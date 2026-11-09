# 0004: Score the classifier in code first, use a calibrated judge from another model second, and recommend few-shot

- **Status:** accepted
- **Date:** 2026-11-09
- **Author:** Member 5
- **Lesson:** L04

## Context

Decision 0005 left the choice between zero-shot and few-shot to the full evaluation, and dropped chain-of-thought
as dominated on one run. The group needs a way to score the classifier that it can trust and defend, and a
recommendation backed by measured quality, cost and latency. The classifier's output is a label from a closed
list, so most of its quality can be scored without a model; what cannot is whether a label different from the
reference still fits the ticket, whether a second label is useful, and whether chain-of-thought reasoning is sound.

## Options considered

| Option | For | Against |
|---|---|---|
| Exact match on the label only | No model, free, reproducible | Cannot grade second labels or reasoning; cannot tell a wrong answer from a wrong reference |
| A model as judge only | Reads the ticket | A model scoring a model measures agreement, not truth; position and self-preference bias |
| Code first, plus a judge from another model family, run in both orders and calibrated on ten answers we scored by hand (chosen) | The headline number needs no model; the judge covers what code cannot, and its bias is measured | One more prompt to version; 180 extra calls per evaluation |
| BLEU, ROUGE, token F1 | Course metrics | Meant for free text; meaningless on a one-word label |

## Criteria

A score is only reported if it can be reproduced from committed files (`runs/eval/`); the judge is used only if it
agrees with our hand scores on at least eight of ten answers in each order (`evals/rubric.md`).
Measured on 2026-11-09 with `openai/gpt-4o-mini` (temperature 0) on the 30 cases of `evals/test_cases.csv`
(`runs/eval/summary.md`):

| Strategy | Errors, second label accepted | Confident errors | Cost per 1,000 calls | Median latency |
|---|---|---|---|---|
| Zero-shot | 9 / 30 | 9 | $0.121 | 0.97 s |
| Few-shot | 7 / 30 | 7 | $0.179 | 0.88 s |
| Chain-of-thought | 9 / 30 | 9 | $0.175 | 1.54 s |

Judge (`anthropic/claude-haiku-4.5`, `prompts/judge.md` v1): agrees with us on 9 / 10 answers with the reference
first and 9 / 10 with the answer first; 13 of its 90 verdicts change when the order is swapped. It passes 22 of 30
few-shot answers, 14 of 30 zero-shot and 10 of 30 chain-of-thought (reference first).

## Decision

1. The headline metric is errors with the second label accepted, scored in code by `src/evaluate.py`, reported
   with its 95% interval, next to errors on the main label alone and the number of confident errors.
2. The judge is used for label fit, second labels and reasoning, because it passed its calibration (9 of 10 in
   each order). The five reference labels it questions (C07, C11, C15, C26, C28) go to a second member.
3. We recommend few-shot for deployment, as a suggestion shown to support staff with its second label, not as
   automatic routing: it is on the Pareto front with zero-shot, has the fewest errors and the lowest latency, and
   the judge passes it far more often; its extra cost is $0.058 per 1,000 tickets. Chain-of-thought stays dropped:
   zero-shot dominates it on errors, cost and latency.

## Consequences

- Easier: every number in `docs/evaluation.md` can be regenerated with four commands, and the judge's bias is a
  measured figure rather than an assumption.
- Harder: each full evaluation costs 90 classifier calls ($0.014) and 180 judge calls ($0.34) on this test set.
- Watch: the 0.7 confidence threshold of decision 0005 does not work on this model: all 25 wrong answers have a
  confidence of 0.7 or more, so confidence cannot decide which tickets go to a person. Watch also the labels the
  judge questions, and the run-to-run variation (1 to 2 labels per strategy), as large as the gap between
  zero-shot and few-shot.
- What would change this decision: a re-check of the labels or a new prompt version that moves the gap between
  zero-shot and few-shot by three cases or more, or puts zero-shot level with few-shot on the judge's pass rate;
  a judge calibration below eight of ten; a larger test set or another model.
