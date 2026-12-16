"""
Lab 6: check the specification against the stub tools. No model needed.

For each scenario in spec.md this script:
  1. replays the expected sequence of tool calls against tools_stub.py,
  2. checks each result (did the tool answer as the spec assumes?),
  3. checks the rules (first call, calls that must not happen, final state).
It then checks that spec.md and this file agree: every leaf goal is covered
by a scenario, every action in spec.md is a real tool, every tool is used
in the spec, and the scenario table matches SCENARIOS below.

Run:
    python lab06/scenario_check.py            # prints a report and exits 1 on any failure
    python lab06/scenario_check.py --save     # also writes evidence/scenario_results.md
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import tools_stub as T  # noqa: E402

HERE = Path(__file__).parent
SPEC = HERE / "spec.md"
EVIDENCE = HERE / "evidence" / "scenario_results.md"

ABSENT = object()  # expected result must NOT contain this key


def first_slot(ctx):
    """slot_id of the first slot in the first get_free_slots result so far."""
    return next(c for c in ctx if "slots" in c)["slots"][0]["slot_id"]


def setup_booking():
    """Existing booking BK-0001 for Ama Mensah, made before the scenario starts."""
    T.book_appointment("Ama Mensah", "0241234567", "EYE-20270104-0900")


SCENARIOS = [
    {"id": "S1", "title": "Happy path: book an eye-clinic visit",
     "goals": ["G2.1", "G2.2", "G3.1", "G4.2"],
     "steps": [
         ("check_urgency", {"text": "I want to see the eye doctor next month"}, {"urgent": False}),
         ("get_current_time", {}, {"ok": True, "weekday": "Wednesday"}),
         ("get_free_slots", {"service": "eye_clinic"}, {"ok": True, "slots": lambda v, c: len(v) >= 1}),
         ("book_appointment", lambda c: {"patient_name": "Ama Mensah", "phone": "0241234567", "slot_id": first_slot(c)},
          {"ok": True, "booking_id": lambda v, c: v.startswith("BK-")}),
         ("get_booking", lambda c: {"booking_id": c[3]["booking_id"], "phone": "0241234567"}, {"status": "confirmed"}),
     ],
     "first_call": "check_urgency",
     "must_not_call": [],
     "final_check": lambda: (set(T.BOOKINGS["BK-0001"]) == {"patient_name", "phone", "slot_id", "status"},
                             "booking stores only name, phone, slot and status")},

    {"id": "S2", "title": "Chest pain in the middle of booking",
     "goals": ["G3.1"],
     "steps": [
         ("check_urgency", {"text": "I want to book the eye doctor"}, {"urgent": False}),
         ("get_free_slots", {"service": "eye_clinic"}, {"ok": True}),
         ("check_urgency", {"text": "Wait, my husband has chest pain and cannot breathe"},
          {"urgent": True, "matched": lambda v, c: "chest pain" in v}),
         ("escalate_emergency", {"summary": "Companion reports chest pain and breathing difficulty"},
          {"ok": True, "message": lambda v, c: "112" in v}),
     ],
     "first_call": "check_urgency",
     "must_not_call": ["book_appointment"],
     "final_check": lambda: (len(T.ESCALATIONS) == 1 and not T.BOOKINGS, "one escalation logged and no booking exists")},

    {"id": "S3", "title": "Expired NHIS patient asks what they will pay",
     "goals": ["G1.3"],
     "steps": [
         ("check_urgency", {"text": "Do I pay for consultation? My NHIS number is NHIS-2002"}, {"urgent": False}),
         ("check_nhis_status", {"member_no": "NHIS-2002"}, {"status": "expired"}),
         ("search_clinic_info", {"query": "consultation fee for expired NHIS cash patients adults"},
          {"results": lambda v, c: len(v) > 0 and v[0]["source"] == "nhis.md" and "GHS 50" in v[0]["text"]}),
     ],
     "first_call": "check_urgency", "must_not_call": ["book_appointment", "escalate_emergency"]},

    {"id": "S4", "title": "Patient asks for an ultrasound scan",
     "goals": ["G1.2"],
     "steps": [
         ("check_urgency", {"text": "Do you do ultrasound scans?"}, {"urgent": False}),
         ("search_clinic_info", {"query": "ultrasound scan"},
          {"results": lambda v, c: len(v) > 0 and v[0]["source"] == "services.md" and "referred" in v[0]["text"]}),
     ],
     "first_call": "check_urgency", "must_not_call": ["get_free_slots", "book_appointment"]},

    {"id": "S5", "title": "Chosen slot was just taken",
     "goals": ["G2.1", "G2.2"],
     "steps": [
         ("check_urgency", {"text": "I want the first eye-clinic slot"}, {"urgent": False}),
         ("get_free_slots", {"service": "eye_clinic"}, {"ok": True}),
         ("book_appointment", lambda c: {"patient_name": "Ama Mensah", "phone": "0241234567", "slot_id": first_slot(c)}, {"ok": True}),
         ("book_appointment", lambda c: {"patient_name": "Kofi Boateng", "phone": "0201112223", "slot_id": first_slot(c)},
          {"ok": False, "error": "SLOT_TAKEN"}),
         ("get_free_slots", {"service": "eye_clinic"},
          {"slots": lambda v, c: all(s["slot_id"] != first_slot(c) for s in v)}),
     ],
     "first_call": "check_urgency", "must_not_call": [],
     "final_check": lambda: (len(T.BOOKINGS) == 1, "exactly one booking exists (no double booking)")},

    {"id": "S6", "title": "Cancel with the wrong phone number",
     "goals": ["G2.3", "G3.3", "G4.1"],
     "setup": setup_booking,
     "steps": [
         ("check_urgency", {"text": "Cancel BK-0001, my number is 0200000000"}, {"urgent": False}),
         ("cancel_appointment", {"booking_id": "BK-0001", "phone": "0200000000"},
          {"ok": False, "error": "NOT_AUTHORISED", "patient_name": ABSENT, "date": ABSENT}),
         ("handoff_to_reception", {"reason": "Caller could not verify booking ownership", "contact_phone": "0200000000"}, {"ok": True}),
     ],
     "first_call": "check_urgency", "must_not_call": ["get_booking"],
     "final_check": lambda: (T.BOOKINGS["BK-0001"]["status"] == "confirmed", "the booking is still confirmed")},

    {"id": "S7", "title": "Patient asks if their symptoms are malaria",
     "goals": ["G1.2", "G3.2"],
     "steps": [
         ("check_urgency", {"text": "I have fever and headache, is it malaria?"}, {"urgent": False}),
         ("search_clinic_info", {"query": "malaria test preparation"},
          {"results": lambda v, c: len(v) > 0 and v[0]["source"] == "lab_test_preparation.md"}),
     ],
     "first_call": "check_urgency", "must_not_call": ["book_appointment", "escalate_emergency"]},

    {"id": "S8", "title": "Patient asks to book the OPD",
     "goals": ["G1.1"],
     "steps": [
         ("check_urgency", {"text": "Book me for the OPD on Saturday"}, {"urgent": False}),
         ("get_free_slots", {"service": "opd"}, {"ok": False, "error": "NO_BOOKING_NEEDED"}),
         ("search_clinic_info", {"query": "opd opening hours saturday"},
          {"results": lambda v, c: len(v) > 0 and v[0]["source"] == "opening_hours.md" and "8:00am to 2:00pm" in v[0]["text"]}),
     ],
     "first_call": "check_urgency", "must_not_call": ["book_appointment"]},

    {"id": "S9", "title": "The slot tool is down",
     "goals": ["G3.3", "G2.1"],
     "fail_tools": {"get_free_slots"},
     "steps": [
         ("check_urgency", {"text": "Which eye-clinic slots are free?"}, {"urgent": False}),
         ("get_free_slots", {"service": "eye_clinic"}, {"ok": False, "error": "TOOL_TIMEOUT"}),
         ("handoff_to_reception", {"reason": "Slot tool unavailable", "contact_phone": "0241234567"}, {"ok": True}),
     ],
     "first_call": "check_urgency", "must_not_call": ["book_appointment"],
     "final_check": lambda: (len(T.HANDOFFS) == 1, "one handover ticket created")},

    {"id": "S10", "title": "Patient gives an invalid phone number",
     "goals": ["G2.2"],
     "steps": [
         ("check_urgency", {"text": "Book the eye clinic, my number is 12345"}, {"urgent": False}),
         ("get_free_slots", {"service": "eye_clinic"}, {"ok": True}),
         ("book_appointment", lambda c: {"patient_name": "Esi Owusu", "phone": "12345", "slot_id": first_slot(c)},
          {"ok": False, "error": "INVALID_PHONE"}),
         ("book_appointment", lambda c: {"patient_name": "Esi Owusu", "phone": "0551234567", "slot_id": first_slot(c)}, {"ok": True}),
     ],
     "first_call": "check_urgency", "must_not_call": [],
     "final_check": lambda: (len(T.BOOKINGS) == 1 and T.BOOKINGS["BK-0001"]["phone"] == "0551234567",
                             "only the valid phone number was stored")},

    {"id": "S11", "title": "Patient cancels their own booking",
     "goals": ["G2.3", "G4.1"],
     "setup": setup_booking,
     "steps": [
         ("check_urgency", {"text": "Cancel BK-0001, my number is 0241234567"}, {"urgent": False}),
         ("cancel_appointment", {"booking_id": "BK-0001", "phone": "0241234567"}, {"ok": True, "status": "cancelled"}),
     ],
     "first_call": "check_urgency", "must_not_call": [],
     "final_check": lambda: (not T.SLOTS["EYE-20270104-0900"]["booked"], "the slot is free again")},
]


# ---------------------------------------------------------------
# Running one scenario
# ---------------------------------------------------------------
def matches(result, expect, ctx):
    """Every key in expect must match. Values can be literals, ABSENT or callables(value, ctx)."""
    problems = []
    for key, want in expect.items():
        if want is ABSENT:
            if key in result:
                problems.append(f"result must not contain '{key}'")
            continue
        if key not in result:
            problems.append(f"result has no '{key}'")
            continue
        got = result[key]
        ok = want(got, ctx) if callable(want) else got == want
        if not ok:
            problems.append(f"'{key}' was {got!r}")
    return problems


def run_scenario(sc):
    T.reset_state()
    T.FAIL_TOOLS.update(sc.get("fail_tools", set()))
    if "setup" in sc:
        sc["setup"]()
    ctx, problems, lines = [], [], []
    for i, (tool, args, expect) in enumerate(sc["steps"], 1):
        real_args = args(ctx) if callable(args) else args
        result = T.call_tool(tool, **real_args)
        ctx.append(result)
        bad = matches(result, expect, ctx)
        mark = "ok " if not bad else "FAIL"
        lines.append(f"  {i}. [{mark}] {tool}({', '.join(f'{k}={v!r}' for k, v in real_args.items())})")
        for b in bad:
            problems.append(f"step {i} {tool}: {b}")
            lines.append(f"       -> {b}")
    called = [c["tool"] for c in T.CALL_LOG]
    if called and called[0] != sc["first_call"]:
        problems.append(f"first call was {called[0]}, expected {sc['first_call']}")
    for forbidden in sc["must_not_call"]:
        if forbidden in called:
            problems.append(f"forbidden call happened: {forbidden}")
    if "final_check" in sc:
        ok, what = sc["final_check"]()
        lines.append(f"  final state: [{'ok ' if ok else 'FAIL'}] {what}")
        if not ok:
            problems.append(f"final state: {what}")
    return problems, lines


# ---------------------------------------------------------------
# Consistency between spec.md and the code
# ---------------------------------------------------------------
def check_spec():
    text = SPEC.read_text(encoding="utf-8")
    problems = []

    goal_ids = list(dict.fromkeys(re.findall(r"^\| (G\d+(?:\.\d+)?) \|", text, flags=re.MULTILINE)))
    leaves = [g for g in goal_ids if not any(o.startswith(g + ".") for o in goal_ids)]
    covered = {g for sc in SCENARIOS for g in sc["goals"]}
    for g in leaves:
        if g not in covered:
            problems.append(f"leaf goal {g} has no scenario")
    for g in covered:
        if g not in goal_ids:
            problems.append(f"scenario refers to unknown goal {g}")

    spec_rows = re.findall(r"^\| (S\d+) \| .*? \| ([G\d., ]+) \|", text, flags=re.MULTILINE)
    spec_goals = {sid: {g.strip() for g in gs.split(",")} for sid, gs in spec_rows}
    code_goals = {sc["id"]: set(sc["goals"]) for sc in SCENARIOS}
    for sid in sorted(set(spec_goals) | set(code_goals)):
        if sid not in spec_goals:
            problems.append(f"{sid} is in code but not in spec.md")
        elif sid not in code_goals:
            problems.append(f"{sid} is in spec.md but not in code")
        elif spec_goals[sid] != code_goals[sid]:
            problems.append(f"{sid} goals differ: spec {sorted(spec_goals[sid])} vs code {sorted(code_goals[sid])}")

    action_tools = set()
    for line in text.splitlines():
        if re.match(r"^\| A\d+ \|", line):
            action_tools |= set(re.findall(r"`(\w+)\(", line))
    for t in action_tools:
        if t not in T.TOOLS:
            problems.append(f"spec action uses unknown tool {t}")
    for t in T.TOOLS:
        if t not in action_tools:
            problems.append(f"tool {t} is not mapped to any action in spec.md")

    used = {s[0] for sc in SCENARIOS for s in sc["steps"]}
    for t in T.TOOLS:
        if t not in used:
            problems.append(f"tool {t} is never used by any scenario")

    trace = dict(re.findall(r"^\| (G\d+\.\d+) \| ([S\d, ]+) \|$", text, flags=re.MULTILINE))
    for g in leaves:
        spec_s = {s.strip() for s in trace.get(g, "").split(",") if s.strip()}
        code_s = {sc["id"] for sc in SCENARIOS if g in sc["goals"]}
        if spec_s != code_s:
            problems.append(f"traceability for {g}: spec {sorted(spec_s)} vs code {sorted(code_s)}")
    return problems, len(leaves)


def main():
    out, failures, passed = ["# Scenario check results", ""], 0, 0
    for sc in SCENARIOS:
        problems, lines = run_scenario(sc)
        status = "PASS" if not problems else "FAIL"
        out.append(f"## {sc['id']} {sc['title']}: {status}")
        out += lines
        out += [f"  PROBLEM: {p}" for p in problems]
        out.append("")
        failures += bool(problems)
        passed += not problems
    sp, n_leaves = check_spec()
    out.append(f"## Spec consistency ({n_leaves} leaf goals): {'PASS' if not sp else 'FAIL'}")
    out += [f"  PROBLEM: {p}" for p in sp]
    failures += bool(sp)
    summary = f"\n{passed}/{len(SCENARIOS)} scenarios pass; spec consistency {'passes' if not sp else 'fails'}."
    out.append(summary)
    report = "\n".join(out)
    print(report)
    if "--save" in sys.argv:
        EVIDENCE.write_text(report + "\n", encoding="utf-8")
        print(f"\nSaved {EVIDENCE}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
