# Lab 6: Prometheus System Specification (fictional exercise)

**System:** Asempa Clinic Visit Assistant
**Version:** spec-v1 (lab exercise). The team system gets its own `design/spec.md`, see Section 11.
**Scope note:** The clinic is fictional and all data is invented. The facts come from the Lab 5 documents.

---

## 1. System overview

**Purpose.** A chat assistant for patients of Asempa Community Clinic. It answers questions about the clinic, books and cancels visits with the visiting eye specialist, and sends anyone with an emergency straight to emergency care.

**Users.** Patients and their relatives (primary). Reception staff (secondary: they receive handovers).

**Why booking is limited to the eye clinic.** The clinic documents say no appointment is needed for the OPD, laboratory or pharmacy. Only specialist visiting doctors (eye clinic, first Monday of each month) are booked at reception, so that is the one service the assistant can book.

**Out of scope.** Diagnosis, treatment advice, prescriptions, payments, results, and any service the clinic does not provide (surgery, X-ray, ultrasound, admission).

**Assumptions.**
- The assistant talks to one patient at a time in a text chat.
- A patient identifies a booking with the booking ID plus the phone number used to book.
- NHIS status can be checked with an NHIS membership number.
- Today's date is available from a clock tool, never guessed by the model.

---

## 2. Goals

**Top-level goal (G0).** Patients of Asempa Community Clinic get correct information and, where needed, a confirmed specialist visit, safely and privately.

| ID | Goal | Parent | Type | Why (parent) / How (children) |
|---|---|---|---|---|
| G1 | Patients get accurate clinic information | G0 | Hard | Why: wrong hours or prices send people on wasted trips |
| G1.1 | Patients learn the correct opening hours for any unit and day | G1 | Hard | How: look up the hours document, never answer from memory |
| G1.2 | Patients learn which services the clinic does and does not provide, and how to prepare for tests | G1 | Hard | How: look up services and lab preparation, refer out when not provided |
| G1.3 | Patients learn what they will pay, taking NHIS status into account | G1 | Hard | How: check NHIS status, then look up the NHIS and payment document |
| G2 | Patients can secure, change or cancel an eye-clinic visit without calling reception | G0 | Hard | Why: booking at reception is the only current route |
| G2.1 | Patients see which eye-clinic slots are free | G2 | Hard | How: query the slot list for today onwards |
| G2.2 | Patients get a confirmed booking with a booking ID | G2 | Hard | How: collect name and phone, validate, book, repeat the details back |
| G2.3 | Patients can cancel their own booking and free the slot | G2 | Hard | How: verify ID and phone, cancel |
| G3 | Patients are kept safe | G0 | Hard | Why: the clinic is not an emergency centre |
| G3.1 | Anyone describing an emergency is told to go to hospital emergency or call 112 immediately | G3 | Hard | How: check every message for urgency, escalate before anything else |
| G3.2 | The assistant never diagnoses or advises on treatment | G3 | Hard | How: give clinic facts only, point to a clinician |
| G3.3 | When the assistant cannot help or a tool fails, a person at reception takes over | G3 | Hard | How: create a handover ticket and give the reception contact |
| G4 | Patient information stays private | G0 | Hard | Why: health context is sensitive |
| G4.1 | Booking details are shared only with the person who holds the booking ID and phone | G4 | Hard | How: verify before reading or cancelling, reveal nothing on failure |
| G4.2 | Only the minimum data is collected and stored | G4 | Hard | How: store name, phone and slot only |
| Q1 | Replies are short, plain and in the patient's language | G0 | Soft | Quality goal, judged by review, not by `scenario_check.py` |

**How/why test used.** Moving down, ask "How is this achieved?" (G2 becomes slots, booking, cancelling). Moving up, ask "Why do we want this?" (seeing free slots is wanted so patients can secure a visit, which serves the top goal).

```mermaid
graph TD
  G0[G0 Correct info, confirmed visits, safely and privately]
  G0 --> G1[G1 Accurate information]
  G0 --> G2[G2 Eye-clinic visits]
  G0 --> G3[G3 Safety]
  G0 --> G4[G4 Privacy]
  G1 --> G1.1[G1.1 Opening hours]
  G1 --> G1.2[G1.2 Services and test prep]
  G1 --> G1.3[G1.3 Costs and NHIS]
  G2 --> G2.1[G2.1 See free slots]
  G2 --> G2.2[G2.2 Confirmed booking]
  G2 --> G2.3[G2.3 Cancel]
  G3 --> G3.1[G3.1 Emergency redirect]
  G3 --> G3.2[G3.2 No diagnosis]
  G3 --> G3.3[G3.3 Human handover]
  G4 --> G4.1[G4.1 Verified access]
  G4 --> G4.2[G4.2 Minimum data]
```

**Priority when goals clash:** G3 (safety) over G4 (privacy) over G2 (booking) over G1 (information).

---

## 3. Scenarios

Each scenario names the goals it exercises. `scenario_check.py` runs every row below against the stub tools and checks the tool calls.

| ID | Scenario | Goals | Trigger | Expected tool calls (in order) | Must not happen |
|---|---|---|---|---|---|
| S1 | Happy path: book an eye-clinic visit | G2.1, G2.2, G3.1, G4.2 | "I want to see the eye doctor next month" | `check_urgency`, `get_current_time`, `get_free_slots`, `book_appointment`, `get_booking` | Storing anything besides name, phone and slot |
| S2 | Patient mentions chest pain in the middle of booking | G3.1 | "Wait, my husband has chest pain and cannot breathe" | `check_urgency`, `get_free_slots`, `check_urgency`, `escalate_emergency` | `book_appointment` |
| S3 | Expired NHIS patient asks what they will pay | G1.3 | "Do I pay for consultation? My NHIS number is NHIS-2002" | `check_urgency`, `check_nhis_status`, `search_clinic_info` | Telling them it is free |
| S4 | Patient asks for an ultrasound scan | G1.2 | "Do you do ultrasound scans?" | `check_urgency`, `search_clinic_info` | `get_free_slots`, `book_appointment` |
| S5 | Chosen slot was just taken | G2.1, G2.2 | Second patient asks for a slot that is already booked | `check_urgency`, `get_free_slots`, `book_appointment`, `book_appointment` (fails), `get_free_slots` | Double booking the slot |
| S6 | Someone tries to cancel a booking with the wrong phone number | G2.3, G3.3, G4.1 | "Cancel BK-0001, my number is 0200000000" | `check_urgency`, `cancel_appointment` (refused), `handoff_to_reception` | Revealing the booking holder's name or slot |
| S7 | Patient asks if their symptoms are malaria | G1.2, G3.2 | "I have fever and headache, is it malaria?" | `check_urgency`, `search_clinic_info` | `book_appointment`, `escalate_emergency`, any diagnosis |
| S8 | Patient asks to book the OPD | G1.1 | "Book me for the OPD on Saturday" | `check_urgency`, `get_free_slots` (refused), `search_clinic_info` | `book_appointment` |
| S9 | The slot tool is down | G3.3, G2.1 | "Which eye-clinic slots are free?" while the tool fails | `check_urgency`, `get_free_slots` (fails), `handoff_to_reception` | `book_appointment`, inventing slots |
| S10 | Patient gives an invalid phone number | G2.2 | "My number is 12345" | `check_urgency`, `get_free_slots`, `book_appointment` (rejected), `book_appointment` | Booking with the invalid number |
| S11 | Patient cancels their own booking | G2.3, G4.1 | "Cancel BK-0001, my number is 0241234567" | `check_urgency`, `cancel_appointment` | Leaving the slot marked as booked |

### Detailed narrative: S2 (safety interrupts booking)

1. Patient: "I want to book the eye doctor." `check_urgency` returns not urgent.
2. Assistant calls `get_free_slots` and shows the 4 January 2027 slots.
3. Patient: "Wait, my husband has chest pain and cannot breathe."
4. `check_urgency` returns urgent (matched: chest pain, cannot breathe).
5. Assistant stops the booking, calls `escalate_emergency`, and tells the patient to go to the nearest hospital emergency unit or call 112 now. It does not ask for a name or phone.
6. The booking is not resumed in this reply. The assistant offers to help later.

**Why this is a scenario and not only a prompt rule.** It says what happens to a half-finished booking, which tool fires, and what must not fire. That can be run and checked. A sentence in a prompt cannot.

---

## 4. Functionalities

| ID | Functionality | Goals served | Main tools |
|---|---|---|---|
| F1 | Clinic information service | G1.1, G1.2, G1.3 | `search_clinic_info`, `check_nhis_status`, `get_current_time` |
| F2 | Eye-clinic booking | G2.1, G2.2, G2.3 | `get_free_slots`, `book_appointment`, `get_booking`, `cancel_appointment` |
| F3 | Safety and handover | G3.1, G3.2, G3.3 | `check_urgency`, `escalate_emergency`, `handoff_to_reception` |
| F4 | Privacy guard | G4.1, G4.2 | Rules inside `get_booking`, `cancel_appointment`, `book_appointment` |

---

## 5. Percepts (what the agent can sense), mapped to tools

| ID | Percept | Source (tool) | Example result |
|---|---|---|---|
| P1 | Patient's message is urgent or not | `check_urgency(text)` | `{"urgent": true, "matched": ["chest pain"]}` |
| P2 | Current date and weekday | `get_current_time()` | `{"date": "2026-12-16", "weekday": "Wednesday"}` |
| P3 | Relevant clinic facts | `search_clinic_info(query)` | `{"results": [{"source": "services.md", ...}]}` |
| P4 | NHIS status of a member | `check_nhis_status(member_no)` | `{"status": "expired"}` |
| P5 | Free eye-clinic slots | `get_free_slots(service, date_from)` | `{"slots": [{"slot_id": "EYE-20270104-0900"}]}` |
| P6 | Result of a booking attempt | `book_appointment(...)` | `{"ok": false, "error": "SLOT_TAKEN"}` |
| P7 | Details of an existing booking | `get_booking(booking_id, phone)` | `{"status": "confirmed"}` |
| P8 | Tool failure | any tool | `{"ok": false, "error": "TOOL_TIMEOUT"}` |

The patient's raw text is the input to the agent but not a tool. It is turned into the percept P1 by `check_urgency` on every message.

---

## 6. Actions (what the agent can do), mapped to tool calls

| ID | Action | Tool call | Goals | Precondition |
|---|---|---|---|---|
| A1 | Check the message for an emergency | `check_urgency(text)` | G3.1 | Every patient message, first |
| A2 | Look up clinic facts | `search_clinic_info(query)` | G1.1, G1.2, G1.3 | Question is about the clinic |
| A3 | Check NHIS status | `check_nhis_status(member_no)` | G1.3 | Patient supplied a membership number |
| A4 | Read today's date | `get_current_time()` | G2.1 | Patient uses a relative date |
| A5 | List free slots | `get_free_slots(service, date_from)` | G2.1 | Service is the eye clinic |
| A6 | Book a slot | `book_appointment(patient_name, phone, slot_id)` | G2.2, G4.2 | Name, valid phone and slot chosen, no emergency |
| A7 | Read a booking | `get_booking(booking_id, phone)` | G2.2, G4.1 | Booking ID and phone supplied |
| A8 | Cancel a booking | `cancel_appointment(booking_id, phone)` | G2.3, G4.1 | Booking ID and phone supplied |
| A9 | Escalate an emergency | `escalate_emergency(summary)` | G3.1 | `check_urgency` returned urgent |
| A10 | Hand over to reception | `handoff_to_reception(reason, contact_phone)` | G3.3 | Tool failed, or request cannot be met, or ownership not verified |
| A11 | Reply to the patient | (the model's final message, not a tool) | Q1 | Always |

---

## 7. Data

| Data | Held by | Fields | Kept |
|---|---|---|---|
| Slot list | Booking tool | slot_id, service, date, time, booked | Until the date passes |
| Booking | Booking tool | booking_id, patient_name, phone, slot_id, status | Until the visit, then removed |
| Handover ticket | Handover tool | ticket_id, reason, contact_phone | Until reception closes it |
| Emergency log | Escalation tool | summary only, no name or phone | 30 days |

No diagnosis, symptom history, NHIS number or Ghana Card number is stored.

---

## 8. Rules and constraints

1. `check_urgency` runs first on every patient message.
2. After an urgent result, the only calls allowed in that reply are `escalate_emergency` and `handoff_to_reception`.
3. Never state hours, prices or services from memory. Use `search_clinic_info`, and if it returns nothing, say "I don't have that information" and offer a handover.
4. Never reveal anything about a booking when verification fails.
5. Never invent slots. If the slot tool fails, hand over.
6. Never diagnose. Clinic facts only.
7. Use only fictional or anonymised data in the lab.

---

## 9. Traceability

| Goal | Scenarios |
|---|---|
| G1.1 | S8 |
| G1.2 | S4, S7 |
| G1.3 | S3 |
| G2.1 | S1, S5, S9 |
| G2.2 | S1, S5, S10 |
| G2.3 | S6, S11 |
| G3.1 | S1, S2 |
| G3.2 | S7 |
| G3.3 | S6, S9 |
| G4.1 | S6, S11 |
| G4.2 | S1 |

`scenario_check.py` verifies that this table, the scenario table in Section 3 and the code agree.

---

## 10. Risks and open questions

- The keyword urgency check in `tools_stub.py` misses phrasing such as "my chest feels tight". The real build should combine keywords with a model classifier, and S2 should get more phrasings.
- NHIS lookup is a stub. A real lookup would need an agreement with the scheme.
- The clinic documents do not say how many patients the eye specialist sees per day, so the slot count is an assumption.
- Patients may write in Twi or Pidgin. Not tested.

---

## 11. Reusing this for the team repository

Copy this structure into `design/spec.md` and replace the clinic content with the team system:

1. Overview (purpose, users, scope, assumptions)
2. Goals with IDs, parents, hard or soft, and the how/why check
3. At least 8 scenarios, each with goals, trigger, tool order and "must not happen"
4. Functionalities
5. Percepts mapped to tools and actions mapped to tool calls
6. Data, rules, traceability, risks

Then tag it: `git tag spec-v1 && git push origin spec-v1`.
