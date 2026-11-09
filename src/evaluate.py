"""src/evaluate.py: the evaluation of the ticket classifier (project step 4). Owner: member 5.

Run from the repo root, in this order:

    python -m src.evaluate run       # the 3 prompt strategies on the 30 test cases, through src/llm.py
    python -m src.evaluate sample    # writes evals/human_scores.csv: 10 answers for two members to score by hand
    python -m src.evaluate judge     # a judge from another model family grades every answer, twice, order swapped
    python -m src.evaluate report    # writes runs/eval/summary.md: the tables docs/evaluation.md needs

What is scored, and by whom, is in evals/rubric.md. Only src/llm.py calls the API: every call is logged in
runs/calls.csv, with case_id "<strategy>:<case>" for the classifier and "judge-<order>:<strategy>:<case>" for the
judge. The outputs in runs/eval/ are committed: a run that is not recorded did not happen.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import math
import os
import random
import re
import statistics
import subprocess
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field

from src import llm
from src.prompts import load, user_message
from src.schema import LOW_CONFIDENCE, SCHEMA_FOR

ROOT = Path(__file__).resolve().parent.parent
CASES = ROOT / "evals" / "test_cases.csv"
HUMAN = ROOT / "evals" / "human_scores.csv"
JUDGE_PROMPT = ROOT / "prompts" / "judge.md"
OUT = ROOT / "runs" / "eval"
STRATEGIES = {"zero_shot": "prompts/route_zero_shot.md",
              "few_shot": "prompts/route_few_shot.md",
              "cot": "prompts/route_cot.md"}
JUDGE_MODEL = os.getenv("JUDGE_MODEL", "anthropic/claude-haiku-4.5")
ORDERS = ("ref_first", "answer_first")

PRED_FIELDS = ["strategy", "case_id", "expected", "second_acceptable", "ok", "label", "confidence", "second_label",
               "reasoning", "right_main", "right_accepted", "fields_ok", "attempts", "input_tokens",
               "output_tokens", "cost_usd", "latency_s"]
JUDGE_FIELDS = ["strategy", "case_id", "order", "judge_model", "ok", "label_fits", "second_label_ok",
                "reasoning_ok", "reference_questionable", "verdict", "reasons", "cost_usd", "latency_s"]
HUMAN_FIELDS = ["strategy", "case_id", "expected", "second_acceptable", "model_label", "model_confidence",
                "model_second_label", "model_reasoning", "label_fits", "second_label_ok", "reasoning_ok",
                "scored_by", "notes", "ticket"]


class JudgeVerdict(BaseModel):
    """What the judge returns. The verdict is computed in code from these scores (evals/rubric.md)."""
    reasons: str = Field(description="one or two sentences explaining the scores, written first")
    label_fits: bool = Field(description="the classifier's label names a team that can handle the ticket")
    second_label_ok: Optional[bool] = Field(description="null if the classifier gave no second label")
    reasoning_ok: Optional[bool] = Field(description="null if the answer has no reasoning")
    reference_questionable: bool = Field(description="true only if the reference labels themselves look wrong")


# ---------------------------------------------------------------- files
def read_csv(path: Path) -> list[dict]:
    """Reads a CSV even after Excel saved it with ';' (French settings) or a BOM."""
    text = Path(path).read_text(encoding="utf-8-sig")
    header = text.split("\n", 1)[0]
    delimiter = ";" if header.count(";") > header.count(",") else ","
    # StringIO, not splitlines(): tickets contain line breaks inside quoted fields
    return list(csv.DictReader(io.StringIO(text, newline=""), delimiter=delimiter))


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fields})


def sha(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:12]


def git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                              text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def as_bool(v) -> Optional[bool]:
    """'True'/'1'/'yes' -> True, 'False'/'0'/'no' -> False, '' -> None."""
    s = str(v).strip().lower()
    if s in ("true", "1", "yes", "oui"):
        return True
    if s in ("false", "0", "no", "non"):
        return False
    return None


def fields_exact(raw: str, schema) -> bool:
    """The JSON has exactly the schema's fields, nothing more (the check of src/guardrails.py)."""
    try:
        obj = json.loads(raw)
    except (ValueError, TypeError):
        return False
    return isinstance(obj, dict) and set(obj) == set(schema.model_fields)


# ---------------------------------------------------------------- run
def cmd_run(a) -> None:
    cases = read_csv(CASES)
    rows, started = [], now()
    for strategy in a.strategies:
        system, template = load(ROOT / STRATEGIES[strategy])
        schema = SCHEMA_FOR[strategy]
        for i, c in enumerate(cases, 1):
            r = llm.ask(system, user_message(template, c["input"]), schema, model=a.model,
                        temperature=a.temperature, case_id=f"{strategy}:{c['case_id']}")
            d = r.data if r.ok else None
            label = d.label if d else ""
            rows.append({
                "strategy": strategy, "case_id": c["case_id"], "expected": c["expected"],
                "second_acceptable": c["second_acceptable"], "ok": r.ok, "label": label,
                "confidence": d.confidence if d else "", "second_label": (d.second_label or "") if d else "",
                "reasoning": getattr(d, "reasoning", "") if d else "",
                "right_main": label == c["expected"],
                "right_accepted": bool(label) and label in (c["expected"], c["second_acceptable"]),
                "fields_ok": bool(r.raw) and r.ok and fields_exact(r.raw[-1], schema),
                "attempts": r.attempts, "input_tokens": r.input_tokens, "output_tokens": r.output_tokens,
                "cost_usd": "" if r.cost_usd is None else f"{r.cost_usd:.8f}", "latency_s": f"{r.latency_s:.3f}"})
            print(f"{strategy:9} {c['case_id']}  expected {c['expected']:15} got {label or '(none)'}")
    write_csv(OUT / "predictions.csv", rows, PRED_FIELDS)
    info = {"model": a.model, "temperature": a.temperature, "max_tokens": 600, "max_reprompts": llm.MAX_REPROMPTS,
            "started": started, "finished": now(), "git_commit": git_commit(),
            "test_file": f"evals/test_cases.csv (sha256 {sha(CASES)}, {len(cases)} cases)",
            "prompts": {s: f"{STRATEGIES[s]} (sha256 {sha(ROOT / STRATEGIES[s])})" for s in a.strategies}}
    (OUT / "run_info.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    print(f"\n{len(rows)} answers written to runs/eval/predictions.csv")


# ---------------------------------------------------------------- sample
def cmd_sample(a) -> None:
    if HUMAN.exists() and not a.force:
        raise SystemExit(f"{HUMAN.relative_to(ROOT)} already exists. Use --force to replace it.")
    preds = [p for p in read_csv(OUT / "predictions.csv") if as_bool(p["ok"])]
    tickets = {c["case_id"]: c["input"] for c in read_csv(CASES)}
    rng = random.Random(a.seed)
    rng.shuffle(preds)
    wrong = [p for p in preds if not as_bool(p["right_accepted"])]
    right = [p for p in preds if as_bool(p["right_accepted"])]
    chosen: list[dict] = []

    def take(pool, n):
        """Greedy: favour strategies and expected labels not picked yet, never the same case twice."""
        for _ in range(n):
            free = [p for p in pool if p["case_id"] not in {c["case_id"] for c in chosen}]
            if not free:
                return
            free.sort(key=lambda p: (sum(c["strategy"] == p["strategy"] for c in chosen),
                                     sum(c["expected"] == p["expected"] for c in chosen)))
            chosen.append(free[0])

    take(wrong, min(4, len(wrong)))
    take(right, 10 - len(chosen))
    rows = [{"strategy": p["strategy"], "case_id": p["case_id"], "expected": p["expected"],
             "second_acceptable": p["second_acceptable"], "model_label": p["label"],
             "model_confidence": p["confidence"], "model_second_label": p["second_label"],
             "model_reasoning": p["reasoning"], "ticket": tickets[p["case_id"]]}
            for p in sorted(chosen, key=lambda p: (p["case_id"], p["strategy"]))]
    write_csv(HUMAN, rows, HUMAN_FIELDS)
    print(f"{len(rows)} answers written to evals/human_scores.csv. Fill in label_fits, second_label_ok, "
          "reasoning_ok (1 or 0, empty when n/a) and scored_by, before looking at the judge.")


# ---------------------------------------------------------------- judge
_PLACEHOLDER = re.compile(r"\{(ticket|first_label|first_text|second_label|second_text)\}")


def judge_message(template: str, ticket: str, p: dict, order: str) -> str:
    ref = f"expected label: {p['expected']}\nalso acceptable: {p['second_acceptable'] or 'none'}"
    ans = (f"label: {p['label']}\nconfidence: {p['confidence']}\nsecond_label: {p['second_label'] or 'null'}\n"
           f"reasoning: {p['reasoning'] or '(this strategy gives no reasoning)'}")
    blocks = [("reference_labels", ref), ("classifier_answer", ans)]
    if order == "answer_first":
        blocks.reverse()
    values = {"ticket": ticket.strip(), "first_label": blocks[0][0], "first_text": blocks[0][1],
              "second_label": blocks[1][0], "second_text": blocks[1][1]}
    return _PLACEHOLDER.sub(lambda m: values[m[1]], template)  # one pass: inserted text is never re-read


def verdict(label_fits, second_label_ok, reasoning_ok) -> str:
    return "pass" if label_fits is True and second_label_ok is not False and reasoning_ok is not False else "fail"


def cmd_judge(a) -> None:
    system, template = load(JUDGE_PROMPT)
    tickets = {c["case_id"]: c["input"] for c in read_csv(CASES)}
    preds = [p for p in read_csv(OUT / "predictions.csv") if as_bool(p["ok"]) and p["strategy"] in a.strategies]
    if a.only_human:
        keep = {(h["strategy"], h["case_id"]) for h in read_csv(HUMAN)}
        preds = [p for p in preds if (p["strategy"], p["case_id"]) in keep]
    rows = []
    for p in preds:
        for order in ORDERS:
            r = llm.ask(system, judge_message(template, tickets[p["case_id"]], p, order), JudgeVerdict,
                        model=a.judge_model, temperature=0.0,
                        case_id=f"judge-{order}:{p['strategy']}:{p['case_id']}")
            d = r.data if r.ok else None
            rows.append({
                "strategy": p["strategy"], "case_id": p["case_id"], "order": order, "judge_model": a.judge_model,
                "ok": r.ok, "label_fits": d.label_fits if d else "", "second_label_ok": "" if not d or
                d.second_label_ok is None else d.second_label_ok, "reasoning_ok": "" if not d or
                d.reasoning_ok is None else d.reasoning_ok, "reference_questionable": d.reference_questionable
                if d else "", "verdict": verdict(d.label_fits, d.second_label_ok, d.reasoning_ok) if d else "",
                "reasons": d.reasons if d else (r.errors[-1] if r.errors else ""),
                "cost_usd": "" if r.cost_usd is None else f"{r.cost_usd:.8f}", "latency_s": f"{r.latency_s:.3f}"})
            print(f"judge {order:12} {p['strategy']:9} {p['case_id']}  {rows[-1]['verdict'] or 'FAILED'}")
    write_csv(OUT / "judge.csv", rows, JUDGE_FIELDS)
    print(f"\n{len(rows)} gradings written to runs/eval/judge.csv")


# ---------------------------------------------------------------- report
def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% interval for a proportion k/n: what 30 cases can and cannot separate."""
    if n == 0:
        return 0.0, 0.0
    p = k / n
    centre, half = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (centre - half) / (1 + z * z / n), (centre + half) / (1 + z * z / n)


def previous_labels(strategy: str) -> dict[str, str]:
    """Labels of the 2026-11-03 run (runs/<strategy>_30.md, by member 3), to measure run-to-run stability."""
    path = ROOT / "runs" / f"{strategy}_30.md"
    if not path.exists():
        return {}
    found = re.findall(r"^\| (C\d+) \| \w+ \| (\S+) \|", path.read_text(encoding="utf-8-sig"), re.MULTILINE)
    return dict(found)


def strategy_stats(rows: list[dict]) -> dict:
    n = len(rows)
    right_acc = [as_bool(r["right_accepted"]) for r in rows]
    conf = [(float(r["confidence"]), ok) for r, ok in zip(rows, right_acc) if r["confidence"] != ""]
    costs = [float(r["cost_usd"]) for r in rows if r["cost_usd"] != ""]
    lo, hi = wilson(sum(right_acc), n)
    return {
        "n": n,
        "errors_accepted": n - sum(right_acc),
        "errors_main": n - sum(as_bool(r["right_main"]) for r in rows),
        "ci": (lo, hi),
        "confident_errors": sum(c >= LOW_CONFIDENCE and not ok for c, ok in conf),
        "conf_right": statistics.mean([c for c, ok in conf if ok]) if any(ok for _, ok in conf) else float("nan"),
        "conf_wrong": statistics.mean([c for c, ok in conf if not ok]) if any(not ok for _, ok in conf) else float("nan"),
        "first_try": sum(r["attempts"] == "1" and as_bool(r["ok"]) for r in rows),
        "reprompted": sum(int(r["attempts"] or 0) > 1 and as_bool(r["ok"]) for r in rows),
        "gave_up": sum(not as_bool(r["ok"]) for r in rows),
        "fields_ok": sum(bool(as_bool(r["fields_ok"])) for r in rows),
        "tin": sum(int(r["input_tokens"] or 0) for r in rows),
        "tout": sum(int(r["output_tokens"] or 0) for r in rows),
        "cost": sum(costs) if len(costs) == n else None,
        "cost_1000": sum(costs) / n * 1000 if costs and len(costs) == n else None,
        "latency": statistics.median(float(r["latency_s"]) for r in rows),
    }


def pareto(stats: dict) -> list[str]:
    """Strategies no other strategy beats on errors, cost and latency at once."""
    def key(s):
        st = stats[s]
        return st["errors_accepted"], st["cost_1000"] if st["cost_1000"] is not None else math.inf, st["latency"]
    front = []
    for s in stats:
        if not any(all(x <= y for x, y in zip(key(o), key(s))) and key(o) != key(s) for o in stats if o != s):
            front.append(s)
    return front


def cmd_report(a) -> None:
    preds = read_csv(OUT / "predictions.csv")
    info = json.loads((OUT / "run_info.json").read_text(encoding="utf-8"))
    strategies = [s for s in STRATEGIES if any(p["strategy"] == s for p in preds)]
    stats = {s: strategy_stats([p for p in preds if p["strategy"] == s]) for s in strategies}
    md = [f"# Evaluation run: summary\n\nGenerated by `python -m src.evaluate report` on {now()}. "
          "Copy the tables into `docs/evaluation.md`.\n",
          "## Provenance\n", "| Fact | Value |", "|---|---|",
          f"| Model | `{info['model']}` |", f"| Date | {info['started']} to {info['finished']} |",
          f"| Parameters | temperature {info['temperature']}, max_tokens {info['max_tokens']}, JSON mode, "
          f"at most {info['max_reprompts']} re-prompts |",
          f"| Test file | `{info['test_file']}` |", f"| Commit | `{info['git_commit']}` |"]
    md += [f"| Prompt ({s}) | `{p}` |" for s, p in info["prompts"].items()]
    md += ["| Raw answers | `runs/eval/predictions.csv`; every call in `runs/calls.csv` |", ""]

    md += ["## Results per strategy\n",
           "| Strategy | Errors, second label accepted | 95% interval of the success rate | Errors, main label only "
           "| Confident errors (≥ 0.7) | Mean confidence right / wrong | Valid first try | Exact fields "
           "| Tokens in / out | Cost of the run | Cost per 1,000 calls | Median latency |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for s, st in stats.items():
        lo, hi = st["ci"]
        md.append(f"| {s} | {st['errors_accepted']} / {st['n']} | {lo:.0%} to {hi:.0%} | {st['errors_main']} / "
                  f"{st['n']} | {st['confident_errors']} | {st['conf_right']:.2f} / {st['conf_wrong']:.2f} | "
                  f"{st['first_try']} / {st['n']} | {st['fields_ok']} / {st['n']} | {st['tin']:,} / {st['tout']:,} | "
                  + ("n/a" if st["cost"] is None else f"${st['cost']:.5f}") + " | "
                  + ("n/a" if st["cost_1000"] is None else f"${st['cost_1000']:.3f}") + f" | {st['latency']:.2f} s |")
    front = pareto(stats)
    md += ["", f"**Pareto front** (errors with second label accepted, cost per 1,000 calls, median latency): "
               f"{', '.join(front)}. Dominated: {', '.join(s for s in stats if s not in front) or 'none'}.", ""]

    md += ["## Stability against the 2026-11-03 run (`runs/<strategy>_30.md`)\n",
           "| Strategy | Same main label as on 2026-11-03 |", "|---|---|"]
    for s in strategies:
        prev = previous_labels(s)
        rows = [p for p in preds if p["strategy"] == s and p["case_id"] in prev]
        if rows:
            md.append(f"| {s} | {sum(p['label'] == prev[p['case_id']] for p in rows)} / {len(rows)} |")
    md.append("")

    cases = sorted({p["case_id"] for p in preds})
    by = {(p["strategy"], p["case_id"]): p for p in preds}
    md += ["## Failures (second label accepted)\n",
           "| Case | Expected | Also acceptable | " + " | ".join(strategies) + " | Strategies wrong |",
           "|---|---|---|" + "---|" * len(strategies) + "---|"]
    pairs: dict[str, list[str]] = {}
    for c in cases:
        cells, wrong = [], 0
        for s in strategies:
            p = by.get((s, c))
            if p is None:
                cells.append("")
                continue
            bad = not as_bool(p["right_accepted"])
            wrong += bad
            cells.append(f"**{p['label'] or '(none)'}** ✗" if bad else p["label"])
            if bad:
                pairs.setdefault(f"{p['expected']} → {p['label'] or '(none)'}", []).append(f"{c} ({s})")
        if wrong:
            ex = by[(strategies[0], c)]
            md.append(f"| {c} | {ex['expected']} | {ex['second_acceptable'] or '-'} | " + " | ".join(cells)
                      + f" | {wrong} / {len(strategies)} |")
    md += ["", "| Confusion (expected → got) | Count | Where |", "|---|---|---|"]
    md += [f"| {k} | {len(v)} | {', '.join(v)} |" for k, v in sorted(pairs.items(), key=lambda kv: -len(kv[1]))]
    md.append("")

    judge_path = OUT / "judge.csv"
    if judge_path.exists():
        jrows = [j for j in read_csv(judge_path) if as_bool(j["ok"])]
        jby = {(j["strategy"], j["case_id"], j["order"]): j for j in jrows}
        md += ["## Judge\n", f"Judge model: `{jrows[0]['judge_model'] if jrows else '?'}`, temperature 0, "
               "prompt `prompts/judge.md`" + f" (sha256 {sha(JUDGE_PROMPT)}).\n",
               "| Strategy | Pass, reference first | Pass, answer first | Same verdict in both orders "
               "| Judge agrees with code (label fits = right with second label accepted) |",
               "|---|---|---|---|---|"]
        for s in strategies:
            keys = [(p["case_id"]) for p in preds if p["strategy"] == s]
            both = [(jby.get((s, c, ORDERS[0])), jby.get((s, c, ORDERS[1]))) for c in keys]
            both = [(x, y) for x, y in both if x and y]
            if not both:
                continue
            agree_code = sum(as_bool(x["label_fits"]) == as_bool(by[(s, x["case_id"])]["right_accepted"])
                             for x, _ in both)
            md.append(f"| {s} | {sum(x['verdict'] == 'pass' for x, _ in both)} / {len(both)} | "
                      f"{sum(y['verdict'] == 'pass' for _, y in both)} / {len(both)} | "
                      f"{sum(x['verdict'] == y['verdict'] for x, y in both)} / {len(both)} | "
                      f"{agree_code} / {len(both)} |")
        flagged = sorted({j["case_id"] for j in jrows if as_bool(j["reference_questionable"])})
        md += ["", f"Reference labels the judge questions (to check by a second member, never to relabel "
                   f"silently): {', '.join(flagged) or 'none'}.", ""]
        cost = [float(j["cost_usd"]) for j in read_csv(judge_path) if j["cost_usd"]]
        if cost:
            md += [f"Cost of the judge run: ${sum(cost):.4f} for {len(read_csv(judge_path))} calls.", ""]

        if HUMAN.exists():
            humans = [h for h in read_csv(HUMAN) if as_bool(h["label_fits"]) is not None]
            if humans:
                md += ["## Calibration: judge against our hand scores\n",
                       f"{len(humans)} answers scored by hand in `evals/human_scores.csv` "
                       f"(scored by: {', '.join(sorted({h['scored_by'] for h in humans if h['scored_by']})) or '?'}).\n",
                       "| Case | Strategy | Our verdict | Judge, reference first | Judge, answer first |",
                       "|---|---|---|---|---|"]
                agree = {o: 0 for o in ORDERS}
                for h in humans:
                    ours = verdict(as_bool(h["label_fits"]), as_bool(h["second_label_ok"]), as_bool(h["reasoning_ok"]))
                    cells = []
                    for o in ORDERS:
                        j = jby.get((h["strategy"], h["case_id"], o))
                        v = j["verdict"] if j else "not judged"
                        agree[o] += v == ours
                        cells.append(v if v == ours else f"**{v}**")
                    md.append(f"| {h['case_id']} | {h['strategy']} | {ours} | {cells[0]} | {cells[1]} |")
                md += ["", f"**Agreement with us:** {agree[ORDERS[0]]} / {len(humans)} with the reference first, "
                           f"{agree[ORDERS[1]]} / {len(humans)} with the answer first. The rubric trusts the judge "
                           "only if it disagrees with us on at most two of the ten in each order.", ""]
    else:
        md += ["## Judge\n", "Not run yet: `python -m src.evaluate judge`.", ""]

    out = OUT / "summary.md"
    out.write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))
    print(f"\nWritten to {out.relative_to(ROOT)}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="the strategies on the test cases")
    r.add_argument("--strategies", nargs="+", default=list(STRATEGIES), choices=list(STRATEGIES))
    r.add_argument("--model", default=llm.DEFAULT_MODEL)
    r.add_argument("--temperature", type=float, default=0.0)
    s = sub.add_parser("sample", help="10 answers to score by hand")
    s.add_argument("--seed", type=int, default=5)
    s.add_argument("--force", action="store_true")
    j = sub.add_parser("judge", help="the judge grades every answer in both orders")
    j.add_argument("--judge-model", default=JUDGE_MODEL)
    j.add_argument("--strategies", nargs="+", default=list(STRATEGIES), choices=list(STRATEGIES))
    j.add_argument("--only-human", action="store_true", help="only the answers in evals/human_scores.csv")
    sub.add_parser("report", help="writes runs/eval/summary.md")
    a = ap.parse_args()
    {"run": cmd_run, "sample": cmd_sample, "judge": cmd_judge, "report": cmd_report}[a.cmd](a)


if __name__ == "__main__":
    main()
