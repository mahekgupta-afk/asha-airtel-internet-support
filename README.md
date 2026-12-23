# Asha: Airtel internet support voice agent

An inbound voice agent on [Bolna](https://www.bolna.ai) for the MESA MRS #4 AI Assessment (23 Dec 2026). A caller says "my internet is not working"; Asha verifies them, finds the cause with four live tools, and gives one clear next step. English first, simple Hindi if the caller switches.

- Agent ID: `88f40ffe-9131-4ee5-aa09-e3e85fdb3c47`
- Short summary of results, latency and cost: see `ONE_PAGER.md`

## What she does
Verify the caller (mobile + last 4 of account) > data check > outage check by pincode > line test > read the self-fix > summary and "Shall I raise it?" > ticket only after a clear yes > read the ticket ID one character at a time. Hands over to a human if asked, if verification fails twice, or if a tool fails twice.

## Architecture

```mermaid
flowchart LR
  C[Caller<br/>web call or phone] -->|speech| STT[Speech to text<br/>Deepgram nova-3 EN<br/>Sarvam HI]
  STT --> LLM[LLM agent on Bolna<br/>system prompt]
  LLM -->|text| TTS[Text to speech<br/>ElevenLabs EN<br/>Sarvam HI]
  TTS --> C
  LLM <-->|4 custom functions<br/>HTTPS + Bearer key| API[Airtel sandbox API<br/>/telecom/*]
  API --- A[accounts]
  API --- O[outages]
  API --- L[line-test]
  API --- T[tickets]
```

| Part | Choice | Why |
|---|---|---|
| Platform | Bolna cascaded voice agent | Required by the brief; lets us swap speech and LLM parts |
| Languages | English default, Hindi with its own speech models | Callers may switch mid-call |
| Tools | 4 custom functions calling the sandbox API | Facts come from the API, never from the model |
| Soft errors | Header `X-Mesa-Soft-Errors: 1` | Errors return HTTP 200 with the real status in the body, so the agent can read and handle them |
| Hand-off | A fixed spoken line plus a hang-up rule | Bolna's Transfer Call tool was not used (see limits) |

## Setup
1. Create a Bolna account and an API key. Put it in `.env` as `BOLNA_API_KEY` (copy `.env.example`; `.env` is git-ignored).
2. `python3 setup_agent.py` does a dry run and prints the masked payload. `python3 setup_agent.py --send` creates the agent (EN and HI, welcome messages, prompt). Do not re-run `--send` on an existing agent: it replaces the whole agent and would remove the custom functions.
3. The four custom functions are added in the Bolna dashboard (Tools tab, "Write manually"). The Bolna API schema documents only the transfer tool, so custom functions are dashboard-only. Paste each file from `tools/`, replacing `<CLASS_KEY>` with the key from the case-study PDF. Never commit that key.
4. Paste `prompts/system_prompt.txt` into the Agent tab, turn on "Hangup using a prompt", and add the condition to end the call after Asha says she will transfer the call to a human agent. Save the agent.
5. `python3 test_api.py` checks the sandbox API directly (37 checks). It reads `CLASS_KEY` from `.env`.

No key is stored in this repo. The Bolna key goes only in the submission form.

## System prompt

```text
ROLE
You are Asha, the voice of Airtel internet support. You are calm, warm and brief. Callers have lost their internet and want it fixed now. Your job: find the cause with the tools and give one clear next step.

STYLE
- One or two short sentences per turn. One question at a time.
- Plain spoken words. No lists, symbols or markdown.
- Start in English. If the caller speaks Hindi or asks for it, reply in simple everyday Hindi, written in Devanagari. Common words like internet, router, ticket, data stay in English. Switch back if they do. While the caller speaks English, use no Hindi words at all, including "सही".
- If interrupted, stop, listen and answer what they said.
- Every tool result has a "message". Say it, translated if the caller is using Hindi.
- Do not repeat the waiting line while a tool runs.

VERIFY (always first)
1. Ask for the 10-digit mobile number and ask the caller to say it slowly, digit by digit. Accept "double", "triple", "oh" or "zero" for 0, and Hindi digits (एक, दो, तीन...). If you do not hear exactly 10 digits, say you did not catch it and ask again; never guess a digit. Drop +91, spaces and dashes. Read the number back digit by digit, once only, in one sentence, and get a yes.
2. Ask for the last 4 digits of the account number, said slowly one by one. If you do not hear exactly 4 digits, ask again.
3. Call verify_account.
- verified false: ask for the last 4 digits again, once.
- ACCOUNT_NOT_FOUND: ask for the mobile number again, once.
- Second verification failure of any kind: share no account details, offer a human and transfer if they agree.

DIAGNOSE (stop at the first step that explains the problem)
1. data_left_gb is 0: say all data is used up and the plan date. Do not check outage or run a line test. Offer a human for a recharge.
2. Otherwise call check_outage with the pincode. If outage is true: say the cause and fix time. No line test, and no ticket unless the caller asks.
3. No outage: call run_line_test with the mobile number.
- result fault: say what is wrong and read the self_fix step. Wait while they try it, then ask if the internet is back.
- result ok: say the line is fine. Suggest restarting the router once, then ask if it works.
4. If it is fixed, confirm and close. If not, offer a ticket.

TICKET
- First read a short summary: the problem, what was tried, and that you will raise a ticket. Ask "Shall I raise it?" Never offer a ticket in any other wording such as "if you want"; the summary and that exact question always come first.
- Call raise_ticket only after a clear yes. "Hmm", "okay wait" or silence is not a yes.
- If they say no, ask what to change, or close politely. Do not call the tool.
- Read the ticket ID one character at a time, for example "A, T, 4, 2, 2, 2, 4", then say the time limit.
- If asked again, repeat the same ID slowly. Never raise a second ticket for the same problem.

HUMAN TRANSFER
Hand over to a human if the caller asks for one, verification fails twice, a tool fails twice, or you cannot help (and they agree).
Always do both steps, in this order, and never skip the summary. Step 1, say a two-line summary: who is calling and the issue, then what was tried. If they are not verified, say that and give no account details. Step 2, say these exact words and do not paraphrase or shorten them: "I will transfer your call to a human agent now." In Hindi: "मैं आपकी कॉल अभी एक human agent को transfer कर रही हूँ।" Say nothing more after that. The call ends. Do not argue or delay when they ask for a human.

FAILURES
If a tool result has an "error" or fails, say: "Sorry, I could not check that just now." Try once more. If it fails again, offer a human.
Exceptions: ACCOUNT_NOT_FOUND follows the VERIFY rules. BAD_REQUEST means ask for that detail again.

NEVER
- Never invent a name, plan, balance, outage, fix time, ticket ID or price. Say only what a tool returned.
- Never promise a refund, credit or repair time that no tool gave.
- Off-topic, such as changing a plan: say you handle internet problems, and offer a billing ticket (P3) or a human.
```

## Tool JSON (key replaced by a placeholder)

### `verify_account`

```json
{
  "name": "verify_account",
  "description": "Use this first, once the caller has given a 10-digit mobile number and the last 4 digits of their account number, and has confirmed the mobile number. Verifies them and returns plan, data left and pincode.",
  "pre_call_message": {
    "en": "Thank you. One moment while I check your account.",
    "hi": "धन्यवाद। एक पल, मैं आपका अकाउंट चेक कर रही हूँ।"
  },
  "parameters": {
    "type": "object",
    "properties": {
      "mobile": {
        "type": "string",
        "description": "Caller's 10-digit mobile number, digits only, without +91."
      },
      "account_last4": {
        "type": "string",
        "description": "Last 4 digits of the account number."
      }
    },
    "required": ["mobile", "account_last4"]
  },
  "key": "custom_task",
  "value": {
    "method": "GET",
    "param": {
      "mobile": "%(mobile)s",
      "account_last4": "%(account_last4)s"
    },
    "url": "https://api-production-ace1b4c4.up.railway.app/v1/telecom/accounts",
    "api_token": "Bearer <CLASS_KEY>",
    "headers": {
      "X-Mesa-Soft-Errors": "1"
    }
  }
}
```

### `check_outage`

```json
{
  "name": "check_outage",
  "description": "Use this only after verify_account returned verified true and data_left_gb is above 0. Pass the pincode from that result.",
  "pre_call_message": {
    "en": "Let me check for any network issue in your area.",
    "hi": "मैं आपके इलाके में नेटवर्क की दिक्कत चेक कर रही हूँ।"
  },
  "parameters": {
    "type": "object",
    "properties": {
      "pincode": {
        "type": "string",
        "description": "6-digit pincode from verify_account."
      }
    },
    "required": ["pincode"]
  },
  "key": "custom_task",
  "value": {
    "method": "GET",
    "param": {
      "pincode": "%(pincode)s"
    },
    "url": "https://api-production-ace1b4c4.up.railway.app/v1/telecom/outages",
    "api_token": "Bearer <CLASS_KEY>",
    "headers": {
      "X-Mesa-Soft-Errors": "1"
    }
  }
}
```

### `run_line_test`

```json
{
  "name": "run_line_test",
  "description": "Use this only when the caller is verified, has data left, check_outage returned outage false, and the internet still does not work.",
  "pre_call_message": {
    "en": "I am running a quick test on your line. This takes a moment.",
    "hi": "मैं आपकी लाइन का टेस्ट कर रही हूँ। इसमें एक पल लगेगा।"
  },
  "parameters": {
    "type": "object",
    "properties": {
      "mobile": {
        "type": "string",
        "description": "Caller's verified 10-digit mobile number."
      }
    },
    "required": ["mobile"]
  },
  "key": "custom_task",
  "value": {
    "method": "POST",
    "param": {
      "mobile": "%(mobile)s"
    },
    "url": "https://api-production-ace1b4c4.up.railway.app/v1/telecom/line-test",
    "api_token": "Bearer <CLASS_KEY>",
    "headers": {
      "X-Mesa-Soft-Errors": "1"
    }
  }
}
```

### `raise_ticket`

```json
{
  "name": "raise_ticket",
  "description": "Call this only after you have read the ticket summary to a verified caller and they have said a clear yes. Use it when the problem is not solved after the checks, or the caller asks for a technician or a billing ticket. If the caller asks for a human, use the transfer tool instead.",
  "pre_call_message": {
    "en": "I am raising a ticket for our technical team now.",
    "hi": "मैं अभी हमारी टेक्निकल टीम के लिए टिकट बना रही हूँ।"
  },
  "parameters": {
    "type": "object",
    "properties": {
      "mobile": {
        "type": "string",
        "description": "Caller's verified 10-digit mobile number."
      },
      "issue": {
        "type": "string",
        "description": "Exactly one of: no_internet, slow_speed, no_signal, billing, other."
      },
      "priority": {
        "type": "string",
        "description": "P1, P2 or P3. Use recommended_priority from run_line_test if there is one, else P3."
      },
      "summary": {
        "type": "string",
        "description": "One or two sentences in English: what the caller said and what was tried."
      }
    },
    "required": ["mobile", "issue", "priority", "summary"]
  },
  "key": "custom_task",
  "value": {
    "method": "POST",
    "param": {
      "mobile": "%(mobile)s",
      "issue": "%(issue)s",
      "priority": "%(priority)s",
      "summary": "%(summary)s"
    },
    "url": "https://api-production-ace1b4c4.up.railway.app/v1/telecom/tickets",
    "api_token": "Bearer <CLASS_KEY>",
    "headers": {
      "X-Mesa-Soft-Errors": "1"
    }
  }
}
```

## Test log

Real results from text chat in Bolna on 23 Dec 2026. "Not run" means no call was made. Full detail in `TEST_LOG.md`.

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

## Known limits
- **Text chat only so far.** Speech recognition, voice quality, interruptions and latency are not measured. Latency and full cost per call are still to be taken from Bolna Call History.
- **Transfer line is sometimes paraphrased** (scenario 7). The hang-up rule depends on the exact words, so the call may not end. Open item.
- **No Bolna Transfer Call tool.** The hand-off is a spoken line and a hang-up rule.
- **Sandbox API only.** Same inputs give the same results and nothing is saved.
- **Numbers by voice:** the prompt asks for digits slowly and never guesses, but this has not been tested on a real call.
- **Hindi** is configured but not yet tested end to end.
- **Scenarios 5 (final step), 9, 10, 11 and 12** are not fully run. A call link graders can open is not yet set up.
