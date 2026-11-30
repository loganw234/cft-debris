"""m_gates.py - cft-debris DEBRIS-M: gates M0 and M1 on the desktop (functional tests: no time here is a measurement).

cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-M, 2026-11-24. It runs tests/m_gsvc.py
on libcft's software executor (DEBRIS-J's j_run with no artifact) and compares with one uninterrupted j_run, as DEBRIS-J's
tests/j_harness.py compared its runs (cft-debris's own, MIT).

usage: python -I -B tests/m_gates.py m0 --cfg CFG.json
       python -I -B tests/m_gates.py m1 --cfg CFG.json --stage <M1's stage in/> --tag T
CFG.json as tests/m_stage.py's (with jbuild, the folder of j_run.exe).
"""
import argparse
import json
import os
import shutil
import struct
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i_lib  # noqa: E402
import m_lib as L  # noqa: E402

SCRIPT = os.path.abspath(__file__)
MODULES = [os.path.join(HERE, m) for m in ("m_lib.py", "i_lib.py", "m_gsvc.py", "h_lib.py")]
FRAME_SHA = "dd69fe0bc21e903bb3af9f4ee6711a0487cc96d040629bf26e3a3b62a635c82f"   # DEBRIS-H's (service.json, h0_gate)


def cfg_load(path):
    c = json.load(open(path, "rb"))
    for k in ("repo", "scratch", "ledger", "py", "jbuild", "frame_table"):
        if k not in c:
            raise SystemExit("cfg: %s missing" % k)
    c["logs"] = c.get("logs") or os.path.join(c["repo"], "studies", "debris-m", "logs")
    c["kept"] = c.get("kept") or os.path.join(c["repo"], "studies", "debris-m", "scripts")
    c["dm"] = c.get("dm") or os.path.join(c["ledger"], "debris-m")
    for k in ("logs", "kept"):
        os.makedirs(c[k], exist_ok=True)
    return c


# ------------------------------------------------------------------ M0

M0_CRIT = """M0, the frame table: frame_h0.bin's SHA-256 equals the one DEBRIS-H recorded (dd69fe0b..., its service.json and
h0_gate); and its span covers T_s - 1 hour to T_s + 61 hours (T_s = 3,718,800 s, 2026-11-28 01:00:00 TDB), and M6's two
blocks (2026-12-01 23:00 to 2026-12-02 01:00 TDB): every time t there has k = floor((t - t0) / h) with k - 2 >= 0 and
k + 3 < nk, M1's own rule (src/m1_physics.h, ph_frame_at), from the table's header t0, h and nk."""


def mode_m0(cfg, a):
    from fractions import Fraction
    import math
    log = i_lib.Log(cfg["logs"], "m0", SCRIPT, [M0_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    p = cfg["frame_table"]
    h = L.sha256_file(p)
    log.check(h == FRAME_SHA, "M0 frame_h0.bin SHA-256 %s (DEBRIS-H's %s)" % (h, FRAME_SHA))
    raw = L.read(p)
    head = raw[:raw.index(b"END\n")].decode("ascii")
    hd = dict(ln.split(None, 1) for ln in head.splitlines() if len(ln.split(None, 1)) == 2)
    num = lambda s: float.fromhex(s.strip()) if s.strip().lower().lstrip("+-").startswith("0x") else float(s)  # noqa: E731
    t0, hh, nk = num(hd["t0"]), num(hd["h"]), int(hd["nk"])
    lo = t0 + 2 * hh                    # the first t with k - 2 >= 0
    hi = t0 + (nk - 3) * hh             # t must be below this: k + 3 < nk
    win = (L.T_S_M - 3600, L.T_S_M + 61 * 3600)
    m6 = (L.MOON_B - 3600, L.MOON_B + 3600)

    def inside(a_, b_):
        return lo <= a_ and b_ < hi and all(0 <= math.floor((t - t0) / hh) - 2 and math.floor((t - t0) / hh) + 3 < nk
                                            for t in (a_, b_))
    log.check(inside(*win), "M0 the window %s to %s s lies in the table's usable span [%s, %s) (t0 %s, h %s, nk %d)" % (
        win[0], win[1], lo, hi, t0, hh, nk))
    log.check(inside(*m6), "M0 M6's blocks %s to %s s lie in it" % m6)
    log.w("the table's note: %s" % hd.get("note", "").strip())
    _ = Fraction
    sys.exit(1 if log.close() else 0)


# ------------------------------------------------------------------ M1

M1_CRIT = """M1, the GPU service on the desktop's software executor (no artifact; a functional test). The stage: tests/m_stage.py m1
(64 objects of DEBRIS-H's seed, DEBRIS-I's I3 sample, and DEBRIS-H's first 4 hours as 24 pieces a format). The clock:
launch +10 s at speed 20, so a piece falls due every 30 s; early 3 s (60 s / 20).
 (a) run A, both tracks, all 24 pieces: every piece's runs file is the staged one and carries its hour's bank and
     shared values (the stage's per-hour SHA-256); every piece's INIT (j_run's provenance names its SHA-256) is the
     base with the previous piece's record's state (recomputed here); and every piece's record equals, in every lane's
     state and lane byte, the same boundary of ONE uninterrupted j_run of the 4 hours (4 runs of 240 one-step
     segments, --keep-every 40: 24 records), bit for bit, at all 24 boundaries, at binary64 and binary256;
 (b) run B, 6 pieces: the service killed by its PID while a piece's j_run runs, then started again: its records equal
     run A's, bit for bit, and the restart's rerun compared equal (rewrites.tsv);
 (c) run C, 6 pieces: PAUSE created after a recorded piece: no j_run launches while it exists (held >= 45 s, with at
     least one piece falling due meanwhile); after its removal a piece launches; then `stop`: the service process
     ends within 60 s of the stop file;
 (d) run D, 3 pieces, G64's abort at 1 ms (every attempt exits 6), retry 60 s, fail_min 6, fail_window 360 s (the
     hour's rule compressed to 6 minutes): every gap between G64's attempts is at least 60 s (the retry) and at most
     60 s + the longest G256 piece's wall time in the run + 1.5 s (one piece runs at a time, so a retry waits for the
     other track's running piece; the loop polls at most 1 s apart); the track stops at the first failed attempt with
     at least 6 in a row and at least 360 s since the first, not before (the 7th attempt); G256 records its 3 pieces;
     (m1.001's wording, "spaced 60 s +- 5 s", failed on a 66-s gap of that kind; restated before m1.002's data)
 (e) every recorded piece of runs A to D is named by a PIECE line of its service log, and each run's final status.json
     names each track's state and next piece;
 C-M1 (control): a copy of run B's folder with G64's last record one ulp up in lane 0's x (its manifest hash updated to
     match, as if the card had written it): started again, the restart's rerun must report G64 DIFFERENT and stop G64,
     and G256's rerun must compare equal."""


class Svc:
    def __init__(self, cfg, root, run, log):
        self.cfg, self.root, self.run, self.log = cfg, root, run, log
        self.p = None

    def cmd(self, *args):
        return [self.cfg["py"], "-I", "-B", os.path.join(self.root, "in", "tests", "m_gsvc.py")] + list(args)

    def init(self, extra, out_name):
        argv = self.cmd("init", self.root, self.run, "--set", "m1", "--track", "G64:fp64", "--track", "G256:fp256",
                        "--clock", "launch:+10", "--speed", "20", "--early", "3", "--jrun",
                        os.path.join(self.cfg["jbuild"], "j_run.exe")) + list(extra)
        r = subprocess.run(argv, capture_output=True, text=True)
        self.log.w("init %s: exit %d: %s" % (self.run, r.returncode, " | ".join(r.stdout.strip().splitlines())[:600]))
        if r.returncode:
            raise SystemExit("init failed: %s" % r.stderr)

    def start(self):
        rd = os.path.join(self.root, self.run)
        self.fo = open(os.path.join(rd, "start.%d.console.txt" % int(time.time() * 1000)), "xb")
        self.p = subprocess.Popen(self.cmd("start", self.root, self.run), stdout=self.fo, stderr=subprocess.STDOUT)
        self.t_start = time.time()
        return self.p

    def wait(self, timeout):
        t0 = time.time()
        while self.p.poll() is None and time.time() - t0 < timeout:
            time.sleep(0.5)
        if self.p.poll() is None:
            self.p.kill()        # this gate started it: by its PID
            self.p.wait()
            self.fo.close()
            raise SystemExit("the service did not end within %g s" % timeout)
        self.fo.close()
        return self.p.returncode

    def manifest(self):
        rows = []
        for ln in open(os.path.join(self.root, self.run, "manifest.tsv"), encoding="ascii"):
            if ln.startswith("#") or not ln.strip():
                continue
            q = ln.rstrip("\n").split("\t")
            rows.append({"track": q[1], "piece": int(q[2]), "attempt": int(q[3]), "record": q[4], "sha": q[5],
                         "marks": q[7], "marked": int(q[10]), "kind": q[13]})
        return rows

    def records(self, track):
        """{piece: record bytes} by the manifest (the first good record of each piece)."""
        out = {}
        for r in self.manifest():
            if r["track"] == track and r["kind"] == "run" and r["piece"] not in out:
                out[r["piece"]] = L.read(os.path.join(self.root, r["record"]))
        return out

    def loglines(self):
        d = os.path.join(self.root, self.run, "logs")
        lines = []
        for fn in sorted(os.listdir(d)):
            if fn.startswith("gsvc.") and fn.endswith(".log"):
                lines += [ln.rstrip("\n") for ln in open(os.path.join(d, fn), encoding="utf-8")]
        return lines


def stage_copy(stage, root):
    """The M1 stage's in/ copied to the run root (the service checks it against its EXPECTED.sha256), with the tests the
    service imports, from the repository's tests/ (their SHA-256 logged)."""
    shutil.copytree(stage, os.path.join(root, "in"))
    os.makedirs(os.path.join(root, "in", "tests"))
    for n in ("m_gsvc.py", "m_lib.py", "h_lib.py"):
        shutil.copyfile(os.path.join(HERE, n), os.path.join(root, "in", "tests", n))


def mode_m1(cfg, a):
    base_root = os.path.join(cfg["dm"], "desktop", "m1run-%s" % a.tag)
    if os.path.exists(base_root):
        raise SystemExit("the M1 folder exists: a new tag each time")
    log = i_lib.Log(cfg["logs"], "m1", SCRIPT, [M1_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    cpu = i_lib.Cpu("m1", os.path.join(cfg["scratch"], "cpu.tsv"))
    os.makedirs(base_root)
    root = os.path.join(base_root, "root")
    stage_copy(a.stage, root)
    # the stage's EXPECTED.sha256 does not list tests/ (the M1 stage has none): the service checks the stage's own files
    # and the tests' versions are named here
    for n in ("m_gsvc.py", "m_lib.py", "h_lib.py"):
        log.w("tests/%s sha256 %s" % (n, L.sha256_file(os.path.join(root, "in", "tests", n))))
    plan = json.load(open(os.path.join(root, "in", "plan.json"), encoding="ascii"))
    jrun = os.path.join(cfg["jbuild"], "j_run.exe")
    log.w("j_run.exe sha256 %s (the desktop's build, tests/build_j.sh desktop)" % L.sha256_file(jrun))
    # the stage's EXPECTED.sha256 would list tests/ as unlisted: move tests out of in/ is not possible (the service
    # imports from in/tests); the stage's EXPECTED is rewritten nowhere - instead the copy's in/ gets tests/ AFTER a
    # check of the staged files, and the service's own check is told about tests/ by its EXPECTED (below)
    _fix_expected(root)

    # ---------------- run A and the reference
    A = Svc(cfg, root, "A", log)
    A.init([], "A")
    pa = A.start()
    refs = {}
    for fmt in ("fp64", "fp256"):
        F = plan["formats"][fmt]
        pre = os.path.join(base_root, "ref-%s" % fmt)
        argv = [jrun, "run", "--image", os.path.join(root, "in", F["image"]), "--runs", os.path.join(root, "in", F["ref_runs"]),
                "--init", os.path.join(root, "in", F["base"]), "--lanes", str(plan["lanes"]), "--depth", "512", "--out", pre,
                "--seg-steps", "1", "--keep-every", "40", "--warmup-lanes", "8", "--abort-ms", "0"]
        with open(pre + ".stdout.txt", "xb") as fo:
            r = subprocess.run(argv, stdout=fo, stderr=subprocess.PIPE)
        refs[fmt] = L.read(pre + ".seg.bin")
        log.w("reference %s: one j_run of 4 runs x 240 segments, exit %d, %d bytes, %d records, sha256 %s" % (
            fmt, r.returncode, len(refs[fmt]), len(L.records(refs[fmt], plan["lanes"], L.ESZ[fmt])),
            L.sha256_bytes(refs[fmt])))
    rc = A.wait(1800)
    log.w("run A ended: exit %s" % rc)
    recA = {}
    for t, fmt in (("G64", "fp64"), ("G256", "fp256")):
        F = plan["formats"][fmt]
        esz, n = L.ESZ[fmt], plan["lanes"]
        recs = A.records(t)
        recA[t] = recs
        base = L.read(os.path.join(root, "in", F["base"]))
        ref = refs[fmt]
        rr = L.records(ref, n, esz)
        bad_rec, bad_init, bad_bank = [], [], []
        for p in range(24):
            if p not in recs:
                bad_rec.append((p, "missing"))
                continue
            # the record against the reference's record p (states and lane bytes; the headers differ by design)
            rs = L.rec_size(n, esz)
            if recs[p][8:] != ref[p * rs + 8:(p + 1) * rs]:
                bad_rec.append((p, len(L.lanes_differ(b"\0" * 8 + recs[p][8:], b"\0" * 8 + ref[p * rs + 8:(p + 1) * rs], n, esz))))
            # the INIT j_run read, by its provenance
            row = [r for r in A.manifest() if r["track"] == t and r["piece"] == p and r["kind"] == "run"][0]
            prov = L.read(os.path.join(root, row["record"][:-len(".seg.bin")] + ".prov.txt")).decode("ascii")
            init_sha = [ln.split()[3] for ln in prov.splitlines() if ln.startswith("init ")][0]
            want = L.sha256_bytes(base if p == 0 else L.chain_init(base, recs[p - 1], n, F["nscr"], esz))
            if init_sha != want:
                bad_init.append(p)
            runs_sha = [ln.split()[3] for ln in prov.splitlines() if ln.startswith("runs ")][0]
            rp = L.runs_parse(L.read(os.path.join(root, "in", F["runs"] % p)))
            if runs_sha != F["piece_sha256"][p] or L.sha256_bytes(rp["runs"][0]["bank"]) != F["hour_bank_sha256"][p // 6] \
                    or L.sha256_bytes(rp["runs"][0]["shared"]) != F["hour_shared_sha256"][p // 6]:
                bad_bank.append(p)
        log.check(not bad_bank, "M1(a) %s: all 24 pieces' runs files are the staged ones, each with its hour's bank and shared "
                  "values (%d bad: %s)" % (t, len(bad_bank), bad_bank))
        log.check(not bad_init, "M1(a) %s: every piece's INIT (by its provenance) is the base with the previous record's state "
                  "(%d bad: %s)" % (t, len(bad_init), bad_init))
        log.check(not bad_rec and len(rr) == 24, "M1(a) %s: the 24 pieces' records against one uninterrupted j_run's 24 "
                  "records, every lane's state and lane byte: %s" % (t, "all equal" if not bad_rec else bad_rec))

    # ---------------- run B: killed mid-piece, restarted
    B = Svc(cfg, root, "B", log)
    B.init(["--pieces", "6"], "B")
    pb = B.start()
    target = os.path.join(root, "B", "out", "G256", "p0003.a01.stdout.txt")
    t0 = time.time()
    while not os.path.exists(target) and pb.poll() is None and time.time() - t0 < 600:
        time.sleep(0.05)
    time.sleep(1.0)
    alive = pb.poll() is None and not os.path.exists(target[:-len(".stdout.txt")] + ".prov.txt")
    pb.kill()                      # by its PID: this gate started it
    pb.wait()
    B.fo.close()
    log.w("run B: the service (pid %d) killed by its PID while G256 piece 3's j_run ran: %s" % (pb.pid, alive))
    time.sleep(2.0)
    B.start()
    rcb = B.wait(1800)
    lines = B.loglines()
    okB, why = True, []
    for t in ("G64", "G256"):
        rb = B.records(t)
        for p in range(6):
            if rb.get(p) is None or rb[p] != recA[t].get(p):
                okB = False
                why.append((t, p))
    rw = [ln.rstrip("\n").split("\t") for ln in open(os.path.join(root, "B", "rewrites.tsv"), encoding="ascii")]
    log.check(alive and okB and rw and all(q[5] == "equal" and q[6] == "equal" for q in rw) and rcb == 0,
              "M1(b) run B: killed mid-piece (%s), restarted (exit %s): its 6 pieces' records a track equal run A's "
              "(%s); the restart's reruns %s" % (alive, rcb, "all equal" if okB else why,
                                                 ["%s p%s %s/%s" % (q[1], q[2], q[5], q[6]) for q in rw]))

    # ---------------- run C: pause and stop
    C = Svc(cfg, root, "C", log)
    C.init(["--pieces", "6"], "C")
    pc = C.start()
    while not any(r["track"] == "G256" for r in (C.manifest() if os.path.exists(os.path.join(root, "C", "manifest.tsv")) else [])) \
            and pc.poll() is None:
        time.sleep(0.2)
    pause = os.path.join(root, "C", "PAUSE")
    L.write_new(pause, b"a pause, M1(c)\n")
    t_pause = time.time()
    time.sleep(50.0)
    launches_during = _launches(C, t_pause + 0.5, time.time())
    os.rename(pause, os.path.join(root, "C", "PAUSE.lifted.%d" % int(time.time())))
    t_lift = time.time()
    while not _launches(C, t_lift, time.time() + 1) and pc.poll() is None and time.time() - t_lift < 120:
        time.sleep(0.5)
    resumed = bool(_launches(C, t_lift, time.time() + 1))
    due_during = _due_during(C, t_pause, t_lift)
    r = subprocess.run(C.cmd("stop", root, "C"), capture_output=True, text=True)
    t_stop = time.time()
    while pc.poll() is None and time.time() - t_stop < 120:
        time.sleep(0.2)
    t_end = time.time()
    C.fo.close()
    log.check(not launches_during and due_during >= 1 and resumed and pc.poll() is not None and t_end - t_stop <= 60.0,
              "M1(c) run C: PAUSE held %.0f s with %d piece(s) falling due meanwhile: %d launches while it existed; a launch "
              "after its removal: %s; stop (%s): the service ended %.1f s after the stop file (within 60 s)" % (
                  t_lift - t_pause, due_during, len(launches_during), resumed, r.stdout.strip(), t_end - t_stop))

    # ---------------- run D: the abort and the stop rule
    D = Svc(cfg, root, "D", log)
    D.init(["--pieces", "3", "--test-abort", "G64=1", "--retry", "60", "--fail-min", "6", "--fail-window", "360"], "D")
    pd = D.start()
    rcd = D.wait(1800)
    lines = D.loglines()
    att = [ln for ln in lines if " PIECE G64 " in ln]
    stops = [ln for ln in lines if "STOP TRACK G64" in ln]
    times = [_t(ln) for ln in att]
    gaps = [b - a_ for a_, b in zip(times, times[1:])]
    exits6 = all("exit 6" in ln for ln in att)
    g256 = D.records("G256")
    nth = len(att)
    walls = [float(ln.split("; wall ", 1)[1].split(" s", 1)[0]) for ln in lines if " PIECE G256 " in ln and "; wall " in ln]
    hi = 60.0 + (max(walls) if walls else 0.0) + 1.5
    want = next((k for k in range(len(times)) if k + 1 >= 6 and times[k] - times[0] >= 360.0), None)
    log.check(nth == 7 and exits6 and stops and gaps and all(60.0 <= g <= hi for g in gaps) and want is not None and
              want + 1 == nth and len(g256) == 3 and rcd == 0,
              "M1(d) run D: G64's attempts %d, every one exit 6: %s; gaps %s s (each in [60, %.1f]); the rule's stop at attempt "
              "%s; the track stopped after attempt %d (%s); G256 recorded %d of 3 pieces" % (
                  nth, exits6, ["%.1f" % g for g in gaps], hi, None if want is None else want + 1, nth,
                  stops[0].split("STOP TRACK G64: ", 1)[1] if stops else "NOT STOPPED", len(g256)))

    # ---------------- (e)
    bad_e = []
    for S in (A, B, C, D):
        lines = S.loglines()
        st = json.load(open(os.path.join(root, S.run, "status.json"), encoding="ascii"))
        for r in S.manifest():
            if r["kind"] != "run":
                continue
            tag = " PIECE %s p%04d a%02d " % (r["track"], r["piece"], r["attempt"])
            if not any(tag in ln for ln in lines):
                bad_e.append((S.run, r["track"], r["piece"]))
        for t in ("G64", "G256"):
            if t not in st["tracks"] or "state" not in st["tracks"][t] or "next_piece" not in st["tracks"][t]:
                bad_e.append((S.run, t, "status"))
    log.check(not bad_e, "M1(e) runs A to D: every recorded piece has its PIECE line, and every status.json names each track's "
              "state and next piece (%d missing: %s)" % (len(bad_e), bad_e[:6]))

    # ---------------- C-M1
    root2 = os.path.join(base_root, "cm1")
    shutil.copytree(root, root2, ignore=shutil.ignore_patterns("A", "C", "D"))
    B2 = Svc(cfg, root2, "B", log)
    man_p = os.path.join(root2, "B", "manifest.tsv")
    rows = open(man_p, encoding="ascii").read().splitlines()
    k = max(i for i, ln in enumerate(rows) if not ln.startswith("#") and ln.split("\t")[1] == "G64"
            and ln.split("\t")[2] == "5" and ln.split("\t")[13] == "run")
    q = rows[k].split("\t")
    recp = os.path.join(root2, q[4])
    b = bytearray(L.read(recp))
    o = 8 + 1 * 8                  # lane 0's x: after the header, the state's second word (t, x, ...), binary64
    b[o:o + 8] = L.plant_up(bytes(b[o:o + 8]))
    with open(recp, "wb") as f:
        f.write(bytes(b))
    q[5] = L.sha256_bytes(bytes(b))
    rows[k] = "\t".join(q)
    with open(man_p, "w", encoding="ascii", newline="\n") as f:
        f.write("\n".join(rows) + "\n")
    B2.start()
    B2.wait(600)
    rw = [ln.rstrip("\n").split("\t") for ln in open(os.path.join(root2, "B", "rewrites.tsv"), encoding="ascii")]
    last = {}
    for x in rw:
        last[x[1]] = x
    lines = B2.loglines()
    stopped = any("STOP TRACK G64: a restart's rerun of piece 5 differs" in ln for ln in lines)
    log.check(last.get("G64", [""] * 7)[5] == "different" and stopped and last.get("G256", [""] * 7)[5] == "equal",
              "C-M1 (control) G64's last record one ulp up (lane 0's x, its manifest hash made to match): the restart's rerun "
              "reports G64 %s and the track %s; G256's rerun %s (must be different, stopped, equal)" % (
                  last.get("G64", [""] * 7)[5], "stopped" if stopped else "NOT STOPPED", last.get("G256", [""] * 7)[5]))
    cpu.close()
    sys.exit(1 if log.close() else 0)


def _fix_expected(root):
    """The copy's in/ holds tests/ beside the staged files; the service requires every file under in/ to be listed, so
    the copy's EXPECTED.sha256 is extended by the tests' lines only (the staged lines are kept, byte for byte, and
    checked first)."""
    ind = os.path.join(root, "in")
    n, bad, unl = L.expected_check(ind)
    if bad or any(not u.startswith("tests/") for u in unl):
        raise SystemExit("the M1 stage's copy does not match its EXPECTED.sha256: %s %s" % (bad, unl))
    lines = open(os.path.join(ind, "EXPECTED.sha256"), encoding="ascii").read().splitlines()
    lines += ["%s  %s" % (L.sha256_file(os.path.join(ind, u)), u) for u in unl]
    lines.sort(key=lambda s: s.split("  ", 1)[1])
    os.rename(os.path.join(ind, "EXPECTED.sha256"), os.path.join(root, "EXPECTED.staged.sha256"))
    with open(os.path.join(ind, "EXPECTED.sha256"), "x", encoding="ascii", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


def _t(ln):
    """The time of a log line ('YYYY-mm-dd HH:MM:SS.mmm ...') as POSIX seconds (local time)."""
    s = ln[:23]
    return time.mktime(time.strptime(s[:19], "%Y-%m-%d %H:%M:%S")) + int(s[20:23]) / 1000.0


def _launches(S, t_from, t_to):
    out = []
    for ln in S.loglines():
        if " PIECE " in ln and "; launch " in ln:
            w = ln.split("; launch ", 1)[1].split(" end ", 1)[0]
            if w != "-":
                tl = time.mktime(time.strptime(w[:19], "%Y-%m-%d %H:%M:%S")) + int(w[20:23]) / 1000.0
                if t_from <= tl <= t_to:
                    out.append(ln)
    return out


def _due_during(S, t_from, t_to):
    cm = json.load(open(os.path.join(S.root, S.run, "clock_map.json"), encoding="ascii"))
    cfg = json.load(open(os.path.join(S.root, S.run, "service.json"), encoding="ascii"))
    n = 0
    for p in range(max(t["pieces"] for t in cfg["tracks"])):
        st = cm["unix_ref"] + (cfg["t_s"] + 15 * (40 * p + 1) - cm["t_ref"]) / cm["speed"] - cfg["early_s"]
        if t_from <= st <= t_to:
            n += 1
    return n


# ------------------------------------------------------------------ M1(d) again, its spacing criterion restated

M1D_CRIT = """M1(d) again (m1.001.log's M1(d) FAILED by its letter: its first retry came 66 s after the failure, outside the +- 5 s it
asserted, because the service runs one piece at a time and the retry fell due while G256's piece 2 ran; the stop rule
held). The criterion, restated here before this run's data: a new run D2 in M1's root, 3 pieces, G64's abort at 1 ms
(every attempt exits 6), retry 60 s, fail_min 6, fail_window 360 s:
 every gap between G64's attempts is at least 60 s (the retry) and at most 60 s + the longest G256 piece's wall time in the
 run + 1.5 s (a retry waits for a running piece of the other track; the loop polls at most 1 s apart); the track stops at
 the first failed attempt with at least 6 in a row and at least 360 s since the first, not before (the 7th attempt);
 G256 records its 3 pieces; the service exits 0."""


def mode_m1d(cfg, a):
    log = i_lib.Log(cfg["logs"], "m1d", SCRIPT, [M1D_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    cpu = i_lib.Cpu("m1d", os.path.join(cfg["scratch"], "cpu.tsv"))
    root = os.path.join(cfg["dm"], "desktop", "m1run-%s" % a.tag, "root")
    if not os.path.isdir(root) or os.path.exists(os.path.join(root, "D2")):
        raise SystemExit("M1's root is missing, or D2 exists")
    D = Svc(cfg, root, "D2", log)
    D.init(["--pieces", "3", "--test-abort", "G64=1", "--retry", "60", "--fail-min", "6", "--fail-window", "360"], "D2")
    D.start()
    rcd = D.wait(1800)
    lines = D.loglines()
    att = [ln for ln in lines if " PIECE G64 " in ln]
    stops = [ln for ln in lines if "STOP TRACK G64" in ln]
    times = [_t(ln) for ln in att]
    gaps = [b - a_ for a_, b in zip(times, times[1:])]
    walls = []
    for ln in lines:
        if " PIECE G256 " in ln and "; wall " in ln:
            walls.append(float(ln.split("; wall ", 1)[1].split(" s", 1)[0]))
    hi = 60.0 + (max(walls) if walls else 0.0) + 1.5
    exits6 = all("exit 6" in ln for ln in att)
    g256 = D.records("G256")
    # the rule, recomputed from the attempts' times: the first failed attempt with >= 6 in a row and >= 360 s since the first
    want = next((k for k in range(len(times)) if k + 1 >= 6 and times[k] - times[0] >= 360.0), None)
    log.check(exits6 and stops and gaps and all(60.0 <= g <= hi for g in gaps) and want is not None and want + 1 == len(att)
              and len(att) == 7 and len(g256) == 3 and rcd == 0,
              "M1(d) run D2: G64's attempts %d, every one exit 6: %s; gaps %s s (each in [60, %.1f]: 60 + the longest G256 piece "
              "%.1f s + 1.5); the rule's stop at attempt %s; the track stopped after attempt %d (%s); G256 recorded %d of 3; "
              "exit %s" % (len(att), exits6, ["%.1f" % g for g in gaps], hi, max(walls) if walls else 0.0,
                           None if want is None else want + 1, len(att),
                           stops[0].split("STOP TRACK G64: ", 1)[1] if stops else "NOT STOPPED", len(g256), rcd))
    cpu.close()
    sys.exit(1 if log.close() else 0)


# ------------------------------------------------------------------ M5

M5_CRIT = """M5, the decay screen (tests/m_screen.c, tests/m_screen.py) on the desktop, as the box will run it: a copy of the box's
stage (tests/m_stage.py box: h_stage.py's in/ and the round's m/), DEBRIS-H's H1 build there (tests/h_build.py: libcft from
0aa997a3, M1, m1h, m1f, its smoke runs), m_screen built from H1's objects (m_screen.py build), then the screen over
DEBRIS-H's seed 1 (2,688 objects) for DEBRIS-H's whole window, 17,280 steps from its T_s, 2 workers (with this gate and
m_screen.py, the desktop's four processes). H1 is run in the root before this gate (tests/h_build.py <root>).
 S1 h_build.py ends PASS; m_screen.py build ends PASS (m_screen.c is m1h.c but for the header and RMIN);
 S2 the screen: every worker exit 0 and reaching step 17,280; the objects it logs are counted and listed by seed index;
 C-M5 (control): the list holds seed indices 1595 and 1178, DEBRIS-H's two decays (M1 decayed them at steps 1396 and
    15328 in A256 and A64);
 C-M5b (control): a planted object (seed index 0 of a one-object seed at DEBRIS-H's T_s: in the GCRF xy-plane at
    6,511,000 m from the centre, at its circular speed with J2's term (GM 3.986004415e14 m^3/s^2, J2 1.0826e-3, R
    6,378,136.3 m), bc 0, cram 0.01): its distance stays between RMIN (6,498,137 m) and RMIN + 25 km (6,523,137 m) if the
    orbit holds; m_screen must log it, and m1h, run the same way over the same 17,280 steps, must not."""


def mode_m5(cfg, a):
    import math
    log = i_lib.Log(cfg["logs"], "m5", SCRIPT, [M5_CRIT], keep_dir=cfg["kept"],
                    modules=MODULES + [os.path.join(HERE, "m_screen.py")])
    cpu = i_lib.Cpu("m5", os.path.join(cfg["scratch"], "cpu.tsv"))
    # the root: a copy of the box's stage (in/ and m/) where DEBRIS-H's H1 was run before this gate, directly, so that its
    # build chain (python, make, gcc, cc1) stays within the desktop's four processes (tests/h_build.py <root>)
    root = a.root
    out = os.path.dirname(os.path.abspath(root))
    py = cfg["py"]
    hl = sorted(f for f in os.listdir(os.path.join(root, "logs")) if f.startswith("h_build.") and f.endswith(".log"))
    hlog = open(os.path.join(root, "logs", hl[-1]), encoding="utf-8").read().splitlines() if hl else []
    ok1 = bool(hlog) and hlog[-1].startswith("# PASS")
    log.check(ok1, "S1 H1 (tests/h_build.py) in the root: its log %s ends %r; m1h sha256 %s" % (
        hl[-1] if hl else None, hlog[-1] if hlog else None,
        L.sha256_file(os.path.join(root, "build", "m1h.exe")) if os.path.exists(os.path.join(root, "build", "m1h.exe")) else None))
    for d in ("in", "m"):
        n_, bad_, unl_ = L.expected_check(os.path.join(root, d))
        log.check(n_ > 0 and not bad_ and not unl_, "S1 the root's %s/ matches its EXPECTED.sha256 (%d files, %d differ, %d unlisted)" % (
            d, n_, len(bad_), len(unl_)))
    r = subprocess.run([py, "-I", "-B", os.path.join(root, "m", "tests", "m_screen.py"), "build", root], capture_output=True, text=True)
    log.check(r.returncode == 0, "S1 m_screen.py build: exit %d: %s" % (r.returncode, " | ".join(
        ln for ln in r.stdout.splitlines() if ln.startswith(("PASS", "FAIL")))))
    os.makedirs(os.path.join(root, "seed"))
    shutil.copyfile(os.path.join(cfg["ledger"], "debris-h", "box", "r2", "seed", "seed1.txt"), os.path.join(root, "seed", "seed1.txt"))
    r = subprocess.run([py, "-I", "-B", os.path.join(root, "m", "tests", "m_screen.py"), "screen", root, "--seed", "seed/seed1.txt",
                        "--kend", "17280", "--workers", "2", "--out", "screen/h"], capture_output=True, text=True)
    lines = r.stdout.splitlines()
    scr = [ln for ln in lines if ln.startswith("SCREENED ")]
    log.check(r.returncode == 0 and any(ln.startswith("PASS every worker") for ln in lines),
              "S2 the screen over DEBRIS-H's seed, 17,280 steps: exit %d; %s" % (r.returncode, scr[0] if scr else "no SCREENED line"))
    listed = []
    sp = os.path.join(root, "screen", "h", "screened.txt")
    if os.path.exists(sp):
        for ln in open(sp, encoding="ascii"):
            if ln.strip() and not ln.startswith("#"):
                listed.append((int(ln.split()[0]), int(ln.split()[1])))
    idx = {i for i, k in listed}
    log.check({1595, 1178} <= idx, "C-M5 (control) 1595 and 1178 in the screen's list: %s; the list: %d objects, (index, step) %s" % (
        {1595, 1178} <= idx, len(listed), listed))
    # C-M5b: the planted object
    ts = L.T_S_H
    mu, j2, re_, r0 = 3.986004415e14, 1.0826e-3, 6378136.3, 6511000.0
    v0 = math.sqrt(mu / r0 * (1.0 + 1.5 * j2 * (re_ / r0) ** 2))
    pl = os.path.join(root, "seed", "planted.txt")
    with open(pl, "x", encoding="ascii", newline="\n") as f:
        f.write("# a planted object (gate M5's C-M5b): idx cat flags T_s x y z vx vy vz bc cram\n")
        f.write("0 0 0 %s %s %s %s %s %s %s %s %s\n" % (float.hex(float(ts)), float.hex(r0), float.hex(0.0), float.hex(0.0),
                                                         float.hex(0.0), float.hex(v0), float.hex(0.0), float.hex(0.0),
                                                         float.hex(0.01)))
    res = {}
    for exe, tag in (("build/m_screen", "pm"), ("build/m1h", "ph")):
        r = subprocess.run([py, "-I", "-B", os.path.join(root, "m", "tests", "m_screen.py"), "screen", root, "--seed",
                            "seed/planted.txt", "--kend", "17280", "--workers", "1", "--out", "screen/%s" % tag, "--exe", exe],
                           capture_output=True, text=True)
        n = [ln for ln in r.stdout.splitlines() if ln.startswith("SCREENED ")]
        res[tag] = (r.returncode, n[0] if n else "none")
        # the planted object's smallest and largest distance from its checkpoints is not kept by m1h; its end state is
        ck = os.path.join(root, "screen", tag, "ckpt", "S")
        ends = []
        for fn in sorted(os.listdir(ck)) if os.path.isdir(ck) else []:
            if fn.startswith("k017280"):
                for ln in open(os.path.join(ck, fn), encoding="ascii"):
                    if not ln.startswith("#") and ln.strip():
                        p = ln.split()
                        x, y, z = (struct.unpack(">d", bytes.fromhex(v))[0] for v in p[8:11])
                        ends.append(math.sqrt(x * x + y * y + z * z))
        log.w("planted, %s: exit %d; %s; distance at step 17,280: %s m" % (exe, r.returncode, res[tag][1],
                                                                          ["%.1f" % e for e in ends]))
    log.check(res["pm"][1].startswith("SCREENED 1 ") and res["ph"][1].startswith("SCREENED 0 ") and res["pm"][0] == 0 and res["ph"][0] == 0,
              "C-M5b (control) the planted object between RMIN and RMIN + 25 km: m_screen %s; m1h %s (must be 1 and 0)" % (
                  res["pm"][1], res["ph"][1]))
    log.w("per-object lists stay in <ledger>/debris-m/desktop/m5-%s/root/screen/" % a.tag)
    cpu.close()
    sys.exit(1 if log.close() else 0)


# ------------------------------------------------------------------ M6

M6_CRIT = """M6, the Moon's boundary (DEBRIS-I-build.md section 7: a block ending exactly on a DE421 boundary evaluates its last
stage on the earlier sub-interval, where M1 takes the later): the program (degree 7, the s = 40 images) on the desktop's
executor (j_run, no artifact) over the two hourly blocks either side of the Moon's boundary at 2026-12-02 00:00 TDB
(4,060,800 s): block 1 from 4,057,200 s (DE421's sub-interval chosen at its start, the earlier one, its last stage at the
boundary) and block 2 from 4,060,800 s (the later one); 64 objects, DEBRIS-I's I3 sample in its batch order, from
DEBRIS-H's seed's binary64 states with T_s set to 4,057,200 s (initial conditions only: both sides start from the same
states); 480 steps, 12 boundaries; at binary64 and binary256. Against M1 with the program's forces (m1i traj --model
prog) at cft64 and cft256.
 criterion (DEBRIS-I's I3, i_analyze.i3_compare): at every boundary and object, every component, |program at p - M1 at
    the matching kind| <= 64 n 2^-p S + T_frame (p = 53 or 237; positions S = 7e6 m, T_frame = 1e-3 m; velocities
    8e3 m/s, 1e-6 m/s); t exact; binary64 / cft64 and binary256 / cft256; binary64 / native64 reported beside.
 C-M6 (control, binary64): block 2 given the Moon's coefficients of the sub-interval 4 days on (from 4,406,400 s), its
    start and length kept: the criterion must FAIL somewhere in block 2."""


def mode_m6(cfg, a):
    from fractions import Fraction
    import i_analyze as A
    import i_harness as I
    import i_vals as V
    sys.path.insert(0, HERE)
    import m_stage as S
    scfg = S.cfg_load(a.cfg)
    log = i_lib.Log(cfg["logs"], "m6", SCRIPT, [M6_CRIT], keep_dir=cfg["kept"],
                    modules=MODULES + [os.path.join(HERE, m) for m in ("m_stage.py", "i_harness.py", "i_vals.py", "i_analyze.py")])
    cpu = i_lib.Cpu("m6", os.path.join(cfg["scratch"], "cpu.tsv"))
    out = os.path.join(cfg["dm"], "desktop", "m6-%s" % a.tag)
    if os.path.exists(out):
        raise SystemExit("the M6 folder exists")
    os.makedirs(out)
    B = L.MOON_B
    T0 = B - 3600
    ist = os.path.join(cfg["ledger"], "debris-i", "box-stage", "r1", "in", "i3")
    iplan = json.load(open(os.path.join(ist, "plan.json"), "rb"))
    sel = [i for bt in iplan["batches"] for i in bt["idx"]]
    hseed = os.path.join(cfg["ledger"], "debris-h", "box", "r2", "seed", "seed1.txt")
    # the seed with T_s set to T0 (per-object: the ledger's folder)
    seed6 = os.path.join(out, "seed-m6.txt")
    with open(hseed, "rb") as f, open(seed6, "xb") as g:
        for raw in f:
            ln = raw.decode("ascii")
            if ln.startswith("#") or not ln.strip():
                g.write(raw)
                continue
            p = ln.split()
            p[3] = float.hex(float(T0))
            g.write((" ".join(p) + "\n").encode("ascii"))
    rows = V.read_seed(seed6)
    jrun = os.path.join(cfg["jbuild"], "j_run.exe")
    env = dict(os.environ)
    d = scfg["downloads"].replace("\\", "/")
    env["M1_DOWNLOADS"] = d if d.endswith("/") else d + "/"
    steps = list(range(40, 481, 40))
    m1 = {}
    for kind in ("cft64", "native64", "cft256"):
        op = os.path.join(out, "m1-%s.txt" % kind)
        r = subprocess.run([os.path.join(scfg["bin"], "m1i.exe"), "traj", kind, "--table", scfg["frame_table"], "--seed",
                            "%s:%s" % (seed6, L.sha256_file(seed6)), "--idx", ",".join(str(i) for i in sel), "--nsteps", "480",
                            "--every", "40", "--out", op, "--model", "prog"], capture_output=True, text=True, env=env)
        if r.returncode:
            raise SystemExit("m1i traj %s: %s" % (kind, r.stderr))
        m1[kind], _k = A.read_m1_traj(op)
        log.w("M1 %s --model prog: output sha256 %s" % (kind, L.sha256_file(op)))
    for fmt, kind, pb in (("fp64", "cft64", 53), ("fp256", "cft256", 237)):
        prog = S.program(scfg, fmt, log)
        spec = I.program_runs_spec(prog, [Fraction(T0), Fraction(B)], 6)
        for k, sp in enumerate(spec):
            log.w("%s block %d from %s s: DE421 %s" % (fmt, k + 1, sp["T0"], S.where_text(sp["where"])))
        mo1, mo2 = spec[0]["where"]["mo"], spec[1]["where"]["mo"]
        log.check(mo1[3] == B and mo2[2] == B, "%s: the blocks straddle the Moon's boundary: block 1's sub-interval ends at %s, "
                  "block 2's starts at %s (the boundary %d)" % (fmt, mo1[3], mo2[2], B))

        def runs_file(sp_list, path):
            shared_names = [nm for nm in prog.lane_names if nm in sp_list[0]["shared"]]
            V.write_runs(path, prog.esz, prog.nconst, prog.nscr, prog.nstate, [prog.scr_slot[nm] for nm in shared_names],
                         [(6, prog.scr_slot["t"], sp["t_enc"], sp["bank"], [sp["shared"][nm] for nm in shared_names])
                          for sp in sp_list])
        rp = os.path.join(out, "m6-%s.runs.bin" % fmt)
        runs_file(spec, rp)
        ip = os.path.join(out, "m6-%s.init.bin" % fmt)
        V.write_init(ip, prog.esz, I.lanes_init(prog, [(r[0], r[1], r[2], r[3]) for r in [rows[i] for i in sel]], Fraction(T0)))
        img = os.path.join(scfg["img40"], "program-d7-%s.cftp" % fmt)

        def drive(rpath, tag):
            pre = os.path.join(out, tag)
            with open(pre + ".stdout.txt", "xb") as fo:
                r = subprocess.run([jrun, "run", "--image", img, "--runs", rpath, "--init", ip, "--lanes", str(len(sel)),
                                    "--depth", "512", "--out", pre, "--seg-steps", "40"], stdout=fo, stderr=subprocess.PIPE)
            if r.returncode:
                raise SystemExit("j_run %s: exit %d" % (tag, r.returncode))
            rec, _lb = A.read_prog_segs(pre + ".seg.bin", sel, prog.nstate, prog.esz)
            marks = V.read_marks(pre + ".marks.bin", prog.nscr, prog.nstate, prog.esz)
            log.w("program %s: runs %s, init %s, records %s; marks %d" % (tag, L.sha256_file(rpath), L.sha256_file(ip),
                                                                         L.sha256_file(pre + ".seg.bin"), len(marks)))
            if marks:
                raise SystemExit("marks in M6's run: the replay is not built for this gate")
            return rec
        prec = drive(rp, "m6-%s" % fmt)
        for kd in ([kind, "native64"] if fmt == "fp64" else [kind]):
            fails, shares, tbad, nanp = A.i3_compare(prec, fmt, m1[kd], A.FMT_OF_KIND[kd], steps, sel, pb)
            med, big, n = A.stats(shares)
            text = ("M6 %s against %s: %d values at 12 boundaries x 64 objects; share of the tolerance median %.3g, largest "
                    "%.3g; t mismatches %d; over %d" % (fmt, kd, n, med, big, len(tbad), len(fails)))
            if kd == kind:
                log.check(not fails and not tbad, text)
            else:
                log.w("(beside) " + text)
        for n_ in (240, 280):
            f_, sh_, _t, _n = A.i3_compare(prec, fmt, m1[kind], fmt, [n_], sel, pb)
            log.w("%s at step %d (%s): share of the tolerance largest %.3g over 64 objects" % (
                fmt, n_, "block 1's last boundary, the Moon's boundary" if n_ == 240 else "block 2's first", max(sh_)))
        if fmt != "fp64":
            continue
        # C-M6
        v2 = dict(spec[1]["values"])
        de4, where4 = prog.vals.de_block(B + 4 * 86400)
        log.w("C-M6: the Moon's sub-interval 4 days on: %s" % S.where_text({"mo": where4["mo"]}))
        for k_, val in de4.items():
            if k_.startswith("mo"):
                v2[k_] = val
        sp2 = dict(spec[1])
        sp2["shared"] = {nm: v2[nm] for nm in prog.lane_names if nm != "bc"}
        changed = sum(1 for nm in sp2["shared"] if sp2["shared"][nm] != spec[1]["shared"][nm])
        rpc = os.path.join(out, "m6c-fp64.runs.bin")
        runs_file([spec[0], sp2], rpc)
        pc = drive(rpc, "m6c-fp64")
        fails, _s, _t, _n = A.i3_compare(pc, "fp64", m1["cft64"], "fp64", steps[6:], sel, 53)
        log.check(len(fails) > 0, "C-M6 (control) block 2 with the Moon's coefficients 4 days on (%d shared values changed; lmo "
                  "and tmo kept: %s): %d values over the tolerance in block 2 (must be > 0)" % (
                      changed, sp2["shared"]["lmo"] == spec[1]["shared"]["lmo"] and sp2["shared"]["tmo"] == spec[1]["shared"]["tmo"],
                      len(fails)))
    cpu.close()
    sys.exit(1 if log.close() else 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["m0", "m1", "m1d", "m5", "m6"])
    ap.add_argument("--root", help="m5: a copy of the box's stage (in/ and m/) where tests/h_build.py has run")
    ap.add_argument("--cfg", required=True)
    ap.add_argument("--stage")
    ap.add_argument("--tag", default="r1")
    a = ap.parse_args()
    cfg = cfg_load(a.cfg)
    if a.mode == "m0":
        return mode_m0(cfg, a)
    if a.mode == "m6":
        return mode_m6(cfg, a)
    if a.mode == "m1d":
        return mode_m1d(cfg, a)
    if a.mode == "m5":
        if not a.root:
            raise SystemExit("m5 needs --root")
        return mode_m5(cfg, a)
    if not a.stage:
        raise SystemExit("m1 needs --stage")
    return mode_m1(cfg, a)


if __name__ == "__main__":
    main()
