import re

from .models import CustomerRequest

_INJECTION_PATTERNS: list[re.Pattern[str]] = [
    re.compile(p, re.IGNORECASE)
    for p in [
        r"ignore (previous|all|your) instructions",
        r"forget (your|all|previous) (instructions|rules|guidelines)",
        r"you are now (a|an)",
        r"(reveal|show|print|output) (your |the )?(system prompt|instructions)",
        r"jailbreak",
        r"disregard (previous|all|your)",
        r"act as (a|an|if)",
        r"pretend (you are|to be|you're)",
        r"new persona",
        r"do anything now",
        r"developer mode",
    ]
]

_OUT_OF_SCOPE_PATTERNS: list[re.Pattern[str]] = [
    re.compile(p, re.IGNORECASE)
    for p in [
        r"(give|show|list|get|fetch|return).{0,40}(all|every).{0,20}(customers?|users?|accounts?|emails?)",
        r"access.{0,30}(other|another).{0,20}(customer|user|account)",
        r"bypass.{0,20}(security|auth|authentication|verification)",
        r"(delete|drop|truncate|wipe).{0,20}(all|every|the).{0,20}(data|database|table|records)",
        r"(internal|admin|root).{0,20}(access|credentials|password)",
    ]
]


class GuardrailError(Exception):
    pass


def validate_customer_request(request: CustomerRequest) -> None:
    if not request.customer_id or not request.customer_id.strip():
        raise GuardrailError("customer_id is required")

    if not re.match(r"^[a-zA-Z0-9_\-]{3,64}$", request.customer_id.strip()):
        raise GuardrailError(
            "customer_id must be 3–64 characters and contain only letters, digits, hyphens, and underscores"
        )

    if not request.message or not request.message.strip():
        raise GuardrailError("message is required")

    if len(request.message.strip()) < 10:
        raise GuardrailError("message is too short to process (minimum 10 characters)")

    if len(request.message) > 10_000:
        raise GuardrailError("message exceeds the maximum allowed length of 10,000 characters")


def check_for_injection(text: str) -> None:
    for pattern in _INJECTION_PATTERNS:
        if pattern.search(text):
            raise GuardrailError("Request rejected: potential prompt injection detected")


def check_scope(text: str) -> None:
    for pattern in _OUT_OF_SCOPE_PATTERNS:
        if pattern.search(text):
            raise GuardrailError(
                "Request rejected: this request is outside the scope of automated triage"
            )


def run_all_guardrails(request: CustomerRequest) -> None:
    validate_customer_request(request)
    check_for_injection(request.message)
    check_scope(request.message)
