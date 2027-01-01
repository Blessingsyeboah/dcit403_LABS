"""Steps 3 and 4: LangGraph orchestrator with a handoff, refusals and re-planning.

    python orchestrator.py                 # normal run (80 guests, GHS 20,000)
    python orchestrator.py --budget 7000   # forces refuse, then a relaxed request
    python orchestrator.py --demo          # both, into a fresh log
    add --offline to run without a model (log goes to messages_offline.jsonl)
"""
import argparse
import json
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

import llm
import messages
from agents import catering_agent, venue_agent
from messages import Message, log_message

MAX_RELAXATIONS = 3


class State(TypedDict, total=False):
    conversation_id: str
    headcount: int
    budget: int
    relaxations: int
    venue: dict
    menu: dict
    handoff: dict
    next: str
    error: str


def send(sender, receiver, performative, content, cid) -> Message:
    return log_message(Message(sender, receiver, performative, content, cid))


def allowed_next(s: State) -> str:
    """The only sensible next step for this state (the guard on the model's answer)."""
    if s.get("error") or (s.get("venue") and s.get("menu")):
        return "finish"
    return "catering" if s.get("venue") else "venue"


def orchestrator_node(s: State) -> dict:
    expected = allowed_next(s)
    try:
        reply = llm.ask_json(
            'You are an orchestrator. Workers: "venue" (books the hall) and "catering" (needs the venue first). '
            'Choose "finish" when both are done or there is an error. Reply only with JSON {"next": "..."}',
            json.dumps({"have_venue": bool(s.get("venue")), "have_menu": bool(s.get("menu")),
                        "error": s.get("error")}),
            {"next": expected})
    except Exception as e:
        send("orchestrator", "user", "failure", {"reason": f"model unavailable: {e}"}, s["conversation_id"])
        return {"next": "finish", "error": f"model unavailable: {e}"}
    if reply.get("next") != expected:
        print(f"  (orchestrator guard: model said {reply.get('next')!r}, using {expected!r})")
    return {"next": expected}


def relax(s: State, reason: str) -> dict:
    """Re-plan after a refusal: raise the budget by 10%, a limited number of times."""
    n = s.get("relaxations", 0)
    if n >= MAX_RELAXATIONS:
        send("orchestrator", "user", "failure", {"reason": f"gave up after {n} relaxations: {reason}"},
             s["conversation_id"])
        return {"error": reason}
    return {"budget": round(s["budget"] * 1.10), "relaxations": n + 1, "venue": None, "handoff": None}


def venue_node(s: State) -> dict:
    cid = s["conversation_id"]
    request = send("orchestrator", "venue_agent", "request",
                   {"task": "propose a venue", "headcount": s["headcount"], "budget_ghs": s["budget"],
                    "relaxations_so_far": s.get("relaxations", 0)}, cid)
    reply = log_message(venue_agent(request))
    if reply.performative == "refuse":
        return relax(s, reply.content["reason"])
    if reply.performative == "failure":
        return {"error": reply.content["reason"]}
    venue = reply.content
    send("orchestrator", "venue_agent", "accept", {"venue_id": venue["venue_id"]}, cid)
    # ----- the handoff: context passes straight from the Venue Agent to the Catering Agent
    keys = ("venue_id", "venue", "capacity", "cost_ghs", "constraints", "open_flame_allowed", "has_kitchen", "outdoor")
    handoff = send("venue_agent", "catering_agent", "inform",
                   {**{k: venue[k] for k in keys}, "headcount": s["headcount"],
                    "remaining_budget_ghs": s["budget"] - venue["cost_ghs"]}, cid)
    return {"venue": venue, "handoff": handoff.content}


def catering_node(s: State) -> dict:
    cid = s["conversation_id"]
    request = send("orchestrator", "catering_agent", "request",
                   {"task": "propose a menu using the venue handoff"}, cid)
    handoff = Message("venue_agent", "catering_agent", "inform", s["handoff"], cid) if s.get("handoff") else None
    reply = log_message(catering_agent(request, handoff))
    if reply.performative == "refuse":
        return relax(s, reply.content["reason"])
    if reply.performative == "failure":
        return {"error": reply.content["reason"]}
    send("orchestrator", "catering_agent", "accept", {"option_id": reply.content["option_id"]}, cid)
    return {"menu": reply.content}


def build_graph():
    g = StateGraph(State)
    g.add_node("orchestrator", orchestrator_node)
    g.add_node("venue", venue_node)
    g.add_node("catering", catering_node)
    g.add_edge(START, "orchestrator")
    g.add_conditional_edges("orchestrator", lambda s: s["next"],
                            {"venue": "venue", "catering": "catering", "finish": END})
    g.add_edge("venue", "orchestrator")
    g.add_edge("catering", "orchestrator")
    return g.compile()


def run(cid: str, headcount: int, budget: int) -> State:
    send("user", "orchestrator", "request", {"task": "plan dinner", "headcount": headcount, "budget_ghs": budget}, cid)
    s = build_graph().invoke({"conversation_id": cid, "headcount": headcount, "budget": budget, "relaxations": 0},
                             {"recursion_limit": 40})
    if s.get("venue") and s.get("menu"):
        total = s["venue"]["cost_ghs"] + s["menu"]["total_ghs"]
        result = {"venue": s["venue"]["venue"], "caterer": s["menu"]["caterer"], "package": s["menu"]["package"],
                  "total_ghs": total, "budget_ghs": s["budget"], "original_budget_ghs": budget}
        send("orchestrator", "user", "inform", result, cid)
        print(f"[{cid}] {result}")
    else:
        print(f"[{cid}] no plan: {s.get('error')}")
    return s


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--headcount", type=int, default=80)
    ap.add_argument("--budget", type=int, default=20000)
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args()
    llm.OFFLINE = args.offline
    if args.offline:
        messages.LOG_PATH = messages.LOG_PATH.with_name("messages_offline.jsonl")
    if args.demo:
        messages.LOG_PATH.unlink(missing_ok=True)
        run("dinner-normal", 80, 20000)
        run("dinner-tight", 80, 7000)
    else:
        run(f"dinner-{args.headcount}-{args.budget}", args.headcount, args.budget)


if __name__ == "__main__":
    main()
