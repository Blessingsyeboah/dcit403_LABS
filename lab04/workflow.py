"""Lab 4: NetLink Ghana complaint workflow in LangGraph.

Patterns in the graph:
  parallelisation       classify + sentiment both start from START, "join" waits for both
  routing               join -> billing | network | account | other
  prompt chaining       team node -> draft -> check
  evaluator-optimizer   check -> revise -> check (capped by MAX_REVISIONS)

Run from inside lab04/:
  python workflow.py --step1            classify/sentiment directly on 3 samples
  python workflow.py --mermaid          print the graph and save evidence/graph.mmd
  python workflow.py --samples          3 complaints through the whole graph
  python workflow.py "My bill is wrong"  one complaint, with a step-by-step trace

Switches (environment variables):
  USE_SKILL=0       baseline run without the skill
  WEAKEN_DRAFT=1    deliberately bad draft prompt, to force one check FAIL then revise
  MAX_REVISIONS=3   stretch task: up to three evaluator-optimizer rounds
"""
import os
import sys
from datetime import date
from typing import TypedDict

from dotenv import load_dotenv
from langgraph.graph import END, START, StateGraph
from litellm import completion

load_dotenv()
MODEL = os.getenv("LLM_MODEL")

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.join(HERE, "skills", "complaint-reply")

USE_SKILL = os.getenv("USE_SKILL", "1") != "0"
WEAKEN_DRAFT = os.getenv("WEAKEN_DRAFT", "0") == "1"
MAX_REVISIONS = int(os.getenv("MAX_REVISIONS", "1"))

CATEGORIES = ["billing", "network", "account", "other"]
SENTIMENTS = ["positive", "neutral", "negative", "angry"]


class State(TypedDict, total=False):
    complaint: str
    category: str
    sentiment: str
    team: str
    next_steps: str
    reply: str
    verdict: str
    revisions: int


def llm(system: str, user: str) -> str:
    r = completion(model=MODEL, temperature=0, num_retries=3, messages=[
        {"role": "system", "content": system}, {"role": "user", "content": user}])
    return r.choices[0].message.content.strip()


def pick(text: str, options: list[str], default: str) -> str:
    """Map free model text onto exactly one allowed label (earliest mention wins)."""
    t = text.lower()
    found = sorted((t.find(o), o) for o in options if o in t)
    return found[0][1] if found else default


# ------------------------------------------------------- Step 1: first nodes
def classify(state: State) -> dict:
    out = llm(
        "You classify customer complaints for NetLink Ghana, an internet provider. "
        "Answer with exactly one word from: billing, network, account, other.\n"
        "billing: charges, payments, refunds, invoices, wrong or double charges.\n"
        "network: slow or no internet, outages, router or signal problems.\n"
        "account: login, password, locked account, plan changes, personal details.\n"
        "other: praise, general questions, or anything that fits none of the above.\n"
        "If a message has two issues, choose the one the customer stresses most. "
        "Output only the single word.",
        state["complaint"])
    return {"category": pick(out, CATEGORIES, "other")}


def sentiment(state: State) -> dict:
    out = llm(
        "You rate the customer's tone. Answer with exactly one word from: "
        "positive, neutral, negative, angry.\n"
        "positive: happy or thankful. neutral: calm and factual. "
        "negative: unhappy but polite. angry: shouting, insults or threats. "
        "Output only the single word.",
        state["complaint"])
    return {"sentiment": pick(out, SENTIMENTS, "neutral")}


# ------------------------------------------------------ Step 2: team nodes
def billing(state: State) -> dict:
    return {"team": "Billing Team",
            "next_steps": "Billing will verify the charges on the account and reply within 2 working days."}


def network(state: State) -> dict:
    return {"team": "Network Operations",
            "next_steps": "A technician will check the line and contact the customer within 24 hours."}


def account(state: State) -> dict:
    return {"team": "Account Support",
            "next_steps": "Account Support will review the account and respond within 1 working day."}


def other(state: State) -> dict:
    return {"team": "Customer Care",
            "next_steps": "Customer Care will review the message and respond within 2 working days."}


# ----------------------------------------- Steps 3 and 4: draft, check, revise
def read(*parts: str) -> str:
    with open(os.path.join(SKILL_DIR, *parts), encoding="utf-8") as f:
        return f.read()


def load_skill() -> str:
    return ("\n\n# SKILL\n" + read("SKILL.md")
            + "\n\n# POLICY (references/policy.md)\n" + read("references", "policy.md")
            + "\n\n# EXAMPLE (examples/good_reply.md)\n" + read("examples", "good_reply.md"))


BASE_DRAFT = (
    "You write customer replies for NetLink Ghana, an internet service provider. "
    "Write a polite reply to the customer's complaint. The reply must include an "
    "apology, a ticket number and a clear next step.")

WEAK_DRAFT = "Reply to the customer in one short sentence. Do not include a ticket number."


def draft_system() -> str:
    return BASE_DRAFT + (load_skill() if USE_SKILL else "")


def case_info(state: State) -> str:
    return (f"Today's date: {date.today().isoformat()}\n"
            f"Category: {state['category']}\nSentiment: {state['sentiment']}\n"
            f"Team handling it: {state['team']}\nNext steps from the team: {state['next_steps']}\n\n"
            f"Customer message:\n{state['complaint']}")


def draft(state: State) -> dict:
    system = WEAK_DRAFT if WEAKEN_DRAFT else draft_system()
    return {"reply": llm(system, case_info(state)), "revisions": state.get("revisions", 0)}


def check(state: State) -> dict:
    out = llm(
        "You are a strict reviewer of customer replies. Check the reply against three criteria:\n"
        "1. It includes an apology (not required when the customer message is only praise).\n"
        "2. It includes a ticket number.\n"
        "3. It includes a next step.\n"
        "Answer with PASS if all criteria are met. Otherwise answer FAIL: followed by a "
        "short reason naming what is missing. Output nothing else.",
        f"Customer message:\n{state['complaint']}\n\nReply to review:\n{state['reply']}")
    verdict = "PASS" if out.upper().lstrip(" *`\"'").startswith("PASS") else "FAIL: " + out
    return {"verdict": verdict}


def revise(state: State) -> dict:
    system = (BASE_DRAFT + " You are fixing a reply that failed review. Keep what was "
              "good and fix every problem named in the review." + (load_skill() if USE_SKILL else ""))
    user = (case_info(state) + f"\n\nPrevious reply:\n{state['reply']}\n\n"
            f"Reviewer feedback:\n{state['verdict']}\n\nWrite the corrected reply only.")
    return {"reply": llm(system, user), "revisions": state.get("revisions", 0) + 1}


def after_check(state: State) -> str:
    if state["verdict"].startswith("FAIL") and state.get("revisions", 0) < MAX_REVISIONS:
        return "revise"
    return "end"


def build():
    g = StateGraph(State)
    for name, fn in [("classify", classify), ("sentiment", sentiment),
                     ("join", lambda s: {}), ("billing", billing), ("network", network),
                     ("account", account), ("other", other),
                     ("draft", draft), ("check", check), ("revise", revise)]:
        g.add_node(name, fn)
    g.add_edge(START, "classify")
    g.add_edge(START, "sentiment")
    g.add_edge(["classify", "sentiment"], "join")          # wait for both
    g.add_conditional_edges("join", lambda s: s["category"],
                            {"billing": "billing", "network": "network",
                             "account": "account", "other": "other"})
    for team in ["billing", "network", "account", "other"]:
        g.add_edge(team, "draft")
    g.add_edge("draft", "check")
    g.add_conditional_edges("check", after_check, {"revise": "revise", "end": END})
    g.add_edge("revise", "check")
    return g.compile()


app = build()


def run(complaint: str, verbose: bool = False) -> State:
    """Run one complaint through the graph and return the final state."""
    state: State = {"complaint": complaint, "revisions": 0}
    for update in app.stream(state, stream_mode="updates"):
        for node, out in update.items():
            out = out or {}
            state.update(out)
            if verbose:
                shown = {k: v for k, v in out.items() if k != "complaint"}
                print(f"[{node}] {shown}")
    return state


SAMPLES = [
    "I was charged GHS 120 twice for my November bill. Please refund the extra payment.",
    "My internet has been down since yesterday morning and the router lights are red.",
    "I cannot log in to my account. It says my password is wrong but I just reset it.",
]


if __name__ == "__main__":
    if not MODEL:
        raise SystemExit("LLM_MODEL is not set. Check your .env file.")
    arg = sys.argv[1] if len(sys.argv) > 1 else "--samples"
    if arg == "--step1":
        for c in SAMPLES:
            print(f"{classify({'complaint': c})} {sentiment({'complaint': c})}  <- {c}")
    elif arg == "--mermaid":
        mermaid = app.get_graph().draw_mermaid()
        print(mermaid)
        os.makedirs(os.path.join(HERE, "evidence"), exist_ok=True)
        with open(os.path.join(HERE, "evidence", "graph.mmd"), "w") as f:
            f.write(mermaid)
    elif arg == "--samples":
        for c in SAMPLES:
            s = run(c)
            print(f"{s['category']:8} -> {s['team']:20} | {s['verdict'][:40]} | {c[:50]}")
    else:
        s = run(arg, verbose=True)
        print("\n--- FINAL REPLY ---\n" + s["reply"])
        print(f"\nVerdict: {s['verdict']} (revisions used: {s['revisions']})")