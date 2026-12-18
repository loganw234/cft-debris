"""q_fix.py - cft-debris DEBRIS-Q, fix round 1: the controls of the fetcher's fix (verifier-Q's defect: a slot interrupted
after a request counted as not attempted, and the companion's tick loop requested it again, 10 s later, without end).
Each criterion is written here before its data and asserted in code.

cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-Q, 2026-12-17.

usage: python -I -B tests/q_fix.py run --cfg CFG.json --tag TAG --old <a folder holding Q3's tests/ files> [--random N]
              [--fix1 <a folder holding the fix-1 tests/ files>]
       python -I -B tests/q_fix.py child --code <folder> --spec <spec.json>      (started by run; never by hand)

NEVER THE NETWORK: every request goes to a fake opener inside the child process (no socket is opened; the test base is
http://127.0.0.1:9/gp.php, which q_fetch's test mode requires and which is never contacted). Time is simulated: the
companion's module sees a fake clock (its sleep advances the clock), and run_slot is called with that clock and the
fake opener by a thin wrapper around q_fetch.run_slot, which also notes the slot each request belongs to. The code
under test is the companion's own: q_win.Companion's fetch, alert and loop, unchanged, in a subclass whose other parts
(the scan, the replays, the checks, the state file, the group changes) do nothing. The old code is the companion as
Q3 ran it (q_win.py f4cb9a99, q_fetch.py 28b61899), imported from --old in its own child process.
"""
import argparse
import collections
import http.client
import json
import os
import random
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse

SCRIPT = os.path.abspath(__file__)
HERE = os.path.dirname(SCRIPT)
T0 = 1800000000.0          # the simulated t0 (slot j due at T0 + j x SLOT)
SLOT = 10800.0
SPACING = 10.0
TICK = 10.0
BASE = "http://127.0.0.1:9/gp.php"
OLD_SHA = {"q_win.py": "f4cb9a9968c0ca4f6d44ee884fee5741c2e546606629a5a5d825df86d085fc42",
           "q_fetch.py": "28b61899f38573ca"}
KINDS_D = ["ok", "http500", "http503", "http404", "http403", "http429", "noresponse", "timeout", "badbody", "raise",
           "header", "write", "killsim", "begunfail", "rowfail", "raise_nostop"]

CRIT = """THE FETCHER'S FIX, its controls (the lead's fix message of 2026-12-17, items 1 to 4), fixed before any data.
Simulated: t0 T0, slots every 10,800 s, requests 10 s apart, the companion's tick 10 s. Slot 1 is planted ok; the
faults are planted in slot 2 for (a) to (c).
(a) KILL MID-SLOT: a child runs the companion's loop; slot 2's k-th request (k = 1, then k = 3) blocks in the fake
    opener and the child is killed by its PID (TerminateProcess) while that request is in flight. A new child (the
    restart) runs the loop from 60 s after the kill to T0 + 4 x 10,800 + 120 s (about 2,200 ticks). PASS when:
    A1 before the kill: slot 1 made 4 requests, slot 2 made exactly k (the kill landed as planned);
    A2 the restart made 0 requests for slot 2;
    A3 the restart made 4 requests each for slots 3 and 4, each slot's first request at or after its due time and
       within 20 s of it;
    A4 the restart alerted slot 2 as interrupted, and slots.tsv reads slot 2 as interrupted (its begun row, then an
       interrupted row);
    A5 no STOP file, and no request while one existed.
(b) A FAULT INSIDE run_slot AFTER A REQUEST, one child each from T0 + 10,800 - 20 s to T0 + 4 x 10,800 + 120 s:
    b1 the opener raises ValueError at slot 2's 2nd request; b2 slot 2's 1st response has headers that raise
    AttributeError when read (a header not expected); b3 at slot 2's 3rd request the body's file already exists, so
    writing it raises FileExistsError (verifier-Q's path). PASS when:
    B1 fetch/STOP exists and names the exception's type;
    B2 an alert names slot 2 and the exception's type;
    B3 0 requests after the faulting one, over the rest of the run (slots 3 and 4 due in it);
    B4 slots.tsv reads slot 2 as fault (its begun row, then a fault row);
    B5 slot 1 made 4 requests, all before the fault.
(c) THE OLD CODE (Q3's companion: q_win.py f4cb9a99 and q_fetch.py 28b61899, their SHA-256 checked, and equal to the
    repository's kept copies) under the same five runs, the same criteria: each run must FAIL, and its no-repeat
    criterion (A2 or B3) must be among the failures.
(d) THE BOUND, the new code: simulated 24 h, T0 to T0 + 86,400 + 120 s (slots 1 to 8 due; 8,652 ticks), every slot
    given a failure path from: ok, HTTP 500, 503, 404, 403, 429, no response, a time-out, a bad body, an exception in
    the opener, a header fault, a write fault, a kill (emulated: an exception that no handler of the code catches,
    then a restart 30 s later), the begun row not written (disk full), a request row not written, an exception with
    STOP not writable; each at a request index 1 to 4. A person removes STOP 1,800 s after it appears (the fixed runs)
    or at random (the random runs). Runs: one a path (every slot that path, its index cycling 1 to 4); from q_fix.002 one
    more, the catch-up hold of (e) three times (the companion down from 60 s before slots 1, 4 and 7 are due to 300 s
    before slots 2, 5 and 8 are due, each late slot answered HTTP 500 at its 1st request, the other slots ok); then N
    random runs (each slot a random path and index; 0 to 3 restarts at random times; from q_fix.002 also 0 to 2 spells
    down, each 30 s to 3.5 h; the person's delay 600 to 7,200 s, or never). PASS when, in every run:
    D1 at most 4 requests a slot; D2 at most 32 requests in all; D3 every request made inside run_slot for a slot;
    D4 no request while STOP existed; D5 every request at or after its slot's due time; D6 at most one begun row a
    slot in slots.tsv. And, so that the runs are not empty: the all-ok run makes 32 requests, 4 in each of slots 1
    to 8; every other fixed run's planted fault fired at least once; the catch-up run's slots 2, 5 and 8 made 4
    requests each.
    CORRECTED AFTER q_fix.002's DATA (labelled; a harness error, not the fetcher's): q_fix.002's catch-up run ended at
    T0 + 24 h + 120 s, before its third held slot (slot 8, fetched 600 s after its due time) could be fetched, so its
    "not empty" check failed on slot 8 with 0 requests while D1-D6 held. From q_fix.003 the run's late slots are 1, 4
    and 6 (the companion down from 60 s before each is due to 300 s before the next is due), so the held slots are 2,
    5 and 7, each fetched within the day, and the check is slots 2, 5 and 7 with 4 requests each; nothing else
    changes. --d-only runs only the named (d) runs (q_fix.003: this one run, the rest of q_fix.002 standing).
FIX 2 (q_fix.002 on; the lead's fix-2 message of 2026-12-17):
(e) A HOLD AFTER A CATCH-UP: the companion starts at T0 + 2 x 10,800 - 300 s, so slot 1 (due 3 h earlier) is the slot
    to attempt; its 1st request is answered HTTP 500, which holds the fetcher 900 s, past slot 2's due time. The run
    goes to T0 + 3 x 10,800 + 120 s. PASS when: E1 slot 1 made 1 request; no request in the 900 s after the 500;
    E2 slot 2 made exactly 4 requests, the first at or after the hold's end and within 20 s of it; E3 slots.tsv reads
    slot 2 as begun, then ok (not missed); E4 no alert that a slot is "due again by the files"; E5 slot 3 made 4
    requests, the first within 20 s of its due time. On the fix-1 code (q_win.py a653a464, q_fetch.py 7a77eaee, their
    SHA-256 checked) the same run must FAIL, E2 among its failures.
(f) STOP THAT CANNOT BE WRITTEN: slot 2's 2nd request raises ValueError and writing fetch/STOP fails (OSError). The run
    goes from T0 + 10,800 - 20 s to T0 + 4 x 10,800 + 120 s. PASS when: F1 an alert names slot 2, says STOP could NOT
    be written and the fetcher is NOT stopped, and no alert of slot 2 says "STOP written"; F2 slots.tsv reads slot 2
    as begun, then fault, the fault row's note saying the fetcher is NOT stopped; F3 no STOP file at the end, and 0
    requests for slot 2 after the fault; F4 slots 3 and 4 made 4 requests each, each first within 20 s of its due
    time; F5 the companion recorded slot 2's status as ended, not stopped.
The child processes run at this script's below-normal priority; one child at a time."""


# ====================================================================== the child: the companion's code under test

class Killed(BaseException):
    """an emulated kill: no handler in the code under test catches it (they catch Exception, or KeyboardInterrupt and
    SystemExit)"""


class Clock:
    def __init__(self, t):
        self.t = float(t)

    def now(self):
        return self.t

    def sleep(self, s):
        self.t += max(0.0, float(s))


class FakeTime:
    """q_win's module name `time`: the simulated clock for time() and sleep(); everything else the real module's"""

    def __init__(self, clock):
        self._c = clock

    def time(self):
        return self._c.now()

    def sleep(self, s):
        self._c.sleep(s)

    def __getattr__(self, k):
        return getattr(time, k)


def body():
    """a made-up CSV of the 17 columns (no GP data): two rows, ephemeris type 0"""
    import q_fetch as F
    rows = [",".join(F.COLUMNS)]
    for i in range(2):
        rows.append(",".join(["Q FIX TEST %d" % i, "2099-001%s" % "AB"[i], "2099-01-01T00:00:00.000000", "15.5",
                              "0.001", "51.6", "100.0", "90.0", "270.0", "0", "U", str(99990 + i), "999", "1", "0.0001",
                              "0.00001", "0"]))
    return ("\n".join(rows) + "\n").encode("ascii")


class Headers:
    def __init__(self):
        self.h = {"Date": "Thu, 01 Jan 2099 00:00:00 GMT"}

    def get(self, k, default=None):
        return self.h.get(k, default)


class BadHeaders:
    def get(self, k, default=None):
        raise AttributeError("planted: a header not expected (%s)" % k)


class Resp:
    def __init__(self, data, headers=None):
        self.status, self.headers, self._d = 200, headers or Headers(), data

    def read(self):
        return self._d

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class Run:
    """one simulated run's plan and its counts (the child's globals for the fake opener and the injected faults)"""

    def __init__(self, r, clock):
        self.out, self.plan, self.clock = r["out"], {int(k): v for k, v in r["plan"].items()}, clock
        self.reqlog = os.path.join(self.out, "reqlog.jsonl")
        self.fired = collections.Counter()
        self.rows = collections.Counter()
        self.nostop = False
        self.person = r.get("person")              # seconds after STOP appears, or None
        self.stop_seen = None
        self.removals = 0
        self.restarts = sorted(r.get("restarts", []))
        self.downs = sorted([float(x), float(y)] for x, y in r.get("downs", []))
        self.down_to = None
        self.kills = 0
        self.starts = 0
        self.cur = None
        self.n = collections.Counter()
        if os.path.exists(self.reqlog):
            for ln in open(self.reqlog, encoding="ascii"):
                q = json.loads(ln)
                if q["j"] is not None:
                    self.n[q["j"]] += 1

    def fault(self, j, n, kind, any_index=False):
        p = self.plan.get(j)
        return p is not None and p["kind"] == kind and (any_index or p.get("at") is None or p["at"] == n) and \
            not self.fired[j]


RUN = None


class Opener:
    def __init__(self, data):
        self.data = data

    def open(self, req, timeout=None):
        R = RUN
        u = urllib.parse.urlsplit(req.full_url)
        g = urllib.parse.parse_qs(u.query).get("GROUP", ["?"])[0]
        j = R.cur
        n = None
        if j is not None:
            R.n[j] += 1
            n = R.n[j]
        stop = os.path.exists(os.path.join(R.out, "fetch", "STOP"))
        with open(R.reqlog, "a", encoding="ascii") as f:
            f.write(json.dumps({"t": R.clock.now(), "j": j, "g": g, "n": n, "stop": stop, "pid": os.getpid(),
                                "host": u.hostname}) + "\n")
            f.flush()
        p = R.plan.get(j, {"kind": "ok"}) if j is not None else {"kind": "ok"}
        k = p["kind"]
        hit = j is not None and k not in ("begunfail", "rowfail") and R.fault(j, n, k)
        if not hit:
            return Resp(self.data)
        R.fired[j] += 1
        if k == "kill":                       # (a): tell the parent, then block until it kills this process
            sys.stdout.write("REQ %d %d\n" % (j, n))
            sys.stdout.flush()
            sys.stdin.readline()
            raise SystemExit("the parent did not kill this child")
        if k == "killsim":
            raise Killed()
        if k.startswith("http"):
            raise urllib.error.HTTPError(req.full_url, int(k[4:]), "planted", http.client.HTTPMessage(), None)
        if k == "noresponse":
            raise urllib.error.URLError("planted: no response")
        if k == "timeout":
            raise socket.timeout("planted: timed out")
        if k == "badbody":
            return Resp(b"planted,not,the,columns\n1,2,3,4\n")
        if k == "raise":
            raise ValueError("planted: a fault after the request")
        if k == "raise_nostop":
            R.nostop = True
            raise ValueError("planted: a fault after the request, STOP not writable")
        if k == "header":
            return Resp(self.data, BadHeaders())
        if k == "write":                      # the body's file appears before the fetcher writes it
            p = os.path.join(R.out, "fetch", "slot%02d" % j, "gp-%s.csv" % g)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "xb") as f:
                f.write(b"planted\n")
            return Resp(self.data)
        return Resp(self.data)                # begunfail and rowfail fire in the file writers, not here


def child(a):
    global RUN
    sys.path.insert(0, os.path.abspath(a.code))
    import q_fetch as F
    import q_win as W
    spec = json.load(open(a.spec, "rb"))
    code = {m: os.path.abspath(sys.modules[m].__file__) for m in ("q_fetch", "q_win")}
    assert all(os.path.dirname(p) == os.path.abspath(a.code) for p in code.values()), code
    clock = Clock(0.0)
    W.time = FakeTime(clock)
    opener = Opener(body())
    real_run, real_append, real_write_new = F.run_slot, F.append, F.write_new

    def run_slot(d, j, *x, **k):
        k["opener"], k["now"], k["sleep"] = opener, clock.now, clock.sleep
        RUN.cur = j
        try:
            return real_run(d, j, *x, **k)
        finally:
            RUN.cur = None

    def append(path, line):
        R, j = RUN, RUN.cur
        if j is not None and line.startswith("%d\tbegun" % j) and R.fault(j, None, "begunfail", any_index=True):
            R.fired[j] += 1
            raise OSError(28, "planted: no space left on device (the begun row)")
        if j is not None and path.endswith("requests.tsv") and line.startswith("%d\t" % j):
            R.rows[j] += 1
            if R.fault(j, R.rows[j], "rowfail"):
                R.fired[j] += 1
                raise OSError(28, "planted: no space left on device (a request row)")
        return real_append(path, line)

    def write_new(path, data):
        if RUN.nostop and os.path.basename(path) == "STOP":
            RUN.nostop = False
            raise OSError(28, "planted: no space left on device (STOP)")
        return real_write_new(path, data)

    F.run_slot, F.append, F.write_new = run_slot, append, write_new

    class Log:
        def w(self, s):
            pass

    class Checker:
        pending = []

        def run(self, states):
            return 0

        def add_slot(self, j, sdir):
            pass

        def summary(self):
            return {}

    class Tick(W.Companion):
        """the companion's fetch, alert and loop as they are; the rest does nothing"""

        def __init__(self, out, t_end):
            self.c = {"fetch": {"t0_unix": T0, "slot_s": SLOT, "spacing_s": SPACING, "base": BASE},
                      "seed_files": {g: os.path.join(out, "no-seed", "gp-%s.csv" % g) for g in F.GROUPS},
                      "tick_s": TICK}
            self.out, self.t_end = out, t_end
            self.st = {"slots": {}, "alerts": [], "groups_last": None}
            self.log, self.checker = Log(), Checker()
            self.fetch_max = 0
            self.ticks = 0

        def scan(self):
            pass

        def replays(self):
            pass

        def track_states(self):
            return {}

        def group_changes(self, j, sdir, d):
            pass

        def save(self):
            pass

        def status(self):
            pass

        def stopped(self):
            R = RUN
            sp = os.path.join(self.out, "fetch", "STOP")
            if R.person is not None:
                if os.path.exists(sp):
                    if R.stop_seen is None:
                        R.stop_seen = clock.now()
                    elif clock.now() >= R.stop_seen + R.person:
                        R.removals += 1
                        os.replace(sp, sp + ".removed-by-the-test.%d" % R.removals)
                        R.stop_seen = None
            if R.downs and clock.now() >= R.downs[0][0]:
                R.down_to = R.downs.pop(0)[1]
                return True                   # this process ends here; the driver starts a new one when the spell ends
            if R.restarts and clock.now() >= R.restarts[0]:
                R.restarts.pop(0)
                return True                   # this process ends here; the driver starts a new one
            self.ticks += 1
            return clock.now() >= self.t_end

    results = []
    for r in spec["runs"]:
        os.makedirs(r["out"], exist_ok=True)
        RUN = Run(r, clock)
        clock.t = float(r["t_start"])
        alerts, ticks = [], 0
        while clock.now() < r["t_end"]:
            RUN.starts += 1
            c = Tick(r["out"], r["t_end"])
            try:
                c.loop()
            except Killed:
                RUN.kills += 1
                clock.sleep(30.0)
            alerts += [x["what"] for x in c.st["alerts"]]
            if RUN.down_to is not None:
                clock.t = max(clock.t, RUN.down_to)
                RUN.down_to = None
            st_slots = c.st["slots"]
            ticks += c.ticks
        sp = os.path.join(r["out"], "fetch", "STOP")
        results.append({"name": r["name"], "alerts": alerts, "ticks": ticks, "fired": dict(RUN.fired),
                        "st_slots": st_slots,
                        "kills": RUN.kills, "starts": RUN.starts, "removals": RUN.removals,
                        "stop": open(sp, encoding="utf-8").read() if os.path.exists(sp) else None,
                        "t_end": clock.now()})
    with open(spec["result"], "w", encoding="utf-8", newline="\n") as f:
        json.dump({"code": {m: sha(p) for m, p in code.items()}, "runs": results}, f)
    return 0


# ====================================================================== the parent: runs, criteria, the log

def sha(p):
    import hashlib
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def reqs_of(out):
    p = os.path.join(out, "reqlog.jsonl")
    return [json.loads(x) for x in open(p, encoding="ascii")] if os.path.exists(p) else []


def slot_rows(out):
    """slots.tsv read here, independently of q_fetch: {slot: [status, ...]} in file order"""
    p = os.path.join(out, "fetch", "slots.tsv")
    by = collections.defaultdict(list)
    if os.path.exists(p):
        for ln in open(p, encoding="utf-8"):
            q = ln.rstrip("\n").split("\t")
            if q and q[0].isdigit():
                by[int(q[0])].append(q[1] if len(q) > 1 else "")
    return by


class Parent:
    def __init__(self, cfg, a, log):
        self.cfg, self.a, self.log = cfg, a, log
        self.work = os.path.join(cfg["scratch"], "fix-%s" % a.tag)
        os.makedirs(self.work)
        self.k = 0

    def spec(self, name, runs):
        self.k += 1
        sp = os.path.join(self.work, "%02d-%s.spec.json" % (self.k, name))
        res = os.path.join(self.work, "%02d-%s.result.json" % (self.k, name))
        with open(sp, "x", encoding="utf-8", newline="\n") as f:
            json.dump({"runs": runs, "result": res}, f)
        return sp, res

    def cmd(self, code, sp):
        return [sys.executable, "-I", "-B", SCRIPT, "child", "--code", code, "--spec", sp]

    def child(self, code, name, runs):
        sp, res = self.spec(name, runs)
        with open(sp + ".stderr.txt", "x", encoding="utf-8") as err:
            rc = subprocess.run(self.cmd(code, sp), stdout=subprocess.DEVNULL, stderr=err, timeout=1800).returncode
        if rc != 0:
            raise SystemExit("child %s exited %s (see %s.stderr.txt)" % (name, rc, sp))
        return json.load(open(res, "rb"))

    def kill_child(self, code, name, run, k):
        """run until slot 2's k-th request is in flight, then kill the child by its PID"""
        sp, res = self.spec(name, [run])
        err = open(sp + ".stderr.txt", "x", encoding="utf-8")
        p = subprocess.Popen(self.cmd(code, sp), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, text=True)
        guard = threading.Timer(600.0, lambda: os.kill(p.pid, signal.SIGTERM))
        guard.start()
        line = p.stdout.readline().strip()
        try:
            os.kill(p.pid, signal.SIGTERM)        # Windows: TerminateProcess, by the PID of the child started here
        except OSError:
            pass                                  # it had ended already: A1 reports it
        rc = p.wait()
        guard.cancel()
        err.close()
        return line, rc

    # ------------------------------------------------------------------ (a)
    def scen_a(self, code, label, k):
        out = os.path.join(self.work, "a-%s-k%d" % (label, k))
        line, rc = self.kill_child(code, "a-%s-k%d-1" % (label, k), {
            "name": "kill", "out": out, "t_start": T0 + SLOT - 20.0, "t_end": T0 + 3 * SLOT,
            "plan": {"2": {"kind": "kill", "at": k}}}, k)
        before = reqs_of(out)
        t_kill = max(r["t"] for r in before)
        res = self.child(code, "a-%s-k%d-2" % (label, k), [{
            "name": "restart", "out": out, "t_start": t_kill + 60.0, "t_end": T0 + 4 * SLOT + 120.0, "plan": {}}])
        rr = res["runs"][0]
        after = reqs_of(out)[len(before):]
        n_b = collections.Counter(r["j"] for r in before)
        n_a = collections.Counter(r["j"] for r in after)
        first = {j: min((r["t"] for r in after if r["j"] == j), default=None) for j in (3, 4)}
        rows = slot_rows(out)
        c = collections.OrderedDict()
        c["A1"] = (n_b[1] == 4 and n_b[2] == k and line == "REQ 2 %d" % k,
                   "before the kill slot 1 %d, slot 2 %d requests; the child's line %r, its exit code %s" % (
                       n_b[1], n_b[2], line, rc))
        c["A2"] = (n_a[2] == 0, "the restart's requests for slot 2: %d" % n_a[2])
        c["A3"] = (n_a[3] == 4 and n_a[4] == 4 and all(
            first[j] is not None and 0.0 <= first[j] - (T0 + j * SLOT) <= 20.0 for j in (3, 4)),
            "the restart's slots 3 and 4: %d and %d requests, first %s s after due" % (
                n_a[3], n_a[4], [None if first[j] is None else round(first[j] - (T0 + j * SLOT), 1) for j in (3, 4)]))
        c["A4"] = (any("slot 2 was interrupted" in x for x in rr["alerts"]) and rows.get(2) == ["begun", "interrupted"],
                   "slot 2's rows in slots.tsv %s; an interrupted alert: %s" % (
                       rows.get(2), any("slot 2 was interrupted" in x for x in rr["alerts"])))
        c["A5"] = (rr["stop"] is None and not any(r["stop"] for r in before + after),
                   "STOP at the end %s; requests made while STOP existed %d" % (
                       rr["stop"] is not None, sum(1 for r in before + after if r["stop"])))
        return c, {"ticks": rr["ticks"], "after": dict(n_a), "alerts": len(rr["alerts"]), "code": res["code"]}

    # ------------------------------------------------------------------ (b)
    BKINDS = {"b1": ("raise", 2, "ValueError"), "b2": ("header", 1, "AttributeError"),
              "b3": ("write", 3, "FileExistsError")}

    def scen_e(self, code, label):
        out = os.path.join(self.work, "e-%s" % label)
        res = self.child(code, "e-%s" % label, [{
            "name": "e", "out": out, "t_start": T0 + 2 * SLOT - 300.0, "t_end": T0 + 3 * SLOT + 120.0,
            "plan": {"1": {"kind": "http500", "at": 1}}}])
        rr = res["runs"][0]
        rq = reqs_of(out)
        n = collections.Counter(r["j"] for r in rq)
        t5 = min((r["t"] for r in rq if r["j"] == 1), default=None)
        during = [r for r in rq if t5 is not None and t5 < r["t"] < t5 + 900.0]
        s2 = sorted(r["t"] for r in rq if r["j"] == 2)
        s3 = sorted(r["t"] for r in rq if r["j"] == 3)
        rows = slot_rows(out)
        bar = [x for x in rr["alerts"] if "due again by the files" in x]
        c = collections.OrderedDict()
        c["E1"] = (n[1] == 1 and not during, "slot 1: %d request(s), the 500 at +%s s after slot 2's due time; requests "
                   "in the 900 s after it: %d" % (n[1], None if t5 is None else round(t5 - (T0 + 2 * SLOT), 1),
                                                  len(during)))
        c["E2"] = (n[2] == 4 and t5 is not None and bool(s2) and t5 + 900.0 <= s2[0] <= t5 + 920.0,
                   "slot 2: %d requests, the first %s s after the hold's end" % (
                       n[2], None if not s2 or t5 is None else round(s2[0] - (t5 + 900.0), 1)))
        c["E3"] = (rows.get(2) == ["begun", "ok"], "slot 2's rows in slots.tsv %s" % rows.get(2))
        c["E4"] = (not bar, "alerts that a slot is due again by the files: %d" % len(bar))
        c["E5"] = (n[3] == 4 and bool(s3) and 0.0 <= s3[0] - (T0 + 3 * SLOT) <= 20.0,
                   "slot 3: %d requests, the first %s s after due" % (
                       n[3], None if not s3 else round(s3[0] - (T0 + 3 * SLOT), 1)))
        return c, {"ticks": rr["ticks"], "requests": dict(n), "code": res["code"]}

    def scen_f(self, code, label):
        out = os.path.join(self.work, "f-%s" % label)
        res = self.child(code, "f-%s" % label, [{
            "name": "f", "out": out, "t_start": T0 + SLOT - 20.0, "t_end": T0 + 4 * SLOT + 120.0,
            "plan": {"2": {"kind": "raise_nostop", "at": 2}}}])
        rr = res["runs"][0]
        rq = reqs_of(out)
        n = collections.Counter(r["j"] for r in rq)
        tf = [r["t"] for r in rq if r["j"] == 2 and r["n"] == 2]
        t_f = tf[0] if tf else None
        later2 = [r for r in rq if r["j"] == 2 and t_f is not None and r["t"] > t_f]
        rows = slot_rows(out)
        notes = [ln.rstrip("\n").split("\t") for ln in open(os.path.join(out, "fetch", "slots.tsv"), encoding="utf-8")
                 if ln.startswith("2\tfault\t")]
        al2 = [x for x in rr["alerts"] if x.startswith("slot 2:")]
        first = {j: min((r["t"] for r in rq if r["j"] == j), default=None) for j in (3, 4)}
        c = collections.OrderedDict()
        c["F1"] = (any("STOP could NOT be written" in x and "NOT stopped" in x for x in al2) and
                   not any("STOP written" in x for x in al2), "slot 2's alerts: %s" % [x[:150] for x in al2])
        c["F2"] = (rows.get(2) == ["begun", "fault"] and len(notes) == 1 and "NOT stopped" in notes[0][3],
                   "slot 2's rows %s; its fault row's note says NOT stopped: %s" % (
                       rows.get(2), bool(notes) and "NOT stopped" in notes[0][3]))
        c["F3"] = (rr["stop"] is None and t_f is not None and not later2,
                   "STOP at the end %s; requests for slot 2 after the fault %d" % (rr["stop"] is not None, len(later2)))
        c["F4"] = (n[3] == 4 and n[4] == 4 and all(
            first[j] is not None and 0.0 <= first[j] - (T0 + j * SLOT) <= 20.0 for j in (3, 4)),
            "slots 3 and 4: %d and %d requests, first %s s after due" % (
                n[3], n[4], [None if first[j] is None else round(first[j] - (T0 + j * SLOT), 1) for j in (3, 4)]))
        st2 = (rr.get("st_slots") or {}).get("2", {}).get("status")
        c["F5"] = (st2 == "ended", "the companion's status of slot 2: %s" % st2)
        return c, {"ticks": rr["ticks"], "requests": dict(n), "code": res["code"]}

    def scen_b(self, code, label, b):
        kind, at, exc = self.BKINDS[b]
        out = os.path.join(self.work, "%s-%s" % (b, label))
        res = self.child(code, "%s-%s" % (b, label), [{
            "name": b, "out": out, "t_start": T0 + SLOT - 20.0, "t_end": T0 + 4 * SLOT + 120.0,
            "plan": {"2": {"kind": kind, "at": at}}}])
        rr = res["runs"][0]
        rq = reqs_of(out)
        tf = [r["t"] for r in rq if r["j"] == 2 and r["n"] == at]
        t_f = tf[0] if tf else None
        later = [r for r in rq if t_f is not None and r["t"] > t_f]
        rows = slot_rows(out)
        al = [x for x in rr["alerts"] if "slot 2" in x and exc in x]
        c = collections.OrderedDict()
        c["B1"] = (rr["stop"] is not None and exc in rr["stop"], "fetch/STOP %s" % (
            "absent" if rr["stop"] is None else "present, naming %s: %s" % (exc, exc in rr["stop"])))
        c["B2"] = (bool(al), "alerts naming slot 2 and %s: %d (of %d alerts)" % (exc, len(al), len(rr["alerts"])))
        c["B3"] = (t_f is not None and not later, "requests after the fault (at +%s s): %d, over %d ticks" % (
            None if t_f is None else round(t_f - T0, 1), len(later),
            int((T0 + 4 * SLOT + 120.0 - (t_f or T0)) // TICK)))
        c["B4"] = (rows.get(2) == ["begun", "fault"], "slot 2's rows in slots.tsv %s" % rows.get(2))
        c["B5"] = (sum(1 for r in rq if r["j"] == 1) == 4 and all(r["t"] < (t_f or 0) for r in rq if r["j"] == 1),
                   "slot 1: %d requests, before the fault" % sum(1 for r in rq if r["j"] == 1))
        return c, {"ticks": rr["ticks"], "requests": len(rq), "code": res["code"]}

    # ------------------------------------------------------------------ (d)
    def runs_d(self, n_random):
        runs = []
        for kind in KINDS_D:
            runs.append({"name": "fixed-%s" % kind, "out": os.path.join(self.work, "d-fixed-%s" % kind),
                         "t_start": T0, "t_end": T0 + 86400.0 + 120.0, "person": 1800.0,
                         "plan": {str(j): {"kind": kind, "at": (j - 1) % 4 + 1} for j in range(1, 9)}})
        runs.append({"name": "fixed-catchup-hold", "out": os.path.join(self.work, "d-fixed-catchup-hold"),
                     "t_start": T0, "t_end": T0 + 86400.0 + 120.0, "person": 1800.0,
                     "downs": [[T0 + k * SLOT - 60.0, T0 + (k + 1) * SLOT - 300.0] for k in (1, 4, 6)],
                     "plan": {str(j): {"kind": "http500" if j in (1, 4, 6) else "ok", "at": 1} for j in range(1, 9)}})
        for s in range(1, n_random + 1):
            g = random.Random(1000 + s)
            dn = []
            for _ in range(g.randint(0, 2)):
                x = g.uniform(T0, T0 + 86400.0)
                dn.append([x, x + g.uniform(30.0, 12600.0)])
            runs.append({"name": "random-%d" % s, "out": os.path.join(self.work, "d-random-%d" % s),
                         "t_start": T0, "t_end": T0 + 86400.0 + 120.0,
                         "person": g.choice([None, g.uniform(600.0, 7200.0)]),
                         "restarts": sorted(g.uniform(T0, T0 + 86400.0) for _ in range(g.randint(0, 3))),
                         "downs": dn,
                         "plan": {str(j): {"kind": g.choice(KINDS_D), "at": g.randint(1, 4)} for j in range(1, 9)}})
        return runs

    def judge_d(self, r, res):
        rq = reqs_of(r["out"])
        per = collections.Counter(q["j"] for q in rq)
        rows = slot_rows(r["out"])
        d = {"D1": max([v for j, v in per.items() if j is not None] or [0]) <= 4,
             "D2": len(rq) <= 32,
             "D3": all(q["j"] is not None for q in rq),
             "D4": not any(q["stop"] for q in rq),
             "D5": all(q["j"] is not None and q["t"] >= T0 + q["j"] * SLOT for q in rq),
             "D6": all(v.count("begun") <= 1 for v in rows.values())}
        return d, len(rq), max([v for j, v in per.items() if j is not None] or [0]), per


def mode_run(cfg, a):
    sys.path.insert(0, HERE)
    import h_lib as H
    import q_lib as Q
    Q.below_normal()
    cpu = H.CpuAccount("q_fix_%s" % a.tag, os.path.join(cfg["scratch"], "cpu.tsv"))
    log = Q.open_log(cfg, "q_fix", SCRIPT, CRIT, extra=[os.path.join(HERE, m) for m in ("q_fetch.py", "q_win.py")])
    P = Parent(cfg, a, log)
    old = os.path.abspath(a.old)
    okold = sha(os.path.join(old, "q_win.py")) == OLD_SHA["q_win.py"] and sha(
        os.path.join(old, "q_fetch.py")).startswith(OLD_SHA["q_fetch.py"])
    kept = os.path.join(cfg["repo"], "studies", "debris-q", "scripts")
    same = open(os.path.join(old, "q_win.py"), "rb").read() == open(os.path.join(kept, "q_win.f4cb9a9968c0.py"),
                                                                     "rb").read() and \
        open(os.path.join(old, "q_fetch.py"), "rb").read() == open(os.path.join(kept, "q_fetch.28b61899f385.py"),
                                                                   "rb").read()
    log.check(okold and same, "(c) the old code: q_win.py %s, q_fetch.py %s (Q3's companion log names q_win f4cb9a99, "
              "q_fetch 28b61899); byte-equal to the repository's kept copies scripts/q_win.f4cb9a9968c0.py and "
              "q_fetch.28b61899f385.py: %s" % (sha(os.path.join(old, "q_win.py"))[:16],
                                              sha(os.path.join(old, "q_fetch.py"))[:16], same))
    fix1 = os.path.abspath(a.fix1) if a.fix1 else None
    if fix1:
        okf = sha(os.path.join(fix1, "q_win.py")).startswith("a653a464d6db2c29") and sha(
            os.path.join(fix1, "q_fetch.py")).startswith("7a77eaee145b83eb")
        samef = open(os.path.join(fix1, "q_win.py"), "rb").read() == open(
            os.path.join(kept, "q_win.a653a464d6db.py"), "rb").read() and open(
            os.path.join(fix1, "q_fetch.py"), "rb").read() == open(os.path.join(kept, "q_fetch.7a77eaee145b.py"),
                                                                    "rb").read()
        log.check(okf and samef, "(e) the fix-1 code: q_win.py %s, q_fetch.py %s; byte-equal to the kept copies "
                  "scripts/q_win.a653a464d6db.py and q_fetch.7a77eaee145b.py: %s" % (
                      sha(os.path.join(fix1, "q_win.py"))[:16], sha(os.path.join(fix1, "q_fetch.py"))[:16], samef))
    log.w("the new code: q_win.py %s, q_fetch.py %s" % (sha(os.path.join(HERE, "q_win.py"))[:16],
                                                       sha(os.path.join(HERE, "q_fetch.py"))[:16]))
    scen = [("a", 1), ("a", 3), ("b", "b1"), ("b", "b2"), ("b", "b3")]
    oldfail = []
    plan_runs = [("new", HERE, scen + [("e", None), ("f", None)]), ("old", old, scen)]
    if fix1:
        plan_runs.append(("fix1", fix1, [("e", None)]))
    if a.d_only:
        plan_runs = []
        log.w("--d-only %s: (a) to (c), (e) and (f) not run here (q_fix.002 stands for them)" % a.d_only)
    for label, code, sc in plan_runs:
        for kind, x in sc:
            t1 = time.time()
            if kind == "e":
                c, info = P.scen_e(code, label)
                nm, key = "(e) a hold after a catch-up", "E2"
            elif kind == "f":
                c, info = P.scen_f(code, label)
                nm, key = "(f) STOP not writable", "F1"
            elif kind == "a":
                c, info = P.scen_a(code, label, x)
                nm, key = "(a) kill after request %d" % x, "A2"
            else:
                c, info = P.scen_b(code, label, x)
                nm, key = "(b) %s %s" % (x, P.BKINDS[x][0]), "B3"
            for k, (ok, msg) in c.items():
                log.w("  %s %s %s: %s %s" % (label, nm, k, "pass" if ok else "FAIL", msg))
            allok = all(ok for ok, _ in c.values())
            log.w("  %s %s: %s; %s; %.1f s" % (label, nm, "PASS" if allok else "FAIL", json.dumps(
                {k: v for k, v in info.items() if k != "code"}), time.time() - t1))
            if label == "new":
                log.check(allok, "%s on the new code: %s" % (nm, ", ".join(
                    "%s %s" % (k, "pass" if ok else "FAIL") for k, (ok, _) in c.items())))
            else:
                bad = [k for k, (ok, _) in c.items() if not ok]
                oldfail.append(not allok and key in bad)
                log.check(not allok and key in bad, "(%s) %s on the %s code FAILS as it must: failed %s (%s among "
                          "them: %s)" % ("c" if label == "old" else "e", nm, "old" if label == "old" else "fix-1",
                                         bad, key, c[key][1]))
            log.w("    code: %s" % {m: v[:16] for m, v in info["code"].items()})
    # (d)
    runs = P.runs_d(a.random)
    if a.d_only:
        runs = [r for r in runs if r["name"] in a.d_only.split(",")]
    t1 = time.time()
    res = P.child(HERE, "d", runs)
    log.w("(d) %d runs in one child, %.1f s of wall; code %s" % (len(runs), time.time() - t1,
                                                                {m: v[:16] for m, v in res["code"].items()}))
    allok, worst_slot, worst_tot = True, 0, 0
    agg = collections.Counter()
    for r, rr in zip(runs, res["runs"]):
        d, n, mx, per = P.judge_d(r, rr)
        ok = all(d.values())
        allok &= ok
        worst_slot, worst_tot = max(worst_slot, mx), max(worst_tot, n)
        agg["kills"] += rr["kills"]
        agg["starts"] += rr["starts"]
        agg["removals"] += rr["removals"]
        agg["fired"] += sum(rr["fired"].values())
        nonempty = True
        if r["name"] == "fixed-ok":
            nonempty = n == 32 and all(per[j] == 4 for j in range(1, 9))
        elif r["name"] == "fixed-catchup-hold":
            nonempty = all(per[j] == 4 for j in (2, 5, 7)) and sum(rr["fired"].values()) >= 3
        elif r["name"].startswith("fixed-"):
            nonempty = sum(rr["fired"].values()) >= 1
        allok &= nonempty
        log.w("  (d) %-20s %s: requests %2d, most in a slot %d, faults fired %d, kills %d, process starts %d, STOP "
              "removed %d, STOP at the end %s; %s%s" % (
                  r["name"], "pass" if ok and nonempty else "FAIL", n, mx, sum(rr["fired"].values()), rr["kills"],
                  rr["starts"], rr["removals"], rr["stop"] is not None,
                  " ".join("%s %s" % (k, "ok" if v else "FAIL") for k, v in d.items()),
                  "" if nonempty else "; EMPTY (the planted fault did not fire, or the ok run is short)"))
    log.check(allok, "(d) the bound over %d simulated days (%d fixed paths, %d random): the most requests in a slot "
              "%d (at most 4), in a day %d (at most 32); D1-D6 hold in every run; the all-ok run 32 requests; every "
              "fixed path's fault fired; in all %d faults fired, %d kills, %d process starts, %d STOP removals" % (
                  len(runs), len(KINDS_D), a.random, worst_slot, worst_tot, agg["fired"], agg["kills"], agg["starts"],
                  agg["removals"]))
    log.w("records: <scratch>/fix-%s (specs, results, each run's fetch/ and reqlog.jsonl)" % a.tag)
    rc = log.close()
    cpu.close("q_fix %s" % a.tag)
    return rc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["run", "child"])
    ap.add_argument("--cfg")
    ap.add_argument("--tag")
    ap.add_argument("--old")
    ap.add_argument("--fix1", default=None, help="a folder holding the fix-1 tests/ (q_win a653a464, q_fetch 7a77eaee)")
    ap.add_argument("--d-only", default=None, help="only these (d) runs, by name, comma-separated")
    ap.add_argument("--random", type=int, default=12)
    ap.add_argument("--code")
    ap.add_argument("--spec")
    a = ap.parse_args()
    if a.mode == "child":
        return child(a)
    sys.path.insert(0, HERE)
    import q_lib as Q
    return mode_run(Q.cfg_load(a.cfg), a)


if __name__ == "__main__":
    sys.exit(main())
