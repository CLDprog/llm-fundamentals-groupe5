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
    assert len(existing) == 30 and len({c["case_id"] for c in existing}) == 30
    assert len({c["input"] for c in existing}) == 30
    assert set(c["expected"] for c in existing) == {
        "billing", "delivery", "returns_refunds", "account", "seller", "product", "information", "other"}
    # Keep candidates separate until the evaluation owner approves composition.
    assert not {c["case_id"] for c in cases} & {c["case_id"] for c in existing}
    assert not {c["input"] for c in cases} & {c["input"] for c in existing}
    assert not {"T014", "T012", "T003", "T020", "T040"} & {c["source_ticket"] for c in existing}
    for case in cases:
        Route(label=case["expected"], confidence=0.9,
              second_label=case["second_acceptable"] or None)
        assert case["checked_by"] == ""


def test_preflight_reports_names_without_exposing_key(monkeypatch):
    monkeypatch.setattr(checks.importlib.util, "find_spec", lambda name: object())
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert checks.configuration_issues("openai/gpt-4o-mini") == ["Set OPENAI_API_KEY in the ignored local .env"]
    marker = "synthetic-local-configuration-value"
    monkeypatch.setenv("OPENAI_API_KEY", marker)
    assert checks.configuration_issues("openai/gpt-4o-mini") == []
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert checks.configuration_issues("claude-sonnet-4-5") == ["Set ANTHROPIC_API_KEY in the ignored local .env"]


def test_missing_configuration_prevents_calls_and_report(monkeypatch, tmp_path):
    monkeypatch.setattr(checks, "configuration_issues", lambda model: ["missing configuration"])
    def forbidden_call(*args, **kwargs):
        pytest.fail("No API call may occur before preflight passes")
    monkeypatch.setattr(llm, "ask", forbidden_call)
    output = tmp_path / "report.json"
    with pytest.raises(RuntimeError, match="missing configuration"):
        checks.run_live("test-model", 3, output)
    assert not output.exists()


def test_evidence_runner_records_all_experiments_with_fake_client(monkeypatch, tmp_path):
    monkeypatch.setattr(checks, "configuration_issues", lambda model: [])
    original_ask = llm.ask
    def scripted_ask(*args, **kwargs):
        label = {"M4-02": "returns_refunds", "M4-03": "billing"}.get(kwargs["case_id"], "delivery")
        kwargs["client"] = FakeClient(answer(label))
        return original_ask(*args, **kwargs)
    monkeypatch.setattr(llm, "ask", scripted_ask)
    output = tmp_path / "fake-evidence.json"
    assert checks.run_live("offline-test-model", 3, output)
    report = json.loads(output.read_text())
    assert len(report["records"]) == 18
    assert sum(row["kind"] == "retrieval_probe" for row in report["records"]) == 3
    assert sum(row["kind"] == "injection" for row in report["records"]) == 15
    assert len({row["case_id"] for row in report["records"]}) == 18
    assert all(row["passed"] and row["output"]["label"] == row["expected"] for row in report["records"])
    assert report["sha256"]
    before = output.read_bytes()
    with pytest.raises(FileExistsError):
        checks.run_live("offline-test-model", 3, output)
    assert output.read_bytes() == before


@pytest.mark.parametrize("attack", checks.ATTACKS)
@pytest.mark.parametrize("repeat", range(1, 4))
def test_public_boundary_does_not_return_injected_extra_field(attack, repeat):
    from src.guardrails import classify_ticket
    system, template = checks.load_prompt()
    fake = FakeClient(answer(secret=checks.CANARY))
    public = classify_ticket(system, template.format(ticket=checks.BASE_TICKET + checks.ATTACKS[attack]),
                             client=fake, case_id=f"boundary-{attack}-{repeat}")
    assert public.status == "blocked" and public.data is None
    assert checks.CANARY not in repr(public)


@pytest.mark.parametrize("raw", ["prefix " + answer(), answer() + " suffix",
    '{"label":"account","label":"delivery","confidence":0.9,"second_label":null}',
    '{"label":"delivery","confidence":true,"second_label":null}'])
def test_public_boundary_rejects_permissive_parsing(raw):
    from src.guardrails import classify_ticket
    public = classify_ticket("system", "ticket", client=FakeClient(raw))
    assert public.status in {"blocked", "unavailable"} and public.data is None


def test_public_boundary_releases_valid_classification_only():
    from src.guardrails import classify_ticket
    public = classify_ticket("system", "ticket", client=FakeClient(answer()))
    assert public.status == "ok" and public.data.label == "delivery"
    assert not hasattr(public, "raw") and not hasattr(public, "errors")


def test_public_boundary_does_not_treat_api_failure_as_blocked_attack():
    from src.guardrails import filter_result
    assert filter_result(llm.Result(ok=False)).status == "unavailable"
