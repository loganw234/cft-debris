"""q_q1.py - cft-debris DEBRIS-Q: gate Q1 on the desktop (DEBRIS-Q's plan, "The gates", Q1 and its controls): the whole
v1.0 service at small scale on the software executor, functional only (no timing is taken), each criterion written
here before its data and asserted in code.

cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-Q, 2026-12-14.

usage: python -I -B tests/q_q1.py <e|L|sig|cq1|cq2> --cfg CFG.json --tag TAG [options]
  e    Q1 (e) and C-Q3: the fetcher against the stub's planted faults (no service; near zero CPU, ~45 min of wall)
  L    Q1 (a) to (d), (f) live, (g), (h), (i) and C-Q5: the service, its companion and the stub on 64 objects
  sig  the SIGTERM control (C-SIG): the same raised signal with SIG_IGN installed in place of the handler
  cq1  C-Q1: one bit flipped in a checkpoint record; the restart's comparison must stop that track
  cq2  C-Q2: a planted lane change in a card-shaped record; the replay must report it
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

    def after(t):
        later = [x["t"] for x in sl if x["t"] > t + 0.001]
        return min(later) if later else None
    ok2 = True
    for k, code in ((1, "500"), (3, "503")):
        rr = rq(made[k])
        last = rr[-1]
        t_err = float(last[3])
        nxt = after(t_err)
        ok = last[4] == code and made[k][1] == "http%s" % code and nxt is not None and nxt - t_err >= 900.0 and \
            made[k + 1][1] == "ok" and any(("HTTP %s" % code) in x for x in alerts)
        log.w("E2 made slot %d (slot %s): %d requests, the last HTTP %s; the next request %.1f s after it; the next "
              "slot made %s" % (k + 1, made[k][0], len(rr), last[4], (nxt - t_err) if nxt else -1, made[k + 1][1]))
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
    t429 = float(rr9[-1][3])
    ok5 = made[8][1] == "stopped" and rr9[-1][4] == "429" and any("HTTP 429" in x for x in alerts) and \
        person is not None and not [x for x in sl if t429 + 0.001 < x["t"] < person]
    log.check(ok5, "E5 the 429 wrote STOP and alerted; no request while STOP existed (until the simulated person's word)")
    rr10 = rq(made[9])
    t403 = float(rr10[-1][3])
    later = [x for x in sl if x["t"] > t403 + 0.001]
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["e", "L", "sig", "cq1", "cq2"])
    ap.add_argument("--cfg", required=True)
    ap.add_argument("--tag", required=True)
    a = ap.parse_args()
    cfg = Q.cfg_load(a.cfg)
    Q.below_normal()
    cpu = H.CpuAccount("q1_%s_%s" % (a.mode, a.tag), os.path.join(cfg["scratch"], "cpu.tsv"))
    rc = {"e": mode_e}[a.mode](cfg, a)
    cpu.close("q_q1 %s %s" % (a.mode, a.tag))
    return rc


if __name__ == "__main__":
    sys.exit(main())
