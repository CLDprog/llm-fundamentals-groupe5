"""Step 2 evidence: run the first N test cases through src/llm.py and write docs/llm-component-run.md.

    python -m scripts.run_component --cases evals/test_cases.jsonl --prompt prompts/zero_shot.md
Needs: Member 3's src/schema.py (output model) and a JSONL file with one ticket per line
(fields: "id" and "text" or "ticket"). Every call is logged in runs/calls.csv.
"""
from __future__ import annotations

import argparse
import datetime as dt
import importlib
import json
from pathlib import Path

from src import llm


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default="evals/test_cases.jsonl")
    ap.add_argument("--prompt", default="prompts/zero_shot.md", help="system prompt file")
    ap.add_argument("--schema", default="src.schema:TicketClassification", help="module:PydanticClass")
    ap.add_argument("--model", default=llm.DEFAULT_MODEL)
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--out", default="docs/llm-component-run.md")
    a = ap.parse_args()

    mod, cls = a.schema.split(":")
    Out = getattr(importlib.import_module(mod), cls)
    system = Path(a.prompt).read_text(encoding="utf-8")
    cases = [json.loads(x) for x in Path(a.cases).read_text(encoding="utf-8").splitlines() if x.strip()][:a.n]

    rows, tin, tout, cost, lat = [], 0, 0, 0.0, []
    for c in cases:
        r = llm.ask(system, c.get("text") or c.get("ticket"), Out, model=a.model,
                    temperature=a.temperature, case_id=str(c.get("id")))
        outcome = "valid first try" if r.first_try_valid else ("valid after re-prompt" if r.ok else "FAILED")
        rows.append((c.get("id"), r.attempts, outcome, (r.errors[-1] if r.errors else "")[:90].replace("|", "/")))
        tin, tout, lat = tin + r.input_tokens, tout + r.output_tokens, lat + [r.latency_s]
        cost = None if (cost is None or r.cost_usd is None) else cost + r.cost_usd

    n = len(cases)
    first = sum(o == "valid first try" for _, _, o, _ in rows)
    rep = sum(o == "valid after re-prompt" for _, _, o, _ in rows)
    fail = sum(o == "FAILED" for _, _, o, _ in rows)
    lat.sort()
    md = f"""# src/llm.py on the first {n} test cases (project step 2)

**First-try error rate: {(n - first) / max(1, n):.0%}** ({n - first}/{n}).

| Fact | Value |
|---|---|
| Model | `{a.model}` |
| Date (UTC) | {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} |
| Parameters | temperature={a.temperature}, max_tokens=600, JSON mode, max 2 re-prompts, ≤5 API attempts |
| Test file | `{a.cases}` (first {n}); prompt `{a.prompt}`; schema `{a.schema}` |

| Metric | Value |
|---|---|
| Valid first try / after re-prompt / failed | {first} / {rep} / {fail} |
| Tokens in / out | {tin:,} / {tout:,} |
| Total cost | {"n/a" if cost is None else f"${cost:.5f}"} |
| Median latency per case | {(lat[n // 2] if n else 0):.2f} s |

| Case | Attempts | Outcome | Last error |
|---|---|---|---|
""" + "\n".join(f"| {i} | {k} | {o} | {e} |" for i, k, o, e in rows) + "\n\nRaw per-call log: `runs/calls.csv`.\n"
    Path(a.out).write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
