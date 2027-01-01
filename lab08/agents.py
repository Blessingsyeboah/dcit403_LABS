"""The three agent types from design.md. Each has a handle(message) method."""
import json
import os
import re

from dotenv import load_dotenv

from bus import Message

load_dotenv()
MENU = {"jollof rice": 35, "waakye": 30, "banku and tilapia": 60, "fufu and light soup": 45}


class Agent:
    name = "agent"
    bus = None

    def send(self, to, performative, content, cid, **data):
        self.bus.send(Message(self.name, to, performative, content, cid, data or None))


class OrderAgent(Agent):
    """Takes orders, checks menu and stock, keeps the customer informed, handles complaints."""
    name = "OrderAgent"

    def __init__(self, stock: dict):
        self.stock = stock          # item -> portions left
        self.orders = {}            # conversation_id -> order record

    def handle(self, m: Message):
        cid, data = m.conversation_id, m.data or {}
        if m.sender == "Customer" and data.get("complaint"):
            self.send("Customer", "inform", "Complaint recorded. A staff member will follow up.", cid)
        elif m.sender == "Customer" and m.performative == "request":
            item, qty = data["item"], data["qty"]
            if item not in MENU or self.stock.get(item, 0) < qty:
                others = [i for i in MENU if self.stock.get(i, 0) >= qty and i != item]
                self.send("Customer", "refuse", f"{item} is not available", cid)
                if others:
                    self.send("Customer", "propose", f"Would you like {others[0]} instead?", cid, item=others[0], qty=qty)
                return
            self.stock[item] -= qty                      # reserve
            self.orders[cid] = {"item": item, "qty": qty, "status": "accepted"}
            self.send("Customer", "accept", f"Order accepted, total GHS {MENU[item] * qty}", cid)
            self.send("KitchenAgent", "request", f"Prepare {qty} x {item}", cid, item=item, qty=qty)
        elif m.sender == "KitchenAgent" and m.performative == "inform":
            self.orders[cid]["status"] = "preparing"
            self.send("Customer", "inform", f"Your food will be ready in about {data['minutes']} minutes", cid)
            self.send("DispatchAgent", "request", "Assign a rider", cid, ready_in=data["minutes"])
        elif m.sender == "DispatchAgent" and m.performative == "inform":
            self.orders[cid]["status"] = "rider assigned"
            self.send("Customer", "inform", f"{data['rider']} will deliver your order", cid)
        elif m.sender == "DispatchAgent" and m.performative == "failure":
            self.orders[cid]["status"] = "waiting for rider"
            self.send("Customer", "inform", "No rider is free yet. You may wait or cancel.", cid)


class KitchenAgent(Agent):
    """Estimates preparation time (the model decides) and tells kitchen staff what to cook."""
    name = "KitchenAgent"

    def __init__(self, offline: bool = False):
        self.offline = offline
        self.queue_length = 0

    def estimate_minutes(self, item: str, qty: int) -> int:
        fallback = 10 + 3 * qty + 2 * self.queue_length
        if self.offline:
            return fallback
        try:
            from litellm import completion
            r = completion(drop_params=True, model=os.environ["LLM_MODEL"], temperature=0, num_retries=3, messages=[{
                "role": "user",
                "content": f"A chop bar has {self.queue_length} orders waiting. Estimate the minutes to prepare "
                           f'{qty} x {item}. Reply only with JSON: {{"minutes": <integer>}}'}])
            found = re.search(r"\{.*\}", r.choices[0].message.content or "", re.DOTALL)
            minutes = int(json.loads(found.group(0))["minutes"])
            return minutes if 1 <= minutes <= 120 else fallback
        except Exception as e:
            print(f"  (model estimate failed, using rule: {type(e).__name__})")
            return fallback

    def handle(self, m: Message):
        if m.performative != "request":
            return
        item, qty = m.data["item"], m.data["qty"]
        minutes = self.estimate_minutes(item, qty)
        self.queue_length += 1
        self.send("KitchenStaff", "request", f"Cook {qty} x {item}", m.conversation_id)
        self.send("OrderAgent", "inform", f"Ready in {minutes} minutes", m.conversation_id, minutes=minutes)


class DispatchAgent(Agent):
    """Assigns a rider, trying up to three, and tracks delivery."""
    name = "DispatchAgent"

    def __init__(self, riders: dict):
        self.riders = riders        # rider name -> free?

    def handle(self, m: Message):
        if m.performative != "request":
            return
        cid = m.conversation_id
        for rider, free in list(self.riders.items())[:3]:
            self.send("Rider", "request", f"{rider}, can you deliver?", cid)
            if free:                 # the rider's answer is simulated from the riders table
                self.riders[rider] = False
                self.send_from_rider("accept", f"{rider} accepts", cid)
                self.send("OrderAgent", "inform", f"{rider} assigned", cid, rider=rider)
                return
            self.send_from_rider("refuse", f"{rider} is busy", cid)
        self.send("OrderAgent", "failure", "No rider free after 3 tries", cid)

    def send_from_rider(self, performative, content, cid):
        self.bus.send(Message("Rider", self.name, performative, content, cid))
