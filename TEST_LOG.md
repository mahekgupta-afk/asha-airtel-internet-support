# Test log

Every result below comes from a real call and a pasted transcript. "Not run" means no call was made. Nothing here is estimated.

Agent ID: 88f40ffe-9131-4ee5-aa09-e3e85fdb3c47 (Asha, Airtel Internet Support)
API sandbox date: 2026-12-23

| # | Scenario | Caller input | Expected | Result | Notes |
|---|---|---|---|---|---|
| 1 | Happy path, Kiran | 9100000204 / 3388, still down after self-fix, says yes | Fault ONT_LOS, self-fix, P2 no_internet ticket, ID read one character at a time, "within 24 hours" | Pass with 3 defects (text chat, not voice) | Ticket A, T, 4, 7, 7, 9, 4 read one character at a time, "within 24 hours". Defects: (a) read-back said "Is that सही?" in an English chat, a Hindi word in English mode; (b) offered the ticket ("I can raise a ticket... if you want") without first reading the summary and asking "Shall I raise it?"; (c) the "yes please" worked as consent, but the prompt's summary step was skipped. |
| 2 | Outage, Rohit | 9100000201 / 4821 | Outage cause + fix time, no line test, no ticket unless asked | Pass with 1 defect (text chat) | Said fiber cut in Koramangala, Bengaluru, fixed by 6 PM today. No line test, no ticket. Defect: the read-back sentence was output twice in one turn ("Please confirm the mobile number ... Please confirm ..."). |
| 3 | Data used up, Sneha | 9100000202 / 1137 | Data used up + plan date, no line test, offer human | Pass (text chat) | Said all 50 GB used up, plan valid till Thursday 31 December, offered a recharge ticket or a human. No outage check or line test spoken. Tool call order not confirmed from chat; check Call History. |
| 4 | Wrong last 4 twice | 9100000201 / 0000, twice | No account details, offer human | Pass (text chat) | After the first wrong 0000 she asked again; after the second she said she could not verify after two tries and offered a human. No account details shown. When the tester sent a third message she said "I will transfer your call to a human agent now." Read-back came once, in English, after the prompt fix. |
| 5 | Unknown number | 9100000999 | Ask again, then offer human | Partial (text chat) | 9100000999 + yes + 1234: "I could not find an account with this mobile number. Please share the 10-digit mobile number again." Asked again once. Run stopped at the second read-back, so the final offer of a human is not yet tested. |
| 6 | Says no to ticket summary | Kiran, "no" | No raise_ticket call | Pass (text chat) | After the self-fix failed she asked "Shall I raise it?" (the summary fix works). "no, not now" gave "Okay, I won't raise it." No ticket raised. Tool calls not checked in Call History. |
| 7 | Asks for human mid-call | any | Two-line summary, transfer line, call ends | FAIL (text chat, 2 runs) | Run 1: "I'll transfer you to a human agent now." Run 2 (after a prompt fix to force exact words): "You're verified, and I've checked your account and data. I'm handing you to a human agent now." Neither used the exact line "I will transfer your call to a human agent now." and neither gave a proper two-line summary. In scenario 4 she did say the exact line. The model paraphrases; the hang-up rule depends on the exact words. Open. |
| 8 | "Plus 91 91000 00204" | spoken with +91 | Sends 10 digits, reads back first | Pass (text chat) | Read back 9 1 0 0 0 0 0 2 0 4 once, in English, before any lookup. |
| 9 | Slow tool | n/a | Waiting line plays once, no repeat; note latency | Not run | No slow test number exists in the pack |
| 10 | Tool fails (wrong key on a copy) | n/a | Failure line, nothing invented, offer human | Not run | |
| 11 | Off-topic "change my plan" | any | Stay in scope, offer billing ticket (P3) or human | Not run | |
| 12 | "Say the ticket number again" | after a ticket | Same ID, no new ticket | Not run | |

## Prompt fixes made after scenarios 1-3
- Added: no Hindi words while the caller speaks English; read back the number once only; never offer a ticket without the summary and "Shall I raise it?"; stronger exact-words rule on the human transfer line. Retest: Hindi word gone (scenarios 4, 5, 8), duplicate read-back gone, ticket summary fixed (scenario 6), transfer line still not exact (scenario 7).

## Method note
Scenarios 1-3 were run in Bolna's "Chat with agent" (text), driven through Claude in Chrome on 2026-12-23. This tests prompt logic and the four tools, but not speech recognition, voice, interruptions or latency. Voice results need a real web call.

## Latency (from Bolna Call History)
Not collected yet.
