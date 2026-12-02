# Lab 4: Defined Workflows and Reusable Agent Skills (SKILL.md)

**Topic:** Chaining, routing, parallel steps, orchestrator–worker, evaluator–optimizer; SKILL.md design; when to use skills, tools, MCP or agents

**Style:** Standalone. Thursday in code (LangGraph); Wednesday the same workflow in n8n

Instructions are in the DCIT 403 Laboratory Manual (version 2), Lab 4.

## What's in this folder

| File | What it is | Lab step |
|---|---|---|
| `workflow.py` | The LangGraph workflow. All five patterns in one graph | Steps 1 to 3 |
| `skills/complaint-reply/` | The skill: `SKILL.md`, `references/` (tone and three policies), `examples/` (2 good, 1 bad), `REFLECTION.md` | Step 4 |
| `compare.py` | Runs every test complaint without and with the skill and writes `evidence/before_after.md` | Step 5 |
| `tests/sample_complaints.md` | The three provided complaints | Steps 1 to 3 |
| `tests/complaints.md` | Eight test complaints (easy and hard) | Step 5 |
| `n8n_workflow.json` | The same workflow for n8n (import it) | Wednesday |
| `evidence/workflow_graph.md` | Mermaid diagram of the graph | Evidence |
| `concept_check.md` | Draft answers (rewrite in your own words) | Concept check |

## The workflow in plain English

```
            ┌─ classify ──┐
START ──────┤             ├─► orchestrate ─► issue_worker (one per issue) ─► collect
            └─ sentiment ─┘                                                    │
                                                     route by category ◄───────┘
                                   billing / network / account writer   (or escalate to a human)
                                                     │
                                                  evaluate ──fail──► writer again (max 2 revisions)
                                                     │pass
                                                    END
```

| Pattern | Where it is |
|---|---|
| Parallel | `classify` and `sentiment` start together |
| Orchestrator–worker | `orchestrate` splits the complaint; one `issue_worker` per issue |
| Routing | `route()` picks the billing, network or account writer, or `escalate` |
| Chaining | every node feeds the next |
| Evaluator–optimizer | `evaluate` checks the draft (code checks plus a model review) and sends it back |

The skill is used by the three writers. `workflow.py` loads `SKILL.md` and only the policy file for the routed category, so the model never reads files it does not need.

## Running it

Run everything from the **root of your repository**. Set up the Codespace and keys as in Lab 1.

```bash
python lab04/workflow.py                        # the 3 sample complaints (Steps 1 to 3)
python lab04/workflow.py --text "my bill is wrong"
python lab04/workflow.py --file lab04/tests/complaints.md
python lab04/workflow.py --no-skill             # the "before" version
python lab04/workflow.py --graph                # regenerate the Mermaid diagram
python lab04/compare.py                         # Step 5: before and after for 8 complaints
```

Each run saves a trace in `evidence/run_N.txt`. Commit after each step:

```bash
git add lab04
git commit -m "lab04: workflow"
git push
```

## n8n (Wednesday)

1. In n8n choose **Import from file** and pick `n8n_workflow.json`.
2. Open each of the seven **Groq …** nodes and select your Groq credential (the file holds no key).
3. Run with **Test workflow**, change the text in the `Complaint` node and try all three categories plus a non-complaint.
4. Take a screenshot of the canvas after a successful run and save it as `evidence/n8n_screenshot.png`.
5. Check the exported JSON for keys before you commit it.

Notes on the n8n version: the *Route by Category* node is the router; *Evaluator* and *Passed?* are the evaluator, with one revision pass (n8n has no counter here, so the loop is shortened to one pass). The sentiment branch runs first and the writers read its result. If a node type differs in your n8n version, replace it with the closest equivalent and keep the same shape.

## Before you submit

- [ ] Run `workflow.py` on the three sample complaints and keep the traces
- [ ] Read `evidence/workflow_graph.md` and be able to explain every arrow
- [ ] Run `compare.py` and fill in the judgements in `evidence/before_after.md`
- [ ] Rewrite `skills/complaint-reply/REFLECTION.md` (5 to 8 lines, from your own results)
- [ ] Edit the policy files in `references/` if you want different (fictional) rules
- [ ] Rewrite `concept_check.md` in your own words
- [ ] Import the n8n workflow, run it, save the screenshot
- [ ] Add your AI-use log entry and check that no `.env` or key was committed

## Report hints

- **Workflow or agent?** Every path here is fixed in advance, so it is a workflow. The model decides category and wording, not the steps.
- **What did the skill change?** Use the table in `before_after.md`: count how many replies broke a rule before and after.
- **Skill, tool, MCP or agent?** Policies and format rules are a skill. Checking a real balance would be a tool. Reaching a billing system would be MCP.
