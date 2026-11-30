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
     hour's rule compressed to 6 minutes): G64's attempts are spaced 60 s (+- 5 s) apart and the track stops at the
     first failed attempt with at least 6 in a row and at least 360 s since the first, not before; that is the 7th
     attempt; G256 records its 3 pieces;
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
    log.check(nth == 7 and exits6 and stops and all(55.0 <= g <= 65.0 for g in gaps) and times[-1] - times[0] >= 360.0 - 5 and
              len(g256) == 3 and rcd == 0,
              "M1(d) run D: G64's attempts %d, every one exit 6: %s; their spacing %s s; the first to the last %.0f s; the track "
              "stopped after attempt %d (%s); G256 recorded %d of 3 pieces" % (
                  nth, exits6, ["%.0f" % g for g in gaps], (times[-1] - times[0]) if times else -1, nth,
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["m0", "m1"])
    ap.add_argument("--cfg", required=True)
    ap.add_argument("--stage")
    ap.add_argument("--tag", default="r1")
    a = ap.parse_args()
    cfg = cfg_load(a.cfg)
    if a.mode == "m0":
        return mode_m0(cfg, a)
    if not a.stage:
        raise SystemExit("m1 needs --stage")
    return mode_m1(cfg, a)


if __name__ == "__main__":
    main()
