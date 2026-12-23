# Asha: Airtel internet support voice agent

**One line:** an inbound voice agent that finds why a caller's internet is down, using live account data, and gives one clear next step, in English or Hindi.

Agent ID: `88f40ffe-9131-4ee5-aa09-e3e85fdb3c47` (built on Bolna) · Repo: https://github.com/mahekgupta-afk/asha-airtel-internet-support

## The problem
A caller with no internet can only use the phone. Most such calls ask the same few things: is it an outage, is my data finished, is it my line. Each needs a lookup, so callers wait for a human to do three checks.

## What Asha does
1. Asks for the 10-digit mobile number, reads it back, then asks the last 4 digits of the account number, and verifies.
2. Data used up: says so and the plan date, then offers a human.
3. Otherwise checks the pincode for an outage and gives the cause and fix time.
4. No outage: runs a line test and reads the self-fix step.
5. Still broken: summarises, asks "Shall I raise it?", and raises a ticket only after a clear yes. Reads the ticket ID one character at a time.
6. Hands over to a human when asked, when verification fails twice, or when a tool fails twice.

Four tools (calls to the Airtel sandbox API): `verify_account`, `check_outage`, `run_line_test`, `raise_ticket`. Prompt and tool JSON are in the repo.

## Proof (from `TEST_LOG.md`; text chat in Bolna, 23 Dec 2026)
| Result | Scenarios |
|---|---|
| Pass | Kiran (fault, ticket), Rohit (outage), Sneha (data used up), wrong last 4 twice, "no" to ticket, "+91" number |
| Partial | Unknown number (asked again once; final human offer not yet tested) |
| Fail | Asks for a human: Asha paraphrases the transfer line, so the call may not end |
| Not run | Slow tool, tool failure, off-topic request, repeat ticket ID |

Text chat does not test speech recognition, voice quality or interruptions.

## Latency and cost
- **Latency:** not measured yet. To be taken from Bolna Call History (median and worst) after a real voice call.
- **Platform rate:** $0.06 per minute, as shown in the Bolna dashboard (source). Voice and LLM extras and the full cost per call: not measured yet.

## Business case (every input below is an estimate, except the $0.06)
Example: 10,000 calls a month × 4 min × $0.06 = $2,400 Asha cost. If 40% are resolved with no human, that is 4,000 calls × $1.50 human cost = $6,000 avoided. Net about **$3,600 a month**. Call volume, call length, the 40% and the $1.50 are assumptions; replace them with Airtel data. Voice and LLM extras are not included, so this is an upper bound.

## Known limits
- Transfer line is sometimes paraphrased (open item, scenario 7).
- No Bolna Transfer Call tool: the hand-off is a spoken line and a hang-up rule.
- Tested against the sandbox API only, not production.
- Hindi was configured but not yet tested end to end.

## Pilot ask
One pincode cluster, no-internet calls only, English and Hindi. Measure call success, hand-off rate, latency and cost per call. Needs production API access, a real transfer number and Airtel's success targets.
