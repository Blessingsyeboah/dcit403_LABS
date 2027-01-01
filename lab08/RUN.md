# Lab 8: how to run
From inside `lab08/`:

    python main.py
    python log_to_mermaid.py evidence/messages.jsonl --conversation order-001 > evidence/generated_sequence.md

Conversations: order-001 success, order-002 item unavailable, order-003 no free rider.

The included `generated_sequence.md` came from `python main.py --offline` (no model). Run the two commands above and submit your own. With the model, only the estimated minutes should change; re-read section 6 of `design.md` against your diagram.
