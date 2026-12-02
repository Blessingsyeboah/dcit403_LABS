"""
Lab 04: a defined workflow for NetLink Ghana complaints, built in LangGraph.

All five workflow patterns from the lab are in this one graph:

  1. Parallel      classify (category) and sentiment run at the same time
  2. Orchestrator  an orchestrator splits the complaint into separate issues and
     -worker       one worker per issue is started (LangGraph "Send")
  3. Routing       a conditional edge sends the complaint to the billing, network
                   or account writer (or to a human if it is none of them)
  4. Chaining      every step feeds the next: plan -> findings -> draft -> check -> final
  5. Evaluator     a checker reviews the draft; if it fails, the writer revises it
     -optimizer    (at most MAX_REVISIONS times)

The writer uses the SKILL.md in skills/complaint-reply/ (Step 4 of the lab).
Run with --no-skill to get the "before" version without the skill.

Run it from the ROOT of your repository:
    python lab04/workflow.py                      # the three sample complaints
    python lab04/workflow.py --text "my bill is wrong"
    python lab04/workflow.py --file lab04/tests/complaints.md
    python lab04/workflow.py --no-skill           # same, without the skill
    python lab04/workflow.py --graph              # save the Mermaid diagram
"""

import argparse
import json
import operator
import os
import re
import sys
import time
from pathlib import Path
from typing import Annotated, TypedDict

from dotenv import load_dotenv
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

load_dotenv()
MODEL = os.getenv("LLM_MODEL")

HERE = Path(__file__).parent
EVIDENCE = HERE / "evidence"
SKILL_DIR = HERE / "skills" / "complaint-reply"

CATEGORIES = ["billing", "network", "account"]
MAX_REVISIONS = 2          # safety net for the evaluator-optimizer loop
MIN_WORDS, MAX_WORDS = 90, 150


# ---------------------------------------------------------------
# Talking to the model
# ---------------------------------------------------------------
TPM_LIMIT = int(os.getenv("TPM_LIMIT", "6500"))   # Groq free tier allows 8000 tokens a minute
_TOKEN_LOG = []                                    # (time, tokens) of recent calls


def _wait_for_budget(estimate):
    """Pause until the last 60 seconds of calls leave room for this one."""
    while True:
        now = time.time()
        _TOKEN_LOG[:] = [(t, n) for t, n in _TOKEN_LOG if now - t < 60]
        used = sum(n for _, n in _TOKEN_LOG)
        if not _TOKEN_LOG or used + estimate <= TPM_LIMIT:
            return
        wait = max(60 - (now - _TOKEN_LOG[0][0]) + 0.5, 1)
        print(f"  (pausing {wait:.0f}s to stay under the token limit)")
        time.sleep(wait)


def llm(system, user, temperature=0.2):
    """One model call. Stays under the free-tier token limit and retries on errors."""
    import litellm
    from litellm import completion   # imported here so the graph can be tested without a key

    litellm.suppress_debug_info = True
    litellm.drop_params = True       # ignore settings the model does not support
    if not MODEL:
        raise RuntimeError("LLM_MODEL is not set. Copy .env.example to .env.")
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    estimate = (len(system) + len(user)) // 3 + 900      # input guess + room for the answer
    for attempt in range(8):
        _wait_for_budget(estimate)
        try:
            resp = completion(model=MODEL, messages=messages, temperature=temperature,
                              reasoning_effort="low")
            used = getattr(getattr(resp, "usage", None), "total_tokens", None) or estimate
            _TOKEN_LOG.append((time.time(), used))
            return (resp.choices[0].message.content or "").strip()
        except Exception as e:
            if attempt == 7:
                raise
            m = re.search(r"try again in ([\d.]+)(ms|s)", str(e))
            wait = (float(m.group(1)) / (1000 if m.group(2) == "ms" else 1) + 2) if m else 10 * (attempt + 1)
            wait = min(max(wait, 3), 60)
            _TOKEN_LOG.append((time.time(), estimate))   # assume the minute is busy
            print(f"  (waiting {wait:.0f}s, try {attempt + 2} of 8) {str(e)[:200]}")
            time.sleep(wait)


def parse_json(text, default):
    """Pull the first JSON object or list out of a model reply. Never crashes."""
    m = re.search(r"(\{.*\}|\[.*\])", text, re.DOTALL)
    if not m:
        return default
    try:
        return json.loads(m.group(1))
    except json.JSONDecodeError:
        return default


# ---------------------------------------------------------------
# The skill (Step 4): load SKILL.md and its references only when needed
# ---------------------------------------------------------------
def load_skill():
    """Return (description, body) of SKILL.md. The description is what a system
    reads to decide WHETHER to load the skill; the body is the instructions."""
    text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    _, front, body = text.split("---", 2)
    desc = re.search(r"description:\s*(.+)", front).group(1).strip()
    return desc, body.strip()


def load_reference(name):
    return (SKILL_DIR / "references" / f"{name}.md").read_text(encoding="utf-8")


def skill_prompt(category):
    """Skill body + the tone guide + only the policy file for this category."""
    _, body = load_skill()
    return (
        f"{body}\n\n--- references/tone_guide.md ---\n{load_reference('tone_guide')}\n\n"
        f"--- references/{category}_policy.md ---\n{load_reference(category + '_policy')}"
    )


PLAIN_PROMPT = (
    "You are a customer care agent for NetLink Ghana, an internet provider. "
    "Write a reply to the customer's complaint."
)


# ---------------------------------------------------------------
# The state that flows through the graph
# ---------------------------------------------------------------
class State(TypedDict, total=False):
    complaint: str
    use_skill: bool
    category: str
    sentiment: str
    issues: list
    findings: Annotated[list, operator.add]   # workers add to this list in parallel
    draft: str
    feedback: str
    approved: bool
    revisions: int
    final: str
    log: Annotated[list, operator.add]


# ---------------------------------------------------------------
# Nodes
# ---------------------------------------------------------------
def classify(state):
    """Pattern: parallel (branch A). Decide the category."""
    out = llm(
        "Classify a customer complaint for an internet provider. Reply with ONE word: "
        "billing, network, account or other. 'other' is for sales enquiries, legal or "
        "regulator threats, safety issues, staff conduct, or anything unclear.",
        state["complaint"], temperature=0,
    ).lower()
    category = next((c for c in CATEGORIES if c in out), "other")
    return {"category": category, "log": [f"classify  -> {category}"]}


def sentiment(state):
    """Pattern: parallel (branch B). Decide how upset the customer is."""
    out = llm(
        "Rate the customer's mood. Reply with ONE word: calm, frustrated or angry.",
        state["complaint"], temperature=0,
    ).lower()
    mood = next((m for m in ["angry", "frustrated", "calm"] if m in out), "frustrated")
    return {"sentiment": mood, "log": [f"sentiment -> {mood}"]}


def orchestrate(state):
    """Pattern: orchestrator. Split the complaint into separate issues."""
    out = llm(
        "Split this complaint into its separate requests or problems. Reply with a JSON "
        "list of short strings, for example [\"refund the difference\", \"explain the price\"]. "
        "Use one item if there is only one issue. Maximum 4 items.",
        state["complaint"], temperature=0,
    )
    issues = parse_json(out, [])
    if not isinstance(issues, list) or not issues:
        issues = [state["complaint"][:120]]
    issues = [str(i) for i in issues][:4]
    return {"issues": issues, "revisions": 0,
            "log": [f"orchestrator -> {len(issues)} issue(s): {issues}"]}


def fan_out(state):
    """Start one worker per issue (this is what LangGraph's Send does)."""
    return [
        Send("issue_worker", {"issue": i, "category": state["category"],
                              "complaint": state["complaint"]})
        for i in state["issues"]
    ]


def issue_worker(state):
    """Pattern: worker. Look at ONE issue and note what the reply must say about it."""
    cat = state["category"]
    policy = load_reference(cat + "_policy") if cat in CATEGORIES else ""
    out = llm(
        "You help prepare a customer care reply. For the ONE issue below, write a single "
        "line saying what NetLink can honestly say or do about it, using only this policy. "
        "If the policy does not cover it, write: 'a team member will confirm'.\n\n"
        f"POLICY:\n{policy}",
        f"Complaint: {state['complaint']}\nIssue: {state['issue']}", temperature=0,
    )
    line = out.strip().split("\n")[0]
    return {"findings": [f"{state['issue']}: {line}"], "log": [f"worker [{state['issue']}] done"]}


def collect(state):
    """Join point: runs once after every worker has finished."""
    return {"log": [f"collect -> {len(state.get('findings', []))} finding(s)"]}


def route(state):
    """Pattern: routing. Pick the specialist writer for this category."""
    return {"billing": "billing_writer", "network": "network_writer",
            "account": "account_writer"}.get(state["category"], "escalate")


def make_writer(category):
    """Build one writer node per category (the routing targets)."""
    def writer(state):
        system = skill_prompt(category) if state.get("use_skill", True) else PLAIN_PROMPT
        user = (f"Complaint: {state['complaint']}\nCategory: {category}\n"
                f"Sentiment: {state['sentiment']}\nFindings:\n- " + "\n- ".join(state.get("findings", [])))
        if state.get("feedback"):
            user += (f"\n\nYour previous draft:\n{state['draft']}\n\n"
                     f"Reviewer feedback to fix:\n{state['feedback']}")
        draft = llm(system, user, temperature=0.4)
        n = state.get("revisions", 0)
        return {"draft": draft, "log": [f"{category}_writer -> draft ({len(draft.split())} words)"
                                         + (f", revision {n}" if state.get("feedback") else "")]}
    return writer


def escalate(state):
    """Not one of our three categories: hand over to a human, make no promise."""
    note = (f"ESCALATE to a human agent. Category: {state['category']}. "
            f"Mood: {state['sentiment']}. Complaint: {state['complaint']}")
    return {"final": note, "approved": True, "log": ["escalate -> human hand-off"]}


def hard_checks(draft):
    """Rules we can check with plain code (cheap and exact, no model needed)."""
    problems = []
    words = len(draft.split())
    if not MIN_WORDS <= words <= MAX_WORDS:
        problems.append(f"length is {words} words; it must be {MIN_WORDS} to {MAX_WORDS}")
    if not re.search(r"Ref:\s*NL-[A-Z]+-\d{4}", draft):
        problems.append("missing the reference line 'Ref: NL-<CATEGORY>-<4 digits>'")
    if re.search(r"password|PIN\b|card number|ghana card number", draft, re.I) and \
            re.search(r"(send|share|provide|give|confirm).{0,40}(password|PIN\b|card number)", draft, re.I):
        problems.append("asks the customer for a password, PIN or card number")
    if re.search(r"[*#]|^\s*[-•]\s", draft, re.M):
        problems.append("uses markdown or bullet symbols; it must be plain text")
    return problems


def evaluate(state):
    """Pattern: evaluator. Check the draft with code first, then with a model."""
    draft = state["draft"]
    if draft.upper().startswith("ESCALATE"):
        return {"approved": True, "final": draft, "log": ["evaluate -> writer asked to escalate"]}

    problems = hard_checks(draft)
    out = llm(
        "You review a customer care reply. Check: (1) every issue is answered, "
        "(2) no refund, credit, compensation or repair time is promised unless clearly "
        "allowed, (3) polite and matches the customer's mood, (4) a clear next step with "
        "a timeframe. Reply ONLY with JSON: {\"pass\": true or false, \"feedback\": \"...\"}.",
        f"Complaint: {state['complaint']}\nIssues: {state['issues']}\nReply:\n{draft}",
        temperature=0,
    )
    verdict = parse_json(out, {"pass": True, "feedback": ""})
    if not isinstance(verdict, dict):
        verdict = {"pass": True, "feedback": ""}
    if not verdict.get("pass", True):
        problems.append(str(verdict.get("feedback", "")).strip())

    problems = [p for p in problems if p]
    if problems:
        return {"approved": False, "feedback": "; ".join(problems),
                "revisions": state.get("revisions", 0) + 1,
                "log": [f"evaluate -> FAIL: {'; '.join(problems)}"]}
    return {"approved": True, "feedback": "", "final": draft, "log": ["evaluate -> PASS"]}


def after_evaluate(state):
    """Loop back to the same writer, or finish. MAX_REVISIONS stops endless loops."""
    if state["approved"]:
        return END
    if state["revisions"] > MAX_REVISIONS:
        return "give_up"
    return route(state)


def give_up(state):
    """Still failing after the allowed revisions: send the last draft to a human."""
    return {"final": "NEEDS HUMAN REVIEW (checks still failing): " + state["draft"],
            "log": ["give_up -> too many revisions, sent for human review"]}


# ---------------------------------------------------------------
# Building the graph
# ---------------------------------------------------------------
def build_graph():
    g = StateGraph(State)
    g.add_node("classify", classify)
    g.add_node("sentiment", sentiment)
    g.add_node("orchestrate", orchestrate)
    g.add_node("issue_worker", issue_worker)
    g.add_node("collect", collect)
    g.add_node("billing_writer", make_writer("billing"))
    g.add_node("network_writer", make_writer("network"))
    g.add_node("account_writer", make_writer("account"))
    g.add_node("escalate", escalate)
    g.add_node("evaluate", evaluate)
    g.add_node("give_up", give_up)

    # parallel: both start together, then wait for each other
    g.add_edge(START, "classify")
    g.add_edge(START, "sentiment")
    g.add_edge(["classify", "sentiment"], "orchestrate")

    # orchestrator-worker
    g.add_conditional_edges("orchestrate", fan_out, ["issue_worker"])
    g.add_edge("issue_worker", "collect")

    # routing
    g.add_conditional_edges("collect", route,
                            ["billing_writer", "network_writer", "account_writer", "escalate"])

    # chaining + evaluator-optimizer
    for w in ["billing_writer", "network_writer", "account_writer"]:
        g.add_edge(w, "evaluate")
    g.add_conditional_edges("evaluate", after_evaluate,
                            ["billing_writer", "network_writer", "account_writer", "give_up", END])
    g.add_edge("escalate", END)
    g.add_edge("give_up", END)
    return g.compile()


# ---------------------------------------------------------------
# Running it
# ---------------------------------------------------------------
def run_one(graph, complaint, use_skill=True):
    start = {"complaint": complaint, "use_skill": use_skill, "findings": [], "log": []}
    return graph.invoke(start)


def read_complaints(path):
    """Read numbered complaints like:  1. **Billing.** "text" """
    items = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        m = re.match(r'\s*\d+\.\s+\*\*(.+?)\*\*\s*["“](.+?)["”]\s*$', line)
        if m:
            items.append((m.group(1).strip(" ."), m.group(2)))
    return items


def save_run(lines):
    EVIDENCE.mkdir(exist_ok=True)
    n = len(list(EVIDENCE.glob("run_*.txt"))) + 1
    path = EVIDENCE / f"run_{n}.txt"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def save_graph(graph):
    EVIDENCE.mkdir(exist_ok=True)
    mermaid = graph.get_graph().draw_mermaid()
    path = EVIDENCE / "workflow_graph.md"
    path.write_text("# Workflow graph (Mermaid)\n\n```mermaid\n" + mermaid + "\n```\n",
                    encoding="utf-8")
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", help="one complaint to run")
    ap.add_argument("--file", help="a complaints markdown file (numbered list)")
    ap.add_argument("--no-skill", action="store_true", help="run WITHOUT the SKILL.md")
    ap.add_argument("--graph", action="store_true", help="save the Mermaid diagram and stop")
    args = ap.parse_args()

    graph = build_graph()
    if args.graph:
        print(f"Saved {save_graph(graph)}")
        return

    if args.text:
        complaints = [("Custom", args.text)]
    else:
        src = args.file or HERE / "tests" / "sample_complaints.md"
        complaints = read_complaints(src)
        if not complaints:
            sys.exit(f"No complaints found in {src}")

    use_skill = not args.no_skill
    lines = [f"Model: {MODEL}", f"Skill: {'ON' if use_skill else 'OFF'}", ""]
    for title, text in complaints:
        lines += [f"=== {title} ===", f"Complaint: {text}", ""]
        result = run_one(graph, text, use_skill)
        lines += [f"  {entry}" for entry in sorted(result["log"], key=lambda s: s.split()[0] != "classify")]
        lines += ["", "FINAL REPLY:", result["final"], ""]
        print("\n".join(lines[-(len(result['log']) + 6):]))
    print(f"\nSaved {save_run(lines)}")


if __name__ == "__main__":
    main()