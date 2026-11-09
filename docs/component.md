# Our component

Our chosen component is a support-ticket classifier. This page is kept current for the defence.

## The task

Albert's Marketplace is a fictional European beauty marketplace. The component helps support staff triage customer requests by suggesting a category for each ticket. Without such assistance, staff must identify each request's subject themselves. The current process and baseline time or error rate have not been established.

## Which component

A prompt-driven classifier fits the bounded task of assigning a ticket to a defined category. Its predictions can be compared with checked reference labels. The existing schema in `src/schema.py` outlines eight classifications: `billing`, `delivery`, `returns_refunds`, `account`, `seller`, `product`, `information` and `other`. It yields a `label`, a `confidence` from 0 to 1 and a `second_label`, which can be null. If confidence falls below 0.7, a distinct `second_label` is required. The chain-of-thought schema also includes `reasoning`. These are implementation rules, not measured performance; their suitability remains to be evaluated.

## Inputs and outputs

| | Description |
|---|---|
| Input | One support ticket's text; exact fields remain to be defined. |
| Output | A suggested `label`, `confidence` and nullable `second_label`; the chain-of-thought schema also includes `reasoning`. |
| Data used | The repository README mentions 120 labelled support tickets in the company repository. The actual file, version, checksum, labels and suitability remain to be verified before use. |
| Scope and limits | Assist triage, not resolve tickets or make binding customer decisions. Ambiguous or multi-topic tickets can be misclassified; handling and checks remain to be defined. |

## Strategies compared

The three prompt strategies, each run once on the same 30 test cases through `src/llm.py`.

| Fact | Value |
|---|---|
| Model | `openai/gpt-4o-mini`, through OpenRouter |
| Date | 2026-11-03 (UTC 11:46 to 11:49) |
| Parameters | temperature 0, max_tokens 600, JSON mode, at most 2 re-prompts |
| Test file | `evals/test_cases.csv`, 30 cases; labels not yet checked by a second member |

| Strategy | Errors, second label accepted | Errors, main label only | Cost per 1,000 calls | Median latency | Tokens in / out | Prompt file | Results |
|---|---|---|---|---|---|---|---|
| Zero-shot | 8 / 30 | 14 / 30 | $0.120 | 1.22 s | 21,556 / 612 | `prompts/route_zero_shot.md` | `runs/zero_shot_30.md` |
| Few-shot | 7 / 30 | 14 / 30 | $0.171 | 1.17 s | 48,136 / 623 | `prompts/route_few_shot.md` | `runs/few_shot_30.md` |
| Chain-of-thought | 10 / 30 | 16 / 30 | $0.175 | 1.57 s | 24,976 / 2,499 | `prompts/route_cot.md` | `runs/cot_30.md` |

All 90 answers were valid on the first try: no re-prompt, no give-up. Costs are those reported by OpenRouter.

- **Pareto front:** zero-shot (cheapest) and few-shot (fewest errors, fastest). Chain-of-thought is dominated: more errors, higher cost and slower than both.
- **What 30 cases cannot tell:** one case is 3.3 points. Few-shot and zero-shot differ by one case, which this set cannot separate; the 0.05 s latency gap is noise too.
- **Chain-of-thought:** four times the output tokens for no gain. Reasoning helps multi-step problems; here the difficulty is the boundary between labels.
- **Few-shot cost:** 2.2 times the input tokens of zero-shot for 1.4 times the cost, probably because the examples sit in the system prompt and are cached. To confirm from the cache fields of the usage.
- **Failures shared by all three strategies:** C11, C18, C24, C26, C28. When every strategy fails the same way, the expected label or the label definitions are the first suspects, not the prompt.

## Deployment recommendation

The evaluation recommends the few-shot prompt as a suggestion to support staff, with human confirmation rather than automatic routing. In the 2026-11-09 run, it made 7 errors on 30 cases when the second label was accepted, with a median latency of 0.88 s and a reported cost of $0.179 per 1,000 calls. All seven errors had confidence of at least 0.7. The small sample and unreviewed reference labels limit the conclusion; a second member should check the labels before deployment. Rechecking labels, testing a revised prompt, or evaluating more tickets could change the recommendation. See [the evaluation report](evaluation.md) for the full results and conditions.
