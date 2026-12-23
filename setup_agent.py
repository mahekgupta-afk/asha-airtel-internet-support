"""Create or update the Asha agent on Bolna through the v2 agent API.

Default is a DRY RUN: builds the payload, prints it with secrets masked, sends nothing.
  python3 setup_agent.py                 dry run
  python3 setup_agent.py --send          POST /v2/agent (create), or PUT if .agent_id exists
  python3 setup_agent.py --with-custom-tools   also put tools/*.json into api_tools (UNDOCUMENTED, experimental)

Field names come from the Bolna docs read on 2026-12-23:
  https://www.bolna.ai/docs/api-reference/agent/v2/create.md
  https://www.bolna.ai/docs/customizations/multilingual-config-reference.md
Anything marked ASSUMPTION is not confirmed by the docs.
"""
import json
import os
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
BOLNA = "https://api.bolna.ai"


def load_env(path=os.path.join(HERE, ".env")):
    env = {}
    for line in open(path):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip()
    return env


ENV = load_env()
BOLNA_KEY = ENV.get("BOLNA_API_KEY", "")
CLASS_KEY = ENV.get("CLASS_KEY", "")
if not BOLNA_KEY:
    sys.exit("BOLNA_API_KEY must be set in .env")

SYSTEM_PROMPT = open(os.path.join(HERE, "prompts", "system_prompt.txt"), encoding="utf-8").read()

WELCOME = {
    "en": "Hello, this is Asha from Airtel internet support. May I have your 10-digit mobile number?",
    "hi": "नमस्ते, मैं एयरटेल इंटरनेट सपोर्ट से आशा बोल रही हूँ। क्या आप अपना 10 अंकों का मोबाइल नंबर बता सकते हैं?",
}

# Defaults copied from the docs' own examples. CONFIRM these choices before --send.
LLM = {"provider": "openai", "model": "gpt-5.4-mini", "max_tokens": 150, "temperature": 1}  # docs: temperature must be 1 for GPT-5
EN_SYNTH = {"provider": "elevenlabs",
            "provider_config": {"voice": "Angelica", "voice_id": "IkSv4tkouLJ6kYsQA7XD", "model": "eleven_v4_turbo"},
            "stream": True, "buffer_size": 250, "audio_format": "wav"}
HI_SYNTH = {"provider": "sarvam",
            "provider_config": {"voice": "Aparna (Customer)", "voice_id": "aparna_hi_customer",
                                "model": "bulbul:v4-flash", "language": "hi", "speed": 1.0},
            "stream": True, "buffer_size": 150}
EN_STT = {"provider": "deepgram", "model": "nova-3", "language": "en", "stream": True,
          "encoding": "linear16", "sampling_rate": 16000, "endpointing": 250}
HI_STT = {"provider": "sarvam", "model": "saaras:v4", "language": "hi", "stream": True, "endpointing": 500}


def custom_tools():
    """tools/*.json with the class key filled in. UNDOCUMENTED in the API schema (dashboard shape only)."""
    out = []
    for fn in ("verify_account", "check_outage", "run_line_test", "raise_ticket"):
        t = json.load(open(os.path.join(HERE, "tools", fn + ".json"), encoding="utf-8"))
        t["value"]["api_token"] = "Bearer " + CLASS_KEY
        out.append(t)
    return out


def build_payload(with_custom):
    tools = []          # no Transfer Call: the prompt ends the call after "I will transfer your call"
    tools_params = {}
    if with_custom:
        if not CLASS_KEY:
            sys.exit("CLASS_KEY missing in .env")
        tools += custom_tools()
    api_tools = {"tools": tools, "tools_params": tools_params}
    tools_config = {
        "llm_agent": {"agent_type": "simple_llm_agent", "agent_flow_type": "streaming", "llm_config": LLM},
        "transcriber": EN_STT,
        "synthesizer": EN_SYNTH,
        "input": {"provider": "plivo", "format": "wav"},    # ASSUMPTION: telephony provider from docs example
        "output": {"provider": "plivo", "format": "wav"},
        "api_tools": api_tools,
        "multilingual_config": {
            "enabled": True,
            "active_language": "en",
            "language_switch_trigger": "requested_or_auto_detected",
            "languages": {
                "en": {"transcriber": EN_STT, "synthesizer": EN_SYNTH, "welcome_message": WELCOME["en"]},
                "hi": {"transcriber": HI_STT, "synthesizer": HI_SYNTH, "welcome_message": WELCOME["hi"]},
            },
        },
    }
    return {
        "agent_config": {
            "agent_name": "Asha - Airtel Internet Support",
            "agent_welcome_message": WELCOME["en"],
            "tasks": [{
                "task_type": "conversation",
                "toolchain": {"execution": "sequential", "pipelines": [["transcriber", "llm", "synthesizer"]]},
                "tools_config": tools_config,
                "task_config": {"call_terminate": 600, "hangup_after_silence": 15},
            }],
        },
        "agent_prompts": {"task_1": {"system_prompt": SYSTEM_PROMPT}},
    }


def mask(obj):
    """Mask every secret value before printing or saving."""
    s = json.dumps(obj, ensure_ascii=False, indent=2)
    for secret, label in ((BOLNA_KEY, "<BOLNA_API_KEY>"), (CLASS_KEY, "<CLASS_KEY>")):
        if secret:
            s = s.replace(secret, label)
    return s


def request(method, path, body):
    req = urllib.request.Request(BOLNA + path, data=json.dumps(body).encode(), method=method,
                                 headers={"Authorization": "Bearer " + BOLNA_KEY, "Content-Type": "application/json"})
    try:
        r = urllib.request.urlopen(req, timeout=60)
        return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        raw = e.read().decode(errors="replace")
        return e.code, {"_error": raw[:1500]}


def main():
    send = "--send" in sys.argv
    payload = build_payload("--with-custom-tools" in sys.argv)
    masked = mask(payload)
    open(os.path.join(HERE, "payload_preview.json"), "w", encoding="utf-8").write(masked)
    print(masked if not send else "(sending; masked copy saved to payload_preview.json)")
    print(f"\nprompt chars: {len(SYSTEM_PROMPT)}  tools in api_tools: {len(payload['agent_config']['tasks'][0]['tools_config']['api_tools']['tools'])}")
    if not send:
        print("DRY RUN: nothing sent. Re-run with --send after you approve.")
        return
    id_file = os.path.join(HERE, ".agent_id")
    if os.path.exists(id_file):
        aid = open(id_file).read().strip()
        code, js = request("PUT", f"/v2/agent/{aid}", payload)
    else:
        code, js = request("POST", "/v2/agent", payload)
        if code in (200, 201) and js.get("agent_id"):
            open(id_file, "w").write(js["agent_id"])
    print("HTTP", code, mask(js))


if __name__ == "__main__":
    main()
