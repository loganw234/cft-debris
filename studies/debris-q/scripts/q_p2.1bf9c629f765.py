"""q_p2.py - cft-debris DEBRIS-Q phase 2: Q2 and Q3 judged from their records, which this script only reads. Each
mode's criteria are written here before its data and asserted in code (DEBRIS-Q's plan, "The gates": Q2, and Q3's S1
to S6 with its measurements; the lead's phase 2 message of 2026-12-17).
cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-Q, 2026-12-17.

usage: q_p2.py <pace|clock|bits|fetch|checks|manifest|events> --cfg <cfg.json> --gpu <studies/debris-q/gpu>
               --dq <the ledger's debris-q> --out <a ledger folder for per-object and process-name tables>
The log (studies/debris-q/logs/p2_<mode>.NNN.log) carries counts, times and aggregates only: objects by seed index at
most, no catalogue number, state, element set or process name. Tables that name objects or processes go to --out, in
the ledger, each written new.
"""
import argparse
import bisect
import csv
import datetime
import json
import math
import os
import random
import re
import statistics
import struct
import sys
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h_lib as H      # noqa: E402
import m_lib as L      # noqa: E402
import q_lib as Q      # noqa: E402

SCRIPT = os.path.abspath(__file__)
LAG_C = 300.0          # section 2 (c): no piece starts more than 5 minutes behind outside a spell
LAG_CAP = 1800.0       # (b): the lag never passes 30 minutes
RECOVER = 3600.0       # (b): on time again within 60 minutes of a spell's end
OTHER_LINE = 8.0       # (a): the desktop's other load above 8 processors
CARD_LINE = 1.0        # (a): another process using the card at 1 % or more
VM_EXCESS = 1.0        # an episode of other work in the WSL VM: its use 1 processor or more above ours
MERGE_S = 60.0         # samples of one episode at most this far apart
KMAX = {"Q64": 1008, "Q256": 584}

CRIT = {}
CRIT["pace"] = """S1, PACING, Q3 (and Q2p's lags, MEASURED). By the lead's reading of section 2 (slip 5, recorded 2026-12-14
before Q3's data; the lead's, and named so): (c) holds everywhere: a piece of kind run starts at most 300 s behind (lag =
launch - its first step's due time, 0 if launched before it, the manifest's; a rerun's from its PIECE line, the
manifest holding run rows only) unless its launch falls in a named spell; (a) applies only to
lags above that line: such a lag must fall in a named spell, (b) caps it at 1,800 s, and the track's next run piece
launched after the spell's end is within the 300-s line and launches within 3,600 s of the spell's end. The second
track's lag by design (the shared card's lock) is measured and reported, not a failure.
SPELLS, named from the records, each kind fixed now: (1) the card: a sample of the sampler whose card use by processes
other than the WSL VM (card_named + card_unnamed) is 1 % or more; (2) the desktop's other load: a sample whose busy
processors less the sampler's own, less ours (the WSL VM up to 1.10 processors while one of our pieces runs and up to
0.10 otherwise; the companion's own process by its PID; n_run processes, the companion's replays; java processes, the
companion's Orekit checks: no other java on the desktop is known, BELIEVED, and the raw count of samples whose
sampler-column others exceeds 8.0 is logged beside) exceed 8.0;
(3) the lock held by another session: a piece with lock wait above 0; (4) a restart: from the stop file's time to the
restart's last REWRITE line. Samples of one kind within 60 s of each other form one spell. Also listed, as episodes,
not spells: the WSL VM's use 1 processor or more above ours (other work in the VM). For each spell and episode: its
times, peak, and the pieces it overlaps with their wall and lag against their track's median.
Asserted: P0 each track 144 pieces of kind run, 0..143 once each; P1 (c); P2 (a) and (b); P3 every rerun inside the
restart's spell. MEASURED, no pass condition: each track's lag and wall distributions (min, 10th, median, 90th, max),
LATE counts (a piece ended after its last step's due time), the letter of (a) (pieces behind outside any spell), Q2p's
lags. Process names of spells and episodes go to --out only (the repository names none)."""
CRIT["clock"] = """SLIP 14, THE WSL CLOCK AGAINST WINDOWS' (MEASURED, no pass condition; the method fixed now): the service's
times are cft-gpu's (Linux CLOCK_REALTIME, time.time()); the sampler's are Windows' (its utc column, each sample the
interval [utc - dt_s, utc]). Our pieces show in the sampler as the WSL VM's processor use of about 1 processor: in Q2r
one burst from the first piece's launch to the last piece's end; in Q3 one burst a cycle, from Q64's launch to Q256's
end. An edge is placed inside its sample by linear interpolation: f = (vm - base) / (plateau - base), base the median
of the samples wholly before the burst (60 s to 15 s before), plateau the median of those wholly inside; the burst the
longest run of consecutive samples with f > 0.10 within 40 s of the WSL interval; the onset at the end of its first
sample less f dt, the end at the start of its last sample plus f dt (f at most 1). A Q3 cycle
is left out if its base exceeds 0.20 or its plateau is outside 0.90 to 1.15 processors (counted).
Reported: Q2r's WSL span and Windows span, their ratio, and R_both on each clock (R_both = 6 pieces x 600 s / the
span); Q3's offsets (Windows - WSL) at each onset and end, their spread, and a least-squares line in time (its slope
in parts per million and the drift it implies over 24 h).
ADDED AFTER p2_clock.001's DATA (labelled so; no pass condition): (i) Q2r's onset cannot be timed (its sampler began
about 2 s before the first launch, the VM already busy with the service's start), so Q2r's END alone: base the median
of Q3's accepted cycles' bases, plateau Q2r's median, the end as above; (ii) Q3's rate at the scale of a cycle (about
230 s): each cycle's WSL span (Q256's end - Q64's launch) over its Windows span (end - onset), distribution; (iii) the
line refitted on the cycles whose offset is within 1 s of the median (log 001's least-squares lines were moved by a few
cycles with other VM work beside the edges: min -22.2 s, max +9.6 s); (iv) ADDED AFTER p2_clock.002's DATA: (ii)'s
ratio by the desktop's load in the cycle (the median busy of the samples inside it: below 4, 4 to 6, 6 and more
processors), as DEBRIS-N's slow clock was seen under load."""
CRIT["bits"] = """S2, THE BITS, Q3 (and Q2p): B1 replays.tsv: one row a track and hour, hours 0..23 (Q2p: hour 0), each
"equal", none planted; each row's piece = q_lib.draw_piece(track, hour) and its lanes = q_lib.draw_lanes(N, kmax,
replay_seed_str(track, hour)) with N the lanes, kmax 1,008 (Q64) or 584 (Q256), seed 20261214; 20 lanes, among them 0,
kmax - 1, kmax and N - 1. B2 rewrites.tsv: every rerun's four comparisons equal (record, marks, the manifest's hash,
the inputs); Q3 one rerun a track (the planned restart), Q2p one a track (the SIGTERM's restart). B3 every manifest
row's marked count 0 and marks SHA-256 that of no bytes, so every mark replayed holds with none to replay; the
companion's marks.tsv absent or without rows. B4 the companion's log: both SELFTEST lines EQUAL; every REPLAY line
EQUAL; no ALERT line. The log lines read by their time stamp's form ("<date> <time> -0700 SELFTEST" and so on)."""
CRIT["fetch"] = """S3, THE FETCHES, Q3: F1 slots.tsv: slots 1..8, each ok with 4 bodies (each slot read as its end row:
the last row of it that is not "begun"; a slot with a begun row and no end row reads as INTERRUPTED and fails F1; the
fix of 2026-12-17 writes the begun rows, which Q3's fetcher did not); F2 requests.tsv: 32 requests, 4 a slot
(each group once), every outcome 200, none 403, 429, 500 or 503; F3 slot j's first request at or after U + 10,800 j
and within 20 s of it (U the config's t0_unix; the companion's tick is 10 s), and the slot's requests at least 9.9 s
apart; F4 every request to CelesTrak's GP query for its group, FORMAT=csv; F5 each kept body's SHA-256 (the ledger's
fetch/slotNN/gp-<group>.csv) equals its row's, and its rows count its row's. No request outside the 8 slots."""
CRIT["checks"] = """S4, THE CHECKS, Q3: C1 the eligible sets recomputed here, independently of q_check.add_slot, by its rule as
written: each slot's four files in order, ephemeris type 0, per catalogue number the latest epoch; a seed object (the
stage's seed_meta.tsv) is eligible if that epoch is later than the last set taken for it (at first the seed's set,
found in the seed fetch's files by catalogue number and epoch) and no earlier than T_s; a set taken is not taken
again. Per slot, the recomputed (seed index, epoch) pairs equal the check tables' rows. C2 every row's b and k
recomputed (b the 600-s boundary nearest e_q, ties to the later; k = (b - T_s) / 600) equal the row's. C3 every row,
each track: status checked, or a count-out status of the rule (decayed, marked, void, notfinite, refused, stopped);
T1 pass on every checked row, and t1err_m <= 0.01 v_ms recomputed; C4 T3b: every row's partner recomputed by the rule
(the slot's eligible checks in ascending catalogue number; the first after it, cyclically, of another group whose
plane differs by more than 5 degrees) equals the row's, and every row with a partner passes with t3b_m > 100,000 m.
MEASURED, no pass condition: the miss by H's horizon bins per track (count, median, 90th percentile as the ceil(0.9 n)-
th smallest, max); Q64 against Q256: the distance between the two tracks' positions (binary256 rounded to binary64)
at each check's b, by the same bins, and over every lane at each hour boundary 1..24 (median, 90th, max)."""
CRIT["manifest"] = """S5, THE MANIFEST, for Q2r, Q2p and Q3, from the ledger's copies (q2-back-r, q2-back-p, q3-back), checked
against their COPIED.sha256 first: M1 every row 18 columns; per track the rows of kind run cover pieces 0..N-1 once
each (the pieces init set); M2 each row's record and marks files exist in the copy, with the row's SHA-256 and bytes;
every marks file empty; M3 each record is one record of the track's lanes, and every lane's t in it equals T_s +
600 (p + 1) encoded in the track's format; M4 each row's first due time equals the clock map's for its piece (unix_ref
+ (T_s + 600 p + 15 - t_ref) / speed, to 1 ms; unpaced: none), its lag = max(0, launch - first due) to 1 ms, its
launch before its end; M5 each rerun (rewrites.tsv; the manifest holds run rows only) has its four comparisons equal
and its new record's and marks' SHA-256, read from the copy, equal to its piece's run row's; every run row's INIT
SHA-256 distinct. M6 Q3's stops.tsv holds the one planned stop."""
CRIT["events"] = """S6, EVENTS, Q3: E1 events.q.tsv's header equals the ledger's events.tsv's; every row 14 columns, id Qnnnn,
round DEBRIS-Q. E2 the group changes recomputed here from the seed fetch's files and slots 1..8 (per group the catalogue
numbers of each good slot against the last good slot's, at first the seed fetch's): one row each, kind joined_group or
left_group, with the same slot and group; each row's evidence names files whose SHA-256 (as the row's 16-hex prefix) are
those of the kept files.
E3 decays: every lane's radius (|x, y, z| of its state rounded to binary64) at every recorded boundary 1..144, each
track, above 6,498,137 m, and so no m1_decay row; or else one m1_decay row a lane. E4 the ledger's events.tsv holds one
row of round DEBRIS-Q for each row of events.q.tsv (its id Qnnnn named in the row's related column, or the same
kind, catalogue number and group). The repository carries counts only."""

CRIT["svctext"] = """THE TEXT FIXES' FUNCTIONAL CHECK (phase 2; no timing): this tests/ folder's q_svc.py (with the TRACK line's
and starts.tsv's fixes) run on the desktop's software n_run (cfg bin) at below-normal priority, over a new root holding a
copy of the Q1 stage (--stage, checked against its EXPECTED.sha256 before and after the copy): init with one track
Q64:fp64:8, --test --test-lanes 8, --pieces 1, --clock unpaced; then start, waited for at most 600 s. Pass: init and
start exit 0; the TRACK line reads "runs staged for H hours (6H pieces), 1 pieces to run (0.17 h)" with H the stage's
runs files; one PIECE line, run: OK; starts.tsv's one row holds "<root>" and not the root's path; END in the log.
Fail otherwise. The root's path is written as <root> in this log."""


# ------------------------------------------------------------------ helpers

def ts_unix(s):
    """'2026-12-16 12:38:06.212-0700' -> unix seconds"""
    return datetime.datetime.strptime(s, "%Y-%m-%d %H:%M:%S.%f%z").timestamp()


def f64(b, fmt):
    """an encoding's value rounded to binary64: m_lib.to_f64's, with int / int (correctly rounded) for speed"""
    if fmt == "fp64":
        return struct.unpack("<d", b)[0]
    r = L.dec_int(b, fmt)
    return float("nan") if r is None else r[0] / r[1]


def positions(rec, n, esz, fmt):
    """every lane's (x, y, z) in a record, rounded to binary64"""
    _r, _s, so, _lo = L.records(rec, n, esz)[0]
    w = L.NST * esz
    if fmt == "fp64":
        v = struct.unpack_from("<%dd" % (n * L.NST), rec, so)
        return [v[l * L.NST + 1:l * L.NST + 4] for l in range(n)]
    return [tuple(f64(rec[so + l * w + i * esz:so + l * w + (i + 1) * esz], fmt) for i in (1, 2, 3)) for l in range(n)]


PIECE_RX = re.compile(r"PIECE (\S+) p(\d+) a(\d+) (\w+): (OK|FAILED); launch (\S+ \S+) end (\S+ \S+); first step due "
                      r"(\S+ \S+), last due (\S+ \S+); (on time|BEHIND lag ([\d.]+) s)")


def piece_lines(lines):
    out = []
    for t_, s, src in lines:
        m = PIECE_RX.match(s)
        if m:
            lw = re.search(r"lock wait ([\d.]+) s", s)
            out.append({"track": m.group(1), "piece": int(m.group(2)), "attempt": int(m.group(3)), "kind": m.group(4),
                        "ok": m.group(5) == "OK", "launch": ts_unix(m.group(6)), "end": ts_unix(m.group(7)),
                        "due": ts_unix(m.group(8)), "last_due": ts_unix(m.group(9)),
                        "lag": float(m.group(11)) if m.group(11) else 0.0, "lock": float(lw.group(1)) if lw else 0.0,
                        "late": "LATE" in s, "src": src})
    return out


def utc_unix(s):
    return datetime.datetime.strptime(s, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=datetime.timezone.utc).timestamp()


def lab(u):
    return Q.ts_label(u) if hasattr(Q, "ts_label") else H.tdb_label(u)


def tlab(u):
    lt = datetime.datetime.fromtimestamp(u).astimezone()
    return lt.strftime("%Y-%m-%d %H:%M:%S.") + "%03d" % (lt.microsecond // 1000)


def quant(vals, qs=(0.0, 0.1, 0.5, 0.9, 1.0)):
    v = sorted(vals)
    if not v:
        return [None] * len(qs)
    out = []
    for q in qs:
        if q == 0.5:
            out.append(statistics.median(v))
        else:
            out.append(v[min(len(v) - 1, max(0, math.ceil(q * len(v)) - 1))] if q > 0 else v[0])
    return out


def fq(vals, fmt="%.1f"):
    return "/".join(("-" if x is None else fmt % x) for x in quant(vals))


def manifest(path):
    rows = []
    for ln in open(path, encoding="ascii"):
        if ln.startswith("#") or not ln.strip():
            continue
        q = ln.rstrip("\n").split("\t")
        rows.append({"n": len(q), "q": q, "seen": float(q[0]), "track": q[1], "piece": int(q[2]), "attempt": int(q[3]),
                     "record": q[4], "sha": q[5], "bytes": int(q[6]), "marks": q[7], "marks_sha": q[8],
                     "marks_bytes": int(q[9]), "marked": int(q[10]), "launch": float(q[11]), "end": float(q[12]),
                     "kind": q[13], "init": q[14], "runs": q[15], "due": float(q[16]) if q[16] not in ("", "-") else None,
                     "lag": float(q[17]) if q[17] not in ("", "-") else None})
    return rows


def log_lines(paths):
    out = []
    for p in paths:
        for ln in open(p, encoding="utf-8"):
            ln = ln.rstrip("\n")
            if len(ln) > 28 and ln[4] == "-" and ln[28] == " ":
                out.append((ts_unix(ln[:28]), ln[29:], os.path.basename(p)))
    return out


def samples(path):
    out = []
    with open(path, encoding="utf-8") as f:
        rd = csv.DictReader(f, delimiter="\t")
        for r in rd:
            b = utc_unix(r["utc"])
            dt = float(r["dt_s"])
            out.append({"k": int(r["k"]), "a": b - dt, "b": b, "dt": dt, "busy": float(r["busy"]), "vm": float(r["vm"]),
                        "self": float(r["self"]), "others": float(r["others"]),
                        "card_named": float(r["card_named"] or 0), "card_unnamed": float(r["card_unnamed"] or 0)})
    return out


def episodes(idx_list, smp):
    """consecutive sample indices (by time) merged when at most MERGE_S apart"""
    eps = []
    for i in idx_list:
        s = smp[i]
        if eps and s["a"] - smp[eps[-1][-1]]["b"] <= MERGE_S:
            eps[-1].append(i)
        else:
            eps.append([i])
    return eps


def write_table(path, header, rows):
    data = "\t".join(header) + "\n" + "".join("\t".join(str(x) for x in r) + "\n" for r in rows)
    H.write_new(path, data.encode("utf-8"))


# ------------------------------------------------------------------ pace (S1)

def mode_pace(cfg, a, log):
    g = a.gpu
    rows = manifest(os.path.join(g, "Q3", "manifest.tsv"))
    lines = log_lines([os.path.join(g, "Q3", "logs", "qsvc.%03d.log" % n) for n in (1, 2)])
    runs = {t: sorted([r for r in rows if r["track"] == t and r["kind"] == "run"], key=lambda r: r["piece"])
            for t in ("Q64", "Q256")}
    for t, rr in runs.items():
        log.check([r["piece"] for r in rr] == list(range(144)),
                  "P0 %s: %d pieces of kind run, 0..143 once each: %s; attempts %s" % (
                      t, len(rr), [r["piece"] for r in rr] == list(range(144)), sorted({r["attempt"] for r in rr})))
    pls = piece_lines(lines)
    reruns = [r for r in pls if r["kind"] != "run"]
    pl = {(r["track"], r["piece"], r["attempt"], r["kind"]): r for r in pls}
    agree = all((r["track"], r["piece"], r["attempt"], "run") in pl and
                abs(pl[(r["track"], r["piece"], r["attempt"], "run")]["launch"] - r["launch"]) < 0.002 and
                abs(pl[(r["track"], r["piece"], r["attempt"], "run")]["lag"] - r["lag"]) < 0.051
                for t in runs for r in runs[t])
    log.check(all(v["ok"] for v in pls) and agree and len(pls) == len(pl),
              "P0 every PIECE line OK (%d lines: %d run, %d rerun; %d not OK); each run piece's line's launch and lag "
              "the manifest's: %s" % (len(pls), len(pls) - len(reruns), len(reruns),
                                      sum(1 for v in pls if not v["ok"]), agree))
    # spell (4): the restart
    stop_files = [x for x in open(os.path.join(g, "Q3", "stops.tsv"), encoding="utf-8") if not x.startswith("#")]
    sp = []
    for x in stop_files:
        q = x.rstrip("\n").split("\t")
        ns = int(q[2].split(".")[-1])
        rw = [t_ for t_, s, src in lines if s.startswith("REWRITE") and src == "qsvc.002.log"]
        sp.append({"kind": "(4) the planned restart", "a": ns / 1e9, "b": max(rw), "peak": "-"})
    # spell (3): the lock
    for v in pls:
        if v["lock"] > 0:
            sp.append({"kind": "(3) the lock held by another session", "a": v["launch"] - v["lock"], "b": v["launch"],
                       "peak": "%.1f s" % v["lock"]})
    # the sampler
    smp = samples(os.path.join(a.dq, "lead", "samplers", "q3", "samples.tsv"))
    smp.sort(key=lambda s: s["b"])
    ours = [(min(r["launch"] for r in rows if r["piece"] == p and r["kind"] == "run"),
             max(r["end"] for r in rows if r["piece"] == p and r["kind"] == "run")) for p in range(144)]
    ours += [(r["launch"], r["end"]) for r in reruns]
    ours.sort()
    starts = [o[0] for o in ours]

    def busy_ours(s):
        i = bisect.bisect_right(starts, s["b"] + 2.0) - 1
        while i >= 0 and ours[i][0] <= s["b"] + 2.0:
            if ours[i][1] >= s["a"] - 2.0:
                return True
            i -= 1
        return False

    # the companion's own PID and the n_run replays, from the processes' file (names go nowhere but --out)
    qw = open(os.path.join(a.dq, "q3-comp", "logs", "qwin.001.log"), encoding="utf-8").read()
    cpid = int(re.search(r"; pid (\d+)", qw).group(1))
    ourcpu, names = {}, {}
    with open(os.path.join(a.dq, "lead", "samplers", "q3", "procs.tsv"), encoding="utf-8") as f:
        next(f)
        for ln in f:
            q = ln.rstrip("\n").split("\t")
            if q[1] != "cpu" or not q[4]:
                continue
            k, pid, nm, c = int(q[0]), int(q[2]), q[3], float(q[4])
            if pid == cpid or nm in ("n_run", "n_run.exe", "java", "java.exe"):
                ourcpu[k] = ourcpu.get(k, 0.0) + c
            if c >= 0.05:
                names.setdefault(k, []).append((c, nm))
    other, vmx = [], []
    for s in smp:
        bo = busy_ours(s)
        vo = min(s["vm"], 1.10 if bo else 0.10)
        s["other"] = s["busy"] - s["self"] - vo - ourcpu.get(s["k"], 0.0)
        s["vmx"] = s["vm"] - vo
    i_card = [i for i, s in enumerate(smp) if s["card_named"] + s["card_unnamed"] >= CARD_LINE]
    i_oth = [i for i, s in enumerate(smp) if s["other"] > OTHER_LINE]
    i_vmx = [i for i, s in enumerate(smp) if s["vmx"] >= VM_EXCESS]
    for e in episodes(i_card, smp):
        sp.append({"kind": "(1) the card", "a": smp[e[0]]["a"], "b": smp[e[-1]]["b"],
                   "peak": "%.2f %%" % max(smp[i]["card_named"] + smp[i]["card_unnamed"] for i in e), "idx": e})
    for e in episodes(i_oth, smp):
        sp.append({"kind": "(2) the desktop's other load", "a": smp[e[0]]["a"], "b": smp[e[-1]]["b"],
                   "peak": "%.2f processors" % max(smp[i]["other"] for i in e), "idx": e})
    eps = [{"kind": "episode: other work in the WSL VM", "a": smp[e[0]]["a"], "b": smp[e[-1]]["b"],
            "peak": "%.2f processors" % max(smp[i]["vmx"] for i in e), "idx": e} for e in episodes(i_vmx, smp)]
    log.w("SAMPLER: %d samples %s to %s; the companion's pid read from its log; spells: (1) %d samples, (2) %d samples; "
          "VM episodes %d samples; samples whose sampler-column others exceeds %.1f (raw, ours not removed) %d; ours "
          "(the companion, n_run, java) at most %.2f processors in a sample" % (
              len(smp), tlab(smp[0]["a"]), tlab(smp[-1]["b"]), len(i_card), len(i_oth), len(i_vmx), OTHER_LINE,
              sum(1 for s in smp if s["others"] > OTHER_LINE), max(ourcpu.values()) if ourcpu else 0.0))
    log.w("MEASURED the desktop over Q3 (processors of 12): busy min/10th/median/90th/max %s; others (ours removed) %s; "
          "the WSL VM %s" % (fq([s["busy"] for s in smp], "%.2f"), fq([s["other"] for s in smp], "%.2f"),
                             fq([s["vm"] for s in smp], "%.2f")))
    med = {t: (statistics.median(r["end"] - r["launch"] for r in runs[t]), statistics.median(r["lag"] for r in runs[t]))
           for t in runs}

    def effect(x):
        ov = [r for t in runs for r in runs[t] if r["launch"] <= x["b"] and r["end"] >= x["a"]]
        if not ov:
            return "no piece ran in it"
        dw = max(abs((r["end"] - r["launch"]) - med[r["track"]][0]) for r in ov)
        dl = max(abs(r["lag"] - med[r["track"]][1]) for r in ov)
        return "%d pieces ran in it (%s); their wall at most %.1f s and their lag at most %.1f s from their track's " \
               "median" % (len(ov), ", ".join("%s p%d" % (r["track"], r["piece"]) for r in ov[:6]) +
                           (" ..." if len(ov) > 6 else ""), dw, dl)
    tab = []
    for n, x in enumerate(sorted(sp, key=lambda x: x["a"]) + eps):
        log.w("SPELL %s: %s to %s (%.0f s), peak %s; %s" % (x["kind"], tlab(x["a"]), tlab(x["b"]), x["b"] - x["a"],
                                                             x["peak"], effect(x)))
        if "idx" in x:
            agg = {}
            for i in x["idx"]:
                for c, nm in names.get(smp[i]["k"], []):
                    agg[nm] = agg.get(nm, 0.0) + c / len(x["idx"])
            top = sorted(agg.items(), key=lambda kv: -kv[1])[:6]
            tab.append([x["kind"], tlab(x["a"]), tlab(x["b"]), x["peak"], "; ".join("%s %.2f" % kv for kv in top)])
        else:
            tab.append([x["kind"], tlab(x["a"]), tlab(x["b"]), x["peak"], "-"])
    os.makedirs(a.out, exist_ok=True)
    write_table(os.path.join(a.out, "spells.q3.tsv"), ["kind", "from", "to", "peak", "top processes by mean use"], tab)
    log.w("the spells' processes (by name): <out>/spells.q3.tsv (the ledger only)")

    def in_spell(u):
        return [x for x in sp if x["a"] - 1.0 <= u <= x["b"] + 1.0]
    # (c) and (a)/(b)
    bad_c, over = [], []
    for t in runs:
        for r in runs[t]:
            if r["lag"] > LAG_C:
                over.append(r)
                if not in_spell(r["launch"]):
                    bad_c.append(r)
    log.check(not bad_c, "P1 (c): every run piece's lag at most %.0f s, or in a named spell: %d over the line, %d of "
              "them outside every spell" % (LAG_C, len(over), len(bad_c)))
    ok2 = True
    for r in over + reruns:
        ss = in_spell(r["launch"])
        if not ss:
            ok2 = False
            continue
        end = max(x["b"] for x in ss)
        nxt = [x for x in runs[r["track"]] if x["launch"] > end]
        rec = nxt[0] if nxt else None
        ok = r["lag"] <= LAG_CAP and (rec is None or (rec["lag"] <= LAG_C and rec["launch"] - end <= RECOVER))
        ok2 &= ok
        log.w("P2 %s p%d (%s): lag %.1f s in %s; capped (<= %.0f s): %s; the track's next run piece p%s lag %.1f s, "
              "%.0f s after the spell's end" % (r["track"], r["piece"], r["kind"], r["lag"], "; ".join(
                  x["kind"] for x in ss), LAG_CAP, r["lag"] <= LAG_CAP, rec["piece"] if rec else "-",
                  rec["lag"] if rec else float("nan"), (rec["launch"] - end) if rec else float("nan")))
    log.check(ok2, "P2 (a) and (b): every lag over %.0f s (run pieces and reruns) in a named spell, at most %.0f s, "
              "the track back within the line within %.0f s of the spell's end" % (LAG_C, LAG_CAP, RECOVER))
    rsp = [x for x in sp if x["kind"].startswith("(4)")]
    log.check(len(rsp) == 1 and all(rsp[0]["a"] <= r["launch"] <= rsp[0]["b"] for r in reruns) and len(reruns) == 2,
              "P3 the %d reruns inside the restart's spell (%s to %s)" % (len(reruns), tlab(rsp[0]["a"]) if rsp else "-",
                                                                         tlab(rsp[0]["b"]) if rsp else "-"))
    for t in runs:
        lags = [r["lag"] for r in runs[t]]
        walls = [r["end"] - r["launch"] for r in runs[t]]
        late = sum(1 for r in runs[t] if r["end"] > r["due"] + 585.0)
        beh = sum(1 for x in lags if x > 0)
        letter = sum(1 for r in runs[t] if r["lag"] > 0 and not in_spell(r["launch"]))
        log.w("MEASURED %s: lag (launch - first due) min/10th/median/90th/max %s s; behind (lag > 0) %d of 144; wall %s "
              "s; LATE %d; behind outside any spell (the letter of (a)) %d" % (t, fq(lags), beh, fq(walls), late, letter))
    for r in reruns:
        log.w("MEASURED Q3 rerun %s p%d: lag %.1f s, wall %.1f s" % (r["track"], r["piece"], r["lag"],
                                                                     r["end"] - r["launch"]))
    q2 = piece_lines(log_lines([os.path.join(g, "Q2p", "logs", "qsvc.%03d.log" % n) for n in (1, 2)]))
    for t in ("Q64", "Q256"):
        rr = [r for r in q2 if r["track"] == t]
        log.w("MEASURED Q2p %s: %s" % (t, "; ".join("p%d %s lag %.1f s" % (r["piece"], r["kind"], r["lag"])
                                                     for r in sorted(rr, key=lambda r: r["launch"]))))


# ------------------------------------------------------------------ clock (slip 14)

def edges(smp, lo, hi, w_on, w_off):
    """the burst's onset and end (Windows) around the WSL interval [w_on, w_off], or (None, why)"""
    pre = [s for s in smp if w_on - 60.0 <= s["a"] and s["b"] <= w_on - 15.0]
    ins = [s for s in smp if s["a"] >= w_on + 15.0 and s["b"] <= w_off - 15.0]
    win = [s for s in smp if s["b"] >= lo and s["a"] <= hi]
    if len(pre) < 2 or len(ins) < 2 or not win:
        return None, "too few samples"
    base = statistics.median(s["vm"] for s in pre)
    plat = statistics.median(s["vm"] for s in ins)
    if base > 0.20 or not 0.90 <= plat <= 1.15:
        return None, "base %.2f plateau %.2f" % (base, plat)
    f = [(s, (s["vm"] - base) / (plat - base)) for s in win]
    runs_, cur = [], []
    for s, x in f:
        if x > 0.10 and (not cur or s["a"] - cur[-1][0]["b"] < 1.0):
            cur.append((s, x))
        else:
            if cur:
                runs_.append(cur)
            cur = [(s, x)] if x > 0.10 else []
    if cur:
        runs_.append(cur)
    if not runs_:
        return None, "no burst"
    up = max(runs_, key=len)
    s0, f0 = up[0]
    s1, f1 = up[-1]
    on = s0["b"] - min(f0, 1.0) * s0["dt"]
    off = s1["a"] + min(f1, 1.0) * s1["dt"]
    return (on, off, base, plat), None


def mode_clock(cfg, a, log):
    g = a.gpu
    # Q2r
    rows = manifest(os.path.join(g, "Q2r", "manifest.tsv"))
    w_on, w_off = min(r["launch"] for r in rows), max(r["end"] for r in rows)
    q2r_off = w_off
    smp = sorted(samples(os.path.join(a.dq, "lead", "samplers", "q2r", "samples.tsv")), key=lambda s: s["b"])
    q2smp = smp
    e, why = edges(smp, w_on - 40.0, w_off + 40.0, w_on, w_off)
    if e is None:
        log.w("Q2r: the burst's onset not found (%s); the sampler's first sample %s to %s, the first launch %s (WSL); "
              "(i) below" % (why, tlab(smp[0]["a"]), tlab(smp[0]["b"]), tlab(w_on)))
    else:
        on, off, base, plat = e
        ws, ns = w_off - w_on, off - on
        log.w("MEASURED Q2r: the WSL span %s to %s = %.3f s (the manifest); the Windows span %s to %s = %.3f s (the "
              "sampler; base %.3f, plateau %.3f processors); onset - launch %+.2f s, end - end %+.2f s; WSL / Windows "
              "%.5f; R_both %.4f on the WSL clock, %.4f on Windows'" % (
                  tlab(w_on), tlab(w_off), ws, tlab(on), tlab(off), ns, base, plat, on - w_on, off - w_off, ws / ns,
                  3600.0 / ws, 3600.0 / ns))
        log.check(True, "Q2r measured (no pass condition)")
    # Q3
    rows = manifest(os.path.join(g, "Q3", "manifest.tsv"))
    smp = sorted(samples(os.path.join(a.dq, "lead", "samplers", "q3", "samples.tsv")), key=lambda s: s["b"])
    pts, left = [], []
    for p in range(144):
        r64 = [r for r in rows if r["track"] == "Q64" and r["piece"] == p and r["kind"] == "run"][0]
        r256 = [r for r in rows if r["track"] == "Q256" and r["piece"] == p and r["kind"] == "run"][0]
        e, why = edges(smp, r64["launch"] - 40.0, r256["end"] + 40.0, r64["launch"], r256["end"])
        if e is None:
            left.append((p, why))
            continue
        busy = statistics.median(s_["busy"] for s_ in smp if s_["a"] >= e[0] and s_["b"] <= e[1])
        pts.append((r64["launch"], e[0] - r64["launch"], r256["end"], e[1] - r256["end"],
                    (r256["end"] - r64["launch"]) / (e[1] - e[0]), e[2], busy))
    t0 = pts[0][0]

    def fit(xs, ys):
        mx, my = statistics.fmean(xs), statistics.fmean(ys)
        sxx = sum((x - mx) ** 2 for x in xs)
        sl = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
        res = [y - (my + sl * (x - mx)) for x, y in zip(xs, ys)]
        return sl, my - sl * mx, statistics.pstdev(res)
    for nm, xi, yi in (("onset", 0, 1), ("end", 2, 3)):
        xs = [p_[xi] - t0 for p_ in pts]
        ys = [p_[yi] for p_ in pts]
        sl, ic, sd = fit(xs, ys)
        log.w("MEASURED Q3 %s (Windows - WSL): %d cycles; min/10th/median/90th/max %s s; line: %+.3f s at the first "
              "cycle, slope %+.2f ppm (%+.3f s over 24 h), residual sd %.3f s" % (
                  nm, len(ys), fq(ys, "%+.3f"), ic, sl * 1e6, sl * 86400.0, sd))
    log.w("Q3 cycles left out: %d %s" % (len(left), left[:12]))
    by_h = {}
    for p_ in pts:
        by_h.setdefault(int((p_[0] - t0) // 10800), []).append(p_[1])
    log.w("MEASURED Q3 onset offset by 3-h block (median, s): %s" % " ".join(
        "%d:%+.3f" % (h, statistics.median(v)) for h, v in sorted(by_h.items())))
    # (ii) the rate at a cycle's scale, (iii) the line on the cycles within 1 s of the median
    rat = [p_[4] for p_ in pts]
    log.w("MEASURED (ii) Q3 WSL span / Windows span a cycle: %d cycles; min/10th/median/90th/max %s; mean of the "
          "middle 80 %% %.6f" % (len(rat), fq(rat, "%.5f"), statistics.fmean(sorted(rat)[len(rat) // 10:
                                                                                         len(rat) - len(rat) // 10])))
    for lo, hi in ((0.0, 4.0), (4.0, 6.0), (6.0, 99.0)):
        v = [p_[4] for p_ in pts if lo <= p_[6] < hi]
        log.w("MEASURED (iv) Q3 the ratio for cycles whose desktop busy median is %.0f to %.0f processors: %d cycles%s" % (
            lo, hi, len(v), (", min/10th/median/90th/max " + fq(v, "%.5f")) if v else ""))
    for nm, xi, yi in (("onset", 0, 1), ("end", 2, 3)):
        md = statistics.median(p_[yi] for p_ in pts)
        keep = [p_ for p_ in pts if abs(p_[yi] - md) <= 1.0]
        sl, ic, sd = fit([p_[xi] - t0 for p_ in keep], [p_[yi] for p_ in keep])
        log.w("MEASURED (iii) Q3 %s, the %d cycles within 1 s of the median %+.3f s: line %+.3f s at the first cycle, "
              "slope %+.2f ppm (%+.3f s over 24 h), residual sd %.3f s" % (nm, len(keep), md, ic, sl * 1e6,
                                                                         sl * 86400.0, sd))
    # (i) Q2r's end alone
    base3 = statistics.median(p_[5] for p_ in pts)
    plat2 = statistics.median(s_["vm"] for s_ in q2smp if q2smp[0]["b"] + 15.0 <= s_["a"] and s_["b"] <= q2r_off - 15.0)
    up = [s_ for s_ in q2smp if (s_["vm"] - base3) / (plat2 - base3) > 0.10]
    s1 = up[-1]
    f1 = min(1.0, (s1["vm"] - base3) / (plat2 - base3))
    off2 = s1["a"] + f1 * s1["dt"]
    log.w("MEASURED (i) Q2r's end: the last busy sample %s to %s, vm %.3f (base %.3f from Q3, plateau %.3f); the end "
          "%s Windows against %s WSL: %+.3f s; the sampler's last sample ends %s" % (
              tlab(s1["a"]), tlab(s1["b"]), s1["vm"], base3, plat2, tlab(off2), tlab(q2r_off), off2 - q2r_off,
              tlab(q2smp[-1]["b"])))
    log.check(len(pts) >= 100, "Q3 measured over %d of 144 cycles (no pass condition; at least 100 for a reading)" %
              len(pts))


# ------------------------------------------------------------------ bits (S2)

def mode_bits(cfg, a, log):
    for run, comp, hours, nlanes in (("Q3", "q3-comp", 24, None), ("Q2p", "q2-comp", 1, None)):
        sj = json.load(open(os.path.join(a.gpu, run, "service.json"), "rb"))
        lanes = {t["name"]: t["lanes"] for t in sj["tracks"]}
        rr = [ln.rstrip("\n").split("\t") for ln in open(os.path.join(a.gpu, comp, "replays.tsv"), encoding="utf-8")
              if ln.strip() and not ln.startswith("#")]
        ok, seen = True, set()
        for q in rr:
            t, h, p, ls = q[0], int(q[1]), int(q[2]), [int(x) for x in q[3].split(",")]
            n, km = lanes[t], KMAX[t]
            want_p = Q.draw_piece(t, h)
            want_l = Q.draw_lanes(n, km, Q.replay_seed_str(t, h))
            good = (q[4] == "equal" and p == want_p and ls == want_l and len(ls) == 20 and
                    {0, km - 1, km, n - 1} <= set(ls) and (len(q) < 8 or q[7] in ("", "None", "-")))
            ok &= good
            seen.add((t, h))
            if not good:
                log.w("B1 %s: row %s not as drawn or not equal (piece %d drawn %d)" % (run, q[:3], p, want_p))
        want = {(t, h) for t in lanes for h in range(hours)}
        log.check(ok and seen == want and len(rr) == len(want),
                  "B1 %s: %d replay rows, one a track and hour (%d wanted), each equal, at the drawn piece and lanes" % (
                      run, len(rr), len(want)))
        rw = [ln.rstrip("\n").split("\t") for ln in open(os.path.join(a.gpu, run, "rewrites.tsv"), encoding="utf-8")
              if ln.strip() and not ln.startswith("#")]
        log.check(len(rw) == 2 and {q[1] for q in rw} == {"Q64", "Q256"} and all(q[5:9] == ["equal"] * 4 for q in rw),
                  "B2 %s: %d reruns, %s" % (run, len(rw), [(q[1], q[2], q[5:9]) for q in rw]))
        mf = manifest(os.path.join(a.gpu, run, "manifest.tsv"))
        empty = H.sha256_bytes(b"")
        log.check(all(r["marked"] == 0 and r["marks_sha"] == empty and r["marks_bytes"] == 0 for r in mf),
                  "B3 %s: %d manifest rows, marked 0 and empty marks in every one" % (run, len(mf)))
        mp = os.path.join(a.dq, comp, "marks.tsv")
        log.check(not os.path.exists(mp) or not [x for x in open(mp, encoding="utf-8") if x.strip() and
                                                  not x.startswith("#")],
                  "B3 %s: the companion's marks.tsv %s" % (run, "absent" if not os.path.exists(mp) else "without rows"))
        lp = os.path.join(a.dq, comp, "logs", "qwin.001.log")
        ls_ = [x for x in open(lp, encoding="utf-8")]
        stamp = r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d [-+]\d{4} "
        st = [x for x in ls_ if re.match(stamp + "SELFTEST ", x)]
        rp = [x for x in ls_ if re.match(stamp + "REPLAY ", x)]
        al = [x for x in ls_ if re.match(stamp + "ALERT", x)]
        log.check(len(st) == 2 and all(x.count("EQUAL") == 2 for x in st) and len(rp) == len(rr) and
                  all(": EQUAL;" in x for x in rp) and not al,
                  "B4 %s: SELFTEST lines %d (each lanes 0 and 1 EQUAL), REPLAY lines %d all EQUAL, ALERT lines %d" % (
                      run, len(st), len(rp), len(al)))


# ------------------------------------------------------------------ fetch (S3)

def mode_fetch(cfg, a, log):
    comp = os.path.join(a.dq, "q3-comp")
    cj = json.load(open(os.path.join(a.dq, "lead", "q3-comp.json"), "rb"))
    U = float(cj["fetch"]["t0_unix"])
    rows = [ln.rstrip("\n").split("\t") for ln in open(os.path.join(comp, "fetch", "slots.tsv"), encoding="utf-8")
            if ln.strip() and not ln.startswith("#")]
    by = {}
    for q in rows:                       # each slot read as its end row; begun alone reads as interrupted
        j = int(q[0])
        if q[1] == "begun":
            by.setdefault(j, [q[0], "interrupted"] + q[2:])
        else:
            by[j] = q
    sl = [by[j] for j in sorted(by)]
    log.check([int(q[0]) for q in sl] == list(range(1, 9)) and all(q[1] == "ok" and q[2] == "4" for q in sl),
              "F1 slots.tsv (%d rows, %d begun, %d slots read as interrupted): %s" % (
                  len(rows), sum(1 for q in rows if q[1] == "begun"), sum(1 for q in sl if q[1] == "interrupted"),
                  [(q[0], q[1], q[2]) for q in sl]))
    with open(os.path.join(comp, "fetch", "requests.tsv"), encoding="utf-8") as f:
        head = f.readline().lstrip("# ").rstrip("\n").split("\t")
        rq = [dict(zip(head, ln.rstrip("\n").split("\t"))) for ln in f if ln.strip()]
    log.check(len(rq) == 32 and all(r["outcome"] == "200" for r in rq) and
              all(sorted(r["group"] for r in rq if r["slot"] == str(j)) == sorted(H.GROUPS) for j in range(1, 9)),
              "F2 requests.tsv: %d requests, outcomes %s, each group once a slot" % (
                  len(rq), sorted({r["outcome"] for r in rq})))
    ok3, gaps = True, []
    for j in range(1, 9):
        ts = sorted(float(r["t_request"]) for r in rq if r["slot"] == str(j))
        d0 = ts[0] - (U + 10800.0 * j)
        sp = [y - x for x, y in zip(ts, ts[1:])]
        gaps.append((j, round(d0, 1), round(min(sp), 2)))
        ok3 &= 0.0 <= d0 <= 20.0 and min(sp) >= 9.9
    log.check(ok3, "F3 each slot's first request after U + 10,800 j, within 20 s, its requests at least 9.9 s apart: "
              "(slot, s after its due time, least spacing) %s" % gaps)
    ok4 = all(re.match(r"^https://celestrak\.org/NORAD/elements/gp\.php\?GROUP=%s&FORMAT=csv$" % re.escape(r["group"]),
                       r["url"]) for r in rq)
    log.check(ok4, "F4 every URL CelesTrak's GP query for its group, FORMAT=csv: %s" % ok4)
    ok5, nb = True, 0
    for r in rq:
        p = os.path.join(comp, "fetch", r["file"])
        good = os.path.exists(p) and H.sha256(p) == r["sha256"]
        if good and r.get("rows"):
            good = len(H.read_gp(p, r["group"])) == int(r["rows"])
        ok5 &= good
        nb += int(r["body_bytes"])
    log.check(ok5, "F5 every kept body's SHA-256 and row count its row's (%d bodies, %d bytes in all)" % (len(rq), nb))


# ------------------------------------------------------------------ checks (S4)

def plane(row):
    i, w = math.radians(float(row["INCLINATION"])), math.radians(float(row["RA_OF_ASC_NODE"]))
    return (math.sin(i) * math.sin(w), -math.sin(i) * math.cos(w), math.cos(i))


def angle(p, q):
    d = max(-1.0, min(1.0, sum(x * y for x, y in zip(p, q))))
    return math.degrees(math.acos(d))


BINS = [(0, 6), (6, 24), (24, 48), (48, 72), (72, 168), (168, 1e9)]


def bin_of(h):
    for lo, hi in BINS:
        if lo <= h < hi:
            return "%d-%s h" % (lo, "" if hi > 1e8 else str(hi))
    return "?"


def p90(v):
    v = sorted(v)
    return v[math.ceil(0.9 * len(v)) - 1] if v else None


def mode_checks(cfg, a, log):
    import q_check as QC
    comp = os.path.join(a.dq, "q3-comp")
    cj = json.load(open(os.path.join(a.dq, "lead", "q3-comp.json"), "rb"))
    sj = json.load(open(os.path.join(a.gpu, "Q3", "service.json"), "rb"))
    ts = float(sj["t_s"])
    H.load_leaps(os.path.join(cj["boxin"], "orekit", "tai-utc.dat"))    # as q_win and q_check do
    meta = {}
    with open(os.path.join(a.dq, "q3-in", "seed", "seed_meta.tsv"), encoding="utf-8") as f:
        rd = [ln.rstrip("\n").split("\t") for ln in f if not ln.startswith("#")]
    hd = rd[0]
    for q in rd[1:]:
        d = dict(zip(hd, q))
        meta[int(d["idx"])] = d
    last = {}
    seedrows = {}
    for gname, p in cj["seed_files"].items():
        for r in H.read_gp(p, gname):
            seedrows.setdefault(int(r["NORAD_CAT_ID"]), []).append(r)
    for i, d in meta.items():
        c = [r for r in seedrows.get(int(d["cat"]), []) if r["EPOCH"] == d["epoch"] and r["EPHEMERIS_TYPE"] == "0"]
        if c:
            last[i] = H.epoch_tdb(c[0])
    tabs = {}
    for fn in sorted(os.listdir(os.path.join(comp, "checks"))):
        if fn.startswith("slot") and fn.endswith(".tsv"):
            ls = [ln.rstrip("\n").split("\t") for ln in open(os.path.join(comp, "checks", fn), encoding="utf-8")
                  if not ln.startswith("#")]
            tabs[int(fn[4:6])] = [dict(zip(ls[0], q)) for q in ls[1:] if q and q[0]]
    allrows = [r for j in tabs for r in tabs[j]]
    ok1, ok2, ok3, ok4 = True, True, True, True
    counts = []
    for j in range(1, 9):
        new = {}
        for gname in H.GROUPS:
            p = os.path.join(comp, "fetch", "slot%02d" % j, "gp-%s.csv" % gname)
            for r in H.read_gp(p, gname):
                if r["EPHEMERIS_TYPE"] != "0":
                    continue
                c = int(r["NORAD_CAT_ID"])
                if c in new and H.epoch_tdb(new[c]) >= H.epoch_tdb(r):
                    continue
                new[c] = r
        el = []
        for i in sorted(meta):
            r = new.get(int(meta[i]["cat"]))
            if r is None or i not in last:
                continue
            ex = H.epoch_tdb(r)
            if ex > last[i] and ex >= ts:
                el.append((i, r, ex))
                last[i] = ex
        got = {(int(r["idx"]), r["new_epoch"]) for r in tabs.get(j, [])}
        want = {(i, r["EPOCH"]) for i, r, ex in el}
        ok1 &= got == want and len(tabs.get(j, [])) == len(want)
        counts.append((j, len(want), len(tabs.get(j, []))))
        # b, k
        byi = {int(r["idx"]): r for r in tabs.get(j, [])}
        for i, r, ex in el:
            row = byi.get(i)
            if row is None:
                continue
            eq = H.quantize(ex)
            b = ts + 600.0 * math.floor((float(eq) - ts) / 600.0 + 0.5)
            ok2 &= float.fromhex(row["b"]) == b and int(row["k"]) == int(round((b - ts) / 600.0)) and \
                float.fromhex(row["e_q"]) == float(eq)
        # partners, by the rule, over the slot's eligible list in ascending catalogue number
        items = sorted(((int(meta[i]["cat"]), i, r) for i, r, ex in el))
        for n_, (c, i, r) in enumerate(items):
            pr = None
            for m_ in range(1, len(items)):
                c2, i2, r2 = items[(n_ + m_) % len(items)]
                if r2["GROUP"] != r["GROUP"] and angle(plane(r), plane(r2)) > 5.0:
                    pr = i2
                    break
            row = byi.get(i)
            if row is not None:
                ok4 &= str(pr) == row["partner"] or (pr is None and row["partner"] in ("", "-", "None"))
    log.check(ok1, "C1 the eligible sets recomputed equal the check tables' rows, by slot (slot, recomputed, rows): %s"
              % counts)
    log.check(ok2, "C2 every row's e_q, b and k recomputed equal the row's")
    stat, t1bad, t3bad, nopart = {}, 0, 0, 0
    for r in allrows:
        for t in ("Q64", "Q256"):
            s = r["%s_status" % t]
            stat[(t, s)] = stat.get((t, s), 0) + 1
            if s not in ("checked", "decayed", "marked", "void", "notfinite", "refused", "stopped"):
                ok3 = False
            if s == "checked":
                if r["%s_t1" % t] != "pass" or not float(r["%s_t1err_m" % t]) <= 0.01 * float(r["%s_v_ms" % t]):
                    t1bad += 1
                if r["partner"] in ("", "-", "None"):
                    nopart += 1
                elif r["%s_t3b" % t] != "pass" or not float(r["%s_t3b_m" % t]) > 100000.0:
                    t3bad += 1
    log.check(ok3 and t1bad == 0, "C3 statuses %s; T1 failures (the flag or the recomputed 1 %% bound) %d" % (
        sorted(stat.items()), t1bad))
    log.check(ok4 and t3bad == 0, "C4 every partner recomputed by the rule equals the row's; T3b failures %d; rows "
              "with no partner %d" % (t3bad, nopart))
    # measured: the miss by horizon, Q64 against Q256
    for t in ("Q64", "Q256"):
        cells = {}
        for r in allrows:
            if r["%s_status" % t] == "checked":
                cells.setdefault(bin_of(float(r["horizon_h"])), []).append(float(r["%s_miss_m" % t]))
        log.w("MEASURED miss %s by horizon (n, median km, 90th km, max km): %s" % (t, "; ".join(
            "%s: %d, %.3f, %.3f, %.3f" % (k, len(v), statistics.median(v) / 1e3, p90(v) / 1e3, max(v) / 1e3)
            for k, v in sorted(cells.items(), key=lambda kv: float(kv[0].split("-")[0])))))
    tr = {}
    for d in sj["tracks"]:
        tr[d["name"]] = QC.RunTrack(os.path.join(a.dq, "q3-back"), "Q3", d, os.path.join(a.dq, "q3-in"))
        tr[d["name"]].refresh()
    cells = {}
    for r in allrows:
        k, i = int(r["k"]), int(r["idx"])
        if k > 144:
            continue
        t64, x64, _v = tr["Q64"].state(k, i)
        t256, x256, _w = tr["Q256"].state(k, i)
        if Fraction(*t64) != Fraction(*t256) or Fraction(*t64) != Fraction(r["b"] and float.fromhex(r["b"])):
            raise SystemExit("the tracks' t differ at a check, or from its b")
        cells.setdefault(bin_of(float(r["horizon_h"])), []).append(math.dist(x64, x256))
    log.w("MEASURED Q64 against Q256 at the checks' b (n, median m, 90th m, max m): %s" % "; ".join(
        "%s: %d, %.3e, %.3e, %.3e" % (k, len(v), statistics.median(v), p90(v), max(v))
        for k, v in sorted(cells.items(), key=lambda kv: float(kv[0].split("-")[0]))))
    hrs = []
    n = tr["Q64"].n
    for h in range(1, 25):
        k = 6 * h
        pa = positions(tr["Q64"].record(k - 1), n, tr["Q64"].esz, "fp64")
        pb = positions(tr["Q256"].record(k - 1), n, tr["Q256"].esz, "fp256")
        dd = [math.dist(x, y) for x, y in zip(pa, pb)]
        hrs.append("%d: %.2e/%.2e/%.2e" % (h, statistics.median(dd), p90(dd), max(dd)))
    log.w("MEASURED Q64 against Q256 over all %d lanes at each hour boundary (hour: median/90th/max m): %s" % (
        n, "; ".join(hrs)))


# ------------------------------------------------------------------ manifest (S5)

def mode_manifest(cfg, a, log):
    for run, back in (("Q2r", "q2-back-r"), ("Q2p", "q2-back-p"), ("Q3", "q3-back")):
        bd = os.path.join(a.dq, back)
        n, bad, unl = 0, [], []
        for ln in open(os.path.join(bd, "COPIED.sha256"), encoding="ascii"):
            h, p = ln.rstrip("\n").split("  ", 1)
            n += 1
            if H.sha256(os.path.join(bd, p)) != h:
                bad.append(p)
        log.check(not bad, "%s: COPIED.sha256 %d files, %d differ" % (run, n, len(bad)))
        sj = json.load(open(os.path.join(bd, run, "service.json"), "rb"))
        cm = json.load(open(os.path.join(bd, run, "clock_map.json"), "rb"))
        rows = manifest(os.path.join(bd, run, "manifest.tsv"))
        ts = float(sj["t_s"])
        ok1 = all(r["n"] == 18 for r in rows)
        ok2 = ok3 = ok4 = ok5 = True
        inits = {}
        for d in sj["tracks"]:
            t = d["name"]
            rr = sorted([r for r in rows if r["track"] == t and r["kind"] == "run"], key=lambda r: r["piece"])
            ok1 &= [r["piece"] for r in rr] == list(range(d["pieces"]))
            for r in [x for x in rows if x["track"] == t]:
                p = os.path.join(bd, r["record"])
                mp = os.path.join(bd, r["marks"])
                if not (os.path.exists(p) and os.path.exists(mp)):
                    ok2 = False
                    continue
                b = L.read(p)
                ok2 &= L.sha256_bytes(b) == r["sha"] and len(b) == r["bytes"] and H.sha256(mp) == r["marks_sha"] and \
                    os.path.getsize(mp) == r["marks_bytes"] == 0
                recs = L.records(b, d["lanes"], d["esz"])
                tw = L.to_bytes(L.enc_int(int(ts) + 600 * (r["piece"] + 1), d["fmt"]), d["fmt"]) if ts else None
                ok3 &= len(recs) == 1 and L.record_t(b, d["lanes"], d["esz"], d["fmt"]) == {tw}
                if r["due"] is not None:
                    ok4 &= abs(max(0.0, r["launch"] - r["due"]) - r["lag"]) <= 0.0015 and r["launch"] < r["end"]
                else:
                    ok4 &= r["lag"] == 0.0 and r["launch"] < r["end"] and cm.get("unix_ref") is None
                    if cm.get("unix_ref") is not None:
                        want = float(cm["unix_ref"]) + (ts + 600.0 * r["piece"] + 15.0 - float(cm["t_ref"])) / float(
                            cm.get("speed", 1.0))
                        ok4 &= abs(want - r["due"]) <= 0.001
                ok5 &= r["kind"] == "run" and r["init"] not in inits
                inits[r["init"]] = (t, r["piece"])
        rwp = os.path.join(bd, run, "rewrites.tsv")
        rw = [ln.rstrip("\n").split("\t") for ln in open(rwp, encoding="utf-8")
              if ln.strip() and not ln.startswith("#")] if os.path.exists(rwp) else []
        for q in rw:
            o = [x for x in rows if x["track"] == q[1] and x["piece"] == int(q[2]) and x["kind"] == "run"][0]
            nb = os.path.join(bd, q[4])
            nm = nb.replace(".seg.bin", ".marks.bin")
            ok5 &= q[3] == o["record"] and q[5:9] == ["equal"] * 4 and os.path.exists(nb) and \
                H.sha256(nb) == o["sha"] and H.sha256(nm) == o["marks_sha"]
        log.w("%s: %d reruns in rewrites.tsv: %s" % (run, len(rw), ", ".join("%s p%s" % (q[1], q[2]) for q in rw)))
        log.check(ok1, "M1 %s: %d rows of 18 columns; each track's run rows pieces 0..N-1 once each" % (run, len(rows)))
        log.check(ok2, "M2 %s: every record and marks file present with the row's SHA-256 and bytes; marks empty" % run)
        log.check(ok3, "M3 %s: every record one record, every lane's t = T_s + 600 (p + 1)" % run)
        log.check(ok4, "M4 %s: lag = max(0, launch - first due), launch before end%s" % (
            run, "; first due from the clock map" if cm.get("unix_ref") is not None else " (unpaced: no due times)"))
        log.check(ok5, "M5 %s: every row of kind run; each rerun's four comparisons equal and its new record and marks "
                  "SHA-256 its piece's run row's; INIT SHA-256 distinct (%d) across the run pieces" % (run, len(inits)))
        if run == "Q3":
            st = [x for x in open(os.path.join(bd, run, "stops.tsv"), encoding="utf-8") if not x.startswith("#")]
            log.check(len(st) == 1, "M6 Q3: stops.tsv %d row(s)" % len(st))


# ------------------------------------------------------------------ events (S6)

def mode_events(cfg, a, log):
    comp = os.path.join(a.dq, "q3-comp")
    cj = json.load(open(os.path.join(a.dq, "lead", "q3-comp.json"), "rb"))
    led = os.path.dirname(os.path.abspath(a.dq))
    eh = open(os.path.join(led, "events", "events.tsv"), encoding="utf-8").readline().rstrip("\n")
    ls = [ln.rstrip("\n") for ln in open(os.path.join(comp, "events.q.tsv"), encoding="utf-8")]
    rows = [dict(zip(eh.split("\t"), x.split("\t"))) for x in ls[1:] if x.strip()]
    log.check(ls[0] == eh and all(len(x.split("\t")) == 14 for x in ls[1:] if x.strip()) and
              all(re.match(r"^Q\d{4}$", r["id"]) and r["round"] == "DEBRIS-Q" for r in rows),
              "E1 events.q.tsv: the header events.tsv's; %d rows of 14 columns, Qnnnn, DEBRIS-Q" % len(rows))
    prev = {g: {int(r["NORAD_CAT_ID"]) for r in H.read_gp(p, g)} for g, p in cj["seed_files"].items()}
    changes = []
    for j in range(1, 9):
        for g in H.GROUPS:
            p = os.path.join(comp, "fetch", "slot%02d" % j, "gp-%s.csv" % g)
            cur = {int(r["NORAD_CAT_ID"]) for r in H.read_gp(p, g)}
            for c in sorted(cur - prev[g]):
                changes.append(("joined_group", c, g, j))
            for c in sorted(prev[g] - cur):
                changes.append(("left_group", c, g, j))
            prev[g] = cur
    got = sorted((r["kind"], int(r["cat"]), r["group"]) for r in rows if r["kind"] != "m1_decay")
    want = sorted((k, c, g) for k, c, g, j in changes)
    ev_ok = True
    for r in rows:
        ms = list(re.finditer(r"(fetch/slot\d\d/gp-[a-z0-9-]+\.csv) sha256 ([0-9a-f]{16,64})", r["evidence"]))
        ev_ok &= len(ms) >= 1
        for m in ms:
            p = os.path.join(comp, m.group(1))
            ev_ok &= os.path.exists(p) and H.sha256(p).startswith(m.group(2))
    log.check(got == want and ev_ok, "E2 group changes recomputed: %d (%s); events.q.tsv's: %d; each evidence file's "
              "SHA-256 the kept file's: %s" % (len(want), ", ".join("%s slot %d" % (k, j) for k, c, g, j in changes),
                                                len(got), ev_ok))
    sj = json.load(open(os.path.join(a.gpu, "Q3", "service.json"), "rb"))
    import q_check as QC
    low = {}
    mins = {}
    for d in sj["tracks"]:
        tr = QC.RunTrack(os.path.join(a.dq, "q3-back"), "Q3", d, os.path.join(a.dq, "q3-in"))
        tr.refresh()
        m_ = float("inf")
        for k in range(1, 145):
            for l, x in enumerate(positions(tr.record(k - 1), tr.n, tr.esz, tr.fmt)):
                rr = math.sqrt(x[0] * x[0] + x[1] * x[1] + x[2] * x[2])
                if rr < m_:
                    m_ = rr
                if rr <= H.RMIN:
                    low.setdefault(d["name"], set()).add(l)
        mins[d["name"]] = m_
    dec = [r for r in rows if r["kind"] == "m1_decay"]
    log.check(not low and not dec, "E3 decays: lanes at or below 6,498,137 m %s; the least radius %s m; m1_decay rows "
              "%d" % ({k: len(v) for k, v in low.items()}, {k: "%.0f" % v for k, v in mins.items()}, len(dec)))
    er = [dict(zip(eh.split("\t"), ln.rstrip("\n").split("\t"))) for ln in
          open(os.path.join(led, "events", "events.tsv"), encoding="utf-8")][1:]
    dq = [r for r in er if r.get("round") == "DEBRIS-Q"]
    ok4 = all(any((r["id"] in x.get("related", "") or (x["kind"] == r["kind"] and x["cat"] == r["cat"] and
                                                         x["group"] == r["group"])) for x in dq) for r in rows)
    log.check(ok4 and len(dq) == len(rows), "E4 the ledger's events.tsv: %d rows of round DEBRIS-Q for %d rows of "
              "events.q.tsv" % (len(dq), len(rows)))


def mode_svctext(cfg, a, log):
    import shutil
    import subprocess
    root = os.path.join(cfg["scratch"], "p2svc-%s" % a.tag)
    if os.path.exists(root):
        raise SystemExit("the root exists: a new tag each time")
    n, bad, unl = L.expected_check(a.stage)
    log.check(n > 0 and not bad and not unl, "the stage: %d files match its EXPECTED.sha256" % n)
    shutil.copytree(a.stage, os.path.join(root, "in"))
    n2, bad2, unl2 = L.expected_check(os.path.join(root, "in"))
    log.check(n2 == n and not bad2 and not unl2, "the copy: %d files match" % n2)
    svc = os.path.join(HERE, "q_svc.py")
    log.w("q_svc.py (this tests/ folder's) sha256 %s" % H.sha256(svc))
    base = [sys.executable, "-I", "-B", svc]
    r = subprocess.run(base + ["init", root, "T", "--stage", "in", "--track", "Q64:fp64:8", "--pieces", "1", "--clock",
                               "unpaced", "--test", "--test-lanes", "8", "--nrun", os.path.join(cfg["bin"], "n_run.exe")],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = r.stdout.decode("utf-8", "replace").replace(root, "<root>").strip().splitlines()
    log.check(r.returncode == 0, "init exit %d: %s" % (r.returncode, " | ".join(out[-3:])))
    with open(os.path.join(root, "start01.console.txt"), "xb") as f:
        pr = subprocess.Popen(base + ["start", root, "T"], stdout=f, stderr=subprocess.STDOUT)
        try:
            rc = pr.wait(600)
        except subprocess.TimeoutExpired:
            pr.kill()
            rc = None
    log.check(rc == 0, "start exit %s" % rc)
    lp = os.path.join(root, "T", "logs", "qsvc.001.log")
    ls = open(lp, encoding="utf-8").read().splitlines() if os.path.exists(lp) else []
    tr = [x for x in ls if " TRACK " in x and ": base " in x]       # the stage line (not "TRACK .. done")
    for x in tr:
        log.w("  " + x.replace(root, "<root>")[29:])
    sj = json.load(open(os.path.join(root, "T", "service.json"), "rb"))
    hn = len(sj["tracks"][0]["hours"])
    want = "runs staged for %d hours (%d pieces), 1 pieces to run (0.17 h)" % (hn, 6 * hn)
    log.check(len(tr) == 1 and want in tr[0], "the TRACK line holds \"%s\"" % want)
    pc = [x for x in ls if " PIECE " in x]
    log.check(len(pc) == 1 and " run: OK;" in pc[0], "one PIECE line, run: OK (%d lines)" % len(pc))
    log.check(any(" END" in x for x in ls), "END in the log")
    st = open(os.path.join(root, "T", "logs", "starts.tsv"), encoding="utf-8").read().splitlines()
    rp = os.path.normpath(root)
    log.w("  starts.tsv: %s" % " | ".join(x.replace(rp, "[THE ROOT'S PATH]").replace(root, "[THE ROOT'S PATH]")
                                         for x in st))
    log.check(len(st) == 1 and "<root>" in st[0] and rp not in st[0] and root not in st[0],
              "starts.tsv's row holds <root>, not the root's path")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=list(CRIT))
    ap.add_argument("--cfg", required=True)
    ap.add_argument("--gpu", required=True)
    ap.add_argument("--dq", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--stage", default=None, help="svctext: the Q1 stage's in/ folder")
    ap.add_argument("--tag", default=None, help="svctext: the new root's tag")
    a = ap.parse_args()
    cfg = Q.cfg_load(a.cfg)
    Q.below_normal()
    cpu = H.CpuAccount("p2_%s" % a.mode, os.path.join(cfg["scratch"], "cpu.tsv"))
    log = Q.open_log(cfg, "p2_%s" % a.mode, SCRIPT, CRIT[a.mode], extra=[os.path.join(HERE, m) for m in (
        "q_check.py", "m_lib.py")])
    {"pace": mode_pace, "clock": mode_clock, "bits": mode_bits, "fetch": mode_fetch, "checks": mode_checks,
     "manifest": mode_manifest, "events": mode_events, "svctext": mode_svctext}[a.mode](cfg, a, log)
    rc = log.close()
    cpu.close("q_p2 %s" % a.mode)
    return rc


if __name__ == "__main__":
    sys.exit(main())
