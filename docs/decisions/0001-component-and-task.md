# 0001: Propose a support-ticket classifier

- Status: proposed
- Date: 2026-11-02
- Author: Hugo van Zuylen (hugozyn)
- Lesson: L01

## Context

Albert’s Marketplace is a fictional European beauty marketplace. Support staff need to identify the subject of customer requests. Hugo proposes a bounded classification task; the group has not yet confirmed the selection.

## Options considered

| Option | For | Against |
|---|---|---|
| Support-ticket classifier | Bounded task with measurable outputs. | Categories and suitable evaluation data must be confirmed. |
| Product-review extraction | Produces structured information from reviews. | Fields and evaluation criteria must be defined. |
| Document retrieval | Can ground answers in company documents. | Requires suitable documents and verification of retrieved evidence. |

## Criteria

Assess business fit, available data, feasibility, measurable quality, cost, latency and robustness. Comparative scores require evidence and have not yet been established.

## Decision

Hugo proposes classifying support tickets into an agreed set of categories to assist triage. The task has a clear input and output and can be evaluated against checked labels. This is a proposal, not yet an approved group decision. Confirm the choice and categories with the group before marking it accepted.

## Consequences

The bounded output makes comparisons possible, but ambiguous or multi-topic tickets may be misclassified. The group must agree on categories and handling of uncertain cases, verify the available dataset and define evaluation. Quality, cost, latency and failure modes remain to be measured.
