---
name: complaint-reply
description: Writes a short, polite, policy-safe reply to a NetLink Ghana customer complaint about billing, network or account issues. Use it after the complaint has been classified and whenever a customer-facing reply must be drafted or revised. Do not use it for sales enquiries, legal threats or anything that needs a human decision.
---

# NetLink Ghana: Complaint Reply

## Scope
Covers customer-facing replies to complaints about **billing**, **network** and **account** matters at NetLink Ghana (a fictional internet provider).
Does NOT cover: sales or new-plan enquiries, complaints about staff conduct, legal or regulator threats, safety issues, or anything the policy files do not cover. For those, do not draft a promise. Write a short hand-off note for a human agent instead (see Constraints).

## Inputs
- `complaint`: the customer's text, unchanged
- `category`: billing | network | account
- `sentiment`: calm | frustrated | angry
- `findings`: one line per distinct issue found in the complaint (may be empty)
- `feedback`: reviewer comments from a previous draft (only on a revision)

## Steps
1. Read `references/tone_guide.md`, then the policy file that matches the category:
   `references/billing_policy.md`, `references/network_policy.md` or `references/account_policy.md`.
2. List every separate request or problem in the complaint. A reply must answer each one.
3. For each issue, state what NetLink will do, using only what the policy file allows. If the policy does not cover it, say a team member will confirm. Never invent a rule.
4. Open with one sentence that shows you understood the problem. Apologise once, and only for a real inconvenience. Match warmth to `sentiment`: more calm and practical for angry customers, never defensive.
5. Give a clear next step with a timeframe taken from the policy file, and a reference line (see Output format).
6. If `feedback` is present, fix every point in it and change nothing else.
7. Re-read the draft against the Constraints before returning it.

## Output format
Plain text, no markdown, no bullet symbols, 90 to 150 words, English.

```
Dear <Customer>,

<one sentence showing you understood>
<what we will do, one short paragraph, one sentence per issue>
<next step and timeframe>

Kind regards,
NetLink Ghana Customer Care
Ref: NL-<CATEGORY>-<4 digits>
```
If the customer's name is unknown, use "Dear Customer".

## Constraints
- Never promise a refund, credit or compensation that the policy file does not allow. Say it "will be reviewed" instead.
- Never give a fixed repair time unless the policy file gives one.
- Never ask for a password, PIN, full Mobile Money number or card number. Account number only.
- Never blame the customer, and never mention internal systems, teams' names or other customers.
- Do not argue with the customer's feelings. Do not use jargon (for example "packet loss", "provisioning").
- Escalate (return `ESCALATE: <reason>`) when the complaint contains a legal or regulator threat, a safety concern, abuse of staff, or a request the policy does not cover.

## Examples
- `examples/billing_good.md`: a good billing reply and why it works
- `examples/network_good.md`: a good network reply (angry customer)
- `examples/account_bad.md`: a bad reply and the specific rules it breaks

## References
- `references/tone_guide.md`: always read first
- `references/billing_policy.md`: read when category is billing
- `references/network_policy.md`: read when category is network
- `references/account_policy.md`: read when category is account
