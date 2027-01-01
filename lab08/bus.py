"""A simple in-memory message bus that logs every message."""
import json
from collections import deque
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class Message:
    sender: str
    receiver: str
    performative: str   # request, inform, propose, accept, refuse, failure
    content: str
    conversation_id: str
    data: dict | None = None


class MessageBus:
    def __init__(self, log_path: Path):
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.queue: deque[Message] = deque()
        self.agents = {}

    def register(self, agent):
        self.agents[agent.name] = agent
        agent.bus = self

    def send(self, msg: Message):
        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(asdict(msg), ensure_ascii=False) + "\n")
        self.queue.append(msg)

    def run(self, max_messages: int = 100):
        """Deliver messages in order. Receivers without a class are external actors."""
        for _ in range(max_messages):
            if not self.queue:
                return
            msg = self.queue.popleft()
            if msg.receiver in self.agents:
                self.agents[msg.receiver].handle(msg)
        raise RuntimeError("message limit reached: possible loop")
