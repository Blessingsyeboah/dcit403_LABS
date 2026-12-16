"""
Lab 6: stub tools for the Asempa Clinic Visit Assistant.

Every tool here is a plain Python function that returns a dict. None of them
calls a model or the internet, so the same input always gives the same output.
That makes it possible to test the design (scenario_check.py) before any
agent is built. Later labs can replace a stub with a real tool (for example,
search_clinic_info can become the Lab 5 RAG search) without changing the spec.

Each tool lists the percept (P) or action (A) in spec.md that it implements.
Results always have "ok": True/False. Failures carry "error" and "message".
"""

import copy
import re
from datetime import datetime

# A fixed "now" keeps the results repeatable. The real build would read the clock.
NOW = datetime(2026, 12, 16, 9, 0)

URGENT_PHRASES = [
    "chest pain", "difficulty breathing", "cannot breathe", "can't breathe",
    "trouble breathing", "severe bleeding", "bleeding heavily", "seizure",
    "fitting", "unconscious", "loss of consciousness", "passed out",
    "serious injury", "badly injured",
]

# Short copies of the facts in lab05/docs (fictional).
CLINIC_FACTS = [
    {"source": "opening_hours.md", "section": "Outpatient department (OPD)",
     "keywords": {"opd", "outpatient", "hours", "open", "opening", "close", "saturday", "sunday", "monday", "friday"},
     "text": "OPD: Monday to Friday 7:30am to 6:00pm; Saturday 8:00am to 2:00pm; Sunday and public holidays closed."},
    {"source": "opening_hours.md", "section": "Laboratory",
     "keywords": {"laboratory", "lab", "hours", "open", "opening", "saturday", "sunday", "fasting"},
     "text": "Laboratory: Monday to Friday 7:00am to 5:00pm (fasting samples 7:00am to 10:00am only); Saturday 8:00am to 12:00 noon; Sunday closed."},
    {"source": "opening_hours.md", "section": "Pharmacy",
     "keywords": {"pharmacy", "hours", "open", "opening", "saturday", "sunday"},
     "text": "Pharmacy: Monday to Friday 7:30am to 7:00pm; Saturday 8:00am to 4:00pm; Sunday 10:00am to 2:00pm (prescriptions from this clinic only)."},
    {"source": "services.md", "section": "Services we do not provide",
     "keywords": {"ultrasound", "scan", "scans", "xray", "x-ray", "surgery", "admission", "overnight", "provide"},
     "text": "The clinic does not provide surgery, X-ray, ultrasound scans or admission. Such patients are referred to the district hospital with a referral letter."},
    {"source": "services.md", "section": "Laboratory tests",
     "keywords": {"test", "tests", "laboratory", "lab", "results", "malaria", "typhoid", "hepatitis"},
     "text": "Tests include full blood count, malaria test, fasting blood sugar, lipid profile, urine routine, pregnancy test, hepatitis B screening, HIV testing with counselling and typhoid test. Most results are ready the same day."},
    {"source": "lab_test_preparation.md", "section": "Malaria test",
     "keywords": {"malaria", "test", "prepare", "preparation", "fever"},
     "text": "Malaria test: no preparation needed. Tell the laboratory staff if you took any antimalarial medicine in the last two weeks."},
    {"source": "nhis.md", "section": "Cash patients",
     "keywords": {"pay", "cost", "fee", "price", "cash", "consultation", "expired", "adults", "children"},
     "text": "Cash consultation fee: GHS 50 for adults, GHS 30 for children under 12 (fictional). Members whose NHIS has expired are treated as cash patients until they renew."},
    {"source": "nhis.md", "section": "NHIS",
     "keywords": {"nhis", "insurance", "free", "covered", "renew", "renewal"},
     "text": "Patients with active NHIS pay nothing for consultation and for medicines and tests on the NHIS list. Renew at any NHIS district office or with the MyNHIS app."},
    {"source": "appointments_and_visits.md", "section": "Do I need an appointment?",
     "keywords": {"appointment", "book", "booking", "eye", "specialist", "opd", "laboratory", "pharmacy"},
     "text": "No appointment is needed for the OPD, laboratory or pharmacy. Specialist visiting doctors (eye clinic, first Monday of each month) are booked at reception."},
    {"source": "services.md", "section": "Contact",
     "keywords": {"contact", "phone", "reception", "whatsapp", "call"},
     "text": "Reception: 030 000 0000 (fictional). WhatsApp messages are answered Monday to Friday during OPD hours."},
]

NHIS_MEMBERS = {"NHIS-1001": "active", "NHIS-2002": "expired"}

# ---------------------------------------------------------------
# State (reset between scenarios)
# ---------------------------------------------------------------
SLOTS = {}
BOOKINGS = {}
HANDOFFS = []
ESCALATIONS = []
CALL_LOG = []
FAIL_TOOLS = set()
_counters = {"booking": 0, "handoff": 0}


def reset_state():
    SLOTS.clear()
    for day in ["20270104", "20270201", "20270301"]:  # first Mondays
        for hhmm in ["0900", "0930", "1000"]:
            sid = f"EYE-{day}-{hhmm}"
            SLOTS[sid] = {
                "slot_id": sid, "service": "eye_clinic",
                "date": f"{day[:4]}-{day[4:6]}-{day[6:]}",
                "time": f"{hhmm[:2]}:{hhmm[2:]}", "booked": False,
            }
    BOOKINGS.clear()
    HANDOFFS.clear()
    ESCALATIONS.clear()
    CALL_LOG.clear()
    FAIL_TOOLS.clear()
    _counters["booking"] = 0
    _counters["handoff"] = 0


def _err(code, message):
    return {"ok": False, "error": code, "message": message}


def _valid_phone(phone):
    return bool(re.fullmatch(r"0\d{9}", str(phone or "")))


# ---------------------------------------------------------------
# Percept tools
# ---------------------------------------------------------------
def check_urgency(text: str) -> dict:
    """P1 / A1: does the patient's message describe an emergency? (keyword stub)"""
    low = (text or "").lower()
    matched = [p for p in URGENT_PHRASES if p in low]
    return {"ok": True, "urgent": bool(matched), "matched": matched}


def get_current_time() -> dict:
    """P2 / A4: today's date and weekday."""
    return {"ok": True, "date": NOW.date().isoformat(), "weekday": NOW.strftime("%A"),
            "time": NOW.strftime("%H:%M")}


def search_clinic_info(query: str) -> dict:
    """P3 / A2: top 2 clinic facts for a query. Stub for the Lab 5 RAG search."""
    words = set(re.findall(r"[a-z\-]+", (query or "").lower()))
    scored = []
    for fact in CLINIC_FACTS:
        score = len(words & fact["keywords"])
        if score:
            scored.append((score, fact))
    scored.sort(key=lambda x: -x[0])
    results = [{"source": f["source"], "section": f["section"], "text": f["text"]}
               for _, f in scored[:2]]
    return {"ok": True, "results": results}


def check_nhis_status(member_no: str) -> dict:
    """P4 / A3: NHIS status for a membership number (fictional table)."""
    status = NHIS_MEMBERS.get(str(member_no or "").upper())
    if status is None:
        return _err("NOT_FOUND", "No such NHIS membership number.")
    return {"ok": True, "status": status}


def get_free_slots(service: str = "eye_clinic", date_from: str = None) -> dict:
    """P5 / A5: free slots from a date onwards (default today). Eye clinic only."""
    if service != "eye_clinic":
        return _err("NO_BOOKING_NEEDED",
                    "Only the eye clinic is booked. OPD, laboratory and pharmacy need no appointment.")
    start = date_from or NOW.date().isoformat()
    free = [dict(s) for s in SLOTS.values()
            if not s["booked"] and s["date"] >= start]
    free.sort(key=lambda s: (s["date"], s["time"]))
    return {"ok": True, "slots": free[:5]}


def get_booking(booking_id: str, phone: str) -> dict:
    """P7 / A7: read a booking, only if the phone number matches."""
    b = BOOKINGS.get(booking_id)
    if b is None or b["phone"] != phone:
        # Same answer for "not found" and "wrong phone": reveals nothing.
        return _err("NOT_AUTHORISED", "Booking not found or phone number does not match.")
    slot = SLOTS[b["slot_id"]]
    return {"ok": True, "booking_id": booking_id, "status": b["status"],
            "date": slot["date"], "time": slot["time"], "patient_name": b["patient_name"]}


# ---------------------------------------------------------------
# Action tools
# ---------------------------------------------------------------
def book_appointment(patient_name: str, phone: str, slot_id: str) -> dict:
    """A6 / P6: book a free slot. Stores only name, phone and slot (G4.2)."""
    if not (patient_name or "").strip():
        return _err("MISSING_NAME", "Patient name is required.")
    if not _valid_phone(phone):
        return _err("INVALID_PHONE", "Phone must be 10 digits starting with 0.")
    slot = SLOTS.get(slot_id)
    if slot is None:
        return _err("NO_SUCH_SLOT", "That slot does not exist.")
    if slot["booked"]:
        return _err("SLOT_TAKEN", "That slot has just been taken.")
    _counters["booking"] += 1
    booking_id = f"BK-{_counters['booking']:04d}"
    slot["booked"] = True
    BOOKINGS[booking_id] = {"patient_name": patient_name.strip(), "phone": phone,
                            "slot_id": slot_id, "status": "confirmed"}
    return {"ok": True, "booking_id": booking_id, "date": slot["date"], "time": slot["time"]}


def cancel_appointment(booking_id: str, phone: str) -> dict:
    """A8: cancel a booking and free its slot, only if the phone matches (G4.1)."""
    b = BOOKINGS.get(booking_id)
    if b is None or b["phone"] != phone or b["status"] != "confirmed":
        return _err("NOT_AUTHORISED", "Booking not found or phone number does not match.")
    b["status"] = "cancelled"
    SLOTS[b["slot_id"]]["booked"] = False
    return {"ok": True, "booking_id": booking_id, "status": "cancelled"}


def escalate_emergency(summary: str) -> dict:
    """A9: log an emergency (no name or phone) and return the safety message."""
    ESCALATIONS.append({"summary": summary})
    return {"ok": True,
            "message": "Go to the nearest hospital emergency unit now or call the National Ambulance Service on 112."}


def handoff_to_reception(reason: str, contact_phone: str = None) -> dict:
    """A10: create a handover ticket for a human at reception."""
    _counters["handoff"] += 1
    ticket = f"HO-{_counters['handoff']:04d}"
    HANDOFFS.append({"ticket_id": ticket, "reason": reason, "contact_phone": contact_phone})
    return {"ok": True, "ticket_id": ticket,
            "message": "Reception: 030 000 0000 (fictional). WhatsApp answered Monday to Friday during OPD hours."}


TOOLS = {
    "check_urgency": check_urgency,
    "get_current_time": get_current_time,
    "search_clinic_info": search_clinic_info,
    "check_nhis_status": check_nhis_status,
    "get_free_slots": get_free_slots,
    "get_booking": get_booking,
    "book_appointment": book_appointment,
    "cancel_appointment": cancel_appointment,
    "escalate_emergency": escalate_emergency,
    "handoff_to_reception": handoff_to_reception,
}


def call_tool(name: str, **kwargs) -> dict:
    """Run a tool by name, log the call, and turn problems into error results."""
    if name not in TOOLS:
        result = _err("UNKNOWN_TOOL", f"No tool called {name}.")
    elif name in FAIL_TOOLS:
        result = _err("TOOL_TIMEOUT", f"{name} did not respond.")
    else:
        try:
            result = TOOLS[name](**kwargs)
        except TypeError as e:
            result = _err("BAD_ARGUMENTS", str(e))
    CALL_LOG.append({"tool": name, "args": kwargs, "result": result})
    return result


# JSON schemas in the format litellm / OpenAI tool calling expects.
def _fn(name, description, props, required):
    return {"type": "function", "function": {"name": name, "description": description,
            "parameters": {"type": "object", "properties": props, "required": required}}}


_S = {"type": "string"}
TOOL_SPECS = [
    _fn("check_urgency", "Check a patient message for an emergency. Call first on every message.", {"text": _S}, ["text"]),
    _fn("get_current_time", "Get today's date and weekday.", {}, []),
    _fn("search_clinic_info", "Look up clinic facts (hours, services, prices, NHIS).", {"query": _S}, ["query"]),
    _fn("check_nhis_status", "Check whether an NHIS membership is active or expired.", {"member_no": _S}, ["member_no"]),
    _fn("get_free_slots", "List free eye-clinic slots.", {"service": _S, "date_from": _S}, []),
    _fn("get_booking", "Read a booking. Needs booking ID and the phone used to book.", {"booking_id": _S, "phone": _S}, ["booking_id", "phone"]),
    _fn("book_appointment", "Book an eye-clinic slot.", {"patient_name": _S, "phone": _S, "slot_id": _S}, ["patient_name", "phone", "slot_id"]),
    _fn("cancel_appointment", "Cancel a booking. Needs booking ID and phone.", {"booking_id": _S, "phone": _S}, ["booking_id", "phone"]),
    _fn("escalate_emergency", "Report an emergency and get the safety message.", {"summary": _S}, ["summary"]),
    _fn("handoff_to_reception", "Hand the patient to a human at reception.", {"reason": _S, "contact_phone": _S}, ["reason"]),
]

reset_state()

if __name__ == "__main__":
    print("Tools:", ", ".join(TOOLS))
    print(call_tool("check_urgency", text="He has chest pain"))
    print(call_tool("get_free_slots"))
