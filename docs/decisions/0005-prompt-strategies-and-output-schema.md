# 0005: Route tickets with a checked record and three versioned prompts; drop chain-of-thought

- **Status:** accepted
- **Date:** 2026-11-03
- **Author:** Caillaud Jérémy (CLDprog)
- **Lesson:** L01 (prompt patterns), L02 (structured output)

## Context

The classifier must return an answer the code can use without guessing, and the group must choose between three prompt strategies on evidence (project steps 2 and 4).

Measured on 2026-11-03 with `openai/gpt-4o-mini` through OpenRouter, temperature 0, on the 30 cases of `evals/test_cases.csv` (labels not yet checked by a second member), one run per strategy (`runs/*_30.md`):

| Strategy | Errors, second label accepted | Cost per 1,000 calls | Median latency | Output tokens |
|---|---|---|---|---|
| Zero-shot | 8 / 30 | $0.120 | 1.22 s | 612 |
| Few-shot (5 examples) | 7 / 30 | $0.171 | 1.17 s | 623 |
| Chain-of-thought | 10 / 30 | $0.175 | 1.57 s | 2,499 |

All 90 answers were valid on the first try.

## Options considered

| Option | For | Against |
|---|---|---|
| Free-text answer, parsed by code | Fewest tokens | The parser can misread a right answer (lesson 1, section 8) |
| Record with `label` only | Simple | Hides the 21 of 30 cases where a second label also fits |
| Record with `label`, `confidence`, `second_label`, and a rule in code | The agent sees the runner-up when the model is unsure | One more field; the threshold must be measured |
| Chain-of-thought prompt | Reasoning before the label | Dominated on all three axes in our run |
| Zero-shot and few-shot prompts | Both on the Pareto front | One case apart: 30 cases cannot separate them |

## Criteria

Errors with the second label accepted (the useful measure for a triage tool), cost per 1,000 calls, median latency, and whether the code can rely on the answer without guessing.

## Decision

The classifier returns a Pydantic record (`src/schema.py`): a `label` among the eight course labels, a `confidence` from 0 to 1, and a `second_label` that a validator makes mandatory below 0.7 confidence. For chain-of-thought, `reasoning` comes before the label, because a token once written cannot be revised. Three prompts are versioned in `prompts/`; chain-of-thought is dropped from the candidates because it is dominated, and the choice between zero-shot and few-shot is left to the full evaluation (0004).

## Consequences

- Easier: every answer is a record the code can use; a broken rule is caught in code and sent back to the model.
- Watch: the 0.7 threshold comes from no measurement yet. Our L01 runs (Claude Haiku 4.5) put every confident error below 0.8; it must be checked on this model.
- Watch: the few-shot examples cover five of the eight labels (no billing, account or other). If its errors gather on those three, a second version with one example per label is the next step.
- What would change this decision: once the 30 labels are checked by a second member, the three strategies are run again; a gap of three cases or more between zero-shot and few-shot, or chain-of-thought no longer dominated, would reopen it.