"""Step 2: the two worker agents. Code filters; the model only chooses and explains."""
import json
from pathlib import Path

import llm
from messages import Message

DATA = Path(__file__).parent / "data"


def _load(name: str) -> list[dict]:
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))[name]


# ------------------------------------------------------------------ tools
def find_venues(headcount: int, max_cost: float) -> list[dict]:
    """Venues big enough and cheap enough that allow an outside caterer."""
    return [v for v in _load("venues")
            if v["capacity"] >= headcount and v["cost_ghs"] <= max_cost
            and not any("in-house catering only" in c for c in v["constraints"])]


def venue_facts(venue: dict) -> dict:
    """The facts about a venue that limit which caterer can work there."""
    rules = " ".join(venue["constraints"]).lower()
    return {"venue_id": venue["id"], "venue": venue["name"], "capacity": venue["capacity"],
            "cost_ghs": venue["cost_ghs"], "constraints": venue["constraints"],
            "open_flame_allowed": "open-flame cooking allowed" in rules,
            "has_kitchen": venue["has_kitchen"], "outdoor": "outdoor" in rules}


def find_menus(handoff: dict) -> list[dict]:
    """Packages that respect the handed-over venue constraints and budget."""
    head, money = handoff["headcount"], handoff["remaining_budget_ghs"]
    options = []
    for c in _load("caterers"):
        needs = " ".join(c["needs"]).lower()
        if head < c["min_guests"]:
            continue
        if "open-flame" in needs and not handoff["open_flame_allowed"]:
            continue
        if "kitchen access" in needs and not handoff["has_kitchen"]:
            continue
        if "outdoor space" in needs and not handoff["outdoor"]:
            continue
        for package, items in c["packages"].items():
            per_head = c["price_per_head_ghs"] + (c["premium_extra_per_head_ghs"] if package == "premium" else 0)
            if per_head * head <= money:
                options.append({"option_id": f"{c['id']}-{package}", "caterer": c["name"], "package": package,
                                "menu": items, "per_head_ghs": per_head, "total_ghs": per_head * head})
    return options


def cheapest_catering(headcount: int) -> int:
    """Money the venue choice must leave for food."""
    return min(c["price_per_head_ghs"] for c in _load("caterers") if headcount >= c["min_guests"]) * headcount


def _choose(role: str, options: list[dict], key: str, request: dict) -> tuple[dict, str]:
    cheapest = min(options, key=lambda o: o.get("cost_ghs", o.get("total_ghs")))
    reply = llm.ask_json(
        f"You are the {role} for a department end-of-year dinner. Pick the best option from the list. "
        f'Reply only with JSON: {{"choice": "<{key}>", "reason": "<one sentence>"}}',
        json.dumps({"request": request, "options": options}),
        {"choice": cheapest[key], "reason": "offline rule: cheapest option that meets every constraint"})
    by_id = {o[key]: o for o in options}
    if reply.get("choice") in by_id:            # never accept an invented option
        return by_id[reply["choice"]], str(reply.get("reason", ""))
    return cheapest, "model choice was not on the list, so the cheapest valid option was used"


# ------------------------------------------------------------------ agents
def venue_agent(request: Message) -> Message:
    """request -> propose | refuse | failure"""
    c, cid = request.content, request.conversation_id
    reply = lambda perf, content: Message("venue_agent", "orchestrator", perf, content, cid)
    try:
        max_cost = c["budget_ghs"] - cheapest_catering(c["headcount"])
        options = [venue_facts(v) for v in find_venues(c["headcount"], max_cost)]
        if not options:
            return reply("refuse", {"reason": f"No venue holds {c['headcount']} guests, allows outside catering and "
                                              f"leaves enough of GHS {c['budget_ghs']} for food "
                                              f"(venue limit GHS {max(max_cost, 0)})."})
        best, reason = _choose("Venue Agent", options, "venue_id", c)
        return reply("propose", {**best, "reason": reason})
    except Exception as e:
        return reply("failure", {"reason": f"{type(e).__name__}: {e}"})


def catering_agent(request: Message, handoff: Message | None) -> Message:
    """request (+ the venue's inform) -> propose | refuse | failure"""
    cid = request.conversation_id
    reply = lambda perf, content: Message("catering_agent", "orchestrator", perf, content, cid)
    if handoff is None:
        return reply("refuse", {"reason": "No venue handoff received, so constraints are unknown."})
    try:
        options = find_menus(handoff.content)
        if not options:
            return reply("refuse", {"reason": f"No package fits {handoff.content['venue']} with "
                                              f"GHS {handoff.content['remaining_budget_ghs']} left."})
        best, reason = _choose("Catering Agent", options, "option_id", handoff.content)
        return reply("propose", {**best, "venue": handoff.content["venue"], "reason": reason})
    except Exception as e:
        return reply("failure", {"reason": f"{type(e).__name__}: {e}"})
