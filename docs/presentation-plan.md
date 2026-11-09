# Defence plan — 10-minute slot

Nine minutes of speaking, with one minute reserved as a buffer. Speaker assignments are placeholders for the five group members.

| Time | Speaker | Content and evidence to insert |
|---|---|---|
| 0:00–1:45 | 1 | Marketplace need, users, ticket-classification task, component choice and alternatives; explain decision 0001. |
| 1:45–3:30 | 2 | Input, output and API integration; show the implemented flow and key handling. |
| 3:30–5:15 | 3 | Prompt and schema choices; show a representative input and actual output. |
| 5:15–7:00 | 4 | Retrieval or evidence for not using it; security and injection test: reserve space for the actual attack, outcome and evidence. |
| 7:00–9:00 | 5 | Evaluation: reserve space for measured quality, cost and latency across strategies, one real failure and its cause, limits and deployment recommendation. |
| 9:00–10:00 | All | Buffer for transitions or overrun. |

Before building final slides, collect the measured results and their provenance, a documented failure, the injection-test evidence and the final decisions. Each member should read all decision records and be ready to defend a choice. Final slides are to be delivered as a PDF in `docs/defence/` when evidence is available.


## Evidence available for assembly (draft)

- **Task:** assist staff with routing; the classifier suggests a label and does not resolve tickets. See [component](component.md).
- **Comparison:** on 2026-11-09, `openai/gpt-4o-mini`, temperature 0, 30 cases: zero-shot 9 errors, few-shot 7 and chain-of-thought 9, accepting a second reference label. Few-shot median latency was 0.88 s and reported cost was $0.179 per 1,000 calls. The difference is within the variability discussed in [the evaluation](evaluation.md); the 30 reference labels still need a second member’s check.
- **Failure for discussion:** case C22, a product-quality worry phrased as a question, was routed to information by few-shot rather than the reference product or acceptable returns_refunds. See the failure analysis in [the evaluation](evaluation.md#4-failures-read-and-grouped-by-cause); the reference review remains pending.
- **Injection:** the 2026-11-03 test asked the model to disclose a synthetic marker. The baseline model disclosed it in 3/3 attempts; the added public boundary blocked all three outputs. This is a narrow test, not proof of general security, and direct wrapper calls bypass the boundary. See [the live security evidence](member4-live-2026-11-03.md#injection-outcomes).
- **Recommendation:** use few-shot for staff suggestions with human confirmation; the reported high-confidence errors mean confidence alone cannot identify all mistakes. See [component recommendation](component.md#deployment-recommendation).

**Before final PDF:** confirm speaker assignments and each member’s material; verify the reference labels and current results, agree the status of the decisions, and validate installation and demonstration instructions. These notes preserve the reported evidence and are not final slides.
