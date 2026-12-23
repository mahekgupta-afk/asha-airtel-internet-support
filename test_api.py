"""Calls all four Airtel sandbox tools for every seed case and checks the
results against CONTEXT.md. Reads CLASS_KEY from .env; never prints it.
Run: python3 test_api.py
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))


def load_env(path=os.path.join(HERE, ".env")):
    env = {}
    if os.path.exists(path):
        for line in open(path):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    return env


ENV = load_env()
BASE = ENV.get("API_BASE_URL", "https://api-production-ace1b4c4.up.railway.app/v1")
KEY = ENV.get("CLASS_KEY", "")
if not KEY:
    sys.exit("CLASS_KEY missing in .env")


def call(method, path, params=None, body=None, key=KEY, soft=True):
    """Returns (http_status, json_body, seconds)."""
    url = BASE + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    headers = {"Authorization": "Bearer " + key}
    if soft:
        headers["X-Mesa-Soft-Errors"] = "1"
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    t0 = time.time()
    try:
        r = urllib.request.urlopen(req, timeout=30)
        code, raw = r.status, r.read()
    except urllib.error.HTTPError as e:
        code, raw = e.code, e.read()
    dt = time.time() - t0
    try:
        js = json.loads(raw)
    except Exception:
        js = {"_raw": raw[:200].decode(errors="replace")}
    return code, js, dt


results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond)))
    print(("PASS  " if cond else "FAIL  ") + name + (f"   [{detail}]" if detail else ""))


def real_status(js, http):
    # With soft errors, errors return HTTP 200 and the real code is in "status"
    return js.get("status", http)


verify = lambda m, l, **kw: call("GET", "/telecom/accounts", {"mobile": m, "account_last4": l}, **kw)
outage = lambda p, **kw: call("GET", "/telecom/outages", {"pincode": p}, **kw)
linetest = lambda m, **kw: call("POST", "/telecom/line-test", body={"mobile": m}, **kw)

print("== verify_account ==")
for mob, l4, name, pin, data_left in [
    ("9100000201", "4821", "Rohit Kumar", "560034", 2875),
    ("9100000202", "1137", "Sneha Patel", "400076", 0),
    ("9100000204", "3388", "Kiran Rao", "400076", 3100),
]:
    c, j, dt = verify(mob, l4)
    check(f"verify {mob}/{l4} verified true", j.get("verified") is True, f"http {c}, {dt:.2f}s")
    check(f"  name={name}", j.get("name") == name, f"got {j.get('name')}")
    check(f"  pincode={pin}", str(j.get("pincode")) == pin, f"got {j.get('pincode')}")
    check(f"  data_left_gb={data_left}", j.get("data_left_gb") == data_left, f"got {j.get('data_left_gb')}")
    check("  has message", bool(j.get("message")))
    if mob.endswith("202"):
        check("  Sneha plan_expires_on present", bool(j.get("plan_expires_on")), str(j.get("plan_expires_on")))

c, j, _ = verify("9100000201", "0000")
check("wrong last4 -> verified false, no name/pincode leaked",
      j.get("verified") is False and not j.get("name") and not j.get("pincode"), f"http {c}, keys {sorted(j)}")

c, j, _ = verify("9100000999", "1234")
check("unknown number -> 404 ACCOUNT_NOT_FOUND",
      real_status(j, c) == 404 and j.get("error") == "ACCOUNT_NOT_FOUND", f"http {c}, status {j.get('status')}, error {j.get('error')}")

c, j, _ = verify("12345", "4821")
check("malformed mobile -> 422 BAD_REQUEST (observed, not in CONTEXT.md)",
      real_status(j, c) == 422, f"http {c}, status {j.get('status')}, error {j.get('error')}, field {j.get('field')}")

print("== check_outage ==")
c, j, dt = outage("560034")
check("560034 outage true", j.get("outage") is True, f"{dt:.2f}s")
check("  cause + eta_spoken present", bool(j.get("cause")) and bool(j.get("eta_spoken")), f"area {j.get('area')}")
for pin in ("400076", "110017"):
    c, j, _ = outage(pin)
    check(f"{pin} outage false", j.get("outage") is False, f"http {c}")
c, j, _ = outage("5600")
check("5600 -> 422 BAD_REQUEST with field",
      real_status(j, c) == 422 and j.get("error") == "BAD_REQUEST" and bool(j.get("field")),
      f"http {c}, status {j.get('status')}, field {j.get('field')}")

print("== run_line_test ==")
for mob in ("9100000201", "9100000202"):
    c, j, dt = linetest(mob)
    check(f"{mob} line test ok", j.get("result") == "ok", f"{dt:.2f}s")
c, j, dt = linetest("9100000204")
check("9100000204 line test fault ONT_LOS", j.get("result") == "fault" and j.get("fault_code") == "ONT_LOS", f"{dt:.2f}s")
check("  fault_spoken, self_fix present", bool(j.get("fault_spoken")) and bool(j.get("self_fix")))
check("  recommended_priority P2", j.get("recommended_priority") == "P2", f"got {j.get('recommended_priority')}")
c, j, _ = linetest("9100000999")
check("line test unknown number -> 404 (observed)", real_status(j, c) == 404, f"http {c}, status {j.get('status')}, error {j.get('error')}")

print("== raise_ticket (sandbox: nothing is saved) ==")
body = {"mobile": "9100000204", "issue": "no_internet", "priority": "P2",
        "summary": "Caller has no internet. Line test showed ONT_LOS. Self-fix tried, still down."}
c, j, dt = call("POST", "/telecom/tickets", body=body)
check("ticket P2 no_internet created", bool(j.get("ticket_id")), f"http {c}, {dt:.2f}s")
check("  priority P2 and sla present", j.get("priority") == "P2" and bool(j.get("sla")), f"sla {j.get('sla')}")
c2, j2, _ = call("POST", "/telecom/tickets", body=body)
check("  same inputs -> same ticket_id (deterministic)", j2.get("ticket_id") == j.get("ticket_id"))
bad = dict(body, issue="human")
c, j, _ = call("POST", "/telecom/tickets", body=bad)
check("ticket with invalid issue -> 422 (observed)", real_status(j, c) == 422, f"http {c}, status {j.get('status')}, field {j.get('field')}")

print("== errors ==")
c, j, _ = outage("560034", key="wrong-key")
check("wrong key with soft errors -> status 401 UNAUTHORIZED",
      real_status(j, c) == 401 and j.get("error") == "UNAUTHORIZED", f"http {c}, status {j.get('status')}")
c, j, _ = outage("560034", key="wrong-key", soft=False)
check("wrong key without soft header -> HTTP 401", c == 401, f"http {c}")
c, j, _ = call("GET", "/telecom/nope")
check("wrong path -> 404 NOT_FOUND", real_status(j, c) == 404 and j.get("error") == "NOT_FOUND", f"http {c}, error {j.get('error')}")

passed = sum(ok for _, ok in results)
print(f"\n{passed}/{len(results)} checks passed")
sys.exit(0 if passed == len(results) else 1)
