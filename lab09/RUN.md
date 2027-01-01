# Lab 9: how to run
From the repository root first: `python scripts/refresh_dates.py` (the old order dates are all past 14 days).
This also resets the Lab 3 stock file, so commit Lab 3 first.

Then from inside `lab09/`:

    python refund_graph.py --cases        # five traces and manual_refunds.csv
    python refund_graph.py KM1042 damaged # type approve or reject yourself
    python refund_graph.py KM1004 late    # out-of-window order (Step 1 checkpoint)

The second command records a payment in evidence/payments.json, so running it again for the same order is refused.

Choices to be able to explain:
- Refund amount = item price plus delivery (the manual does not say; change if your class decided otherwise).
- "Retry up to three times" is read as one first try plus three retries, waiting 1, 2 and 4 seconds.
- Some timeouts happen after the money moved; the idempotency key and a status check stop a double refund.
- Only the word "approve" pays.
