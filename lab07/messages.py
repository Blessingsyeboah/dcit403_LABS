"""Step 1: FIPA-ACL style messages and the JSON-lines log."""
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

PERFORMATIVES = ("request", "inform", "propose", "accept", "refuse", "failure")


@dataclass
class Message:
    sender: str
    receiver: str
    performative: str
    content: dict
    conversation_id: str

    def __post_init__(self):
        if self.performative not in PERFORMATIVES:
            raise ValueError(f"Unknown performative: {self.performative}")


LOG_PATH = Path(__file__).parent / "evidence" / "messages.jsonl"


def log_message(msg: Message, path: Path | None = None) -> Message:
    """Append one message as one JSON line."""
    path = Path(path or LOG_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {"timestamp": datetime.now(timezone.utc).isoformat(), **asdict(msg)}
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    return msg
