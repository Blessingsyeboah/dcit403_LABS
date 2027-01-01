# Lab 8: Architectural Design and AUML Interaction Diagrams: Concept Check

Answer in your own words before the Wednesday session (independent work). Your answers feed Section 2 of your lab report (Concept and classical root).

## Q1. Two functionalities both read and write the orders table and run one after the other. Should they be in the same agent? Why?

_Your answer:_

Usually yes. They share data and work closely (high cohesion), so splitting them adds messages and a risk of both changing the same record. I would separate them only for a clear reason, such as different permissions or the need to run independently.



## Q2. List the eight fields of a Prometheus agent descriptor.

_Your answer:_

Name, description, goals, percepts, actions, data used, interactions with other agents, cardinality.


## Q3. Which AUML fragment would you use for "if the rider is not free, try the next rider up to three times"?

_Your answer:_

`loop`, with the guard "up to 3 riders, until one accepts". An `alt` after it shows the two outcomes: rider assigned or none free.



## Q4. What is the difference between a system overview diagram and an interaction diagram?

_Your answer:_

The overview is one static picture of all agents, percepts, actions, data stores and message links. An interaction diagram shows the order of messages over time in one scenario or protocol.

