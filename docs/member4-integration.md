# Member 4 ownership and integration

## Agreed scope

Member 4 prepares the retrieval decision, injection checks, output guardrails,
six candidate cases and assisted cross-review. Follow the group's task definition:
ticket routing into eight categories. The role descriptions below follow the
README, the existing API module and current work, rather than inventing a final
assignment for every group member.

| Area | Existing work / owner | Member 4 boundary |
|---|---|---|
| Task definition and common docs | Hugo | Keep component.md identical to main; supply a dated evidence report |
| Prompt files, schema and loader | Jérémy | Reuse src.prompts and src.schema; leave measured prompts unchanged |
| API, retries and logging | Jules / member 2 | Call src.llm.ask; no new SDK call or modification of llm.py |
| Shared case selection and evaluation | Existing selection by Jérémy; coordinate with evaluation lead | Keep test_cases.csv unchanged; provide member4_cases.csv separately |
| Retrieval and safety | Yanis / member 4 | Add guardrails.py, test_guardrails.py and member4 evidence files |

## Current branch alignment

Integrated main revision 5dd67a4, including the shared prompt loader and CoT prompt.
No other member's branch was edited. The branch withdraws its earlier common-CSV
replacement proposal and common component-page addition. Candidate-case integration
is still required for the six-case course contribution, but awaits agreement on
composition rather than silently replacing course examples.

Only frozen member4-prefixed call snapshots and the exact measured candidate-file
snapshot are proposed for version control.
The wrapper's general runs/calls.csv remains a local working log.

## Security integration handoff

The API owner can adopt src.guardrails.classify_ticket for Route outputs; this is
additive and leaves src.llm.ask compatible for existing consumers. The public
boundary returns status ok, blocked or unavailable, and no raw model/error text.
The application must route blocked/unavailable to human review. It does not certify
correctness of an allowed label. CoT free-text reasoning remains outside this API
and needs an agreed policy with the prompt/schema owner. No existing runner is
silently switched to a different schema or release policy.

## Before each future push

1. Fetch main and inspect relevant open PRs for changed contracts and file ownership.
2. Compare the proposed diff against current main; keep edits inside member 4 scope.
3. Reuse shared modules; coordinate a needed contract or shared-file change before implementing it.
4. Run appropriate offline checks; run billable model checks only when a changed input or unresolved failure justifies them.
5. Preserve published prompts, decision records and dated evidence; document any changed scope in the PR.
6. Obtain another member's review before merge. Never invent human sign-offs.
