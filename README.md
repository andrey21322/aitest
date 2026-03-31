# Support Triage Agent

An AI-powered customer support triage system that automates ticket creation, knowledge base lookup, SLA management, and response drafting for a SaaS platform.

---

## Problem Statement

Support teams in SaaS companies face high volumes of repetitive L1 tickets — password resets, billing inquiries, API questions — that consume engineer time but require no deep expertise. A human agent must read each request, create a ticket, search internal docs, and draft a response. At scale, this is slow and inconsistent.

This agent automates the entire L1 triage workflow: it reads an incoming customer message, creates a structured ticket, searches the knowledge base, computes the SLA deadline, and produces a professional draft response — all in a single multi-step reasoning loop.

---

## What the Agent Does

**In scope:**
- Ingest a free-text customer support message
- Look up the customer's ticket history for context
- Create a support ticket with a category and priority
- Search a knowledge base for relevant self-service articles
- Calculate the SLA deadline based on ticket priority
- Update the ticket with resolution notes and status
- Return a structured JSON result + human-readable draft response

**Out of scope:**
- Sending emails (draft only — no email integration)
- Human escalation routing (produces a flag; actual routing is external)
- Multi-turn conversation with the customer
- Learning from historical resolutions (static KB only)

---

## Business Cases Covered

1. **Account access** — password reset, 2FA lockout, account suspension
2. **Billing disputes** — duplicate charges, refund requests, invoice questions
3. **API / technical issues** — rate limit errors, performance degradation, webhook failures
4. **Subscription management** — plan upgrades/downgrades, pricing questions
5. **Data / compliance** — GDPR export requests, account deletion
6. **Service status** — outage reporting, SLA breach claims

---

## Architecture

```
CustomerRequest
      │
      ▼
┌─────────────────────────────────────────┐
│           Guardrails Layer              │
│  • Input validation (length, format)    │
│  • Prompt injection detection           │
│  • Out-of-scope request blocking        │
└──────────────────┬──────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────┐
│        SupportTriageAgent               │
│   (Anthropic tool-use agentic loop)     │
│                                         │
│  ┌──────────────────────────────────┐   │
│  │         Tool Dispatcher          │   │
│  │  • get_customer_history          │   │
│  │  • create_ticket                 │   │
│  │  • search_knowledge_base         │   │
│  │  • calculate_sla_deadline        │   │
│  │  • update_ticket                 │   │
│  └──────────────────────────────────┘   │
└──────────────────┬──────────────────────┘
        ┌──────────┴──────────┐
        ▼                     ▼
┌───────────────┐   ┌──────────────────┐
│  TicketStore  │   │  KnowledgeBase   │
│ (in-memory    │   │  (JSON + keyword │
│  CRUD store)  │   │   search)        │
└───────────────┘   └──────────────────┘
        │
        ▼
┌───────────────┐
│    Tracer     │
│  (structlog   │
│   + records)  │
└───────────────┘
        │
        ▼
   AgentResult
  (JSON + prose)
```

**Data flow:**
1. `CustomerRequest` passes guardrails
2. Agent sends the message to Claude with all 5 tool schemas
3. Claude reasons and emits `tool_use` blocks in sequence
4. Orchestrator executes each tool call against real stores
5. Tool results are fed back to Claude as `tool_result` blocks
6. Loop continues until Claude emits `end_turn` with a JSON payload
7. Orchestrator assembles `AgentResult` from ticket store + LLM output

**Why a custom orchestrator instead of LangGraph/LangChain?**
The Anthropic tool-use API is first-class — Claude manages its own planning and tool sequencing. A thin hand-rolled loop is more transparent, has fewer dependencies, and gives full control over retry logic and state without fighting framework abstractions.

---

## Setup

**Requirements:** Python 3.11+, an Anthropic API key

```bash
cd support-triage-agent

python -m venv .venv
source .venv/bin/activate     # Windows: .venv\Scripts\activate

pip install -r requirements.txt

export ANTHROPIC_API_KEY=your_key_here
```

---

## Running

**With built-in sample requests (3 scenarios):**
```bash
python main.py
```

**With a custom JSON input file:**
```bash
python main.py path/to/input.json
```

Single request format:
```json
{
  "customer_id": "cust-001",
  "message": "Your message here",
  "channel": "email"
}
```

Batch format (array of the above).

Each run writes a `trace_<TICKET_ID>.json` file containing the full tool call trace.

---

## Tests

```bash
pip install -r requirements.txt
pytest
```

**Test coverage:**
| File | What it tests |
|------|--------------|
| `test_ticket_store.py` | CRUD operations, filtering, ID generation |
| `test_tools.py` | All 5 tool functions, edge cases, error handling |
| `test_guardrails.py` | Input validation, injection patterns, scope checks |
| `test_e2e.py` | Full agent loop with mocked Anthropic client |

Run with verbose output:
```bash
pytest -v
```

---

## Example Input / Output

**Input:**
```json
{
  "customer_id": "cust-001",
  "message": "I've been trying to reset my password for two hours but I'm not receiving the reset email. Checked spam too.",
  "channel": "email"
}
```

**Output (AgentResult):**
```json
{
  "ticket_id": "TKT-3A7F2C1B",
  "ticket": {
    "category": "account",
    "priority": "medium",
    "status": "resolved"
  },
  "recommended_action": "auto_resolve",
  "knowledge_articles_used": ["kb-001"],
  "resolution_summary": "Customer reported password reset email not arriving. KB article kb-001 provides self-service instructions. Ticket marked resolved with guidance provided.",
  "draft_response": "Dear cust-001,\n\nThank you for reaching out...",
  "tool_calls": [
    { "tool_name": "get_customer_history", "duration_ms": 0.3 },
    { "tool_name": "create_ticket", "duration_ms": 0.2 },
    { "tool_name": "search_knowledge_base", "duration_ms": 1.1 },
    { "tool_name": "calculate_sla_deadline", "duration_ms": 0.1 },
    { "tool_name": "update_ticket", "duration_ms": 0.2 }
  ],
  "success": true
}
```

---

## SLA Policy

| Priority | Response deadline | Trigger conditions |
|----------|------------------|--------------------|
| critical | 1 hour | Data loss, security breach, full outage |
| high | 4 hours | Major feature broken, no workaround |
| medium | 24 hours | Partial issue, workaround available |
| low | 72 hours | Inquiry, feature request |

---

## Trade-offs and Limitations

| Area | Current | Production path |
|------|---------|----------------|
| Storage | In-memory dict | PostgreSQL or Firestore |
| KB search | Keyword scoring | Embeddings + vector search |
| Auth | None | API key / JWT per caller |
| Retry | None | Exponential backoff on 529/500 |
| Human handoff | Flag only | Webhook to Slack / Linear |
| Observability | structlog stdout | OpenTelemetry + Datadog |
| Rate limiting | None | Token bucket per customer_id |

**Known limitations:**
- The agent relies on Claude's judgment for priority classification; high-stakes categories (security, data loss) should be verified by a rule-based pre-classifier before the LLM step
- KB search is keyword-based and degrades on long or paraphrased queries
- No persistent state between runs — ticket store is ephemeral

---

## Real-World Usage

**Not in production today.**

Realistic teams that could adopt this immediately:

1. **Early-stage SaaS (< 5 person support team)** — automates L1 triage so the team handles only escalations; requires connecting the ticket store to an existing system (Zendesk, Linear) and wiring the draft response to a mail/chat API.

2. **B2B API platform** (e.g., payment, infrastructure providers) — high volume of repetitive technical tickets (rate limits, auth errors) where KB coverage is high; the agent's auto-resolve rate would be 60–80% with a good KB.

3. **Internal IT / DevOps helpdesk** — same architecture works for employee-facing support with an internal KB; lower compliance requirements than customer-facing.

**What productionization requires:**
- **Persistent storage:** swap `TicketStore` for a real database with audit logging
- **Authentication & authorization:** validate `customer_id` against a CRM before processing
- **Human-in-the-loop:** route `escalate_to_human` results to an on-call queue with SLA alerting
- **Compliance:** PII handling (mask customer data in logs), GDPR deletion coverage, SOC 2 audit trail
- **Monitoring:** latency / error rate dashboards, LLM cost tracking, auto-resolve accuracy measurement
- **Prompt versioning:** treat system prompts as versioned artifacts with regression tests
