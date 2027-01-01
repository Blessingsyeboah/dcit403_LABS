# Lab 9: Dynamic Workflows: Failure Handling and Human Approval: Concept Check

Answer in your own words before the Wednesday session (independent work). Your answers feed Section 2 of your lab report (Concept and classical root).

## Q1. Why is retrying a payment call dangerous unless the call is idempotent? What does idempotent mean?

_Your answer:_
A timeout does not say whether the money moved: the reply may be lost after the payment was made. Retrying could pay twice. An idempotent call has the same effect whether made once or many times. Here the order ID is the key, so a repeat returns the first receipt.

## Q2. Give one example each of a transient and a permanent failure in your team system.

_Your answer:_
*(Replace with examples from your team system.)* From this lab: a mobile money timeout is transient (retry); an order outside the 14-day window is permanent (explain and stop).

## Q3. Name four conditions that should trigger human approval.

_Your answer:_
High impact (money, health, legal), irreversible, unusual (outside normal limits) and low confidence.


## Q4. Map "approver rejects the refund" to a BDI term.

_Your answer:_
Dropping the intention: the run ends with an explanation because the goal is no longer to be pursued.

