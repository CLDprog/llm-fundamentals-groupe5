"""Step 2 evidence: run the first N rows of evals/test_cases.csv through src/llm.py and update
docs/component.md ("Strategies compared": error rate + 4 facts, re-prompts, give-ups, cost).

    python -m scripts.run_component --prompt prompts/route_cot.md --schema src.schema:RouteWithReasoning
    python -m scripts.run_component --list-columns          # if the ticket column is not auto-detected

Every call is logged by src/llm.py in runs/calls.csv (commit it).
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import importlib
import statistics
from pathlib import Path

from src import llm

from src.prompts import load, user_message

CANDIDATES = ["ticket", "question", "input", "text", "message", "query", "prompt", "user_input", "case"]
START, END = "<!-- step2:start -->", "<!-- step2:end -->"


def read_cases(path: str) -> tuple[list[str], list[dict]]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        rd = csv.DictReader(f)
        return list(rd.fieldnames or []), list(rd)


def pick_col(cols: list[str], wanted: str | None) -> str:
    if wanted:
        if wanted not in cols:
            raise SystemExit(f"column {wanted!r} not in {cols}")
        return wanted
    low = {c.lower(): c for c in cols}
    for c in CANDIDATES:
        if c in low:
            return low[c]
    raise SystemExit(f"Cannot tell which column holds the user input. Columns: {cols}. Use --input-col NAME.")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default="evals/test_cases.csv")
    ap.add_argument("--input-col", default=None)
    ap.add_argument("--id-col", default=None)
    ap.add_argument("--prompt", default="prompts/route_zero_shot.md", help="prompt file in prompts/")
    ap.add_argument("--schema", default="src.schema:Route", help="module:PydanticClass")
    ap.add_argument("--model", default=llm.DEFAULT_MODEL)
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--component-md", default="docs/component.md")
    ap.add_argument("--list-columns", action="store_true")
    a = ap.parse_args()

    cols, data = read_cases(a.cases)
    if a.list_columns:
        print(cols)
        return
    col = pick_col(cols, a.input_col)
    idc = a.id_col or ("id" if "id" in cols else cols[0])
    mod, cls = a.schema.split(":")
    Out = getattr(importlib.import_module(mod), cls)
    system, template = load(a.prompt)
    cases = data[: a.n]

    rows, tin, tout, cost, lat = [], 0, 0, 0.0, []
    for i, c in enumerate(cases, 1):
        cid = str(c.get(idc) or i)
        r = llm.ask(system, user_message(template, c[col]), Out, model=a.model, temperature=a.temperature, case_id=cid)
        outcome = "valid first try" if r.first_try_valid else ("valid after re-prompt" if r.ok else "GAVE UP")
        # the label the model chose, compared with the one a person wrote
        got = getattr(r.data, "label", "(none)") if r.ok else "(none)"
        right_strict = got == c["expected"]
        right_either = right_strict or got == c["second_acceptable"]
        rows.append((cid, r.attempts, outcome, (r.errors[-1] if r.errors else "")[:80].replace("|", "/"),
                     c["expected"], got, right_strict, right_either))
        tin, tout = tin + r.input_tokens, tout + r.output_tokens
        lat.append(r.latency_s)
        cost = None if (cost is None or r.cost_usd is None) else cost + r.cost_usd

    n = len(cases)
    first = sum(x[2] == "valid first try" for x in rows)
    rep = sum(x[2] == "valid after re-prompt" for x in rows)
    gave = sum(x[2] == "GAVE UP" for x in rows)
    err_strict = sum(not x[6] for x in rows)   # wrong against the main label
    err_either = sum(not x[7] for x in rows)   # wrong even with the second acceptable label
    block = f"""{START}
### Step 2 run: the first {n} test cases through `src/llm.py`

**Error rate: {err_either} of {n} ({err_either / max(1, n):.0%}) counting the second acceptable label; {err_strict} of {n} ({err_strict / max(1, n):.0%}) against the main label only.** {n - first} of {n} answers were not valid on the first try.

| Fact | Value |
|---|---|
| Model | `{a.model}` |
| Date (UTC) | {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} |
| Parameters | temperature={a.temperature}, max_tokens=600, JSON mode, max 2 re-prompts, max 5 API attempts |
| Test file | `{a.cases}` (first {n} rows, column `{col}`); prompt `{a.prompt}`; schema `{a.schema}` |

| Metric | Value |
|---|---|
| Valid on first try | {first} |
| Needed a re-prompt (then valid) | {rep} |
| Given up | {gave} |
| Tokens in / out | {tin:,} / {tout:,} |
| Cost of the run | {"n/a (no price for this model)" if cost is None else f"${cost:.5f}"} |
| Median latency per case | {statistics.median(lat) if lat else 0:.2f} s |

Raw log, one row per API call: `runs/calls.csv`.

| Case | Expected | Got | Right | Attempts | Outcome | Last error |
|---|---|---|---|---|---|---|
""" + "\n".join(f"| {i} | {exp} | {got} | {'yes' if ok_e else 'NO'} | {k} | {o} | {e} |"
                for i, k, o, e, exp, got, ok_s, ok_e in rows) + f"\n{END}\n"

    p = Path(a.component_md)
    md = p.read_text(encoding="utf-8")
    if START in md:
        s, e = md.index(START), md.index(END) + len(END)
        md = md[:s] + block.rstrip("\n") + md[e:]
    elif "### Deployment recommendation" in md:
        md = md.replace("### Deployment recommendation", block + "\n### Deployment recommendation", 1)
    else:
        md = md.rstrip("\n") + "\n\n" + block
    p.write_text(md, encoding="utf-8")
    print(block)


if __name__ == "__main__":
    main()
