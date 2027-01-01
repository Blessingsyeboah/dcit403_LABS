# Lab 7: Multi-Agent Systems: Orchestration, Roles and Handoffs: Concept Check

Answer in your own words before the Wednesday session (independent work). Your answers feed Section 2 of your lab report (Concept and classical root).

## Q1. Give two good reasons and one bad reason to split a system into multiple agents.

_Your answer:_

Good: the parts need different data or tools. My Venue Agent uses the venue list and my Catering Agent uses the caterer list.

Good: the parts need different permissions or must be able to run on their own.

Bad: thinking more agents make the system smarter. Each extra agent adds messages, cost, delay and new ways to fail.


## Q2. Which performative should the Venue Agent use when no venue fits the budget? Why not `failure`?

_Your answer:_

`refuse`, with a reason. The agent understood the request and worked correctly, but no venue meets the limits. `failure` means it tried and something broke. At GHS 7,000 my Venue Agent refused, and the orchestrator raised the budget to GHS 7,700 and asked again. When the model rejected the `temperature` setting, I got a `failure`. In my code a failure ends the run, because changing the budget would not fix it.


## Q3. What does an A2A agent card contain, and what classical idea does it replace?

_Your answer:_

It gives the agent's name, description, address, version, capabilities and skills, with their inputs and outputs. For example, my Venue Agent's card lists the skill `propose_venue`. It replaces the FIPA directory facilitator, which helped agents find out who could do what.


## Q4. What context must the Venue Agent pass to the Catering Agent in the handoff?

_Your answer:_

The venue's ID, name, capacity, cost and rules (open flames, kitchen, outdoor space), plus the headcount and the money left. Without these, the Catering Agent could choose a caterer that cooks on open flames where that is banned, or one that costs more than the remaining budget.