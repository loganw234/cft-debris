"""m_analyze.py - cft-debris DEBRIS-M, phase 2: the weekend run's criteria L1 to L6, from its records in the ledger, on
the desktop. Standard library only.

cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-M, 2026-11-30. The box's half (L3, and
the box's methods in L4) calls DEBRIS-H's tests/h_analyze.py as it stands, its METHODS narrowed to this run's tracks;
the G records are read with tests/m_lib.py and the box's with tests/h_lib.py; the G half of L4 is tests/m_check.py's
check mode, run on its own. All cft-debris's own, MIT.

usage: python -I -B tests/m_analyze.py MODE --cfg CFG.json [--tag T] [--jrun <the desktop's j_run.exe>]
  l1     L1, from the G service's run copy (and the G side of L6's events);
  audit  L2: the G tracks' audit on the desktop's software executor; the marks; the restarts' comparisons;
  retried  beside L2, defined after the data: the pieces retried after the card's aborts, replayed as the audit does;
  box    L3, and the box's halves of L4 and L6, through tests/h_analyze.py;
  l5     L5: G64 against A64 and against G256 at every 10-minute boundary;
  l6     L6: both machines' stops, restarts, pauses, behind pieces, marks and fetch stops in time order, and the
         clocks' offsets as the lead's ledger records them.
CFG.json is tests/m_check.py's (repo, scratch, ledger, downloads, java, boxin). The records' places are fixed below
(paths()). Logs hold aggregates, pieces, lanes and seed indices only (no catalogue number, state, home path or GPU
bus: a device line's bus is written "bus <bus>"); per-attempt, per-piece and per-object tables go to the ledger's
debris-m/phase2/<mode>-<tag>/.
"""
import argparse
import collections
import json
import math
import os
import random
import re
import subprocess
import sys
import time
import types
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h_lib as H  # noqa: E402
import h_analyze as HA  # noqa: E402
import i_lib  # noqa: E402
import m_check as MC  # noqa: E402
import m_lib as L  # noqa: E402

SCRIPT = os.path.abspath(__file__)
MODULES = [os.path.join(HERE, m) for m in ("m_lib.py", "h_lib.py", "h_analyze.py", "m_check.py", "h_check.py", "i_lib.py")]
DRAW_SEED = 20261128
STEP = 15
SEG = 40
NPIECE = 360
AUDIT_PIECES = 36
AUDIT_LANES = 64
SPELL_GAP_S = 600.0
BUS = re.compile(r"bus [0-9A-Fa-f]{4}:[0-9A-Fa-f]{2}:[0-9A-Fa-f]{2}\.[0-9A-Fa-f]")

L1_CRIT = """
L1, the G tracks carried in real time (DEBRIS-M's plan, "The long run's criteria"; fixed before the data):
 inputs: the G root's copy equals its COPIED.sha256 (every file listed equal, none unlisted); the card's stage of
   record (<ledger>/debris-m/gpu-stage/r3/in) equals its EXPECTED.sha256, whose SHA-256 is the service's
   stage_expected_sha256; the base INITs equal the service's SHA-256.
 (a) every piece of the window completes: for each track the manifest's rows of kind `run` name pieces 0 to 359 once
     each; each record equals its manifest SHA-256, is one record (run 0, segment 40) of every lane, and every lane's t
     is T_s + 600 (p + 1) exactly; each good attempt's provenance is DONE and names the staged image's and the piece's
     staged SHA-256; and every attempt's provenance (good or failed) names an INIT whose SHA-256 equals the base INIT
     with piece p - 1's record's state, rebuilt here (the base itself for p = 0): the chain.
 (b) no piece is late: a piece is LATE if its good attempt ended after its last step was due (unix_ref + 15 (40 p +
     40)); recounted from the manifest's launch and end, rows of kind `rerun` dropped (verifier-M), held to the
     service's status.json, its SUMMARY lines and its PIECE lines.
 (c) every call is under 1,000 ms: every call after each attempt's warm-up (its `seg` lines' call_ns; READY: "no call
     past 1,000 ms after warm-up"), in every attempt, good or failed.
 (d) every piece's device line is J0's: every attempt's device line equals M2's reference D0
     (debris-m/gpu/m2-5060/m2ctl/device.txt), which must itself equal J0's (debris-j/gpu/r1/out/j0.001/k1.stdout.txt).
 (e) MEASURED: the pieces that start behind (launch after the first step's due time, unix_ref + 15 (40 p + 1)), with
     their lags, recounted as (b); reruns (kind `rerun`) counted, not judged.
 Beside them, MEASURED: every failed attempt with its time and cause (the log's reason, the provenance's status);
 spells (failed attempts of either track, each less than 600 s after the one before); the card's readings before each
 attempt (memory used, utilisation; nvidia-smi index 1); one piece at a time (no two attempts overlap).
"""

AUDIT_CRIT = """
L2, the G tracks' bits (DEBRIS-M's plan, "The audit" and "The long run's criteria"; fixed before the data):
 the draw: one random.Random(20261128); for G64, then G256: its 36 pieces = sorted(rng.sample(range(360), 36)), then for
   each of those pieces in that order its 64 lanes = sorted(rng.sample(range(2687), 64)).
 a replay: the desktop's j_run (DEBRIS-J's driver on libcft's software executor, no artifact) on the staged s = 1 image
   and the staged one-run file of the piece (each held to the service's SHA-256), and an INIT of the drawn lanes, each
   its base INIT bytes with its state replaced by the card's record of piece p - 1 (the base's own for p = 0; the
   card's records held to the manifest), with --lanes 64 --depth 512 --seg-steps 1 --keep-every 40 --warmup-lanes 8
   (the service's options less the card's artifact, device check and abort); two replays at a time.
 (a) every replay exits 0 with its provenance DONE and one record (0, 40), and that record equals the card's record of
     the piece in every drawn lane, state and lane byte, bit for bit (72 replays, 4,608 lane-pieces);
 (b) every marked lane-segment, replayed, is equal: the marks are counted from every attempt's marks file and from the
     manifest; with none, nothing is replayed; with any, this script says so and stops (no replay of marks is built,
     as none was expected and none can be tested);
 (c) every restart's comparison is equal: rewrites.tsv's rows and the log's REWRITE lines (none if no restart), with
     the starts in starts.tsv.
 control C-L2: the first drawn piece of G64 replayed again with its first drawn lane's x one unit in the last place up
   (m_lib.plant_up): exactly that lane differs from the card's record (its state among what differs), every other lane
   equal, state and lane byte.
"""

BOX_CRIT = """
L3, the box's run: DEBRIS-H's H7 (a), (c), (d) and (f), as H7 states them (tests/h_analyze.py's criteria, below), on
 this run's records (<ledger>/debris-m/box/r1). H7 (b) and (e) are MEASURED, not judged (the plan: S004 shares the box
 all weekend): h_analyze's checks for them are written here as MEASURED lines, each saying what H7's letter would read.
 inputs, in place of h_analyze's check_inputs (DEBRIS-H's own copies): every file of the ledger's box/r1 equals
 box/MANIFEST.r1.copy-001.sha256 (the box's own hashes) and none is unlisted; the leap-second file is the stage's
 (h_analyze.LEAPS_SHA). (d)'s copy check uses that manifest where DEBRIS-H's used its copy-003.
 h_analyze's METHODS is narrowed to A256, A64 and B (this run had no A64f track; its tables' A64f columns are empty);
 its fetch rule's resumes: none (the fetcher never stopped). Nothing else in h_analyze is changed.
L4, the box's half, MEASURED, no pass condition: h_analyze's measurements of A256, A64 and (B) by horizon e - e0 and
 its other cells; the G half is tests/m_check.py check's log.
L6, the box's side, MEASURED: h_analyze's timeline (starts, restarts, exits, pauses, fetch and check ends), the
 restarts' REWRITE comparisons, the decays.
"""

L5_CRIT = """
L5, MEASURED, no pass condition (DEBRIS-M's plan, "The tracks compared at each 10-minute boundary"):
 at every boundary K = 0 to 360 (t = T_s + 600 K): the G tracks' base INIT at K = 0, else piece K - 1's record (held to
 the manifest; every lane's t asserted equal to T_s + 600 K); A64's checkpoint k = 40 K (held to the box's
 svc/manifest.tsv; its header's k asserted, and its object count):
 - G64 against G256: the distance of their positions' binary64 roundings (G256's rounded to nearest, ties to even, by
   an integer routine asserted equal to m_lib.to_f64 on every position at K = 1, 180 and 360), over all lanes: median
   and largest;
 - G64 against A64, the model gap (Q3): the distance over the objects A64 has not decayed (decay step -1), lanes
   matched to objects by lanes.json's seed_idx: median and largest.
 Logged every 6 hours (K a multiple of 36), and over the run (the largest median and the largest distance, with K);
 the full table to the ledger.
"""

L6_CRIT = """
L6, the weekend (DEBRIS-M's plan): every stop, restart, pause, behind piece, mark and fetch stop is logged with its time
 and cause, and the clocks' offsets at the launch and at the end. Judged here, from the records:
 (i) every such event of either machine has a log line or record row giving its time and its cause. A behind piece's
     cause is taken as logged when the log holds failed attempts of that piece itself, or failed attempts of either
     track between the last piece of its own track that started on time and its launch, or the piece before it on its
     track ended after this piece's first step was due; else NOT LOGGED. (Widened after the dev trial l6-d1, before the
     run of record: its first wording counted only failures after the last on-time start of either track, and missed
     G256 p144, whose own 26 failed attempts are logged.) A fetch stop is a stop file or a non-200 response (the box's
     requests.tsv: its time and its findings).
 (ii) the clocks' offsets (the box, the desktop, cft-gpu) logged at the launch and at the end: READ from the lead's
     ledger (lead.md), the lines of the DEBRIS-M entries from the launch (2026-11-27) to the run's end (2026-11-30)
     that state a clock's agreement or offset.
 Every event is listed in time order in the ledger's table; the log carries the counts and the spells.
"""


# ------------------------------------------------------------------ places and logs

def paths(cfg):
    dm = os.path.join(cfg["ledger"], "debris-m")
    P = types.SimpleNamespace()
    P.dm = dm
    P.groot = os.path.join(dm, "gpu", "wk")
    P.grun = os.path.join(P.groot, "wk")
    P.gbase = os.path.join(P.groot, "base", "wk1")
    P.gstage = os.path.join(dm, "gpu-stage", "r3", "in")
    P.d0 = os.path.join(dm, "gpu", "m2-5060", "m2ctl", "device.txt")
    P.j0 = os.path.join(cfg["ledger"], "debris-j", "gpu", "r1", "out", "j0.001", "k1.stdout.txt")
    P.box = os.path.join(dm, "box", "r1")
    P.boxman = os.path.join(dm, "box", "MANIFEST.r1.copy-001.sha256")
    P.leaps = os.path.join(cfg["boxin"], "orekit", "tai-utc.dat")
    P.leadmd = os.path.join(cfg["ledger"], "lead.md")
    return P


class Red(MC.Redacted):
    """m_check's redacted log, with a device line's PCI bus written as <bus>."""

    def red(self, s):
        return BUS.sub("bus <bus>", MC.Redacted.red(self, s))


class Measured:
    """For H7 (b) and (e), measured and not judged: a check becomes a MEASURED line saying what H7's letter reads."""

    def __init__(self, log):
        self.log = log

    def w(self, s=""):
        m = re.match(r"^RESULT (H7\(\w\)): (.*)$", s)
        if m:
            s = "MEASURED, not judged (the plan): %s by its letter would read %s" % (m.group(1), m.group(2))
        return self.log.w(s)

    def check(self, ok, s):
        self.log.w("MEASURED, not judged (H7's letter %s): %s" % ("holds" if ok else "does not hold", s))
        return ok


class AuditLabel:
    """h_analyze's (d) names DEBRIS-H's audit time in its label; this run's audit log is read from the ledger's copy."""

    def __init__(self, log):
        self.log = log

    def w(self, s=""):
        return self.log.w(s.replace("audit.001.log (the box, 2026-11-21 15:57)", "audit.001.log (the box's, the ledger's copy)"))

    def check(self, ok, s):
        return self.log.check(ok, s)


def open_log(cfg, name, crits):
    return Red(i_lib.Log(cfg["logs"], name, SCRIPT, crits, keep_dir=cfg["kept"], modules=MODULES), cfg)


def outdir(cfg, mode, tag):
    d = os.path.join(cfg["dm"], "phase2", "%s-%s" % (mode, tag))
    if os.path.exists(d):
        raise SystemExit("%s exists: a new tag each time" % d)
    os.makedirs(d)
    return d


def write_table(path, head, rows, title):
    lines = ["# " + title, "\t".join(head)] + ["\t".join(str(x) for x in r) for r in rows]
    H.write_new(path, ("\n".join(lines) + "\n").encode("ascii"))
    return L.sha256_file(path)


def lab(u):
    """a unix time as the run's local label (-0700)"""
    return time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(u - 7 * 3600)) + ".%03d" % int(round((u % 1) * 1000) % 1000)


def unix_of(label):
    if label in (None, "-"):
        return None
    return datetime.strptime(label, "%Y-%m-%d %H:%M:%S.%f%z").timestamp()


# ------------------------------------------------------------------ the G run's records

PIECE_RE = re.compile(
    r"^(?P<t>\S+ \S+) PIECE (?P<track>\S+) p(?P<p>\d+) a(?P<a>\S+) (?P<kind>\S+): (?:OK|FAILED \((?P<why>.*?)\)); "
    r"launch (?P<launch>.+?) end (?P<end>.+?); first step due (?P<fd>.+?), last due (?P<ld>.+?); "
    r"(?:on time|BEHIND lag (?P<lag>[-\d.]+) s)(?:; LATE by (?P<late>[-\d.]+) s)?; wall (?P<wall>\S+) s; "
    r"call max (?P<cmax>\S+) ms; warm-up (?P<wu>\S+) ms; lock wait (?P<lw>\S+) s; marks (?P<marks>\S+); "
    r"device (?P<dev>.*?); card before \[(?P<cb>.*?)\] after \[(?P<ca>.*?)\](?P<rest>.*)$")


class GRun:
    def __init__(self, P):
        self.P = P
        j = lambda *a: json.load(open(os.path.join(*a), encoding="ascii"))  # noqa: E731
        self.svc = j(P.grun, "service.json")
        self.cm = j(P.grun, "clock_map.json")
        self.status = j(P.grun, "status.json")
        self.info = j(P.gbase, "lanes.json")
        self.tracks = collections.OrderedDict((t["name"], t) for t in self.svc["tracks"])
        self.man = []
        for ln in open(os.path.join(P.grun, "manifest.tsv"), encoding="ascii"):
            if ln.startswith("#") or not ln.strip():
                continue
            q = ln.rstrip("\n").split("\t")
            self.man.append({"seen": float(q[0]), "track": q[1], "piece": int(q[2]), "attempt": int(q[3]), "record": q[4],
                             "sha": q[5], "bytes": int(q[6]), "marks": q[7], "marks_sha": q[8], "marks_bytes": int(q[9]),
                             "marked": int(q[10]), "launch": float(q[11]), "end": float(q[12]), "kind": q[13]})
        self._rec = {}

    def due(self, k):
        c = self.cm
        return c["unix_ref"] + (self.svc["t_s"] + STEP * k - c["t_ref"]) / c["speed"]

    def first_due(self, p):
        return self.due(SEG * p + 1)

    def last_due(self, p):
        return self.due(SEG * p + SEG)

    def base(self, name):
        t = self.tracks[name]
        b = L.read(os.path.join(self.P.gbase, self.info["formats"][t["fmt"]]["init"]))
        if L.sha256_bytes(b) != t["base_sha256"]:
            raise SystemExit("%s: the base INIT is not the service's" % name)
        return b

    def runs(self, name):
        """{piece: the manifest row of kind run} (the first such row of a piece; rerun rows dropped)"""
        out = {}
        for r in self.man:
            if r["track"] == name and r["kind"] == "run" and r["piece"] not in out:
                out[r["piece"]] = r
        return out

    def record(self, row):
        b = L.read(os.path.join(self.P.groot, row["record"]))
        if L.sha256_bytes(b) != row["sha"]:
            raise SystemExit("%s: the record does not match the manifest" % row["record"])
        return b

    def log_lines(self):
        out = []
        for ln in open(os.path.join(self.P.grun, "logs", "gsvc.001.log"), encoding="utf-8"):
            if ln.startswith("#"):
                continue
            w = ln.rstrip("\n").split(" ", 3)
            if len(w) >= 3:
                out.append((w[0] + " " + w[1], w[2], w[3] if len(w) > 3 else "", ln.rstrip("\n")))
        return out

    def pieces_logged(self):
        out = []
        for t, kind, rest, ln in self.log_lines():
            if kind != "PIECE":
                continue
            m = PIECE_RE.match(ln)
            if not m:
                raise SystemExit("a PIECE line this script cannot read: %s" % BUS.sub("bus <bus>", ln[:160]))
            d = m.groupdict()
            d["ok"] = d["why"] is None
            d["p"] = int(d["p"])
            for k in ("launch", "end", "fd", "ld"):
                d[k + "_u"] = unix_of(d[k])
            d["lag"] = float(d["lag"]) if d["lag"] else None
            d["late"] = float(d["late"]) if d["late"] else None
            cb = [x.strip() for x in d["cb"].split(",")]
            d["used_before"] = float(cb[2]) if len(cb) >= 8 else None
            d["util_before"] = float(cb[4]) if len(cb) >= 8 else None
            out.append(d)
        return out


def stdout_info(path):
    dev, calls, warm, abort, rep = None, [], None, None, {}
    for ln in open(path, encoding="utf-8", errors="replace"):
        if ln.startswith("device "):
            dev = ln[7:].rstrip("\r\n")
        elif ln.startswith("seg "):
            w = ln.split()
            calls.append(int(w[w.index("call_ns") + 1]))
        elif ln.startswith("warmup "):
            w = ln.split()
            warm = int(w[w.index("call_ns") + 1])
        elif ln.startswith("ABORT "):
            abort = ln.strip()
        elif ln.startswith("REPORT "):
            k, _, v = ln[7:].strip().partition(" ")
            rep[k] = v
    return {"dev": dev, "calls": calls, "warm": warm, "abort": abort, "rep": rep}


def prov_info(path):
    d = {"status": None, "init": None, "runs": None, "image": None}
    if not os.path.exists(path):
        return d
    for ln in open(path, encoding="utf-8", errors="replace"):
        w = ln.split()
        if not w:
            continue
        if w[0] == "status":
            d["status"] = ln.strip()[7:]
        elif w[0] in ("init", "runs", "image") and len(w) >= 4 and w[2] == "sha256":
            d[w[0]] = w[3]
    return d


def attempts_on_disk(G, name):
    d = os.path.join(G.P.grun, "out", name)
    out = []
    for f in sorted(os.listdir(d)):
        m = re.match(r"^p(\d{4})\.a(\d{2})\.stdout\.txt$", f)
        if m:
            out.append((int(m.group(1)), int(m.group(2)), os.path.join(d, f[:-len(".stdout.txt")])))
    return out


def chain_shas(G, name):
    """{piece: SHA-256 of the INIT the chain gives it}: the base for 0, else the base with piece p - 1's record's state"""
    t = G.tracks[name]
    base = G.base(name)
    runs = G.runs(name)
    out = {0: L.sha256_bytes(base)}
    for p in range(1, t["pieces"]):
        if p - 1 not in runs:
            break
        out[p] = L.sha256_bytes(L.chain_init(base, G.record(runs[p - 1]), t["lanes"], t["nscr"], t["esz"]))
    return out


def spells_of(failed):
    """failed attempts (dicts with launch_u, end_u) of both tracks, in time order, grouped: a new spell when an attempt
    begins SPELL_GAP_S or more after the previous one ended"""
    out = []
    for d in sorted(failed, key=lambda x: x["launch_u"]):
        if out and d["launch_u"] - out[-1][-1]["end_u"] < SPELL_GAP_S:
            out[-1].append(d)
        else:
            out.append([d])
    return out


# ------------------------------------------------------------------ L1

def mode_l1(cfg, a):
    P = paths(cfg)
    log = open_log(cfg, "l1", [L1_CRIT])
    cpu = i_lib.Cpu("l1", os.path.join(cfg["scratch"], "cpu.tsv"))
    out = outdir(cfg, "l1", a.tag)
    # inputs
    n, bad, unl = L.expected_check(P.groot, "COPIED.sha256")
    log.check(n > 0 and not bad and not unl, "inputs: the G root's copy equals COPIED.sha256 (sha256 %s): %d files listed, %d differ or are missing, %d unlisted" % (
        L.sha256_file(os.path.join(P.groot, "COPIED.sha256")), n, len(bad), len(unl)))
    G = GRun(P)
    n, bad, unl = L.expected_check(P.gstage)
    esha = L.sha256_file(os.path.join(P.gstage, "EXPECTED.sha256"))
    log.check(n > 0 and not bad and not unl and esha == G.svc["stage_expected_sha256"],
              "inputs: the card's stage of record (gpu-stage/r3/in) equals its EXPECTED.sha256 (%s; the service's %s): %d files, %d differ, %d unlisted" % (
                  esha[:16], G.svc["stage_expected_sha256"][:16], n, len(bad), len(unl)))
    for name in G.tracks:
        G.base(name)
    log.w("the run: service.json sha256 %s (created by %s); T_s %r; unix_ref %r; T_s due %s; the last step due %s" % (
        L.sha256_file(os.path.join(P.grun, "service.json")), G.svc["created_by"], G.svc["t_s"], G.cm["unix_ref"],
        lab(G.due(0)), lab(G.due(SEG * NPIECE))))
    log.w("tracks: %s" % "; ".join("%s %s, %d lanes, %d pieces, abort %g ms" % (t["name"], t["fmt"], t["lanes"], t["pieces"], t["abort_ms"])
                                    for t in G.tracks.values()))
    pl = G.pieces_logged()
    rows_att = []
    allfailed = []
    ok_all = {"a": True, "b": True, "c": True, "d": True}
    d0 = open(P.d0, encoding="utf-8").read().strip("\r\n")
    j0 = [ln[7:].rstrip("\r\n") for ln in open(P.j0, encoding="utf-8") if ln.startswith("device ")]
    log.check(len(j0) == 1 and j0[0] == d0, "(d) M2's reference D0 equals J0's device line (the RTX 5060 Ti's, DEBRIS-J): %s" % d0)
    ok_all["d"] &= len(j0) == 1 and j0[0] == d0
    summary_lines = [rest for t, kind, rest, ln in G.log_lines() if kind == "SUMMARY"]
    for name, t in G.tracks.items():
        log.w("\n# ---- %s (%s)" % (name, t["fmt"]))
        runs = G.runs(name)
        reruns = [r for r in G.man if r["track"] == name and r["kind"] != "run"]
        dup = sum(1 for r in G.man if r["track"] == name and r["kind"] == "run") - len(runs)
        okp = sorted(runs) == list(range(t["pieces"])) and dup == 0
        # the records
        want_t = {}
        badrec = []
        for p, r in sorted(runs.items()):
            b = G.record(r)
            rr = L.records(b, t["lanes"], t["esz"])
            wt = L.to_bytes(L.enc_int(int(G.svc["t_s"]) + 600 * (p + 1), t["fmt"]), t["fmt"])
            if len(rr) != 1 or rr[0][:2] != (0, SEG) or L.record_t(b, t["lanes"], t["esz"], t["fmt"]) != {wt}:
                badrec.append(p)
        chain = chain_shas(G, name)
        atts = attempts_on_disk(G, name)
        logged = {(d["p"], int(d["a"])): d for d in pl if d["track"] == name and d["a"] != "--"}
        nolog = [d for d in pl if d["track"] == name and d["a"] == "--"]
        badprov, badchain, devbad, over, rows = [], [], [], [], []
        calls_good, warm_all = [], []
        for p, k, pre in atts:
            si = stdout_info(pre + ".stdout.txt")
            pv = prov_info(pre + ".prov.txt")
            d = logged.get((p, k))
            good = runs.get(p) is not None and runs[p]["attempt"] == k
            cmax = max(si["calls"]) / 1e6 if si["calls"] else None
            if si["abort"] and not si["calls"]:
                m = re.search(r"took ([\d.]+) ms", si["abort"])
                cmax = float(m.group(1)) if m else None
            if si["warm"] is not None:
                warm_all.append(si["warm"] / 1e6)
            if cmax is not None and cmax >= 1000.0:
                over.append((p, k, cmax))
            if good:
                calls_good.append(cmax)
                if pv["status"] != "DONE" or pv["runs"] != t["piece_sha256"][p] or pv["image"] != t["image_sha256"]:
                    badprov.append((p, k))
            if pv["init"] is not None and chain.get(p) != pv["init"]:
                badchain.append((p, k))
            if si["dev"] != d0:
                devbad.append((p, k))
            if d is None:
                badprov.append((p, k, "no PIECE line"))
                continue
            if not d["ok"]:
                allfailed.append(dict(d, track=name, cmax=cmax, status=pv["status"]))
            rows.append([name, p, k, d["kind"], "ok" if d["ok"] else "failed", "%.3f" % d["launch_u"], "%.3f" % d["end_u"],
                         "%.3f" % G.first_due(p), "%.3f" % G.last_due(p), d["lag"] if d["lag"] is not None else "",
                         d["late"] if d["late"] is not None else "", "%.1f" % cmax if cmax is not None else "",
                         "%.1f" % (si["warm"] / 1e6) if si["warm"] is not None else "", d["lw"],
                         "equal" if si["dev"] == d0 else "DIFFERS", d["used_before"], d["util_before"],
                         pv["status"] or "", (d["why"] or "").replace("\t", " ")])
        rows_att += rows
        ok = log.check(okp and not badrec and not badprov and not badchain and len(atts) == len(logged) and not nolog,
                       "(a) %s: %d pieces recorded of %d (kind run, pieces 0..%d once each: %s; %d duplicate run rows); %d records not one record (0, 40) with every lane's t at T_s + 600 (p + 1) %s; %d attempts on disk, %d PIECE lines with an attempt, %d without; provenance: %d good attempts not DONE or not the staged image's and piece's SHA-256; the chain: %d attempts whose INIT SHA-256 is not the base with the previous record's state (%d INITs rebuilt)" % (
                           name, len(runs), t["pieces"], t["pieces"] - 1, okp, dup, len(badrec), badrec[:5], len(atts), len(logged),
                           len(nolog), len(badprov), len(badchain), len(chain)))
        ok_all["a"] &= ok
        # behind and late, from the manifest, against the log and the counters
        beh = [(p, r["launch"] - G.first_due(p)) for p, r in sorted(runs.items()) if r["launch"] > G.first_due(p)]
        lat = [(p, r["end"] - G.last_due(p)) for p, r in sorted(runs.items()) if r["end"] > G.last_due(p)]
        lg_beh = sorted(d["p"] for d in pl if d["track"] == name and d["ok"] and d["kind"] == "run" and d["lag"] is not None)
        lg_lat = sorted(d["p"] for d in pl if d["track"] == name and d["ok"] and d["kind"] == "run" and d["late"] is not None)
        st = G.status["tracks"][name]
        sm = [s for s in summary_lines if s.startswith(name + " ")]
        same = [p for p, _ in beh] == lg_beh and [p for p, _ in lat] == lg_lat and st["behind"] == len(beh) and st["late"] == len(lat) \
            and sm and ("behind %d, late %d" % (len(beh), len(lat))) in sm[0] and st["attempts"] == len(atts)
        log.check(same, "the recount (manifest, kind run; %d rerun rows dropped) equals the log's PIECE lines and the counters: behind %d, late %d (status.json %d, %d; SUMMARY '%s'); attempts %d (status.json %d)" % (
            len(reruns), len(beh), len(lat), st["behind"], st["late"], sm[0] if sm else "missing", len(atts), st["attempts"]))
        ok = log.check(not lat, "(b) %s: no piece late: %d late%s" % (
            name, len(lat), (": " + ", ".join("p%d by %.1f s (ended %s)" % (p, x, lab(runs[p]["end"])) for p, x in lat)) if lat else ""))
        ok_all["b"] &= ok
        ok = log.check(not over, "(c) %s: every call after the warm-up under 1,000 ms, every attempt: %d attempts with a call of 1,000 ms or more (largest %.1f ms); the good pieces' largest call %.1f ms (median of their largest %.1f ms); warm-up calls (not judged) up to %.1f ms" % (
            name, len(over), max([x[2] for x in over] or [0.0]), max(c for c in calls_good if c is not None),
            H.median([c for c in calls_good if c is not None]), max(warm_all or [0.0])))
        ok_all["c"] &= ok
        ok = log.check(not devbad, "(d) %s: every attempt's device line equals D0: %d of %d differ" % (name, len(devbad), len(atts)))
        ok_all["d"] &= ok
        log.w("MEASURED (e) %s: %d pieces started behind: %s" % (name, len(beh), ", ".join("p%d lag %.1f s (%s)" % (
            p, x, lab(runs[p]["launch"])) for p, x in beh) or "none"))
        log.w("MEASURED (e) %s: reruns (kind rerun) %d; failed attempts %d; attempts a piece: %s" % (
            name, len(reruns), len(atts) - len(runs), dict(sorted(collections.Counter(collections.Counter(p for p, k, pre in atts).values()).items()))))
        mk = [r for r in G.man if r["track"] == name and (r["marked"] or r["marks_bytes"])]
        log.w("MEASURED %s marks: %d manifest rows with marks (sum %d)" % (name, len(mk), sum(r["marked"] for r in mk)))
    # across the tracks
    log.w("\n# ---- both tracks")
    ivs = sorted((d["launch_u"], d["end_u"], d["track"], d["p"]) for d in pl if d["launch_u"] and d["end_u"])
    ovl = [(x, y) for x, y in zip(ivs, ivs[1:]) if y[0] < x[1]]
    log.w("MEASURED one piece at a time: %d attempts; %d overlaps%s" % (len(ivs), len(ovl), (": %s" % ovl[:3]) if ovl else ""))
    why = collections.Counter(re.sub(r"call \d+ \(run 0 segment \d+\) took [\d.]+ ms", "call N took X ms", d["why"]) for d in allfailed)
    log.w("MEASURED failed attempts %d, by cause: %s" % (len(allfailed), "; ".join("%d x '%s'" % (v, k) for k, v in why.most_common())))
    used_ok = [d["used_before"] for d in pl if d["ok"] and d["used_before"] is not None]
    util_ok = [d["util_before"] for d in pl if d["ok"] and d["util_before"] is not None]
    log.w("MEASURED the card before the good attempts: memory used median %.0f MiB, largest %.0f MiB; utilisation median %.0f%%, largest %.0f%%" % (
        H.median(used_ok), max(used_ok), H.median(util_ok), max(util_ok)))
    sp = spells_of(allfailed)
    for i, s in enumerate(sp, 1):
        c = collections.Counter(d["track"] for d in s)
        used = [d["used_before"] for d in s if d["used_before"] is not None] or [float("nan")]
        util = [d["util_before"] for d in s if d["util_before"] is not None] or [float("nan")]
        log.w("MEASURED spell %d: %s to %s; failed attempts %s; pieces %s; calls up to %.1f ms; the card before them: memory used %.0f to %.0f MiB, utilisation %.0f to %.0f%%" % (
            i, s[0]["launch"], s[-1]["end"], ", ".join("%s %d" % kv for kv in sorted(c.items())),
            ", ".join(sorted(set("%s p%d" % (d["track"], d["p"]) for d in s))), max(d["cmax"] or 0.0 for d in s),
            min(used), max(used), min(util), max(util)))
    tsha = write_table(os.path.join(out, "attempts.tsv"), ["track", "piece", "attempt", "kind", "result", "launch_unix", "end_unix",
                                                         "first_due_unix", "last_due_unix", "behind_lag_s", "late_s", "call_max_ms",
                                                         "warmup_ms", "lock_wait_s", "device", "card_used_before_mib",
                                                         "card_util_before_pct", "prov_status", "why"],
                       rows_att, "m_analyze l1: every attempt of the G tracks (pieces only; no object)")
    log.w("table <ledger>/debris-m/phase2/l1-%s/attempts.tsv sha256 %s (%d rows)" % (a.tag, tsha, len(rows_att)))
    log.w("\n# L1: (a) %s; (b) %s; (c) %s; (d) %s; (e) MEASURED" % tuple("PASS" if ok_all[k] else "FAIL" for k in "abcd"))
    cpu.close()
    return log.close()


# ------------------------------------------------------------------ L2, the audit

def draw_audit(G):
    rng = random.Random(DRAW_SEED)
    out = []
    for name in ("G64", "G256"):
        t = G.tracks[name]
        for p in sorted(rng.sample(range(t["pieces"]), AUDIT_PIECES)):
            out.append([name, p, None])
        for x in out:
            if x[0] == name:
                x[2] = sorted(rng.sample(range(t["lanes"]), AUDIT_LANES))
    return [tuple(x) for x in out]


def replay_init(base, prev, n_all, nscr, esz, lanes, plant_lane=None):
    lane_b = nscr * esz
    w = L.NST * esz
    so = L.records(prev, n_all, esz)[0][2] if prev is not None else None
    parts = []
    for l in lanes:
        b = bytearray(base[l * lane_b:(l + 1) * lane_b])
        if prev is not None:
            b[0:w] = prev[so + l * w:so + (l + 1) * w]
        if plant_lane == l:
            b[esz:2 * esz] = L.plant_up(bytes(b[esz:2 * esz]))     # x, one unit in the last place up
        parts.append(bytes(b))
    return b"".join(parts)


def compare_lanes(drec, crec, lanes, n_all, esz):
    rr = L.records(drec, len(lanes), esz)
    if len(rr) != 1 or rr[0][:2] != (0, SEG):
        return None
    _r, _s, dso, dlo = rr[0]
    _r, _s, cso, clo = L.records(crec, n_all, esz)[0]
    w = L.NST * esz
    diff = []
    for i, l in enumerate(lanes):
        if drec[dso + i * w:dso + (i + 1) * w] != crec[cso + l * w:cso + (l + 1) * w]:
            diff.append((l, "state"))
        if drec[dlo + i] != crec[clo + l]:
            diff.append((l, "byte"))
    return diff


def run_jobs(jobs, nmax=2):
    pending, running = list(jobs), []
    while pending or running:
        while pending and len(running) < nmax:
            j = pending.pop(0)
            H.assert_safe(j["argv"])
            fo, fe = open(j["pre"] + ".stdout.txt", "xb"), open(j["pre"] + ".stderr.txt", "xb")
            j["t0"] = time.time()
            running.append((j, subprocess.Popen([str(x) for x in j["argv"]], stdout=fo, stderr=fe), fo, fe))
        for x in list(running):
            if x[1].poll() is not None:
                x[2].close()
                x[3].close()
                x[0]["rc"] = x[1].returncode
                x[0]["wall"] = time.time() - x[0]["t0"]
                running.remove(x)
        time.sleep(0.05)


def mode_audit(cfg, a):
    P = paths(cfg)
    log = open_log(cfg, "audit", [AUDIT_CRIT])
    cpu = i_lib.Cpu("audit", os.path.join(cfg["scratch"], "cpu.tsv"))
    out = outdir(cfg, "audit", a.tag)
    work = os.path.join(out, "work")
    os.makedirs(work)
    jrun = os.path.abspath(a.jrun)
    G = GRun(P)
    n, bad, unl = L.expected_check(P.gstage)
    esha = L.sha256_file(os.path.join(P.gstage, "EXPECTED.sha256"))
    log.check(n > 0 and not bad and not unl and esha == G.svc["stage_expected_sha256"],
              "inputs: the card's stage of record equals its EXPECTED.sha256 (%s, the service's): %d files, %d differ, %d unlisted" % (esha[:16], n, len(bad), len(unl)))
    log.w("the desktop's j_run: sha256 %s (DEBRIS-M's phase-1 build of tests/j_run.c on libcft's software executor)" % L.sha256_file(jrun))
    draw = draw_audit(G)
    if a.limit:
        draw = [x for x in draw if x[0] == "G64"][:a.limit] + [x for x in draw if x[0] == "G256"][:a.limit]
        log.w("TEST ONLY (--limit %d): the first %d draws of each track; not an audit of record" % (a.limit, a.limit))
    for name in ("G64", "G256"):
        log.w("the draw, %s: pieces %s" % (name, [p for nm, p, ls in draw if nm == name]))
    H.write_new(os.path.join(out, "draw.json"), json.dumps([[nm, p, ls] for nm, p, ls in draw]).encode("ascii"))
    log.w("the draw's lanes, every piece: <ledger>/debris-m/phase2/audit-%s/draw.json sha256 %s" % (a.tag, L.sha256_file(os.path.join(out, "draw.json"))))
    bases = {nm: G.base(nm) for nm in G.tracks}
    runs = {nm: G.runs(nm) for nm in G.tracks}
    jobs = []
    ctl = ("G64", draw[0][1], draw[0][2], draw[0][2][0]) if draw[0][0] == "G64" else None
    for nm, p, lanes, plant in [(nm, p, ls, None) for nm, p, ls in draw] + [ctl]:
        t = G.tracks[nm]
        fmt = t["fmt"]
        img = os.path.join(P.gstage, t["image"][len("in/"):])
        rp = os.path.join(P.gstage, (t["runs"] % p)[len("in/"):])
        if L.sha256_file(img) != t["image_sha256"] or L.sha256_file(rp) != t["piece_sha256"][p]:
            raise SystemExit("%s p%d: the staged image or runs file is not the service's" % (nm, p))
        prev = G.record(runs[nm][p - 1]) if p > 0 else None
        init = replay_init(bases[nm], prev, t["lanes"], t["nscr"], t["esz"], lanes, plant)
        tag = "%s-p%04d%s" % (nm, p, "-ctl" if plant is not None else "")
        ip = os.path.join(work, tag + ".init.bin")
        H.write_new(ip, init)
        pre = os.path.join(work, tag)
        argv = [jrun, "run", "--image", img, "--runs", rp, "--init", ip, "--lanes", len(lanes), "--depth", 512, "--out", pre,
                "--seg-steps", 1, "--keep-every", SEG, "--warmup-lanes", 8]
        jobs.append({"name": nm, "p": p, "lanes": lanes, "plant": plant, "pre": pre, "argv": argv, "init_sha": L.sha256_bytes(init),
                     "fmt": fmt, "esz": t["esz"], "n_all": t["lanes"]})
    t0 = time.time()
    run_jobs(jobs, nmax=2)
    log.w("the replays: %d j_run processes, two at a time, %.0f s of wall time (a functional run: no timing is judged)" % (len(jobs), time.time() - t0))
    rows = []
    res = {"G64": [0, 0, 0], "G256": [0, 0, 0]}
    ctl_ok = None
    for j in jobs:
        pv = prov_info(j["pre"] + ".prov.txt")
        si = stdout_info(j["pre"] + ".stdout.txt")
        crec = G.record(runs[j["name"]][j["p"]])
        drec = L.read(j["pre"] + ".seg.bin") if os.path.exists(j["pre"] + ".seg.bin") else b""
        diff = compare_lanes(drec, crec, j["lanes"], j["n_all"], j["esz"]) if j["rc"] == 0 else None
        okrun = j["rc"] == 0 and pv["status"] == "DONE" and pv["init"] == j["init_sha"] and si["dev"] == "none" and diff is not None
        if j["plant"] is None:
            r = res[j["name"]]
            r[0] += 1
            r[1] += okrun and not diff
            r[2] += len(j["lanes"])
            rows.append([j["name"], j["p"], len(j["lanes"]), j["rc"], pv["status"], "equal" if okrun and not diff else "DIFFERENT",
                         len(set(l for l, _ in diff)) if diff else 0, "%.1f" % j["wall"]])
        else:
            lanes_d = sorted(set(l for l, _ in diff)) if diff else []
            ctl_ok = okrun and lanes_d == [j["plant"]] and (j["plant"], "state") in diff
            log.check(ctl_ok, "C-L2: G64 piece %d replayed with lane %d's x one ulp up: lanes differing from the card's record %s (%s); every other of the %d lanes equal" % (
                j["p"], j["plant"], lanes_d, ", ".join("%d %s" % x for x in (diff or [])), len(j["lanes"])))
    for nm in ("G64", "G256"):
        r = res[nm]
        log.check(r[0] == AUDIT_PIECES and r[1] == r[0], "(a) %s: %d replays, %d equal to the card's record in every drawn lane, state and lane byte, bit for bit (%d lane-pieces)" % (
            nm, r[0], r[1], r[2]))
    bad = [x for x in rows if x[5] != "equal"]
    if bad:
        log.w("the replays not equal: %s" % bad[:10])
    tsha = write_table(os.path.join(out, "replays.tsv"), ["track", "piece", "lanes", "exit", "prov_status", "result", "lanes_differing", "wall_s"],
                       rows, "m_analyze audit: the G tracks' replays (the drawn lanes in draw.json)")
    log.w("table <ledger>/debris-m/phase2/audit-%s/replays.tsv sha256 %s" % (a.tag, tsha))
    # (b) the marks
    nmk = nmb = 0
    for nm, t in G.tracks.items():
        for p, k, pre in attempts_on_disk(G, nm):
            mp = pre + ".marks.bin"
            if os.path.exists(mp):
                b = L.read(mp)
                nmb += len(b) > 0
                nmk += L.marks_count(b, t["nscr"], t["esz"])
    mman = sum(r["marked"] for r in G.man)
    log.check(nmk == 0 and nmb == 0 and mman == 0, "(b) every marked lane-segment replayed equal: marked lane-segments in every attempt's marks file %d (%d files not empty), in the manifest %d; nothing to replay" % (
        nmk, nmb, mman))
    if nmk or mman:
        raise SystemExit("marks present: their replay is not built (see the criteria)")
    # (c) the restarts
    starts = [ln for ln in open(os.path.join(P.grun, "logs", "starts.tsv"), encoding="ascii") if ln.strip() and not ln.startswith("#")]
    rw = os.path.join(P.grun, "rewrites.tsv")
    rwl = [ln for ln in open(rw, encoding="ascii")] if os.path.exists(rw) else []
    rwlog = [x for x in G.log_lines() if x[1] == "REWRITE"]
    rwbad = [ln for ln in rwl if "different" in ln] + [x[3] for x in rwlog if "DIFFERENT" in x[3]]
    log.check(not rwbad, "(c) every restart's comparison equal: starts %d (starts.tsv); rewrites.tsv %s (%d rows); REWRITE lines %d; %d with a difference" % (
        len(starts), "present" if rwl else "absent", len(rwl), len(rwlog), len(rwbad)))
    log.w("\n# L2: (a) %s; (b) %s; (c) %s; C-L2 %s" % ("PASS" if all(res[n][1] == res[n][0] == AUDIT_PIECES for n in res) else "FAIL",
                                                     "PASS" if nmk == 0 else "FAIL", "PASS" if not rwbad else "FAIL", "PASS" if ctl_ok else "FAIL"))
    cpu.close()
    return log.close()


RETRIED_CRIT = """
DEFINED AFTER THE DATA, beside L2 (not a criterion of the plan; MEASURED, for the lead and Logan to weigh): the pieces
 whose good attempt followed failed attempts (the card's 1,000-ms aborts: the manifest's good attempt numbered 2 or
 more), replayed exactly as the audit replays them (its inputs, options and comparison), 64 lanes each, drawn with one
 random.Random(20261130): for G64, then G256, for each such piece in order, sorted(rng.sample(range(2687), 64)). Each
 replay is held to the card's record in every drawn lane, state and lane byte, bit for bit; two replays at a time.
"""


def mode_retried(cfg, a):
    P = paths(cfg)
    log = open_log(cfg, "retried", [RETRIED_CRIT])
    cpu = i_lib.Cpu("retried", os.path.join(cfg["scratch"], "cpu.tsv"))
    out = outdir(cfg, "retried", a.tag)
    work = os.path.join(out, "work")
    os.makedirs(work)
    jrun = os.path.abspath(a.jrun)
    G = GRun(P)
    n, bad, unl = L.expected_check(P.gstage)
    esha = L.sha256_file(os.path.join(P.gstage, "EXPECTED.sha256"))
    log.check(n > 0 and not bad and not unl and esha == G.svc["stage_expected_sha256"],
              "inputs: the card's stage of record equals its EXPECTED.sha256 (%s, the service's): %d files, %d differ, %d unlisted" % (esha[:16], n, len(bad), len(unl)))
    log.w("the desktop's j_run: sha256 %s" % L.sha256_file(jrun))
    rng = random.Random(DRAW_SEED + 2)
    runs = {nm: G.runs(nm) for nm in G.tracks}
    draw = []
    for nm in ("G64", "G256"):
        for p in sorted(p for p, r in runs[nm].items() if r["attempt"] > 1):
            draw.append((nm, p, sorted(rng.sample(range(G.tracks[nm]["lanes"]), AUDIT_LANES))))
        log.w("the retried pieces, %s: %s (the good attempt's number: %s)" % (nm, [p for x, p, ls in draw if x == nm],
                                                                            [runs[nm][p]["attempt"] for x, p, ls in draw if x == nm]))
    H.write_new(os.path.join(out, "draw.json"), json.dumps([[nm, p, ls] for nm, p, ls in draw]).encode("ascii"))
    bases = {nm: G.base(nm) for nm in G.tracks}
    jobs = []
    for nm, p, lanes in draw:
        t = G.tracks[nm]
        img = os.path.join(P.gstage, t["image"][len("in/"):])
        rp = os.path.join(P.gstage, (t["runs"] % p)[len("in/"):])
        if L.sha256_file(img) != t["image_sha256"] or L.sha256_file(rp) != t["piece_sha256"][p]:
            raise SystemExit("%s p%d: the staged image or runs file is not the service's" % (nm, p))
        prev = G.record(runs[nm][p - 1]) if p > 0 else None
        init = replay_init(bases[nm], prev, t["lanes"], t["nscr"], t["esz"], lanes)
        pre = os.path.join(work, "%s-p%04d" % (nm, p))
        H.write_new(pre + ".init.bin", init)
        argv = [jrun, "run", "--image", img, "--runs", rp, "--init", pre + ".init.bin", "--lanes", len(lanes), "--depth", 512,
                "--out", pre, "--seg-steps", 1, "--keep-every", SEG, "--warmup-lanes", 8]
        jobs.append({"name": nm, "p": p, "lanes": lanes, "pre": pre, "argv": argv, "init_sha": L.sha256_bytes(init),
                     "esz": t["esz"], "n_all": t["lanes"]})
    t0 = time.time()
    run_jobs(jobs, nmax=2)
    log.w("the replays: %d j_run processes, two at a time, %.0f s of wall time" % (len(jobs), time.time() - t0))
    rows, res = [], collections.defaultdict(lambda: [0, 0])
    for j in jobs:
        pv = prov_info(j["pre"] + ".prov.txt")
        si = stdout_info(j["pre"] + ".stdout.txt")
        drec = L.read(j["pre"] + ".seg.bin") if os.path.exists(j["pre"] + ".seg.bin") else b""
        diff = compare_lanes(drec, G.record(runs[j["name"]][j["p"]]), j["lanes"], j["n_all"], j["esz"]) if j["rc"] == 0 else None
        eq = j["rc"] == 0 and pv["status"] == "DONE" and pv["init"] == j["init_sha"] and si["dev"] == "none" and diff == []
        res[j["name"]][0] += 1
        res[j["name"]][1] += eq
        rows.append([j["name"], j["p"], len(j["lanes"]), j["rc"], pv["status"], "equal" if eq else "DIFFERENT",
                     len(set(l for l, _ in diff)) if diff else 0])
    for nm in ("G64", "G256"):
        log.w("MEASURED %s: %d retried pieces replayed, %d equal to the card's record in every drawn lane, state and lane byte, bit for bit (%d lane-pieces)" % (
            nm, res[nm][0], res[nm][1], AUDIT_LANES * res[nm][0]))
    tsha = write_table(os.path.join(out, "replays.tsv"), ["track", "piece", "lanes", "exit", "prov_status", "result", "lanes_differing"],
                       rows, "m_analyze retried: the retried pieces' replays (the drawn lanes in draw.json)")
    log.w("table <ledger>/debris-m/phase2/retried-%s/replays.tsv sha256 %s" % (a.tag, tsha))
    cpu.close()
    return log.close() or sum(res[n][0] - res[n][1] for n in res)


# ------------------------------------------------------------------ L3, and the box's halves of L4 and L6

def box_inputs(log, P):
    sums = HA.read_sums(P.boxman)
    bad = [p for p, h in sorted(sums.items()) if not os.path.isfile(os.path.join(P.box, p)) or L.sha256_file(os.path.join(P.box, p)) != h]
    have = set()
    for d, _, fs in os.walk(P.box):
        for f in fs:
            have.add(os.path.relpath(os.path.join(d, f), P.box).replace(os.sep, "/"))
    extra = sorted(have - set(sums))
    log.check(not bad and not extra, "inputs: the ledger's box/r1 equals box/MANIFEST.r1.copy-001.sha256 (sha256 %s): %d files listed, %d differ or are missing, %d unlisted" % (
        L.sha256_file(P.boxman), len(sums), len(bad), len(extra)))
    log.check(L.sha256_file(P.leaps) == HA.LEAPS_SHA, "inputs: the leap-second file (the box stage's in/orekit/tai-utc.dat) sha256 %s, h_analyze's %s" % (
        L.sha256_file(P.leaps)[:16], HA.LEAPS_SHA[:16]))
    return sums


def mode_box(cfg, a):
    P = paths(cfg)
    log = open_log(cfg, "box", [BOX_CRIT, HA.CRITERIA])
    cpu = i_lib.Cpu("box", os.path.join(cfg["scratch"], "cpu.tsv"))
    out = outdir(cfg, "box", a.tag)
    sums = box_inputs(log, P)
    HA.METHODS = ["A256", "A64", "B"]
    H.load_leaps(P.leaps)
    ab = types.SimpleNamespace(box=P.box, r2=P.box, leaps=P.leaps, resumed=[], no_d1=False)
    cfgb = json.load(open(os.path.join(P.box, "svc", "service.json"), encoding="ascii"))
    cm = json.load(open(os.path.join(P.box, "svc", "clock_map.json"), encoding="ascii"))
    meta = HA.read_meta(os.path.join(P.box, "seed", "seed_meta.tsv"))
    sl = HA.service_lines(ab)
    log.w("# the run: T_s %s TDB s (%s local), %d objects, steps 1..%d, tracks %s; unix_ref %.6f; seed_meta.tsv sha256 %s" % (
        float.hex(cfgb["ts"]), HA.lt(cm["unix_ref"]), cfgb["nobj"], cfgb["kend"],
        ", ".join("%s %s x%d" % (t["name"], t["kind"], t["workers"]) for t in cfgb["tracks"]), cm["unix_ref"],
        L.sha256_file(os.path.join(P.box, "seed", "seed_meta.tsv"))))
    steps, pauses, decays, xs, ckc = HA.read_steps(ab)
    HA.timeline(log, sl, cm, steps, decays, xs)
    res = {}
    res["a"], req, slots = HA.eval_a(ab, log, sl)
    res["b"], rows, t3hits, sets_by, first_abs = HA.eval_b(ab, Measured(log), meta, cfgb, sl, slots, decays)
    HA.t3_split(ab, log, meta, rows, t3hits, out)
    res["c"] = HA.eval_c(log, rows)
    res["d"], _ = HA.eval_d(ab, AuditLabel(log), cfgb, sums, False)
    res["e"] = HA.eval_e(ab, Measured(log), cfgb, cm, sl, steps, pauses)
    _, man = HA.read_tsv_hashhead(os.path.join(P.box, "svc", "manifest.tsv"))
    res["f"] = HA.eval_f(ab, log, cfgb, sl, man)
    HA.measurements(log, rows, out, meta)
    lines = ["# m_analyze box: departures (absent from the group's fetched file) and decays, per object (the ledger only)",
             "kind\tidx\tcat\tgroup\tslot_or_step\ttrack\tr_m"]
    for i, j in sorted(first_abs.items()):
        lines.append("\t".join(["departure", str(i), meta[i]["cat"], meta[i]["group"], str(j), "", ""]))
    for tr, w, k, i, r in sorted(set(decays)):
        lines.append("\t".join(["decay", str(i), meta[i]["cat"], meta[i]["group"], str(k), tr, "%.3f" % r]))
    H.write_new(os.path.join(out, "departures_decays.tsv"), ("\n".join(lines) + "\n").encode("utf-8"))
    for f in sorted(os.listdir(out)):
        log.w("# ledger table <ledger>/debris-m/phase2/box-%s/%s sha256 %s" % (a.tag, f, L.sha256_file(os.path.join(out, f))))
    labx = {True: "PASS", False: "FAIL", None: "NOT DETERMINED"}
    log.w("\n# L3: H7 (a) %s; (c) %s; (d) %s; (f) %s; (b) and (e) MEASURED, not judged (by their letter they would read %s and %s)" % (
        labx[res["a"]], labx[res["c"]], labx[res["d"]], labx[res["f"]], labx[res["b"]], labx[res["e"]]))
    cpu.close()
    return log.close()


# ------------------------------------------------------------------ L5

def f256_to_f64(b):
    """a binary256 encoding (32 bytes, little-endian) rounded to the nearest binary64, ties to even; finite normal
    values in binary64's normal range only (else m_lib.to_f64)"""
    w = int.from_bytes(b, "little")
    sign = w >> 255
    e = (w >> 236) & 0x7FFFF
    m = w & ((1 << 236) - 1)
    E = e - 262143
    if e == 0 or e == 0x7FFFF or E > 1023 or E < -1022:
        return L.to_f64(b, "fp256")
    sig = (1 << 236) | m
    q, rem = sig >> 184, sig & ((1 << 184) - 1)
    half = 1 << 183
    if rem > half or (rem == half and q & 1):
        q += 1
    v = math.ldexp(q, E - 52)
    return -v if sign else v


def g_positions(rec, n, esz, fmt, base=None, nscr=None):
    """[(x, y, z)] binary64 of every lane: from a record, or from the base INIT (base, nscr) at K = 0; with each lane's t"""
    w = L.NST * esz
    out, ts = [], set()
    conv = (lambda x: L.to_f64(x, "fp64")) if fmt == "fp64" else f256_to_f64
    so = L.records(rec, n, esz)[0][2] if base is None else None
    for l in range(n):
        if base is not None:
            o = l * nscr * esz
            words = [base[o + i * esz:o + (i + 1) * esz] for i in range(4)]
        else:
            words = [rec[so + l * w + i * esz:so + l * w + (i + 1) * esz] for i in range(4)]
        ts.add(words[0])
        out.append(tuple(conv(x) for x in words[1:4]))
    return out, ts


def mode_l5(cfg, a):
    P = paths(cfg)
    log = open_log(cfg, "l5", [L5_CRIT])
    cpu = i_lib.Cpu("l5", os.path.join(cfg["scratch"], "cpu.tsv"))
    out = outdir(cfg, "l5", a.tag)
    G = GRun(P)
    seed = G.info["seed_idx"]
    _, man = HA.read_tsv_hashhead(os.path.join(P.box, "svc", "manifest.tsv"))
    a64 = {int(r["k"]): r for r in man if r["track"] == "A64"}
    t64, t256 = G.tracks["G64"], G.tracks["G256"]
    r64, r256 = G.runs("G64"), G.runs("G256")
    b64, b256 = G.base("G64"), G.base("G256")
    n = t64["lanes"]
    log.w("lanes %d; seed_idx the identity: %s; A64 checkpoints in the manifest %d" % (n, seed == list(range(n)), len(a64)))
    rows = []
    worst = {"gg_med": (-1, -1.0), "gg_max": (-1, -1.0), "ga_med": (-1, -1.0), "ga_max": (-1, -1.0)}
    probs = []
    for K in range(0, NPIECE + 1):
        tK = L.enc_int(int(G.svc["t_s"]) + 600 * K, "fp64"), L.enc_int(int(G.svc["t_s"]) + 600 * K, "fp256")
        if K == 0:
            p64, ts64 = g_positions(None, n, 8, "fp64", b64, t64["nscr"])
            p256, ts256 = g_positions(None, n, 32, "fp256", b256, t256["nscr"])
        else:
            p64, ts64 = g_positions(G.record(r64[K - 1]), n, 8, "fp64")
            rec256 = G.record(r256[K - 1])
            p256, ts256 = g_positions(rec256, n, 32, "fp256")
            if K in (1, 180, 360):
                so = L.records(rec256, n, 32)[0][2]
                slow = [tuple(L.to_f64(rec256[so + l * 224 + i * 32:so + l * 224 + (i + 1) * 32], "fp256") for i in range(1, 4)) for l in range(n)]
                if slow != p256:
                    probs.append("K %d: the integer rounding differs from m_lib.to_f64" % K)
                else:
                    log.w("the integer rounding equals m_lib.to_f64 on all %d positions at K %d" % (3 * n, K))
        if ts64 != {L.to_bytes(tK[0], "fp64")} or ts256 != {L.to_bytes(tK[1], "fp256")}:
            probs.append("K %d: a lane's t is not T_s + 600 K" % K)
        r = a64.get(40 * K)
        cp = os.path.join(P.box, r["file"]) if r else None
        if r is None or L.sha256_file(cp) != r["sha256"]:
            probs.append("K %d: A64's checkpoint missing or not the manifest's" % K)
            continue
        hdr, objs = H.read_ckpt(cp)
        if int(hdr.get("k", -1)) != 40 * K or not hdr["_complete"] or len(objs) != n:
            probs.append("K %d: A64's checkpoint header k %s, complete %s, %d objects" % (K, hdr.get("k"), hdr["_complete"], len(objs)))
        dgg = [H.dist(p64[l], p256[l]) for l in range(n)]
        dga = [H.dist(p64[l], [H.f64(x) for x in objs[seed[l]][2][:3]]) for l in range(n) if objs[seed[l]][0] < 0]
        mg, xg, ma, xa = H.median(dgg), max(dgg), H.median(dga), max(dga)
        for key, v in (("gg_med", mg), ("gg_max", xg), ("ga_med", ma), ("ga_max", xa)):
            if v > worst[key][1]:
                worst[key] = (K, v)
        rows.append([K, 600 * K, n, "%.6e" % mg, "%.6e" % xg, len(dga), "%.6e" % ma, "%.6e" % xa])
        if K % 36 == 0:
            log.w("MEASURED K %3d (%4.1f h): G64-G256 median %.3e m, largest %.3e m; G64-A64 (n %d) median %.3f m, largest %.3f m" % (
                K, K / 6.0, mg, xg, len(dga), ma, xa))
    log.check(not probs, "the inputs at every boundary (t, the rounding, A64's checkpoints): %d problems%s" % (len(probs), (": " + "; ".join(probs[:5])) if probs else ""))
    log.w("MEASURED over the run, G64 against G256: the largest median %.3e m (K %d); the largest distance %.3e m (K %d)" % (
        worst["gg_med"][1], worst["gg_med"][0], worst["gg_max"][1], worst["gg_max"][0]))
    log.w("MEASURED over the run, G64 against A64 (the model gap): the largest median %.3f m (K %d); the largest distance %.3f m (K %d)" % (
        worst["ga_med"][1], worst["ga_med"][0], worst["ga_max"][1], worst["ga_max"][0]))
    tsha = write_table(os.path.join(out, "boundaries.tsv"), ["K", "t_minus_Ts_s", "lanes", "G64_G256_median_m", "G64_G256_max_m",
                                                           "A64_objects", "G64_A64_median_m", "G64_A64_max_m"], rows,
                       "m_analyze l5: G64 against G256 and against A64 at every 10-minute boundary (aggregates)")
    log.w("table <ledger>/debris-m/phase2/l5-%s/boundaries.tsv sha256 %s (%d rows)" % (a.tag, tsha, len(rows)))
    cpu.close()
    return log.close()


# ------------------------------------------------------------------ L6

def mode_l6(cfg, a):
    P = paths(cfg)
    log = open_log(cfg, "l6", [L6_CRIT])
    cpu = i_lib.Cpu("l6", os.path.join(cfg["scratch"], "cpu.tsv"))
    out = outdir(cfg, "l6", a.tag)
    G = GRun(P)
    ev = []      # (unix, machine, kind, what, cause, record)
    pl = G.pieces_logged()
    glog = "gpu/wk/wk/logs/gsvc.001.log"
    for d in pl:
        if not d["ok"]:
            ev.append((d["launch_u"], "card", "failed attempt", "%s p%d a%s" % (d["track"], d["p"], d["a"]), d["why"], glog))
    # behind and late pieces, and the rule for a behind piece's cause
    order = sorted([d for d in pl], key=lambda d: d["launch_u"])
    nb = nb_cause = 0
    nocause = []
    for name in G.tracks:
        runs = G.runs(name)
        for p, r in sorted(runs.items()):
            if r["launch"] > G.first_due(p):
                nb += 1
                last_on = max([d["launch_u"] for d in order if d["ok"] and d["lag"] is None and d["track"] == name and d["launch_u"] < r["launch"]] or [0.0])
                fails = [d for d in order if not d["ok"] and d["launch_u"] < r["launch"] and
                         (last_on <= d["launch_u"] or (d["track"] == name and d["p"] == p))]
                prev_late = p > 0 and runs[p - 1]["end"] > G.first_due(p)
                if fails or prev_late:
                    nb_cause += 1
                    cause = ("%d failed attempts logged, its own and either track's since its track's last on-time start (%s)" % (len(fails), ", ".join(sorted(set(
                        "%s p%d" % (d["track"], d["p"]) for d in fails)))) if fails else "") + \
                            ("; " if fails and prev_late else "") + ("its track's piece %d ended after this piece's first step was due" % (p - 1) if prev_late else "")
                else:
                    cause = "NOT LOGGED"
                    nocause.append("%s p%d" % (name, p))
                ev.append((r["launch"], "card", "behind piece", "%s p%d lag %.1f s" % (name, p, r["launch"] - G.first_due(p)), cause, glog))
            if r["end"] > G.last_due(p):
                ev.append((r["end"], "card", "late piece", "%s p%d late by %.1f s" % (name, p, r["end"] - G.last_due(p)),
                           ("started behind by %.1f s" % (r["launch"] - G.first_due(p))) if r["launch"] > G.first_due(p)
                           else "ran %.1f s" % (r["end"] - r["launch"]), glog))
    gkinds = collections.Counter(k for t, k, r, ln in G.log_lines())
    gstops = [f for f in os.listdir(P.grun) if f.startswith(("STOP", "PAUSE"))]
    starts = [ln for ln in open(os.path.join(P.grun, "logs", "starts.tsv"), encoding="ascii") if ln.strip() and not ln.startswith("#")]
    marks = sum(r["marked"] for r in G.man)
    log.w("the card: log line kinds %s; stop or pause files in the run folder %s; starts %d; marks %d" % (dict(gkinds), gstops or "none", len(starts), marks))
    for t, k, r, ln in G.log_lines():
        if k in ("STOP", "PAUSE", "RESTART") or k.startswith(("STOP", "PAUSE")):
            ev.append((unix_of(t), "card", k.lower(), r[:120], r[:120], glog))
    # the box
    ab = types.SimpleNamespace(box=P.box, r2=P.box, leaps=P.leaps, resumed=[], no_d1=False)
    sl = HA.service_lines(ab)
    blog = "box/r1/svc/logs/service.001.log"
    bk = collections.Counter(k for t, k, r in sl)
    log.w("the box: service log line kinds %s" % dict(bk))
    import calendar
    for t, k, r in sl:
        if k in ("START", "RESTART") or k.startswith(("STOP", "PAUSE")) or (k == "EXIT" and not r.endswith("code 0")):
            u = calendar.timegm(time.strptime(t, "%Y-%m-%dT%H:%M:%S"))     # the box's log: UTC to the second
            ev.append((float(u), "box", k.lower(), r[:120], r[:160], blog))
    _, req = HA.read_tsv_hashhead(os.path.join(P.box, "svc", "fetch", "requests.tsv"))
    for q in req:
        if q["outcome"] != "200":
            ev.append((float(q["t_request"]), "box", "fetch without a 200", "slot %s %s: %s" % (q["slot"], q["group"], q["outcome"]),
                       q["findings"] or "NOT LOGGED", "box/r1/svc/fetch/requests.tsv"))
    fstops = [f for f in os.listdir(os.path.join(P.box, "svc", "fetch")) if f.startswith("STOP")]
    sstops = [f for f in os.listdir(os.path.join(P.box, "svc")) if f.startswith(("STOP", "PAUSE"))]
    for f in fstops + sstops:
        ev.append((os.path.getmtime(os.path.join(P.box, "svc", "fetch" if f in fstops else "", f)), "box", "stop or pause file", f,
                   open(os.path.join(P.box, "svc", "fetch" if f in fstops else "", f), encoding="utf-8", errors="replace").read()[:160] or "NOT LOGGED",
                   "box/r1/svc"))
    steps, pauses, decays, xs, ckc = HA.read_steps(ab)
    log.w("the box: fetch stop files %s; stop or pause files in svc %s; p/P (pause) lines in the step logs %d; decays %d; X lines %d" % (
        fstops or "none", sstops or "none", len(pauses), len(set(decays)), len(xs)))
    for tr, w, ln in pauses:
        q = ln.split()
        u = float(q[1]) if len(q) > 1 and re.match(r"^[\d.]+$", q[1]) else 0.0
        ev.append((u, "box", "pause (step log)", "%s %s: %s" % (tr, w, ln[:80]), ln[:120], "box/r1/svc/steps"))
    ev.sort(key=lambda x: x[0])
    kinds = collections.Counter((m, k) for u, m, k, w, c, r in ev)
    log.w("MEASURED events: %s" % "; ".join("%s %s %d" % (m, k, v) for (m, k), v in sorted(kinds.items())))
    nc = [x for x in ev if x[4] in ("NOT LOGGED", None, "")]
    log.check(not nc, "(i) every stop, restart, pause, behind piece, mark and fetch stop logged with its time and cause: %d events of those kinds or their causes (failed attempts %d, behind pieces %d of which %d with a logged cause, fetches without a 200 %d, stops 0, restarts %d, pauses %d, marks %d); %d without a cause%s" % (
        len(ev), kinds.get(("card", "failed attempt"), 0), nb, nb_cause, kinds.get(("box", "fetch without a 200"), 0),
        len(starts) - 1 + bk.get("RESTART", 0), len(pauses) + len(gstops) + len(sstops), marks, len(nc),
        (": " + "; ".join("%s %s" % (x[2], x[3]) for x in nc[:6])) if nc else ""))
    # the clocks, READ from the lead's ledger
    lines = open(P.leadmd, encoding="utf-8").read().split("\n")
    i0 = next(i for i, ln in enumerate(lines) if ln.startswith("## 2026-11-27 15:02") and "DEBRIS-M" in ln)
    i1 = next(i for i, ln in enumerate(lines) if ln.startswith("## 2026-11-30 06:46") and "DEBRIS-M" in ln)
    i2 = next((i for i, ln in enumerate(lines) if i > i1 and ln.startswith("## ")), len(lines))
    found = []
    for i in range(i0, i2):
        ln = lines[i]
        if ln.startswith("## "):
            head = ln[3:].split(" | ")[0]
        low = ln.lower()
        if ("clock" in low and ("agree" in low or "offset" in low)) or "offset" in low:
            found.append((i + 1, head, ln.strip()))
    for no, head, ln in found:
        log.w("READ lead.md line %d (entry %s): %s" % (no, head, ln[:220]))
    launch = [x for x in found if x[1] < "2026-11-28"]
    end = [x for x in found if x[1] >= "2026-11-30"]
    log.check(bool(launch) and bool(end) and all(any(m in x[2].lower() for x in launch + end) for m in ("box", "desktop", "cft-gpu")),
              "(ii) the clocks' offsets logged at the launch and at the end for the box, the desktop and cft-gpu: lines at the launch %d, at the end %d (lead.md, DEBRIS-M's entries 2026-11-27 15:02 to 2026-11-30 06:46)" % (len(launch), len(end)))
    # a one-sided bound from the records: cft-gpu's first log line came after the WMI start that made its process
    st = json.load(open(os.path.join(P.dm, "win", "wk1.start.json"), encoding="utf-8-sig"))
    cre = datetime.strptime(st["creation"][:26] + st["creation"][-6:].replace(":", ""), "%Y-%m-%dT%H:%M:%S.%f%z").timestamp()
    first = unix_of(G.log_lines()[0][0])
    log.w("COMPUTED (one-sided) at the launch: the holder cmd.exe was created at %s by the desktop's clock (win/wk1.start.json); the G service's first log line is %s by cft-gpu's clock; so cft-gpu's clock was at most %.3f s ahead of the desktop's (no lower bound from these records; none at the end)" % (
        lab(cre), lab(first), first - cre))
    tab = [[lab(u) if u else "", m, k, w, (c or "").replace("\t", " "), r] for u, m, k, w, c, r in ev]
    tsha = write_table(os.path.join(out, "events.tsv"), ["time_local", "machine", "kind", "what", "cause", "record"],
                       [[BUS.sub("bus <bus>", str(x)) for x in row] for row in tab], "m_analyze l6: the weekend's events (pieces and slots; no object)")
    log.w("table <ledger>/debris-m/phase2/l6-%s/events.tsv sha256 %s (%d rows)" % (a.tag, tsha, len(tab)))
    cpu.close()
    return log.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["l1", "audit", "retried", "box", "l5", "l6"])
    ap.add_argument("--cfg", required=True)
    ap.add_argument("--tag", default="r1")
    ap.add_argument("--jrun", default=None, help="audit: the desktop's j_run.exe")
    ap.add_argument("--limit", type=int, default=0, help="audit, tests only: the first N draws of each track")
    a = ap.parse_args()
    cfg = MC.cfg_load(a.cfg)
    if a.mode in ("audit", "retried") and not a.jrun:
        raise SystemExit("%s needs --jrun" % a.mode)
    f = {"l1": mode_l1, "audit": mode_audit, "retried": mode_retried, "box": mode_box, "l5": mode_l5, "l6": mode_l6}[a.mode]
    sys.exit(1 if f(cfg, a) else 0)


if __name__ == "__main__":
    main()
