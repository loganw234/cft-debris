"""q_q1.py - cft-debris DEBRIS-Q: gate Q1 on the desktop (DEBRIS-Q's plan, "The gates", Q1 and its controls): the whole
v1.0 service at small scale on the software executor, functional only (no timing is taken), each criterion written
here before its data and asserted in code.

cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-Q, 2026-12-14.

usage: python -I -B tests/q_q1.py <e|L|sig|cq1> --cfg CFG.json --tag TAG [--stage <Q1 stage in/>] [--of <L's tag>]
  e    Q1 (e) and C-Q3: the fetcher against the stub's planted faults (no service; near zero CPU, ~45 min of wall)
  L    Q1 (a) to (d), (f) live, (g), (h), (i) and C-Q5: the service, its companion and the stub on 64 objects
  sig  the SIGTERM control (C-SIG): the same raised signal with SIG_IGN installed in place of the handler
  cq1  C-Q1: one bit flipped in a checkpoint record; the restart's comparison must stop that track (a copy of L's root)
  (C-Q2, a planted lane change in a card-shaped record that the replay must report, runs in L after the run)
At most 4 processes of DEBRIS-Q's run at once: this script (the stub and, in L, the companion run as its threads; the
companion's code is tests/q_win.py's Companion, unchanged), the service, the service's n_run, and one child of the
companion (Java or a replay's n_run). This script runs at below-normal priority, and its children inherit it.
"""
import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h_lib as H  # noqa: E402
import m_lib as L  # noqa: E402
import q_fetch as F  # noqa: E402
import q_lib as Q  # noqa: E402
import q_stub as S  # noqa: E402

SCRIPT = os.path.abspath(__file__)
HSLOTS = ("debris-h", "box", "r2", "svc", "fetch")

CRIT_E = """Q1 (e) and C-Q3, the fetcher (tests/q_fetch.py's rules) against the stub (tests/q_stub.py, 127.0.0.1 only), slot
length 60 s and spacing 1 s (a test's), the stub's script: slot 1 DEBRIS-H's slot01 as recorded; slot 2 HTTP 500 for
fengyun-1c-debris; slot 3 slot03; slot 4 HTTP 503 for stations; slot 5 slot05; slot 6 no response for iridium-33-debris
(the stub sleeps 75 s; the client's limit is 60 s); slot 7 a body that fails its check for cosmos-2251-debris; slot 8
slot08; slot 9 HTTP 429 for stations; then (a person's word, simulated here and logged) the STOP file is renamed and
the next slot is served: slot 10 HTTP 403 for fengyun-1c-debris (C-Q3); then one more slot's time passes.
Asserted, each from requests.tsv, slots.tsv, the stub's own log and the alerts:
 E1 slots 1, 3, 5 and 8 ok, 4 bodies each, kept, each body's SHA-256 the recorded file's;
 E2 the 500 and the 503 each end their slot (no request after them in it), each alerts, and the next request comes
    900 s or more after each (the 15-minute hold), and the slot after each is made;
 E3 the no response ends its slot (no STOP), alerts, and the next slot is made;
 E4 the bad body is kept as rejected-gp-<group>.body, ends its slot (no STOP), alerts, and the next slot is made;
 E5 the 429 writes STOP and alerts; no request is made while STOP exists;
 C-Q3 the 403 writes STOP and alerts; the stub sees no request after it while STOP exists (one slot's time later);
 E6 every request carried the generic User-Agent, and went to 127.0.0.1 only; each slot at most once.
"""


def red(cfg):
    return cfg


def wait_until(t):
    while time.time() < t:
        time.sleep(min(1.0, max(0.05, t - time.time())))


def start_stub(script, d):
    os.makedirs(d, exist_ok=True)
    st = S.State(script, d)
    srv = S.ThreadingHTTPServer(("127.0.0.1", 0), S.make_handler(st))
    srv.daemon_threads = True
    with open(os.path.join(d, "requests.tsv"), "ab") as f:
        f.write(("# q_stub (in q_q1's process) sha256 %s; 127.0.0.1:%d; started %.3f\n# t\tslot\tpath\toutcome\tbytes\t"
                 "sha256\tuser_agent\n" % (H.sha256(os.path.join(HERE, "q_stub.py")), srv.server_address[1],
                                           time.time())).encode("utf-8"))
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    return srv, "http://127.0.0.1:%d/NORAD/elements/gp.php" % srv.server_address[1]


def stub_log(d):
    out = []
    for ln in open(os.path.join(d, "requests.tsv"), encoding="utf-8"):
        if ln.startswith("#"):
            continue
        q = ln.rstrip("\n").split("\t")
        out.append({"t": float(q[0]), "slot": int(q[1]), "path": q[2], "outcome": q[3], "ua": q[6] if len(q) > 6 else ""})
    return out


def mode_e(cfg, a):
    log = Q.open_log(cfg, "q1_e", SCRIPT, CRIT_E, extra=[os.path.join(HERE, m) for m in ("q_fetch.py", "q_stub.py")])
    out = os.path.join(cfg["dq"], "q1", "e-%s" % a.tag)
    if os.path.exists(out):
        raise SystemExit("the folder exists: a new tag each time")
    hs = os.path.join(cfg["ledger"], *HSLOTS)
    src = lambda j: os.path.join(hs, "slot%02d" % j)  # noqa: E731
    script = {"slots": [{"src": src(1)}, {"src": src(2), "fault": {"group": "fengyun-1c-debris", "kind": "500"}},
                        {"src": src(3)}, {"src": src(4), "fault": {"group": "stations", "kind": "503"}},
                        {"src": src(5)}, {"src": src(6), "fault": {"group": "iridium-33-debris", "kind": "timeout"}},
                        {"src": src(7), "fault": {"group": "cosmos-2251-debris", "kind": "bad"}},
                        {"src": src(8)}, {"src": src(9), "fault": {"group": "stations", "kind": "429"}},
                        {"src": src(10), "fault": {"group": "fengyun-1c-debris", "kind": "403"}},
                        {"src": src(11)}]}
    os.makedirs(out)
    sp = os.path.join(out, "stub-script.json")
    H.write_new(sp, json.dumps(script, indent=1).encode("ascii"))
    srv, base = start_stub(script, os.path.join(out, "stub"))
    log.w("stub on %s (127.0.0.1 only); script sha256 %s" % (base, H.sha256(sp)))
    fd = os.path.join(out, "fetch")
    seed_files = {g: os.path.join(cfg["downloads"], "gp-%s-SH0" % g, "gp-%s-SH0.csv" % g) for g in H.GROUPS}
    slot_s, spacing = 60.0, 1.0
    t0 = time.time()
    alerts = []
    person = None
    nstop = 0
    held_logged = set()
    while True:
        now = time.time()
        j = F.due_slot(fd, t0, slot_s, now)
        if j is not None:
            st, note, al = F.run_slot(fd, j, t0, seed_files, base=base, slot_s=slot_s, spacing_s=spacing)
            if st == "held":
                if j not in held_logged:
                    log.w("slot %d at +%.0f s: held (%s)" % (j, now - t0, note))
                    held_logged.add(j)
            else:
                log.w("slot %d at +%.0f s: %s %s" % (j, now - t0, st, note))
            alerts += al
            for x in al:
                log.w("ALERT %s" % x)
            if st == "stopped":
                nstop += 1
                if nstop == 1:
                    # a person's word, simulated: the STOP file renamed (never deleted), so that the next slot may be made
                    os.replace(os.path.join(fd, "STOP"), os.path.join(fd, "STOP.removed-by-q1.%d" % time.time_ns()))
                    person = time.time()
                    log.w("PERSON (simulated, the test's own act): fetch/STOP renamed after the 429, so that the next "
                          "slot may be made")
                else:
                    stop2 = time.time()
                    break
        time.sleep(0.5)
    # one more slot's time with STOP present: no request may be made
    wait_until(stop2 + slot_s + 5)
    j = F.due_slot(fd, t0, slot_s, time.time())
    st, note, al = F.run_slot(fd, j, t0, seed_files, base=base, slot_s=slot_s, spacing_s=spacing)
    log.w("slot %s after the 403: %s %s" % (j, st, note))
    srv.shutdown()
    reqs = F.read_requests(fd)
    rows = F.read_slots(fd)
    made = [q for q in rows if q[1] != "missed"]
    log.w("slots made, in order (the k-th answers the stub's script entry k): %s; missed (not attempted, a later slot due "
          "when a request could be made): %s" % ([(int(q[0]), q[1]) for q in made],
                                                 [int(q[0]) for q in rows if q[1] == "missed"]))
    sl = stub_log(os.path.join(out, "stub"))
    rq = lambda q: [x for x in reqs if int(x[0]) == int(q[0])]  # noqa: E731
    ok_n = len(made) == 10
    log.check(ok_n, "10 slots made (the script's 10 entries before the 403's STOP): %d" % len(made))
    if not ok_n:
        return log.close()
    # E1
    ok1 = True
    for k, hj in ((0, 1), (2, 3), (4, 5), (7, 8)):
        rr = rq(made[k])
        good = made[k][1] == "ok" and len(rr) == 4 and all(q[4] == "200" and q[13] == "kept" for q in rr)
        same = all(L.sha256_file(os.path.join(fd, q[9])) == L.sha256_file(os.path.join(src(hj), os.path.basename(q[9])))
                   for q in rr) if good else False
        log.w("E1 made slot %d (slot %s): %s, %d requests, bodies equal to DEBRIS-H's slot%02d files: %s" % (
            k + 1, made[k][0], made[k][1], len(rr), hj, same))
        ok1 &= good and same
    log.check(ok1, "E1 the script's ok slots made, 4 bodies each, kept, each the recorded file's bytes")

    def stub_at(outcome):
        """the stub's own entry for a planted fault (its index in the stub's log): what came after it is read on the
        stub's log, entry after entry (the fetcher's request times are taken before sending, a few ms earlier than the
        stub's; comparing the two clocks' entries counted the fault itself as a later request: q1_e.001's defect)"""
        ix = [i for i, x in enumerate(sl) if x["outcome"] == outcome]
        return ix[0] if len(ix) == 1 else None
    ok2 = True
    for k, code in ((1, "500"), (3, "503")):
        rr = rq(made[k])
        last = rr[-1]
        ie = stub_at("planted HTTP %s" % code)
        gap = (sl[ie + 1]["t"] - sl[ie]["t"]) if ie is not None and ie + 1 < len(sl) else None
        ok = last[4] == code and made[k][1] == "http%s" % code and gap is not None and gap >= 900.0 and \
            made[k + 1][1] == "ok" and any(("HTTP %s" % code) in x for x in alerts)
        log.w("E2 made slot %d (slot %s): %d requests, the last HTTP %s; on the stub's log the next request came %.1f s "
              "after it; the next slot made %s" % (k + 1, made[k][0], len(rr), last[4], gap if gap is not None else -1,
                                                   made[k + 1][1]))
        ok2 &= ok
    log.check(ok2, "E2 the 500 and the 503 each end their slot and alert; the next request 900 s or more later; the "
              "slot after each made")
    rr6 = rq(made[5])
    ok3 = made[5][1] == "noresponse" and rr6[-1][4] == "noresponse" and made[6][1] == "body" and \
        any("no response" in x for x in alerts) and len(rr6[-1]) > 16 and rr6[-1][16].startswith("the slot ends")
    log.check(ok3, "E3 the no response ends its slot (%s, %d requests) with an alert and no STOP; the next slot made "
              "(%s)" % (made[5][1], len(rr6), made[6][1]))
    rr7 = rq(made[6])
    ok4 = made[6][1] == "body" and rr7[-1][13] == "rejected" and os.path.exists(
        os.path.join(fd, "slot%02d" % int(made[6][0]), "rejected-gp-cosmos-2251-debris.body")) and made[7][1] == "ok" \
        and any("fails its check" in x for x in alerts)
    log.check(ok4, "E4 the bad body kept as rejected, its slot ended (%s) with an alert; the next slot made (%s)" % (
        made[6][1], made[7][1]))
    rr9 = rq(made[8])
    i429 = stub_at("planted HTTP 429")
    ok5 = made[8][1] == "stopped" and rr9[-1][4] == "429" and any("HTTP 429" in x for x in alerts) and \
        person is not None and i429 is not None and not [x for x in sl[i429 + 1:] if x["t"] < person]
    log.check(ok5, "E5 the 429 wrote STOP and alerted; no request while STOP existed (until the simulated person's word)")
    rr10 = rq(made[9])
    i403 = stub_at("planted HTTP 403")
    t403 = sl[i403]["t"] if i403 is not None else time.time()
    later = sl[i403 + 1:] if i403 is not None else ["?"]
    okc = made[9][1] == "stopped" and rr10[-1][4] == "403" and any("HTTP 403" in x for x in alerts) and \
        os.path.exists(os.path.join(fd, "STOP")) and not later and st == "refused"
    log.check(okc, "C-Q3 (control) the 403 wrote STOP and alerted; the stub saw %d requests after it, over one slot's "
              "time and more (%.0f s); the next slot was refused: %s" % (len(later), time.time() - t403, note))
    ua = {x["ua"] for x in sl}
    per = {}
    for q in reqs:
        per.setdefault(int(q[0]), []).append(q[1])
    once = all(len(v) == len(set(v)) for v in per.values())
    log.check(ua == {F.UA} and all(q[2].startswith(base) for q in reqs) and once, "E6 the User-Agent %s; every URL on "
              "127.0.0.1; each group at most once a slot: %s" % (sorted(ua), once))
    log.w("records: <ledger>/debris-q/q1/e-%s (fetch/, stub/)" % a.tag)
    return log.close()


# ------------------------------------------------------------------ the service, driven as the lead drives it

KERNEL = None


def pid_running(pid):
    """Windows: True while the process runs (a handle opened by PID and waited on for 0 ms)."""
    import ctypes
    global KERNEL
    if KERNEL is None:
        KERNEL = ctypes.WinDLL("kernel32", use_last_error=True)
        KERNEL.OpenProcess.restype = ctypes.c_void_p
        KERNEL.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
        KERNEL.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        KERNEL.WaitForSingleObject.restype = ctypes.c_uint32
        KERNEL.CloseHandle.argtypes = [ctypes.c_void_p]
    h = KERNEL.OpenProcess(0x1000 | 0x00100000, False, pid)     # QUERY_LIMITED_INFORMATION | SYNCHRONIZE
    if not h:
        return False
    r = KERNEL.WaitForSingleObject(h, 0)
    KERNEL.CloseHandle(h)
    return r == 0x102                                            # WAIT_TIMEOUT: still running


class Svc:
    """One run folder's service. init and start are processes (the stage's tests/q_svc.py, the lead's bytes); stop,
    pause and resume are q_svc.py's own command functions called in this process (the same code as the commands; no
    fifth process of DEBRIS-Q's)."""

    def __init__(self, root, run, log):
        self.root, self.run, self.log = root, run, log
        self.rd = os.path.join(root, run)
        self.svcpy = os.path.join(root, "in", "tests", "q_svc.py")
        self.proc, self.n, self.logs, self.pids = None, 0, {}, {}

    def init(self, args):
        argv = [sys.executable, "-I", "-B", self.svcpy, "init", self.root, self.run] + [str(x) for x in args]
        r = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        out = r.stdout.decode("utf-8", "replace").strip().splitlines()
        self.log.w("INIT %s (exit %d): %s" % (self.run, r.returncode, " | ".join(out[-4:]).replace(self.root, "<root>")))
        if r.returncode:
            raise SystemExit("init failed")
        self.cfg = json.load(open(os.path.join(self.rd, "service.json"), encoding="ascii"))

    def start(self):
        self.n += 1
        f = open(os.path.join(self.rd, "start%02d.console.txt" % self.n), "xb")
        self.proc = subprocess.Popen([sys.executable, "-I", "-B", self.svcpy, "start", self.root, self.run], stdout=f,
                                     stderr=subprocess.STDOUT)
        f.close()
        self.pids[self.n] = self.proc.pid
        self.log.w("START %s #%d: the service's pid %d" % (self.run, self.n, self.proc.pid))
        return self.proc

    def logpath(self, n=None):
        n = n or self.n
        if n in self.logs:
            return self.logs[n]
        pid = self.pids.get(n)
        p = os.path.join(self.rd, "logs", "starts.tsv")
        if pid is None or not os.path.exists(p):
            return None
        for ln in open(p, encoding="utf-8"):
            q = ln.rstrip("\n").split("\t")
            if len(q) >= 4 and int(q[1]) == pid:
                self.logs[n] = os.path.join(self.rd, "logs", "qsvc.%03d.log" % int(q[3].split()[1]))
                return self.logs[n]
        return None

    def lines(self, n=None):
        p = self.logpath(n)
        if not p or not os.path.exists(p):
            return []
        return open(p, encoding="utf-8").read().splitlines()

    def wait_line(self, pat, timeout, after=0, n=None):
        """the index and text of the first line from index `after` holding `pat` (a substring), or (None, None)"""
        t0 = time.time()
        while True:
            ended = self.proc is not None and self.proc.poll() is not None
            ls = self.lines(n)
            for i in range(after, len(ls)):
                if pat in ls[i]:
                    return i, ls[i]
            if ended or time.time() - t0 > timeout:
                return None, None
            time.sleep(0.2)

    def ctl(self, cmd):
        import q_svc as SV
        ns = argparse.Namespace(run=self.rd)
        return {"stop": SV.cmd_stop, "pause": SV.cmd_pause, "resume": SV.cmd_resume}[cmd](ns)

    def wait_exit(self, timeout):
        try:
            return self.proc.wait(timeout)
        except subprocess.TimeoutExpired:
            return None

    def manifest(self):
        rows = []
        p = os.path.join(self.rd, "manifest.tsv")
        if not os.path.exists(p):
            return rows
        for ln in open(p, encoding="ascii"):
            if ln.startswith("#") or not ln.strip():
                continue
            q = ln.rstrip("\n").split("\t")
            if len(q) == 18:
                rows.append({"track": q[1], "piece": int(q[2]), "attempt": int(q[3]), "record": q[4], "sha": q[5],
                             "kind": q[13]})
        return rows

    def count(self, track):
        return len({r["piece"] for r in self.manifest() if r["track"] == track and r["kind"] == "run"})

    def wait_pieces(self, track, k, timeout):
        t0 = time.time()
        while time.time() - t0 < timeout:
            if self.count(track) >= k:
                return True
            if self.proc is not None and self.proc.poll() is not None:
                return self.count(track) >= k
            time.sleep(0.5)
        return False

    def status(self):
        return json.load(open(os.path.join(self.rd, "status.json"), encoding="ascii"))

    def tsv(self, name):
        p = os.path.join(self.rd, name)
        if not os.path.exists(p):
            return []
        return [ln.rstrip("\n").split("\t") for ln in open(p, encoding="utf-8") if ln.strip() and not ln.startswith("#")]


def make_root(stage, root, log):
    if os.path.exists(root):
        raise SystemExit("the root %s exists: a new tag each time" % root)
    n, bad, unl = L.expected_check(stage)
    if bad or unl or not n:
        raise SystemExit("the stage does not match its EXPECTED.sha256")
    shutil.copytree(stage, os.path.join(root, "in"))
    n2, bad2, unl2 = L.expected_check(os.path.join(root, "in"))
    log.check(n2 == n and not bad2 and not unl2, "root <root>: the stage copied, %d files, EXPECTED.sha256 %s, each "
              "file matching" % (n2, H.sha256(os.path.join(root, "in", "EXPECTED.sha256"))))
    tests = {x: H.sha256(os.path.join(root, "in", "tests", x)) for x in ("q_svc.py", "m_lib.py", "h_lib.py")}
    same = all(tests[x] == H.sha256(os.path.join(HERE, x)) for x in tests)
    log.check(same, "the stage's q_svc.py, m_lib.py and h_lib.py are this tests/ folder's (q_svc.py %s)" % tests["q_svc.py"])


def launched(line):
    """(track, piece) from a service's LAUNCH line"""
    q = line.split(" LAUNCH ", 1)[1].split(":")[0].split()
    return q[0], int(q[1][1:])


# ------------------------------------------------------------------ mode sig: the SIGTERM control (C-SIG)

CRIT_SIG = """C-SIG, the control of Q1 (c) (the dispatch's correction: a control must show that the handler is what stopped
the piece): a run folder initialised with --test-sigterm ignore, which installs SIG_IGN for SIGTERM in place of the
service's handler (nothing else differs), one track Q64:fp64:24, 3 pieces, unpaced, on the desktop's software n_run;
while piece 0's n_run runs, the file TEST_SIGTERM makes the service raise SIGTERM in its own process (as in (c)).
Asserted: the service logs the raised signal with "the handler installed: ignore"; it logs no "STOP signal" line;
pieces 1 and 2 are launched after the signal and all 3 pieces are recorded; the service ends with END, exit 0, and a
final status with no stop. (In (c) the same raise with the handler stops the service after the running piece.)
"""


def mode_sig(cfg, a):
    log = Q.open_log(cfg, "q1_sig", SCRIPT, CRIT_SIG)
    root = os.path.join(cfg["scratch"], "q1sig-%s" % a.tag)
    make_root(a.stage, root, log)
    s = Svc(root, "sig", log)
    s.init(["--stage", "in", "--track", "Q64:fp64:24", "--pieces", 3, "--clock", "unpaced", "--test",
            "--test-sigterm", "ignore", "--nrun", os.path.join(cfg["bin"], "n_run.exe")])
    s.start()
    i, ln = s.wait_line(" run: n_run pid ", 120)
    if i is None:
        log.check(False, "piece 0 launched")
        return log.close()
    H.write_new(os.path.join(s.rd, "TEST_SIGTERM"), b"q1 sig\n")
    log.w("TEST_SIGTERM written while %s" % ln.split(" ", 2)[2])
    j, lt = s.wait_line("TEST: SIGTERM raised", 60, after=i)
    rc = s.wait_exit(600)
    ls = s.lines()
    stop_lines = [x for x in ls if "STOP signal" in x or "STOP requested" in x]
    launches_after = [x for x in ls[(j or 0):] if " run: n_run pid " in x]
    st = s.status()
    pieces = s.count("Q64")
    log.w("the service's log: %s" % (lt or "no TEST line").split(" ", 2)[-1])
    log.check(j is not None and "the handler installed: ignore" in lt, "the service raised SIGTERM in its own process "
              "with SIG_IGN installed")
    log.check(not stop_lines, "no STOP line: %s" % (stop_lines or "none"))
    log.check(len(launches_after) == 2 and pieces == 3, "after the signal pieces 1 and 2 launched (%d launches) and 3 "
              "pieces recorded (%d)" % (len(launches_after), pieces))
    log.check(rc == 0 and st["final"] and st["stop_kind"] is None and st["tracks"]["Q64"]["state"] == "done" and
              any(x.endswith("EXIT 0") for x in ls) and any(" END: " in x for x in ls),
              "the service ended with END and exit %s; final status stop %s, Q64 %s" % (
                  rc, st["stop_kind"], st["tracks"]["Q64"]["state"]))
    log.w("records: <scratch>/q1sig-%s/sig (the run folder: logs, manifest, status)" % a.tag)
    return log.close()


# ------------------------------------------------------------------ mode L: the service, the companion and the stub

L_DECAY = {"track": "Q64", "piece": 5, "lane": 15}
L_ADD = 99901
PIECES = 18

CRIT_L = """Q1 (a) to (d), (f) live, (g), (h), (i), C-Q2 and C-Q5 (DEBRIS-Q's plan, gate Q1), fixed before the run:
RUN L: the Q1 stage (64 objects, the fresh seed of (i)) copied into a new root; the stage's tests/q_svc.py (the bytes
the lead stages); init --track Q64:fp64:24 --track Q256:fp256:16 --pieces 18 --clock launch:+30 --speed 8 --test (a
test's speed: each 600-s piece due 75 s after the last) on the desktop's software n_run; the companion (tests/q_win.py's
Companion, run as a thread of this process) on the stub (127.0.0.1 only) serving DEBRIS-H's recorded slots 1 to 5 as
slots 1 to 5, 60 s apart, slot 5 with a planted group change (the lowest seed index of iridium-33-debris dropped; a
row of cosmos-2251-debris copied under the new number 99901); a planted decay (Q64, lane 15, piece 5). The steps, in
order: start (1); once Q256 has 3 pieces, pause, hold 45 s, resume; once one more piece is recorded, two stop files
written in one second (C-Q5); then a stop file written while no service runs; start (2); at its first run piece's
launch, TEST_SIGTERM (the service raises SIGTERM in its own process); start (3); at its first run piece's launch, the
service killed by its PID (TerminateProcess, from this process); start (4) to the end; the companion stopped once
every piece is scanned, every hour replayed and no check waits. Asserted:
 A1 (a) each track 18 pieces 0..17 in the manifest, each record's SHA-256 the manifest's; the final status.json both
    tracks done, with their lag, behind and late counts and the companion's status folded in. Each PIECE line names
    its spell on the clock map (on time, BEHIND, LATE): counted, no pass condition (a test's speed, a shared desktop).
 B1 (b) pause: no LAUNCH between the service's PAUSE-present and PAUSE-absent lines; a LAUNCH after the resume.
 B2 (b) stop: start (1) ends after the running piece, "the service ends", exit 0, its final status.
 B3 (b) the stop file written while no service ran is reported at start (2) (stops.tsv and an alert), not acted on
    (start (2) runs pieces after it).
 B4 (b, c, d) starts (2), (3) and (4) each rerun each track's latest recorded piece: 6 reruns, each equal (rewrites.tsv:
    record, marks, the manifest's hash and the inputs).
 C5 (C-Q5) the two stop files written in one second (their names' times) both in stops.tsv, seen by the running service.
 C1 (c) start (2) logs the raised SIGTERM, then "STOP signal 15 (SIGTERM) seen"; the piece running at the signal ends
    OK and is recorded; exit 0; the final status's stop "signal 15".
 D1 (d) start (3) killed by its PID while n_run runs: its exit code not 0; n_run (its PID from the LAUNCH line) ended
    within 10 s; the killed piece without a manifest row then; start (4) records it as a later attempt.
 F1 (f live) the companion's checks: at least one check checked on each track; T1 on every check; T3b on every check
    with a partner; each status counted.
 G1 (g) the 6 hourly replays (3 hours x 2 tracks) equal; every mark's replay equal (if any); the companion's marks'
    selftest (lanes 0 and 1, each track) equal.
 C2 (C-Q2, the control of (g)) hour 1's replay of Q256 again with one drawn lane's x moved one unit up in the card's
    record reports that lane, and only it, as different.
 H1 (h) events.q.tsv: its header events.tsv's; the planted decay one m1_decay row (Q64, lane 15's catalogue number,
    PLANTED in its detail); the planted drop one left_group row and the planted add one joined_group row; every row 14
    columns, id Qnnnn, round DEBRIS-Q; lane 15's checks after the decay "decayed" on Q64 (counted).
 I1 (i) the stage's seed the fresh seed (plan.json's seed SHA-256 the ledger's seed1.txt's) of 64 objects, fitted from
    the four groups' SH0 fetch; its CPU time (h_seed fit) read from the CPU ledger and logged.
"""


def mode_L(cfg, a):
    import q_check as QC
    import q_replay as R
    import q_win as W
    log = Q.open_log(cfg, "q1_L", SCRIPT, CRIT_L, extra=[os.path.join(HERE, m) for m in (
        "q_svc.py", "q_win.py", "q_check.py", "q_replay.py", "q_fetch.py", "q_stub.py")])
    root = os.path.join(cfg["scratch"], "q1L-%s" % a.tag)
    make_root(a.stage, root, log)
    plan = json.load(open(os.path.join(root, "in", "plan.json"), "rb"))
    meta = W.HC_read_meta(os.path.join(root, "in", "seed", "seed_meta.tsv"))
    hs = os.path.join(cfg["ledger"], *HSLOTS)
    src = lambda j: os.path.join(hs, "slot%02d" % j)  # noqa: E731
    s5i = {int(r["NORAD_CAT_ID"]) for r in H.read_gp(os.path.join(src(5), "gp-iridium-33-debris.csv"),
                                                      "iridium-33-debris")}
    drop_i = min(i for i, v in meta.items() if v["group"] == "iridium-33-debris" and int(v["cat"]) in s5i)
    drop_cat = int(meta[drop_i]["cat"])
    from_cat = int(H.read_gp(os.path.join(src(5), "gp-cosmos-2251-debris.csv"), "cosmos-2251-debris")[0]["NORAD_CAT_ID"])
    script = {"slots": [{"src": src(1)}, {"src": src(2)}, {"src": src(3)}, {"src": src(4)},
                        {"src": src(5), "drop": {"iridium-33-debris": [drop_cat]},
                         "add": {"cosmos-2251-debris": [{"from_cat": from_cat, "cat": L_ADD, "name": "Q1 PLANTED ADD"}]}}]}
    # objects by seed index only (the brief: logs in the repository name no object; q1_L.001 named three catalogue
    # numbers here, and its repository copy was redacted, the original kept in the ledger)
    fc_i = [i for i, v in meta.items() if int(v["cat"]) == from_cat]
    log.w("PLANTS: decay %s (seed index %d); slot 5 drops seed index %d from iridium-33-debris and adds the made-up "
          "number %d to cosmos-2251-debris (a copy of the first row of slot 5's cosmos-2251-debris file, %s)" % (
              L_DECAY, L_DECAY["lane"], drop_i, L_ADD, ("seed index %d" % fc_i[0]) if fc_i else "not in the seed"))
    srv, base = start_stub(script, os.path.join(root, "stub"))
    H.write_new(os.path.join(root, "stub", "script.json"), json.dumps(script, indent=1).encode("ascii"))
    s = Svc(root, "L", log)
    comp_out = os.path.join(root, "comp")
    s.init(["--stage", "in", "--track", "Q64:fp64:24", "--track", "Q256:fp256:16", "--pieces", PIECES, "--clock",
            "launch:+30", "--speed", 8, "--test", "--nrun", os.path.join(cfg["bin"], "n_run.exe"),
            "--companion-status", os.path.join(comp_out, "wstatus.json")])
    seed_files = {g: os.path.join(cfg["downloads"], "gp-%s-SH0" % g, "gp-%s-SH0.csv" % g) for g in H.GROUPS}
    cc = {"root": root, "run": "L", "stage": os.path.join(root, "in"), "out": comp_out,
          "nrun": os.path.join(cfg["bin"], "n_run.exe"), "java": cfg["java"], "boxin": cfg["boxin"], "fp256": cfg["fp256"],
          "repo": cfg["repo"], "seed_files": seed_files,
          "fetch": {"t0_unix": time.time(), "slot_s": 60.0, "spacing_s": 1.0, "base": base, "last_slot": 5},
          "tick_s": 5.0, "test": True, "plants": {"decay": [L_DECAY]}}
    os.makedirs(comp_out)
    ccp = os.path.join(root, "companion.json")
    H.write_new(ccp, json.dumps(cc, indent=1).encode("utf-8"))
    comp = W.Companion(ccp)
    cth = threading.Thread(target=comp.loop, daemon=True)
    cth.start()
    log.w("companion started (a thread of this process); its config <root>/companion.json sha256 %s" % H.sha256(ccp))
    ev = {}
    # ---- start (1): pause, resume, two stops in one second
    s.start()
    s.wait_pieces("Q256", 3, 900)
    s.ctl("pause")
    s.wait_line("PAUSEFILE PAUSE present", 300)
    time.sleep(45)
    s.ctl("resume")
    n_before = len(s.manifest())
    t0 = time.time()
    while len(s.manifest()) <= n_before and time.time() - t0 < 600:
        time.sleep(0.5)
    s.ctl("stop")
    s.ctl("stop")
    names = sorted(f for f in os.listdir(s.rd) if f.startswith("STOP."))
    ev["two_stops"] = names[-2:]
    rc1 = s.wait_exit(300)
    st1 = s.status()
    log.w("start (1) ended: exit %s; stops written %s" % (rc1, ev["two_stops"]))
    # ---- a stop while no service runs; start (2) and the raised SIGTERM
    s.ctl("stop")
    names2 = sorted(f for f in os.listdir(s.rd) if f.startswith("STOP."))
    ev["stray"] = [x for x in names2 if x not in names][0]
    time.sleep(1.0)
    s.start()
    _i2, l2 = s.wait_line(" run: n_run pid ", 600)
    H.write_new(os.path.join(s.rd, "TEST_SIGTERM"), b"q1 L (c)\n")
    ev["sig_launch"] = l2
    rc2 = s.wait_exit(600)
    st2 = s.status()
    log.w("start (2) ended: exit %s" % rc2)
    # ---- start (3): killed by its PID
    s.start()
    _i3, l3 = s.wait_line(" run: n_run pid ", 600)
    time.sleep(2.0)
    npid = int(l3.rsplit(" ", 1)[1]) if l3 else None
    ev["kill_launch"] = l3
    os.kill(s.proc.pid, signal.SIGTERM)              # Windows: TerminateProcess, by the PID
    rc3 = s.wait_exit(60)
    t0 = time.time()
    while npid and pid_running(npid) and time.time() - t0 < 10:
        time.sleep(0.2)
    ev["nrun_gone_s"] = time.time() - t0
    ev["nrun_running"] = bool(npid) and pid_running(npid)
    rows3 = s.manifest()
    log.w("start (3) killed by its PID: exit %s; n_run pid %s running after %.1f s: %s" % (
        rc3, npid, ev["nrun_gone_s"], ev["nrun_running"]))
    # ---- start (4) to the end
    s.start()
    rc4 = s.wait_exit(3600)
    st4 = s.status()
    log.w("start (4) ended: exit %s" % rc4)
    t0 = time.time()
    while time.time() - t0 < 900:
        cst = comp.st
        done = all(cst["scanned"][x] >= PIECES for x in ("Q64", "Q256")) and all(
            len(cst["replayed_hours"][x]) >= PIECES // 6 for x in ("Q64", "Q256")) and not comp.checker.pending and \
            "5" in cst["slots"]
        if done:
            break
        time.sleep(2.0)
    time.sleep(6.0)
    H.write_new(os.path.join(comp_out, "STOP"), b"q1 L: the run is over\n")
    cth.join(120)
    srv.shutdown()
    log.w("companion stopped (joined: %s)" % (not cth.is_alive()))
    # ================================================================ the assertions
    rows = s.manifest()
    ok = True
    for tn in ("Q64", "Q256"):
        mine = {}
        for r in rows:
            if r["track"] == tn and r["kind"] == "run":
                mine.setdefault(r["piece"], r)
        good = sorted(mine) == list(range(PIECES)) and all(
            L.sha256_file(os.path.join(root, r["record"])) == r["sha"] for r in mine.values())
        ok &= good
        log.w("A1 %s: %d pieces, 0..%d in a row %s; each record's SHA-256 the manifest's: %s" % (
            tn, len(mine), PIECES - 1, sorted(mine) == list(range(PIECES)), good))
    ls_all = {n: s.lines(n) for n in (1, 2, 3, 4)}
    spells = {"on time": 0, "BEHIND": 0, "LATE": 0}
    for n, ls in ls_all.items():
        for x in ls:
            if " PIECE " in x and ": OK;" in x:
                for k in spells:
                    if k in x:
                        spells[k] += 1
    tr = st4["tracks"]
    okst = st4["final"] and all(tr[x]["state"] == "done" for x in tr) and all(
        k in tr[x] for x in tr for k in ("lag_max_s", "behind", "late")) and isinstance(st4.get("companion"), dict) and \
        "fetch_summary" in st4["companion"]
    log.w("A1 the clock map: %s; spells of the OK pieces (every start): %s; behind/late/largest lag per track %s" % (
        json.load(open(os.path.join(s.rd, "clock_map.json"), encoding="ascii"))["rule"], spells,
        {x: (tr[x]["behind"], tr[x]["late"], round(tr[x]["lag_max_s"], 1)) for x in tr}))
    log.check(ok and okst and rc4 == 0, "A1 (a) 18 pieces a track, records held to the manifest; the final status both "
              "tracks done with lag, behind and late, the companion's status folded in; start (4) exit %s" % rc4)
    l1 = ls_all[1]
    ip = next((i for i, x in enumerate(l1) if "PAUSEFILE PAUSE present" in x), None)
    ia = next((i for i, x in enumerate(l1) if "PAUSEFILE PAUSE absent" in x), None)
    during = [x for x in l1[ip:ia] if " LAUNCH " in x] if ip is not None and ia is not None else ["?"]
    after = [x for x in l1[ia:] if " LAUNCH " in x] if ia is not None else []
    log.check(ip is not None and ia is not None and not during and bool(after), "B1 (b) pause: PAUSE present at line "
              "%s, absent at line %s; launches between %d; launches after the resume %d" % (ip, ia, len(during),
                                                                                          len(after)))
    log.check(rc1 == 0 and any("STOP requested (file STOP." in x and "the service ends" in x for x in l1) and
              st1["final"] and l1[-1].endswith("EXIT 0"), "B2 (b) stop: start (1) ended after its running piece, exit "
              "%s, final status %s" % (rc1, st1["final"]))
    stops = s.tsv("stops.tsv")
    stray = [q for q in stops if q[2] == ev["stray"]]
    l2s = ls_all[2]
    ial = next((i for i, x in enumerate(l2s) if "ALERT stop file %s" % ev["stray"] in x), None)
    runs_after = [x for x in l2s[(ial or 0):] if " LAUNCH " in x]
    log.check(len(stray) == 1 and "reported at a start" in stray[0][3] and ial is not None and bool(runs_after),
              "B3 (b) the stop file %s written while no service ran: stops.tsv %s; start (2)'s alert at line %s; "
              "launches after it %d (not acted on)" % (ev["stray"], [q[3][:60] for q in stray], ial, len(runs_after)))
    rw = s.tsv("rewrites.tsv")
    eq = [q for q in rw if q[5:9] == ["equal"] * 4]
    log.check(len(rw) == 6 and len(eq) == 6 and sorted(q[1] for q in rw) == ["Q256"] * 3 + ["Q64"] * 3,
              "B4 (b, c, d) reruns: %d rows, %d equal in record, marks, hash and inputs: %s" % (
                  len(rw), len(eq), [(q[1], q[2], q[5]) for q in rw]))
    two = [q for q in stops if q[2] in ev["two_stops"]]
    ns = [int(x.rsplit(".", 1)[1]) for x in ev["two_stops"]]
    log.check(len(ev["two_stops"]) == 2 and abs(ns[1] - ns[0]) < 1e9 and len(two) == 2 and
              all("seen by the running service" in q[3] for q in two), "C5 (C-Q5) two stop files %.3f s apart, both in "
              "stops.tsv as seen by the running service: %s" % (abs(ns[1] - ns[0]) / 1e9, [q[2] for q in two]))
    it = next((i for i, x in enumerate(l2s) if "TEST: SIGTERM raised" in x), None)
    isg = next((i for i, x in enumerate(l2s) if "STOP signal 15 (SIGTERM) seen" in x), None)
    trk, pc = launched(ev["sig_launch"]) if ev["sig_launch"] else ("?", -1)
    okp = any((" PIECE %s p%04d" % (trk, pc)) in x and ": OK;" in x for x in l2s[(isg or 0):])
    rec = any(r["track"] == trk and r["piece"] == pc and r["kind"] == "run" for r in rows)
    log.check(it is not None and isg is not None and isg > it and okp and rec and rc2 == 0 and
              st2["stop_kind"] == "signal 15" and st2["final"], "C1 (c) SIGTERM raised at line %s (%s), STOP signal "
              "seen at line %s; %s p%04d ended OK after it and is recorded: %s; exit %s; final status stop %s" % (
                  it, l2s[it].split("installed: ", 1)[-1] if it is not None else "-", isg, trk, pc, rec, rc2,
                  st2["stop_kind"]))
    ktr, kpc = launched(ev["kill_launch"]) if ev["kill_launch"] else ("?", -1)
    norow = not any(r["track"] == ktr and r["piece"] == kpc and r["kind"] == "run" for r in rows3)
    later = [r for r in rows if r["track"] == ktr and r["piece"] == kpc and r["kind"] == "run"]
    log.check(rc3 not in (0, None) and not ev["nrun_running"] and norow and len(later) == 1 and later[0]["attempt"] >= 2,
              "D1 (d) start (3) killed by its PID: exit %s; its n_run ended within %.1f s (running: %s); %s p%04d had no "
              "row then; start (4) recorded it as attempt %s" % (rc3, ev["nrun_gone_s"], ev["nrun_running"], ktr, kpc,
                                                                [r["attempt"] for r in later]))
    # F1
    cnt = {"Q64": {}, "Q256": {}}
    t1bad = t3bad = t3n = 0
    cdir = os.path.join(comp_out, "checks")
    for fn in sorted(os.listdir(cdir)):
        if not (fn.startswith("slot") and fn.endswith(".tsv")):
            continue
        rr = [x.rstrip("\n").split("\t") for x in open(os.path.join(cdir, fn), encoding="utf-8") if not x.startswith("#")]
        head, body = rr[0], rr[1:]
        for q in body:
            d = dict(zip(head, q))
            for tn in ("Q64", "Q256"):
                stt = d["%s_status" % tn]
                cnt[tn][stt] = cnt[tn].get(stt, 0) + 1
                if stt == "checked":
                    t1bad += d["%s_t1" % tn] != "pass"
                    if d["%s_t3b" % tn] != "none":
                        t3n += 1
                        t3bad += d["%s_t3b" % tn] != "pass"
                if int(d["idx"]) == L_DECAY["lane"]:
                    log.w("H1 lane %d's check at k %s on %s: %s" % (L_DECAY["lane"], d["k"], tn, stt))
    log.check(cnt["Q64"].get("checked", 0) >= 1 and cnt["Q256"].get("checked", 0) >= 1 and t1bad == 0 and t3bad == 0,
              "F1 (f live) checks by status %s; T1 outside 1 %%: %d; T3b with a partner %d, failed %d" % (
                  cnt, t1bad, t3n, t3bad))
    log.w("F1 the companion's summary: %s" % json.dumps(comp.checker.summary()))
    # G1
    rp = [x.rstrip("\n").split("\t") for x in open(os.path.join(comp_out, "replays.tsv"), encoding="utf-8")]
    mk = os.path.join(comp_out, "marks.tsv")
    mks = [x.rstrip("\n").split("\t") for x in open(mk, encoding="utf-8")] if os.path.exists(mk) else []
    selft = comp.st.get("selftest", {})
    log.check(len(rp) == 6 and all(q[4] == "equal" for q in rp) and all(q[5] == "equal" for q in mks) and
              all(selft.get(x, {}).get("equal") for x in ("Q64", "Q256")),
              "G1 (g) hourly replays %s; marks replayed %d, equal %d; the marks' selftest %s" % (
                  [(q[0], q[1], q[2], q[4]) for q in rp], len(mks), sum(1 for q in mks if q[5] == "equal"), selft))
    # C2
    svc = json.load(open(os.path.join(s.rd, "service.json"), encoding="ascii"))
    d256 = [d for d in svc["tracks"] if d["name"] == "Q256"][0]
    t256 = QC.RunTrack(root, "L", d256, os.path.join(root, "in"))
    t256.refresh()
    p1 = Q.draw_piece("Q256", 1)
    lanes = Q.draw_lanes(d256["lanes"], d256["chunk"], Q.replay_seed_str("Q256", 1))
    r2 = R.replay_piece({"nrun": cc["nrun"], "repo": cfg["repo"]}, svc, d256, os.path.join(root, "in"), root, t256.rows,
                        p1, lanes, os.path.join(root, "cq2"), "cq2-Q256-h001", plant=lanes[3])
    log.check(not r2["equal"] and [x[0] for x in r2["diffs"]] == [lanes[3]], "C2 (C-Q2, control) Q256 hour 1 piece %d "
              "with lane %d planted: equal %s, differing lanes %s" % (p1, lanes[3], r2["equal"], r2["diffs"]))
    # H1
    import re
    evp = os.path.join(comp_out, "events.q.tsv")
    er = [x.rstrip("\n").split("\t") for x in open(evp, encoding="utf-8")]
    head_ok = open(os.path.join(cfg["ledger"], "events", "events.tsv"), encoding="utf-8").readline().rstrip("\n") == \
        "\t".join(er[0])
    body = er[1:]
    form = all(len(q) == 14 and re.fullmatch(r"Q\d{4}", q[0]) and q[1] == "DEBRIS-Q" for q in body)
    dec = [q for q in body if q[2] == "m1_decay"]
    left = [q for q in body if q[2] == "left_group" and q[3] == str(drop_cat)]
    join = [q for q in body if q[2] == "joined_group" and q[3] == str(L_ADD)]
    log.w("H1 events: %d rows: %s" % (len(body), [(q[0], q[2], q[6], q[7]) for q in body]))
    log.check(head_ok and form and len(dec) == 1 and dec[0][3] == str(meta[L_DECAY["lane"]]["cat"]) and
              dec[0][7] == "Q64" and "PLANTED" in dec[0][11] and len(left) == 1 and len(join) == 1,
              "H1 (h) the header events.tsv's: %s; every row 14 columns, Qnnnn, DEBRIS-Q: %s; the planted decay %d row, "
              "the planted drop %d row, the planted add %d row" % (head_ok, form, len(dec), len(left), len(join)))
    # I1
    sd = plan["seed"]
    s1sha = H.sha256(os.path.join(cfg["dq"], "q1", "seed1", "seed1.txt"))
    cpu = [ln.rstrip("\n").split("\t") for ln in open(os.path.join(cfg["scratch"], "cpu.tsv"), encoding="utf-8")
           if "\tq1i_seed_fit1\t" in ln]
    log.check(sd["sha256"] == s1sha and plan["objects"] == 64 and len(cpu) == 1, "I1 (i) the stage's seed %s is the "
              "ledger's seed1.txt (%s), 64 objects; the fit (h_seed fit, --seed 1, the SH0 fetch, 64 objects): wall "
              "%s s, %s CPU-s (cycles / 2.5e9), %s s (process times)" % (sd["sha256"][:16], s1sha[:16],
                                                                       cpu[0][2], cpu[0][4], cpu[0][5]))
    # copy to the ledger: the run folder, the companion's folder and the stub's
    dst = os.path.join(cfg["dq"], "q1", "L-%s" % a.tag)
    for sub in ("L", "comp", "stub"):
        shutil.copytree(os.path.join(root, sub), os.path.join(dst, sub),
                        ignore=shutil.ignore_patterns("work", "*.init.bin", "*.runs.bin", "service.lock"))
    lines = []
    for dp, _dn, fns in os.walk(dst):
        for fn in sorted(fns):
            pth = os.path.join(dp, fn)
            lines.append("%s  %s" % (H.sha256(pth), os.path.relpath(pth, dst).replace("\\", "/")))
    H.write_new(os.path.join(dst, "COPIED.sha256"), ("\n".join(lines) + "\n").encode("ascii"))
    log.w("records: <ledger>/debris-q/q1/L-%s (L/, comp/, stub/; work/ folders and the INIT and runs files, which the "
          "manifest's hashes and the stage rebuild, left out), %d files listed in "
          "COPIED.sha256 %s" % (a.tag, len(lines), H.sha256(os.path.join(dst, "COPIED.sha256"))))
    return log.close()


# ------------------------------------------------------------------ mode cq1: C-Q1

CRIT_CQ1 = """C-Q1 (the control of the restart's comparison): run L's root copied (in/ and the run folder) into a new root;
one bit flipped in Q64's latest record (piece 17's, the first byte of lane 0's x) and one in an earlier record of
Q256 (piece 5's, the same byte); then start. Asserted: Q64's rerun of piece 17 differs from its record and the service
stops Q64 (rewrites.tsv "different", the status "stopped", an alert); Q256 is stopped at the start, before any rerun,
because piece 5's record no longer matches the manifest's SHA-256 (its RESUME line names piece 5; the status
"stopped"; no rerun of Q256); the service ends (no live track) with exit 0.
"""


def mode_cq1(cfg, a):
    log = Q.open_log(cfg, "q1_cq1", SCRIPT, CRIT_CQ1)
    src = os.path.join(cfg["scratch"], "q1L-%s" % a.of)
    root = os.path.join(cfg["scratch"], "q1cq1-%s" % a.tag)
    if os.path.exists(root):
        raise SystemExit("the root exists")
    shutil.copytree(os.path.join(src, "in"), os.path.join(root, "in"))
    shutil.copytree(os.path.join(src, "L"), os.path.join(root, "L"), ignore=shutil.ignore_patterns("service.lock"))
    s = Svc(root, "L", log)
    s.cfg = json.load(open(os.path.join(s.rd, "service.json"), encoding="ascii"))
    s.n = len([x for x in os.listdir(s.rd) if x.startswith("start") and x.endswith(".console.txt")])  # run L's starts
    rows = s.manifest()
    flips = {}
    for tn, pc in (("Q64", PIECES - 1), ("Q256", 5)):
        r = [x for x in rows if x["track"] == tn and x["piece"] == pc and x["kind"] == "run"][0]
        d = [x for x in s.cfg["tracks"] if x["name"] == tn][0]
        p = os.path.join(root, r["record"])
        b = bytearray(L.read(p))
        _r, _s, so, _lo = L.records(bytes(b), d["lanes"], d["esz"])[0]
        b[so + d["esz"]] ^= 0x01
        with open(p, "r+b") as f:
            f.write(bytes(b))
        flips[tn] = (pc, r["record"], L.sha256_bytes(bytes(b)) != r["sha"])
    log.w("flipped: %s" % flips)
    nrw0 = len(s.tsv("rewrites.tsv"))
    s.start()
    rc = s.wait_exit(600)
    st = s.status()
    ls = s.lines()
    log.w("the start's log: %s, %d lines" % (os.path.basename(s.logpath() or "none"), len(ls)))
    rw = s.tsv("rewrites.tsv")[nrw0:]
    q64 = [q for q in rw if q[1] == "Q64"]
    q256 = [q for q in rw if q[1] == "Q256"]
    res256 = [x for x in ls if "RESUME Q256" in x]
    log.check(len(q64) == 1 and q64[0][5] == "different" and st["tracks"]["Q64"]["state"] == "stopped" and
              "differs" in (st["tracks"]["Q64"]["why"] or ""), "C-Q1 Q64: rerun rows %s; status %s (%s)" % (
                  [q[1:3] + q[5:9] for q in q64], st["tracks"]["Q64"]["state"], st["tracks"]["Q64"]["why"]))
    log.check(not q256 and st["tracks"]["Q256"]["state"] == "stopped" and any("[5]" in x for x in res256),
              "C-Q1 Q256: no rerun (%d rows); status %s (%s); %s" % (len(q256), st["tracks"]["Q256"]["state"],
                                                                     st["tracks"]["Q256"]["why"],
                                                                     [x.split(" ", 2)[2][:160] for x in res256]))
    log.check(rc == 0 and len([x for x in st["alerts"] if "stopped" in x["what"]]) == 2, "C-Q1 the service ended, "
              "exit %s, with an alert for each track" % rc)
    log.w("records: <scratch>/q1cq1-%s/L" % a.tag)
    return log.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["e", "L", "sig", "cq1"])
    ap.add_argument("--cfg", required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--stage", default=None, help="sig, L: the Q1 stage in/ (tests/q_stage.py stage), copied to a new root")
    ap.add_argument("--of", default=None, help="cq1: the tag of run L whose root is copied")
    a = ap.parse_args()
    cfg = Q.cfg_load(a.cfg)
    Q.below_normal()
    cpu = H.CpuAccount("q1_%s_%s" % (a.mode, a.tag), os.path.join(cfg["scratch"], "cpu.tsv"))
    rc = {"e": mode_e, "sig": mode_sig, "L": mode_L, "cq1": mode_cq1}[a.mode](cfg, a)
    cpu.close("q_q1 %s %s" % (a.mode, a.tag))
    return rc


if __name__ == "__main__":
    sys.exit(main())
