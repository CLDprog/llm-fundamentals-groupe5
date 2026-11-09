"""src/llm.py: the ONLY module in this repo that calls the model API (project step 2).

Owner: Member 2 (API integration).

What it guarantees:
- The client is created WITHOUT a key argument: the key comes from the environment (.env) only.
  Two provider families are supported so the judge can differ from the generator (self-enhancement control):
  model names starting with "claude" use the Anthropic SDK (ANTHROPIC_API_KEY); all others use the
  OpenAI-compatible SDK (OPENAI_API_KEY, optional OPENAI_BASE_URL e.g. OpenRouter).
- One retry layer (this one). SDK retries are off (max_retries=0). Only transient errors are retried
  (429 rate limit, timeout/connection, 5xx) with full-jitter exponential backoff; 4xx errors are never retried.
- stop/finish reason is checked BEFORE the text is trusted (e.g. "length" = cut off -> rejected).
- The answer is validated with the Pydantic model given by the caller (src/schema.py, Member 3).
  On failure the model is re-prompted WITH the validation error, at most 2 times, then a clear failure is returned.
- ONE CSV row per API call in runs/calls.csv: time, model, tokens in/out, cost, latency, attempt,
  API retries, stop reason, validation passed, error.

Usage:
    from src.llm import ask
    from src.schema import TicketClassification          # Member 3's model
    res = ask(system_prompt, ticket_text, TicketClassification)
    if res.ok: res.data.category
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import os
import random
import re
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional, Type

from pydantic import BaseModel, ValidationError

try:  # load .env if python-dotenv is installed; the key is never passed in code
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover
    pass

DEFAULT_MODEL = os.getenv("LLM_MODEL", "openai/gpt-4o-mini")
MAX_REPROMPTS = 2
MAX_API_ATTEMPTS = 5
TIMEOUT_S = float(os.getenv("LLM_TIMEOUT_S", "60"))
LOG_PATH = Path(os.getenv("LLM_CALL_LOG", "runs/calls.csv"))
OK_STOP = {"stop", "end_turn", "tool_calls", "tool_use", "stop_sequence"}
# USD per 1M tokens, filled from the provider's price page (date it in decision 0002).
PRICES: dict[str, tuple[float, float]] = json.loads(os.getenv("LLM_PRICES_JSON", "{}")) or {
    "openai/gpt-4o-mini": (0.15, 0.60),
}

LOG_FIELDS = ["timestamp_utc", "model", "case_id", "attempt", "api_retries", "input_tokens", "output_tokens",
              "cost_usd", "latency_s", "stop_reason", "validation_passed", "error"]
_lock = threading.Lock()
_client = None
_anthropic = None


# ---------------------------------------------------------------- client
def get_client():
    """OpenAI-compatible client. No key argument: the SDK reads OPENAI_API_KEY (and OPENAI_BASE_URL,
    e.g. https://openrouter.ai/api/v1) from the environment."""
    global _client
    if _client is None:
        from openai import OpenAI

        if not os.getenv("OPENAI_API_KEY"):
            raise RuntimeError("OPENAI_API_KEY is not set. Copy .env.example to .env and add YOUR key.")
        _client = OpenAI(max_retries=0, timeout=TIMEOUT_S)  # our retry layer is the only one
    return _client


def get_anthropic_client():
    global _anthropic
    if _anthropic is None:
        from anthropic import Anthropic

        if not os.getenv("ANTHROPIC_API_KEY"):
            raise RuntimeError("ANTHROPIC_API_KEY is not set. Add YOUR key to .env.")
        _anthropic = Anthropic(max_retries=0, timeout=TIMEOUT_S)  # no key argument, one retry layer (ours)
    return _anthropic


def _is_openrouter() -> bool:
    return "openrouter" in os.getenv("OPENAI_BASE_URL", "").lower()


def _complete(client, model: str, messages: list[dict], temperature: float, max_tokens: int):
    """One raw API call -> (text, input_tokens, output_tokens, stop_reason, reported_cost)."""
    if model.lower().startswith("claude"):
        client = client if hasattr(client, "messages") else get_anthropic_client()
        system = next((m["content"] for m in messages if m["role"] == "system"), "")
        r = client.messages.create(model=model, system=system, temperature=temperature, max_tokens=max_tokens,
                                   messages=[m for m in messages if m["role"] != "system"])
        text = "".join(getattr(b, "text", "") for b in r.content)
        return text, int(r.usage.input_tokens), int(r.usage.output_tokens), str(r.stop_reason or "unknown").lower(), None
    client = client if hasattr(client, "chat") else get_client()
    kw: dict = {"extra_body": {"usage": {"include": True}}} if _is_openrouter() else {}  # only OpenRouter knows it
    r = client.chat.completions.create(model=model, messages=messages, temperature=temperature,
                                       max_tokens=max_tokens, response_format={"type": "json_object"}, **kw)
    ch, u = r.choices[0], r.usage
    return (ch.message.content or "", int(getattr(u, "prompt_tokens", 0) or 0),
            int(getattr(u, "completion_tokens", 0) or 0), str(ch.finish_reason or "unknown").lower(),
            getattr(u, "cost", None))


# ---------------------------------------------------------------- errors / retry
TRANSIENT, CLIENT = "transient", "client"


def classify(exc: BaseException) -> Optional[str]:
    name = type(exc).__name__.lower()
    code = getattr(exc, "status_code", None) or getattr(getattr(exc, "response", None), "status_code", None)
    try:
        code = int(code) if code is not None else None
    except (TypeError, ValueError):
        code = None
    if code == 429 or "ratelimit" in name:
        return TRANSIENT
    if isinstance(exc, TimeoutError) or "timeout" in name or "connection" in name:
        return TRANSIENT
    if (code is not None and code >= 500) or "internalserver" in name or "overloaded" in name:
        return TRANSIENT
    if (code is not None and 400 <= code < 500) or any(
            k in name for k in ("authentication", "badrequest", "permission", "notfound", "unprocessable")):
        return CLIENT
    return None  # unknown -> not retried, raised


def with_retries(fn: Callable[[], Any], sleep: Callable[[float], None] = time.sleep,
                 max_attempts: int = MAX_API_ATTEMPTS) -> tuple[Any, int]:
    """Return (result, number_of_retries). Only TRANSIENT errors are retried."""
    for attempt in range(1, max_attempts + 1):
        try:
            return fn(), attempt - 1
        except Exception as exc:  # noqa: BLE001
            if classify(exc) != TRANSIENT or attempt == max_attempts:
                exc.api_retries = attempt - 1  # type: ignore[attr-defined]
                raise
            delay = random.uniform(0, min(30.0, 2 ** (attempt - 1)))
            ra = getattr(getattr(exc, "response", None), "headers", {}) or {}
            try:
                delay = max(delay, min(float(ra.get("retry-after")), 30.0))
            except (TypeError, ValueError, AttributeError):
                pass
            sleep(delay)
    raise RuntimeError("unreachable")


# ---------------------------------------------------------------- logging / cost
def cost_usd(model: str, tin: int, tout: int, reported: Optional[float] = None) -> Optional[float]:
    if reported is not None:  # OpenRouter returns the real cost when usage.include=true
        return float(reported)
    p = PRICES.get(model)
    return None if p is None else (tin * p[0] + tout * p[1]) / 1_000_000


def log_call(**row: Any) -> None:
    row.setdefault("timestamp_utc", dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"))
    with _lock:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        new = not LOG_PATH.exists()
        with LOG_PATH.open("a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=LOG_FIELDS)
            if new:
                w.writeheader()
            w.writerow({k: row.get(k, "") for k in LOG_FIELDS})


# ---------------------------------------------------------------- parsing
_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def extract_json(text: str) -> Any:
    t = _FENCE.sub("", (text or "").strip())
    s, e = t.find("{"), t.rfind("}")
    if s == -1 or e <= s:
        raise ValueError("no JSON object found in the response")
    return json.loads(t[s:e + 1])


# ---------------------------------------------------------------- public API
@dataclass
class Result:
    ok: bool
    data: Optional[BaseModel] = None
    attempts: int = 0
    first_try_valid: bool = False
    errors: list[str] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: Optional[float] = 0.0
    latency_s: float = 0.0
    raw: list[str] = field(default_factory=list)


def ask(system: str, user: str, output_model: Type[BaseModel], *, model: str = DEFAULT_MODEL,
        examples: Optional[list[dict]] = None, temperature: float = 0.0, max_tokens: int = 600,
        case_id: str = "", client=None, sleep: Callable[[float], None] = time.sleep) -> Result:
    """Send one ticket, return a validated `output_model` instance or a clean failure.

    `examples`: optional few-shot turns [{"role": "user"|"assistant", "content": ...}, ...] (Member 3).
    """
    schema = json.dumps(output_model.model_json_schema(), ensure_ascii=False)
    sys_msg = (f"{system}\n\nReturn ONLY one JSON object, no markdown, that validates against this JSON Schema:\n"
               f"{schema}")
    messages: list[dict] = [{"role": "system", "content": sys_msg}, *(examples or []),
                            {"role": "user", "content": user}]
    res = Result(ok=False)

    for attempt in range(1, MAX_REPROMPTS + 2):
        res.attempts = attempt
        t0 = time.perf_counter()
        try:
            (text, tin, tout, stop, reported), retries = with_retries(
                lambda: _complete(client, model, messages, temperature, max_tokens), sleep=sleep)
        except Exception as exc:  # non-retryable or retries exhausted: logged, clean failure
            err = f"API {type(exc).__name__}: {str(exc)[:200]}"
            log_call(model=model, case_id=case_id, attempt=attempt, api_retries=getattr(exc, "api_retries", ""),
                     latency_s=f"{time.perf_counter() - t0:.3f}", validation_passed=False, error=err)
            res.errors.append(err)
            return res
        latency = time.perf_counter() - t0
        c = cost_usd(model, tin, tout, reported)
        res.input_tokens += tin
        res.output_tokens += tout
        res.latency_s += latency
        res.cost_usd = None if (c is None or res.cost_usd is None) else res.cost_usd + c
        res.raw.append(text)

        err = ""
        if stop not in OK_STOP:  # check BEFORE trusting the text
            err = f"response not finished normally (finish_reason={stop}): cut off or filtered"
        else:
            try:
                res.data = output_model.model_validate(extract_json(text))
            except (ValueError, ValidationError) as e:
                err = str(e).replace("\n", " ")[:500]

        log_call(model=model, case_id=case_id, attempt=attempt, api_retries=retries, input_tokens=tin,
                 output_tokens=tout, cost_usd="" if c is None else f"{c:.8f}", latency_s=f"{latency:.3f}",
                 stop_reason=stop, validation_passed=not err, error=err[:300])
        if not err:
            res.ok, res.first_try_valid = True, attempt == 1
            return res
        res.errors.append(err)
        messages += [{"role": "assistant", "content": text or "(empty)"},
                     {"role": "user", "content": f"Your previous answer was invalid: {err}\n"
                                                 "Return ONLY one corrected JSON object that satisfies the schema."}]
    return res  # gave up after MAX_REPROMPTS re-prompts
