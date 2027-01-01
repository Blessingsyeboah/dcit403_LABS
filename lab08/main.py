"""Lab 8, Step 3: run the chop bar agents.

    python main.py             # real run (the model estimates preparation time)
    python main.py --offline   # no model
    python log_to_mermaid.py evidence/messages.jsonl --conversation order-001 > evidence/generated_sequence.md
"""
import argparse
from pathlib import Path

from agents import DispatchAgent, KitchenAgent, OrderAgent
from bus import Message, MessageBus

EVIDENCE = Path(__file__).parent / "evidence"


def scenario(bus, cid, item, qty, riders_free):
    bus.agents["DispatchAgent"].riders = {"Kojo": riders_free, "Yaw": riders_free, "Abena": riders_free}
    bus.send(Message("Customer", "OrderAgent", "request", f"Order {qty} x {item}", cid, {"item": item, "qty": qty}))
    bus.run()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args()
    log = EVIDENCE / ("messages_offline.jsonl" if args.offline else "messages.jsonl")
    log.unlink(missing_ok=True)
    bus = MessageBus(log)
    for agent in (OrderAgent({"jollof rice": 10, "waakye": 6, "banku and tilapia": 0}),
                  KitchenAgent(args.offline), DispatchAgent({})):
        bus.register(agent)
    scenario(bus, "order-001", "jollof rice", 2, True)          # success
    scenario(bus, "order-002", "banku and tilapia", 1, True)    # item unavailable
    scenario(bus, "order-003", "waakye", 1, False)              # no rider free
    print(f"Log written to {log}")


if __name__ == "__main__":
    main()
