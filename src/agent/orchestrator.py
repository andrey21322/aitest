import json
import time
import uuid
from typing import Any

import anthropic
import structlog

from .guardrails import GuardrailError, run_all_guardrails
from .models import (
    AgentResult,
    CustomerRequest,
    RecommendedAction,
    Ticket,
    TicketCategory,
    TicketPriority,
    TicketStatus,
)
from .prompts import SYSTEM_PROMPT, build_user_message
from .tools import TOOL_DEFINITIONS, execute_tool
from ..observability.tracer import Tracer
from ..store.knowledge_base import KnowledgeBase
from ..store.ticket_store import TicketStore

_logger = structlog.get_logger()

_MAX_ITERATIONS = 10
_DEFAULT_MODEL = "claude-sonnet-4-6"


class AgentError(Exception):
    pass


class SupportTriageAgent:
    def __init__(
        self,
        anthropic_client: anthropic.Anthropic,
        ticket_store: TicketStore,
        knowledge_base: KnowledgeBase,
        model: str = _DEFAULT_MODEL,
    ) -> None:
        self._client = anthropic_client
        self._ticket_store = ticket_store
        self._knowledge_base = knowledge_base
        self._model = model

    def run(self, request: CustomerRequest) -> AgentResult:
        tracer = Tracer(str(uuid.uuid4()))
        tracer.log_event("agent_start", customer_id=request.customer_id, channel=request.channel)

        try:
            run_all_guardrails(request)
        except GuardrailError as exc:
            tracer.log_event("guardrail_rejected", reason=str(exc))
            return self._rejected_result(request, str(exc))

        messages: list[dict[str, Any]] = [
            {"role": "user", "content": build_user_message(request)}
        ]

        created_ticket_id: str | None = None
        articles_used: list[str] = []

        for iteration in range(1, _MAX_ITERATIONS + 1):
            tracer.log_event("llm_call", iteration=iteration)

            response = self._client.messages.create(
                model=self._model,
                max_tokens=4096,
                system=SYSTEM_PROMPT,
                tools=TOOL_DEFINITIONS,
                messages=messages,
            )

            messages.append({"role": "assistant", "content": response.content})

            if response.stop_reason == "end_turn":
                break

            if response.stop_reason != "tool_use":
                tracer.log_event("unexpected_stop_reason", stop_reason=response.stop_reason)
                break

            tool_results: list[dict[str, Any]] = []
            for block in response.content:
                if block.type != "tool_use":
                    continue

                tool_start = time.perf_counter()
                tool_output = execute_tool(
                    name=block.name,
                    inputs=block.input,
                    ticket_store=self._ticket_store,
                    knowledge_base=self._knowledge_base,
                )
                duration_ms = (time.perf_counter() - tool_start) * 1000

                tracer.record_tool_call(block.name, block.input, tool_output, duration_ms)

                if block.name == "create_ticket" and "ticket_id" in tool_output:
                    created_ticket_id = tool_output["ticket_id"]

                if block.name == "search_knowledge_base" and "articles" in tool_output:
                    for article in tool_output["articles"]:
                        articles_used.append(article["id"])

                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": json.dumps(tool_output),
                    }
                )

            messages.append({"role": "user", "content": tool_results})

        else:
            tracer.log_event("max_iterations_reached", iterations=_MAX_ITERATIONS)

        if created_ticket_id is None:
            raise AgentError("Agent completed without creating a ticket")

        ticket = self._ticket_store.get(created_ticket_id)
        final_text = self._extract_text(response.content)
        parsed = self._parse_json_response(final_text)

        tracer.log_event(
            "agent_complete",
            ticket_id=created_ticket_id,
            recommended_action=parsed.get("recommended_action"),
        )

        return AgentResult(
            ticket_id=created_ticket_id,
            ticket=ticket,
            resolution_summary=parsed.get("resolution_summary", ""),
            draft_response=parsed.get("draft_response", ""),
            recommended_action=RecommendedAction(
                parsed.get("recommended_action", RecommendedAction.ESCALATE_TO_HUMAN.value)
            ),
            knowledge_articles_used=list(set(articles_used)),
            tool_calls=tracer.get_tool_calls(),
            success=True,
        )

    def _extract_text(self, content: list[Any]) -> str:
        for block in content:
            if hasattr(block, "type") and block.type == "text":
                return block.text
        return ""

    def _parse_json_response(self, text: str) -> dict[str, Any]:
        start = text.find("{")
        end = text.rfind("}") + 1
        if start == -1 or end == 0:
            return {
                "resolution_summary": text.strip(),
                "draft_response": "",
                "recommended_action": RecommendedAction.ESCALATE_TO_HUMAN.value,
            }
        try:
            return json.loads(text[start:end])
        except json.JSONDecodeError:
            return {
                "resolution_summary": text.strip(),
                "draft_response": "",
                "recommended_action": RecommendedAction.ESCALATE_TO_HUMAN.value,
            }

    def _rejected_result(self, request: CustomerRequest, reason: str) -> AgentResult:
        placeholder_ticket = Ticket(
            customer_id=request.customer_id,
            subject="Rejected — failed guardrail check",
            description=request.message[:500],
            category=TicketCategory.GENERAL,
            priority=TicketPriority.LOW,
            status=TicketStatus.CLOSED,
        )
        return AgentResult(
            ticket_id=placeholder_ticket.id,
            ticket=placeholder_ticket,
            resolution_summary=f"Request rejected by guardrails: {reason}",
            draft_response="",
            recommended_action=RecommendedAction.ESCALATE_TO_HUMAN,
            knowledge_articles_used=[],
            tool_calls=[],
            success=False,
            error=reason,
        )
