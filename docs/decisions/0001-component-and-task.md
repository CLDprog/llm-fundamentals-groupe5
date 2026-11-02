# 0001: Classify support tickets

- Status: accepted
- Date: 2026-11-02
- Author: Hugo van Zuylen (hugozyn)
- Lesson: L01

## Context

Albert’s Marketplace is a fictional European beauty marketplace. Support staff need to identify the subject of customer requests. The selected bounded classification task can be evaluated and defended.

## Options considered

| Option | For | Against |
|---|---|---|
| Support-ticket classifier | Bounded task with measurable outputs. | Categories and suitable evaluation data must be defined and verified. |
| Product-review extraction | Produces structured information from reviews. | Fields and evaluation criteria must be defined. |
| Document retrieval | Can ground answers in company documents. | Requires suitable documents and verification of retrieved evidence. |

## Criteria

Business fit, available data, feasibility and measurable quality motivate the choice. Cost, latency and robustness must be measured; comparative scores have not yet been established.

## Decision

The chosen component is a prompt-driven support-ticket classifier. It will assign a suggested category to each ticket to assist support staff with triage. The category set remains to be defined.

## Consequences

The bounded output makes comparisons possible, but ambiguous or multi-topic tickets may be misclassified. The team must define categories and handling of uncertain cases, verify the dataset and evaluate the component. Quality, cost, latency and failure modes remain to be measured.
