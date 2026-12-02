# Lab 4: Defined Workflows and Reusable Agent Skills (SKILL.md): Concept Check

> These are draft answers to get you started. Read each one, make sure you understand it, then rewrite it in your own words before you submit.

## Q1. A bank wants every loan enquiry classified as personal, business or mortgage and answered by a specialist template. Which pattern is this? Workflow or agent?

This is the **routing** pattern, and it is a **workflow**, not an agent. The paths are fixed in advance by a person: classify the enquiry, then send it to one of three known templates. The model only fills in one decision (the category) and the writing inside each template. It does not choose its own steps, tools or order. An agent would be needed only if the next step depended on things nobody could list beforehand.

## Q2. Name the five workflow patterns and give a one-line Ghanaian business example of each.

1. **Prompt chaining:** each step feeds the next. A Mobile Money agent's complaint is summarised, then translated into Twi, then turned into an SMS.
2. **Routing:** classify the input, then send it down the right path. A telecom sends each message to billing, network or sales.
3. **Parallelisation:** independent steps run at the same time. A loan officer's tool checks ID, income and credit history together, then combines the results.
4. **Orchestrator-worker:** one model splits a job and workers handle the parts. A cocoa buying company splits a long supplier report by region, and one worker summarises each region.
5. **Evaluator-optimizer:** one step writes, another checks and sends it back. A legal-aid clinic drafts a letter and a reviewer step rejects it until it is polite and accurate.

## Q3. Why is the `description` field the most important line in a SKILL.md?

A system does not read every skill in full. It first sees only the name and description of each skill, and decides from that line whether to load the rest. If the description is vague, the skill will not be picked when it is needed, or it will be picked when it is not. So the description must say both what the skill does and when to use it. This keeps the model's context small (the long instructions and references load only when needed).

## Q4. Should "look up a customer's balance" be a skill or a tool? Why?

It should be a **tool**. Looking up a balance is an action on live data: it must call a system, return exact numbers and respect permissions. A skill is only written instructions (a method, a format, rules), and it cannot fetch anything. A skill can tell the model *how* to explain a balance politely, but a tool must get the balance. A good design uses both: the tool fetches, the skill shapes the reply.
