# Lab 6: Prometheus System Specification for AI Agents: Concept Check

Answer in your own words before the Wednesday session (independent work). Your answers feed Section 2 of your lab report (Concept and classical root).

## Q1. Name the three Prometheus phases and one artefact from each.

_Your answer:_ The Prometheus method has three phases:
1. **System Specification** - define goals and scenarios for the system.
2. **Architectural Design** - split the system into functionalities and map percepts to tools and actions to tool calls.
3. **Detailed Design** - specify plans and the data and rules needed to implement the agent.


## Q2. Rewrite "Booking screen" as a goal.

_Your answer:_ Let patients select a free eye-clinic slot and receive a confirmed booking.


## Q3. Which question do you ask to move down a goal hierarchy, and which to move up?

_Your answer:_ Move down by asking **“How do we achieve this goal?”** Move up by asking **“Why do we need this goal?”**


## Q4. Why must "patient mentions chest pain" appear as a scenario, not just a rule in the prompt?

_Your answer:_ A prompt rule can detect chest pain, but it does not show the full response. The scenario records the conversation state, tool order and unwanted actions. It makes clear that the booking stops, the patient is told to call 112 or go to emergency care, and no further booking actions happen.

