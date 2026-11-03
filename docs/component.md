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

Compare zero-shot, few-shot and chain-of-thought on the same 30 test cases. The files containing zero-shot and few-shot prompts are available on main; the chain-of-thought prompt file is not yet available there. The comparison results remain to be recorded here. Model, date, parameters and test file for the comparison remain to be recorded.

| Strategy | Error rate | Cost per 1,000 calls | Latency | Prompt file |
|---|---|---|---|---|
| Zero-shot | Pending | Pending | Pending | `prompts/route_zero_shot.md` |
| Few-shot | Pending | Pending | Pending | `prompts/route_few_shot.md` |
| Chain-of-thought | Pending | Pending | Pending | Pending |

## Deployment recommendation

Pending evaluation: identify the recommended variant, measured cost and failures, and what evidence would change the recommendation.

## Member 4 retrieval and security evidence

See [the dated live report](member4-live-2026-11-03.md) for the model, parameters,
inputs and per-case observations. The no-retrieval recommendation now has probe
evidence, pending peer review. The model disclosed a synthetic internal marker;
`src/guardrails.py` adds a fail-closed output boundary. Direct wrapper callers
must adopt that boundary; this is not a deployment-readiness claim or the full
three-strategy evaluation. Decision 0003 is preserved unchanged.
