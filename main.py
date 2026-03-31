import json
import os
import sys
from pathlib import Path

import anthropic

from src.agent.models import CustomerRequest
from src.agent.orchestrator import SupportTriageAgent
from src.store.knowledge_base import KnowledgeBase
from src.store.ticket_store import TicketStore

_DATA_DIR = Path(__file__).parent / "data"

_SAMPLE_REQUESTS: list[dict] = [
    {
        "customer_id": "cust-001",
        "message": (
            "Hi, I've been trying to reset my password for the past two hours but I'm not "
            "receiving the reset email. I checked my spam folder too. I need to access my "
            "account urgently to finish a client deliverable."
        ),
        "channel": "email",
    },
    {
        "customer_id": "cust-002",
        "message": (
            "We were charged twice for our Pro subscription this month. Invoice #INV-20260301 "
            "shows two identical charges of $49 on March 1st. Please refund the duplicate charge."
        ),
        "channel": "chat",
    },
    {
        "customer_id": "cust-003",
        "message": (
            "Our API integration started returning 429 errors yesterday around 14:00 UTC. "
            "We're on the Pro plan and nowhere near our daily quota limit according to our "
            "internal metrics. Is there a rate-limiting issue on your end?"
        ),
        "channel": "email",
    },
]


def _build_agent() -> SupportTriageAgent:
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("Error: ANTHROPIC_API_KEY environment variable is not set.", file=sys.stderr)
        sys.exit(1)

    client = anthropic.Anthropic(api_key=api_key)
    ticket_store = TicketStore()
    knowledge_base = KnowledgeBase(_DATA_DIR / "knowledge_base.json")
    return SupportTriageAgent(
        anthropic_client=client,
        ticket_store=ticket_store,
        knowledge_base=knowledge_base,
    )


def _print_result(result) -> None:
    print("\n" + "=" * 60)
    print(f"TICKET ID     : {result.ticket_id}")
    print(f"SUCCESS       : {result.success}")
    if result.error:
        print(f"ERROR         : {result.error}")
        return
    print(f"CATEGORY      : {result.ticket.category.value}")
    print(f"PRIORITY      : {result.ticket.priority.value}")
    print(f"STATUS        : {result.ticket.status.value}")
    print(f"ACTION        : {result.recommended_action.value}")
    print(f"KB ARTICLES   : {', '.join(result.knowledge_articles_used) or 'none'}")
    print(f"TOOL CALLS    : {len(result.tool_calls)}")
    print()
    print("RESOLUTION SUMMARY")
    print("-" * 40)
    print(result.resolution_summary)
    print()
    print("DRAFT RESPONSE")
    print("-" * 40)
    print(result.draft_response)
    print("=" * 60)

    trace_path = Path(f"trace_{result.ticket_id}.json")
    trace_data = {
        "ticket_id": result.ticket_id,
        "ticket": result.ticket.model_dump(mode="json"),
        "resolution_summary": result.resolution_summary,
        "draft_response": result.draft_response,
        "recommended_action": result.recommended_action.value,
        "knowledge_articles_used": result.knowledge_articles_used,
        "tool_calls": [tc.model_dump(mode="json") for tc in result.tool_calls],
        "success": result.success,
    }
    trace_path.write_text(json.dumps(trace_data, indent=2))
    print(f"\nTrace written to: {trace_path}")


def main() -> None:
    agent = _build_agent()

    if len(sys.argv) > 1:
        input_path = Path(sys.argv[1])
        if not input_path.exists():
            print(f"Error: file not found: {input_path}", file=sys.stderr)
            sys.exit(1)
        raw = json.loads(input_path.read_text())
        requests_data = raw if isinstance(raw, list) else [raw]
    else:
        print("No input file provided — running built-in sample requests.\n")
        requests_data = _SAMPLE_REQUESTS

    for i, data in enumerate(requests_data, 1):
        print(f"\n[Request {i}/{len(requests_data)}] Customer: {data.get('customer_id')}")
        request = CustomerRequest(**data)
        result = agent.run(request)
        _print_result(result)


if __name__ == "__main__":
    main()
