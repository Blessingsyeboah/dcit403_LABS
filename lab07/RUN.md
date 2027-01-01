# Lab 7: how to run
From inside `lab07/`, with `.env` set up:

    python orchestrator.py --demo      # real run: writes evidence/messages.jsonl

That gives a normal plan, then a refusal at GHS 7,000 followed by a request with the budget raised 10% to GHS 7,700.

`evidence/messages_offline.jsonl` was made with `--offline` (no model; the workers pick the cheapest valid option). It tests the code only. **Submit the log from your own real run.**

Design choices to be able to explain:
- Code filters venues and menus; the model only picks from the valid list. An invented choice is rejected.
- The model proposes the orchestrator's `next` step; code overrides it if it is not the only valid step.
- Venues that allow in-house catering only are excluded, because every caterer in the data is external.
- The venue search reserves enough money for the cheapest food.
- `refuse` leads to a relaxed budget (+10%, at most 3 times). `failure` ends the run.
