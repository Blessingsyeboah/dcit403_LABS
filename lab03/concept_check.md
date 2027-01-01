# Lab 3: Percepts and Actions as Tools: Function Calling and MCP: Concept Check

Answer in your own words before the Wednesday session (independent work). Your answers feed Section 2 of your lab report (Concept and classical root).

## Q1. List one advantage and one disadvantage of native function calling compared with the Lab 2 text protocol.

_Your answer:_
Advantage: the API returns a structured tool name and JSON arguments, so parsing failures largely disappear. Disadvantage: it needs a model and provider that support it, and the reasoning is less visible than a written Thought line.


## Q2. In MCP, what is the difference between a tool and a resource? Give a pharmacy example of each.

_Your answer:_
A tool is a function the model can call, for example `record_sale`. A resource is data the application can read, for example `pharmacy://stock/summary`.

## Q3. Why should `record_sale` check the quantity even though the system prompt already says "never oversell"?

_Your answer:_
A prompt is only an instruction and the model can ignore or misread it. The check in code always runs, for every client that uses the server, and protects the stock file.

## Q4. Which messages in the worked example are percepts?

_Your answer:_
Message 1 (the user's question) and message 3 (the tool result). Message 2 is an action and message 4 is the reply.

