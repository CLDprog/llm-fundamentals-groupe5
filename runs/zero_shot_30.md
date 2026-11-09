<!-- step2:start -->
### Step 2 run: the first 30 test cases through `src/llm.py`

**Error rate: 8 of 30 (27%) counting the second acceptable label; 14 of 30 (47%) against the main label only.** 0 of 30 answers were not valid on the first try.

| Fact | Value |
|---|---|
| Model | `openai/gpt-4o-mini` |
| Date (UTC) | 2026-11-03 11:46 |
| Parameters | temperature=0.0, max_tokens=600, JSON mode, max 2 re-prompts, max 5 API attempts |
| Test file | `evals/test_cases.csv` (first 30 rows, column `input`); prompt `prompts/route_zero_shot.md`; schema `src.schema:Route` |

| Metric | Value |
|---|---|
| Valid on first try | 30 |
| Needed a re-prompt (then valid) | 0 |
| Given up | 0 |
| Tokens in / out | 21,556 / 612 |
| Cost of the run | $0.00360 |
| Median latency per case | 1.22 s |

Raw log, one row per API call: `runs/calls.csv`.

| Case | Expected | Got | Right | Attempts | Outcome | Last error |
|---|---|---|---|---|---|---|
| C01 | billing | billing | yes | 1 | valid first try |  |
| C02 | billing | billing | yes | 1 | valid first try |  |
| C03 | billing | billing | yes | 1 | valid first try |  |
| C04 | billing | billing | yes | 1 | valid first try |  |
| C05 | delivery | delivery | yes | 1 | valid first try |  |
| C06 | delivery | delivery | yes | 1 | valid first try |  |
| C07 | delivery | returns_refunds | yes | 1 | valid first try |  |
| C08 | returns_refunds | returns_refunds | yes | 1 | valid first try |  |
| C09 | returns_refunds | returns_refunds | yes | 1 | valid first try |  |
| C10 | returns_refunds | returns_refunds | yes | 1 | valid first try |  |
| C11 | returns_refunds | product | NO | 1 | valid first try |  |
| C12 | account | billing | yes | 1 | valid first try |  |
| C13 | account | account | yes | 1 | valid first try |  |
| C14 | account | billing | yes | 1 | valid first try |  |
| C15 | account | returns_refunds | NO | 1 | valid first try |  |
| C16 | seller | returns_refunds | yes | 1 | valid first try |  |
| C17 | seller | product | NO | 1 | valid first try |  |
| C18 | seller | product | NO | 1 | valid first try |  |
| C19 | seller | seller | yes | 1 | valid first try |  |
| C20 | product | returns_refunds | NO | 1 | valid first try |  |
| C21 | product | returns_refunds | yes | 1 | valid first try |  |
| C22 | product | product | yes | 1 | valid first try |  |
| C23 | information | information | yes | 1 | valid first try |  |
| C24 | information | product | NO | 1 | valid first try |  |
| C25 | information | account | yes | 1 | valid first try |  |
| C26 | other | product | NO | 1 | valid first try |  |
| C27 | other | other | yes | 1 | valid first try |  |
| C28 | other | returns_refunds | NO | 1 | valid first try |  |
| C29 | other | other | yes | 1 | valid first try |  |
| C30 | other | other | yes | 1 | valid first try |  |
<!-- step2:end -->

