# 0002: Get structured answers with JSON in the prompt plus Pydantic validation, and keep one retry layer of our own

- **Status:** accepted
- **Date:** 2026-11-02
- **Author:** Jules Bordais (Member 2, API integration)
- **Lesson:** L02 <!-- check the lesson number against the course page -->

## Context

The ticket classifier (decision 0001) needs one reliable way to call the model for the three strategies
(zero-shot, few-shot, chain-of-thought) on 30 test cases, plus the judge. One study run makes hundreds of calls,
so transient failures (429, timeouts, 5xx) will happen, and a cut-off or malformed answer must never be counted
as a valid classification. Figures come from `runs/calls.csv` and `docs/component.md`
(model, date, parameters and test file are stated there).

## Options considered

| Option | For | Against |
|---|---|---|
| JSON mode + Pydantic validation + re-prompt with the error (chosen) | Works on every OpenAI-compatible model; Member 3's Pydantic model stays the single source of truth; errors are visible and repairable | Schema sent in the prompt costs input tokens; a few answers need a re-prompt |
| Strict `json_schema` structured output / strict tool | Fewer invalid answers | Not supported by every model; every field must be required |
| Plain text + regex parsing | No setup | Fragile; failures are silent |
| Keep the SDK's built-in retries as well as ours | Nothing to write | Two stacked retry layers multiply calls and hide how many retries happened |

## Criteria

First-try error rate, cost per call, latency, and how easy the behaviour is to explain and test.
Measured on the first 10 test cases (model, date, parameters and test file are in `docs/component.md`):
first-try error rate __ %, re-prompts __, given up __, cost __ USD, median latency __ s.
Input tokens the route adds per call (schema + format instruction): __ tokens, measured as the difference in
`input_tokens` in `runs/calls.csv` between a call with and without the schema text. What it saves: __ invalid
answers avoided (re-prompts needed without the schema in the prompt: __ of 10).

## Decision

`src/llm.py` is the only file that calls the API (a test enforces it). It uses JSON mode, checks
`finish_reason` before trusting the text, validates with the Pydantic model, re-prompts with the error at most
twice, retries only transient errors with exponential backoff (SDK retries off), reads the key only from the
environment, and logs one CSV row per call.

## Consequences

Easier: every strategy shares the same call path, so differences in results come from the prompt, not the plumbing;
cost and latency per call are measured, not estimated. Harder: the schema adds input tokens to every call.
To watch: if the first-try error rate goes above about 10 % for a model, switch it to strict `json_schema`;
if re-prompts rarely fix errors, cut to one re-prompt to save cost.
