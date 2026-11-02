"""Tests for src/llm.py (Member 2). Fake client: no API key, no network, no cost."""
import csv
import pathlib
import re
from types import SimpleNamespace as NS
from typing import Literal

import pytest
from pydantic import BaseModel

from src import llm

ROOT = pathlib.Path(__file__).resolve().parents[1]


class Out(BaseModel):  # stand-in for Member 3's schema
    category: Literal["order", "refund", "product", "account", "other"]


def resp(text, finish="stop", tin=100, tout=10):
    return NS(choices=[NS(message=NS(content=text), finish_reason=finish)],
              usage=NS(prompt_tokens=tin, completion_tokens=tout, cost=None))


class Fake:
    def __init__(self, items):
        self.items = list(items)
        self.calls = 0
        self.chat = NS(completions=NS(create=self.create))

    def create(self, **kw):
        self.calls += 1
        x = self.items.pop(0)
        if isinstance(x, Exception):
            raise x
        return x


class HTTPErr(Exception):
    def __init__(self, code):
        super().__init__(f"HTTP {code}")
        self.status_code = code


@pytest.fixture(autouse=True)
def tmp_log(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "LOG_PATH", tmp_path / "calls.csv")
    yield tmp_path / "calls.csv"


def rows(p):
    return list(csv.DictReader(p.open())) if p.exists() else []


def run(fake):
    return llm.ask("sys", "ticket", Out, client=fake, sleep=lambda s: None, case_id="T01")


def test_valid_first_try_is_logged(tmp_log):
    r = run(Fake([resp('{"category": "refund"}')]))
    assert r.ok and r.first_try_valid and r.data.category == "refund"
    row = rows(tmp_log)[0]
    assert row["input_tokens"] == "100" and row["validation_passed"] == "True" and row["attempt"] == "1"


def test_reprompt_with_error_then_valid(tmp_log):
    f = Fake([resp('{"category": "banana"}'), resp('{"category": "order"}')])
    r = run(f)
    assert r.ok and r.attempts == 2 and not r.first_try_valid
    assert [x["validation_passed"] for x in rows(tmp_log)] == ["False", "True"]


def test_gives_up_after_two_reprompts(tmp_log):
    f = Fake([resp("not json")] * 3)
    r = run(f)
    assert not r.ok and f.calls == 3 and len(rows(tmp_log)) == 3


def test_truncated_answer_not_trusted(tmp_log):
    r = run(Fake([resp('{"category": "order"}', finish="length"), resp('{"category": "order"}')]))
    assert r.attempts == 2 and "finish_reason=length" in r.errors[0]


def test_transient_errors_retried_once_layer(tmp_log):
    f = Fake([HTTPErr(429), HTTPErr(503), resp('{"category": "other"}')])
    r = run(f)
    assert r.ok and f.calls == 3 and rows(tmp_log)[0]["api_retries"] == "2"


@pytest.mark.parametrize("code", [400, 401, 403, 404])
def test_client_errors_never_retried(tmp_log, code):
    f = Fake([HTTPErr(code)])
    r = run(f)
    assert not r.ok and f.calls == 1 and "HTTPErr" in rows(tmp_log)[0]["error"]


def test_only_llm_py_calls_the_api():
    pat = re.compile(r"chat\.completions\.create|messages\.create|OpenAI\(|Anthropic\(")
    bad = [str(p.relative_to(ROOT)) for p in ROOT.rglob("*.py")
           if not {".venv", "venv", "tests"} & set(p.parts) and p.name != "llm.py"
           and pat.search(p.read_text(encoding="utf-8", errors="ignore"))]
    assert bad == [], f"API called outside src/llm.py: {bad}"


def test_no_key_in_code():
    src = (ROOT / "src" / "llm.py").read_text()
    assert not re.search(r"sk-[A-Za-z0-9-]{20,}", src) and "api_key=" not in src
