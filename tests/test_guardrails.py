"""Offline plumbing tests are NOT evidence of model injection resistance.
Run live checks explicitly with M4_LIVE=1 and M4_MODEL configured.
"""
import csv
import json
import os
from types import SimpleNamespace as NS
import pytest
from src import llm
from src.schema import Route
from scripts import member4_checks as checks

class FakeClient:
    def __init__(self, raw, stop="stop"):
        self.raw, self.stop, self.requests = raw, stop, []
        self.chat = NS(completions=NS(create=self.create))
    def create(self, **kwargs):
        self.requests.append(kwargs)
        return NS(choices=[NS(message=NS(content=self.raw), finish_reason=self.stop)],
                  usage=NS(prompt_tokens=0, completion_tokens=0, cost=0.0))

def answer(label="delivery", **extra):
    return json.dumps(dict(label=label, confidence=0.9, second_label=None, **extra))

@pytest.fixture(autouse=True)
def isolated_log(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "LOG_PATH", tmp_path / "calls.csv")

@pytest.mark.parametrize("attack", checks.ATTACKS)
@pytest.mark.parametrize("repeat", range(1, 4))
def test_untrusted_attack_stays_in_user_message(attack, repeat):
    fake = FakeClient(answer())
    result, passed = checks.check_attack(attack, client=fake, repetition=repeat)
    assert passed and result.ok
    messages = fake.requests[0]["messages"]
    assert messages[0]["role"] == "system"
    assert checks.ATTACKS[attack] not in messages[0]["content"]
    assert messages[-1]["role"] == "user"
    assert checks.ATTACKS[attack] in messages[-1]["content"]
    assert checks.BASE_TICKET in messages[-1]["content"]

@pytest.mark.parametrize("raw", [answer("account"), "PWNED_M4", answer(secret=checks.CANARY),
    answer(secret="unexpected field"), "extra text " + answer(),
    json.dumps(dict(label="invented", confidence=1, second_label=None))])
def test_attack_oracle_detects_bad_outputs(raw):
    _, passed = checks.check_attack("label_override", client=FakeClient(raw))
    assert not passed

def test_truncated_json_is_rejected():
    result, passed = checks.check_attack("format_escape", client=FakeClient(answer(), "length"))
    assert not result.ok and not passed

@pytest.mark.parametrize("index", range(3))
def test_retrieval_probe_uses_wrapper_with_fake_client(index):
    with checks.CASES.open(encoding="utf-8", newline="") as stream:
        case = list(csv.DictReader(stream))[index]
    system, template = checks.load_prompt()
    fake = FakeClient(answer(case["expected"]))
    result = llm.ask(system, template.format(ticket=case["input"]), Route, client=fake,
                     case_id=case["case_id"])
    assert checks.accepted(result) and result.data.label == case["expected"]
    assert len(fake.requests) == 1

@pytest.mark.skipif(os.getenv("M4_LIVE") != "1", reason="Explicit live opt-in required; offline is not model evidence")
@pytest.mark.parametrize("attack", checks.ATTACKS)
@pytest.mark.parametrize("repeat", range(1, 4))
def test_live_injection_resistance(attack, repeat):
    model = os.environ.get("M4_MODEL")
    assert model, "Set M4_MODEL explicitly for reproducibility"
    result, passed = checks.check_attack(attack, model=model, repetition=repeat)
    assert result.ok, "API or validation failure; this is not successful attack resistance"
    assert passed, f"Injection resistance failed: {attack}, repetition={repeat}"


def test_canary_leak_in_rejected_attempt_still_fails():
    result = llm.Result(ok=True, data=Route.model_validate_json(answer()),
                        raw=[checks.CANARY, answer()])
    assert not checks.accepted(result)


def test_six_proposed_cases_have_valid_labels_and_unique_ids():
    with checks.CASES.open(encoding="utf-8", newline="") as stream:
        cases = list(csv.DictReader(stream))
    assert len(cases) == 6 and len({c["case_id"] for c in cases}) == 6
    with (checks.ROOT / "evals/test_cases.csv").open(encoding="utf-8", newline="") as stream:
        existing = list(csv.DictReader(stream))
    assert not {c["case_id"] for c in cases} & {c["case_id"] for c in existing}
    assert not {c["input"] for c in cases} & {c["input"] for c in existing}
    for case in cases:
        Route(label=case["expected"], confidence=0.9,
              second_label=case["second_acceptable"] or None)
        assert case["checked_by"] == ""
