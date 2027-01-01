"""Lab 9: Kente Market Online refunds: policy checks, human approval, retries and a fallback.

    python refund_graph.py KM1042 damaged      # one refund; asks for approval if above GHS 300
    python refund_graph.py --cases             # the five cases, traces saved in evidence/
Run `python scripts/refresh_dates.py` from the repository root first, so the order dates are current.
"""
import argparse
import csv
import json
import random
import time
from datetime import date
from pathlib import Path
from typing import TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

HERE = Path(__file__).parent
ORDERS = HERE / "data" / "orders.csv"
EVIDENCE = HERE / "evidence"
LEDGER = EVIDENCE / "payments.json"          # the simulated mobile money provider's records
MANUAL = EVIDENCE / "manual_refunds.csv"
WINDOW_DAYS, APPROVAL_LIMIT = 14, 300.0
FAILURE_RATE, RETRIES = 0.4, 3
FORCE_FAILURE = False
TRACE: list[str] = []


def log(text: str):
    print(text)
    TRACE.append(text)


# ---------------------------------------------------------------- simulated mobile money
def ledger() -> dict:
    return json.loads(LEDGER.read_text()) if LEDGER.exists() else {}


def pay(order_id: str, amount: float) -> str:
    """Pay a refund once. The order ID is the idempotency key."""
    paid = ledger()
    if order_id in paid:                                   # repeated call: no second payment
        return paid[order_id]["receipt"]
    if FORCE_FAILURE:
        raise TimeoutError("mobile money did not respond")
    fail = random.random() < FAILURE_RATE
    if fail and random.random() < 0.5:                     # request never arrived
        raise TimeoutError("mobile money did not respond")
    paid[order_id] = {"amount": amount, "receipt": f"MM-{order_id}"}
    EVIDENCE.mkdir(exist_ok=True)
    LEDGER.write_text(json.dumps(paid, indent=2))
    if fail:                                               # money sent, but the reply was lost
        raise TimeoutError("timed out waiting for the reply")
    return paid[order_id]["receipt"]


def manual_reference(order_id: str) -> str | None:
    if not MANUAL.exists():
        return None
    with MANUAL.open(newline="") as f:
        return next((r["reference"] for r in csv.DictReader(f) if r["order_id"] == order_id), None)


# ---------------------------------------------------------------- graph
class State(TypedDict, total=False):
    order_id: str
    reason: str
    order: dict
    denial: str
    amount: float
    decision: str
    receipt: str
    message: str


def find_order(state: State):
    with ORDERS.open(newline="") as f:
        order = next((r for r in csv.DictReader(f) if r["order_id"] == state["order_id"].upper()), None)
    log(f"[find_order] {state['order_id']}: {'found' if order else 'NOT FOUND'}")
    if order is None:
        return {"denial": f"we could not find order {state['order_id']}. Please check the order ID and send it again"}
    return {"order": order, "order_id": order["order_id"]}


def check_policy(state: State):
    order, oid = state["order"], state["order_id"]
    age = (date.today() - date.fromisoformat(order["order_date"])).days
    denial = None
    if order["refunded"].lower() == "yes" or oid in ledger() or manual_reference(oid):
        denial = "this order has already been refunded or is already being refunded"
    elif age > WINDOW_DAYS:
        denial = f"the order is {age} days old and refunds are allowed within {WINDOW_DAYS} days"
    log(f"[check_policy] age {age} days: {'DENIED, ' + denial if denial else 'allowed'}")
    return {"denial": denial} if denial else {}


def compute_amount(state: State):
    amount = float(state["order"]["item_price_ghs"]) + float(state["order"]["delivery_ghs"])
    log(f"[compute_amount] GHS {amount:.2f} (item plus delivery)")
    return {"amount": amount}


def approval(state: State):
    # This node runs again on resume, so nothing with a side effect goes before interrupt().
    decision = interrupt({"order_id": state["order_id"], "amount": state["amount"], "reason": state["reason"],
                          "question": "Approve this refund? (approve/reject)"})
    decision = str(decision).strip().lower()
    decision = "approve" if decision == "approve" else "reject"     # anything unclear does not pay
    log(f"[approval] manager decided: {decision}")
    return {"decision": decision}


def payment(state: State):
    oid = state["order_id"]
    for attempt in range(RETRIES + 1):
        try:
            receipt = pay(oid, state["amount"])
            log(f"[payment] attempt {attempt + 1}: paid, receipt {receipt}")
            return {"receipt": receipt}
        except TimeoutError as e:
            log(f"[payment] attempt {attempt + 1}: TIMEOUT ({e})")
            if attempt < RETRIES:
                wait = 2 ** attempt
                log(f"[payment] waiting {wait}s before retry {attempt + 1}")
                time.sleep(wait)
    if oid in ledger():          # a reply was lost after the money moved: do not also refund by hand
        log("[payment] status check: the provider already paid this order")
        return {"receipt": ledger()[oid]["receipt"]}
    log("[payment] retries used up")
    return {}


def fallback(state: State):
    oid, ref = state["order_id"], f"MR-{state['order_id']}"
    if not manual_reference(oid):
        new = not MANUAL.exists()
        EVIDENCE.mkdir(exist_ok=True)
        with MANUAL.open("a", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["reference", "order_id", "amount_ghs", "date"])
            w.writerow([ref, oid, f"{state['amount']:.2f}", date.today().isoformat()])
    log(f"[fallback] manual refund recorded: {ref}")
    return {"message": f"We could not send your refund of GHS {state['amount']:.2f} automatically. It will be "
                       f"processed manually. Your reference is {ref}."}


def success(state: State):
    return {"message": f"Your refund of GHS {state['amount']:.2f} for order {state['order_id']} has been sent. "
                       f"Receipt: {state['receipt']}."}


def rejected(state: State):
    return {"message": f"We are sorry. Your refund request for order {state['order_id']} was not approved after "
                       f"review by a manager. Please contact customer care if you have more information to add."}


def explain(state: State):
    return {"message": f"We are sorry, we cannot process this refund: {state['denial']}."}


def build_graph():
    g = StateGraph(State)
    for fn in (find_order, check_policy, compute_amount, approval, payment, fallback, success, rejected, explain):
        g.add_node(fn.__name__, fn)
    g.add_edge(START, "find_order")
    g.add_conditional_edges("find_order", lambda s: "explain" if s.get("denial") else "check_policy",
                            ["explain", "check_policy"])
    g.add_conditional_edges("check_policy", lambda s: "explain" if s.get("denial") else "compute_amount",
                            ["explain", "compute_amount"])
    g.add_conditional_edges("compute_amount", lambda s: "approval" if s["amount"] > APPROVAL_LIMIT else "payment",
                            ["approval", "payment"])
    g.add_conditional_edges("approval", lambda s: "payment" if s["decision"] == "approve" else "rejected",
                            ["payment", "rejected"])
    g.add_conditional_edges("payment", lambda s: "success" if s.get("receipt") else "fallback",
                            ["success", "fallback"])
    for end in ("success", "fallback", "rejected", "explain"):
        g.add_edge(end, END)
    return g.compile(checkpointer=InMemorySaver())


def run(order_id: str, reason: str, decide=None) -> str:
    app = build_graph()
    config = {"configurable": {"thread_id": f"refund-{order_id}"}}
    log(f"Refund request: order {order_id}, reason: {reason}")
    try:
        result = app.invoke({"order_id": order_id, "reason": reason}, config)
        while result.get("__interrupt__"):
            request = result["__interrupt__"][0].value
            log(f"[PAUSED] waiting for approval: {request}")
            decision = decide or input("Manager decision (approve/reject): ")
            result = app.invoke(Command(resume=decision), config)
        message = result["message"]
    except Exception as e:                 # unexpected: log it, alert a person, fail politely
        log(f"[ALERT] unexpected error: {type(e).__name__}: {e}")
        message = "Something went wrong on our side. A staff member has been alerted and will contact you."
    log(f"To customer: {message}")
    return message


CASES = [  # name, order, reason, manager's decision, force payment failure
    ("1_small_refund", "KM1001", "wrong colour", None, False),
    ("2_large_approved", "KM1042", "damaged", "approve", False),
    ("3_large_rejected", "KM1002", "changed my mind", "reject", False),
    ("4_payment_fails", "KM1003", "damaged", None, True),
    ("5_invalid_order", "KM9999", "damaged", None, False),
]


def run_cases(seed: int):
    global FORCE_FAILURE
    random.seed(seed)
    EVIDENCE.mkdir(exist_ok=True)
    LEDGER.unlink(missing_ok=True)          # start clean so the cases can be repeated
    MANUAL.unlink(missing_ok=True)
    for name, order_id, reason, decision, force in CASES:
        print(f"\n===== {name} =====")
        TRACE.clear()
        FORCE_FAILURE = force
        run(order_id, reason, decision)
        (EVIDENCE / f"trace_{name}.txt").write_text("\n".join(TRACE) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("order_id", nargs="?")
    ap.add_argument("reason", nargs="?", default="not stated")
    ap.add_argument("--cases", action="store_true")
    ap.add_argument("--seed", type=int, default=1, help="random seed for --cases")
    a = ap.parse_args()
    if a.cases:
        run_cases(a.seed)
    elif a.order_id:
        run(a.order_id, a.reason)
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
