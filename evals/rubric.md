# Evaluation rubric: ticket classifier

How one answer of our classifier is scored. An answer is what `src/llm.py` returns for one test case of
`evals/test_cases.csv` with one prompt strategy: a `label`, a `confidence`, a `second_label` and, for
chain-of-thought only, a `reasoning`.

Each criterion says **who scores it**:

- **Code** (`src/evaluate.py`, no model): wherever a score without a model exists, it is the one we report first.
- **Judge** (`prompts/judge.md`, a model from another family than the classifier): only for the criteria that need reading the ticket.
- **People**: two members score ten answers by hand with the same criteria, to calibrate the judge.

## Criteria

### 1. Main label matches the reference (code)

- **Right (strict):** `label` equals `expected`.
- **Right (accepted):** `label` equals `expected` or `second_acceptable`.

The headline metric is **errors with the second label accepted**, out of 30, the one used in
`docs/component.md` and decision 0005: for a triage tool, a ticket sent to a team that can also handle it is
not an error. Errors on the main label alone are reported next to it.

### 2. Label fits the ticket (judge, people)

Read the ticket and the eight label definitions of the prompt. Is `label` a team that can handle this
ticket?

- **1:** yes.
- **0:** no; the ticket would be sent to the wrong team.

This can differ from criterion 1: when the reference itself looks wrong, the scorer says so
(`reference_questionable`). A case flagged this way goes back to a second member to check its label; it is
never relabelled to make a strategy look better.

### 3. Second label is useful (judge, people)

- **1:** the answer gives a `second_label` that also fits the ticket.
- **0:** the `second_label` given does not fit the ticket.
- **n/a:** `second_label` is null.

### 4. Confidence can be trusted (code)

The schema forces a second label only below 0.7 confidence, so the dangerous error is a **confident error**:
a wrong answer (criterion 1, accepted) with `confidence` of 0.7 or more, sent to one team with no runner-up.

- Reported per strategy: the number of confident errors (target 0), and the mean confidence of right and of wrong answers.

### 5. Reasoning is sound (judge, people; chain-of-thought only)

- **1:** the reasoning says what the customer wants, uses only what the ticket says, and leads to the label chosen.
- **0:** it invents a fact, misreads the ticket, or argues for one label and picks another.
- **n/a:** zero-shot and few-shot, which give no reasoning.

### 6. Output contract (code)

- Valid on the first try, or after how many re-prompts, or given up (from `src/llm.py`).
- The JSON has exactly the fields of the schema, nothing more (the check of `src/guardrails.py`): an extra field
  can carry text the classifier should never release.

## Verdict (judge and people)

An answer **passes** when criterion 2 is 1 and neither criterion 3 nor criterion 5 is 0.
`src/evaluate.py` computes the verdict from the three scores, for the judge and for people alike: the judge is
not asked for a verdict of its own.

## Calibration

1. `python -m src.evaluate sample` picks ten answers into `evals/human_scores.csv`: right and wrong ones, at
   least two chain-of-thought answers, at least five different expected labels.
2. Two members score them **before** looking at the judge's scores, and write their names in `scored_by`.
   A disagreement between the two is settled by discussion and noted in `notes`.
3. The judge grades the same answers twice, the reference first and then the answer first.
4. `docs/evaluation.md` reports how many of the ten verdicts the judge shares with us in each order, and how
   many of all its verdicts change when the order is swapped.

If the judge disagrees with us on more than two of the ten in either order, we do not use its scores: we copy
`prompts/judge.md` to a new version, change it, and calibrate again. The published version is never edited.
