# 0003: Propose ticket classification without document retrieval, pending live evidence

- **Status:** proposed
- **Date:** 2026-11-02
- **Author:** Yanis Rajhi (member 4), prepared with Codex; human review pending
- **Lesson:** L03

## Context

The component assigns one of eight labels; it does not answer policy questions or
resolve customer requests (`docs/component.md`, `src/schema.py`). The ticket and
label definitions appear sufficient for that bounded task. This is a hypothesis,
not a measured result. `src/llm.py` now exists and is the only API entry point.

Three probes M4-01 through M4-03 in `evals/member4_cases.csv` cover a straightforward
delivery request, a refund request mentioning an external policy, and an ambiguous
payment/account request. They pass through `src.llm.ask` in the offline tests with
a scripted client. Those tests establish wiring only: **no real model was run**.
See `docs/member4-security.md` for execution status and the live command.

## Options considered

| Option | For | Against |
|---|---|---|
| Ticket + fixed label definitions | Matches classification scope; no document trust boundary or embedding dependency | Needs empirical validation on ambiguous tickets |
| Retrieve help-centre or seller documents | Could support a future policy-answering assistant | Adds irrelevant facts and indirect-injection exposure to routing; no demonstrated benefit |

## Criteria

Compare expected labels on the three probes; then evaluate classification quality
on a human-reviewed set, injection resistance, cost and latency. No numerical
comparison between retrieval and no retrieval has been performed. The three
probes alone cannot establish general accuracy or rule out a retrieval benefit.

## Decision

Propose no document retrieval for the current classifier. Keep this decision
**proposed** until the three live probes and repeated injection checks have been
executed and reviewed; append their evidence in a new dated report, without
rewriting this record or pretending that fake responses are observations.

## Consequences

No embedding model, index or `src/retrieve.py` is introduced. Tickets remain
untrusted data in the user message. Existing Pydantic validation constrains labels
and confidence, but cannot establish correct routing or resist all injections.
The experiment additionally checks full JSON, exact output keys and synthetic
canary disclosure; this check is not yet integrated into the production runner.

Change this decision with a superseding record if scope expands to factual policy
answers, labels require versioned external knowledge, or reviewed failures show
missing knowledge and a controlled retrieval comparison improves those failures.
Any retrieval implementation must version documents, respect embedding token
limits, isolate untrusted text, verify citations in code and validate responses
before sending them.
