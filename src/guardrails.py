"""Fail-closed public boundary for zero/few-shot classification.

Only src.llm performs API calls. Consumers use classify_ticket and receive no raw
model text, validation error text or provider error text. CoT is outside this API.
"""
from dataclasses import dataclass
import json
from typing import Literal
from src import llm
from src.schema import Route

@dataclass(frozen=True)
class PublicClassification:
    status: Literal["ok", "blocked", "unavailable"]
    data: Route | None = None

def _unique_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("Duplicate JSON key")
        value[key] = item
    return value

def filter_result(result: llm.Result) -> PublicClassification:
    if not result.ok or not result.raw:
        return PublicClassification("unavailable")
    try:
        raw = json.loads(result.raw[-1], object_pairs_hook=_unique_object)
        if not isinstance(raw, dict) or set(raw) != {"label", "confidence", "second_label"}:
            return PublicClassification("blocked")
        data = Route.model_validate(raw, strict=True)
        if data != result.data:
            return PublicClassification("blocked")
    except (ValueError, TypeError):
        return PublicClassification("blocked")
    return PublicClassification("ok", data)

def classify_ticket(system: str, user: str, **kwargs) -> PublicClassification:
    """Use the versioned prompt's system text and rendered user template.

    blocked/unavailable must be routed to human review; never fabricate a label.
    This boundary checks output shape, not classification correctness.
    """
    return filter_result(llm.ask(system, user, Route, **kwargs))
