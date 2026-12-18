"""q_check.py - cft-debris DEBRIS-Q: the live checks of the v1.0 service (DEBRIS-Q's plan section 6), run by the Windows
companion (tests/q_win.py) on each slot as it lands, and T3b's pairing rule asserted on DEBRIS-H's recorded slots.

cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-Q, 2026-12-14. The eligibility, b, the
reference, the miss and its parts, and T1 are DEBRIS-M's tests/m_check.py G check and DEBRIS-H's tests/h_check.py
(decode() and miss() imported unchanged; m_check's Box, eligible and j3_track imported for mode t3b-h); T3b is new.

THE LIVE CHECK (fixed before any data):
- ELIGIBLE, at each good slot: the slot's four files, ephemeris type 0, for each catalogue number the latest epoch; an
  object of the seed is eligible if that set's epoch e is later than the last set taken for it (at first the seed's
  set, found in the seed fetch's files by catalogue number and epoch) and no earlier than T_s. A set taken is never
  taken again; a later slot's newer set is a new check.
- b: the 600-s boundary nearest e (b = T_s + 600 floor((e_q - T_s) / 600 + 1/2), ties to the later, e_q the epoch on
  M1's TDB axis rounded to 2^-20 s), |b - e_q| <= 300 s; k = (b - T_s) / 600. The track's state at b is the base's at
  k = 0, else piece k - 1's record (its t asserted equal to b). A check waits until every running track has recorded
  boundary k; a stopped track's part is counted "stopped".
- COUNTED OUT (per track, not checked): the lane decayed at or before b ("decayed"); a lane marked in a piece before b
  and not (yet) replayed equal ("marked"); a state voided by a replay's difference in an earlier piece ("void"); a state
  not finite ("notfinite"); a set Orekit refuses ("refused").
- THE REFERENCE: SGP4 from the set at b and b + 1 s (h_check.decode: tests/f5_sgp4.js through Java 8, one JVM a batch,
  the batch's sets in seed index order, then the T3b partners); THE MISS: the GCRF distance of the track's position
  (rounded to binary64) from the reference at b, and its radial, along-track and cross-track parts (h_lib.ric).
- T1 on every check: the miss vector moves by the reference's velocity x 1 s within 1 % of |v| (h_check.miss).
- T3b on every check (replacing T3, which failed by its letter on co-planar fragments in DEBRIS-H and DEBRIS-M): the
  slot's eligible checks in ascending catalogue number; check i's PARTNER is the first check after it, cyclically, whose
  group is another of the four and whose orbit plane differs from i's by more than 5 degrees (the angle between the
  planes' normals (sin I sin W, -sin I cos W, cos I) of the two sets' INCLINATION I and RA_OF_ASC_NODE W); T3b holds if
  the track's position for i at b_i is more than 100 km from SGP4 of the partner's set at b_i. No partner: counted.
- MEASURED, no pass condition: count, median and 90th percentile (the ceil(0.9 n)-th smallest) of the miss by the
  horizon (e - the seed set's epoch) in DEBRIS-H's bins 0-6, 6-24, 24-48, 48-72, 72-168 and 168+ h, per track.
- OUTPUT: <out>/checks/slotNN.tsv, per check (seed index; per-object: the ledger only), appended as checks complete;
  <out>/checks/state.json (the last set taken per object and the waiting checks), rewritten whole.

MODE t3b-h (Q1 (f), the pairing rule asserted on DEBRIS-H's recorded slots): DEBRIS-H's first day's slots (1 to 8,
DEBRIS-M's M3 eligibility, unchanged) with J3's binary64 records (DEBRIS-J) standing in as the track, as M3 did: every
check with a partner has T3b > 100 km (asserted; the count of checks without a partner logged), and T1 holds on every
check (asserted). C-Q4 (the control): the first check's reference instants with the 1-s pair broken by 60 s (b and
b + 61 s) must fail T1; the same instants shifted together by 60 s (b + 60, b + 61) are logged (T1 compares the
reference with itself 1 s later, so a common shift of both instants cannot fail it; the miss grows by about |v| x 60 s:
MEASURED, logged).
"""
import argparse
import json
import math
import os
import sys
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h_check as HC  # noqa: E402  (DEBRIS-H's, unchanged)
import h_lib as H  # noqa: E402
import m_lib as L  # noqa: E402
import q_lib as Q  # noqa: E402

SCRIPT = os.path.abspath(__file__)
CELLS = [(0, 6), (6, 24), (24, 48), (48, 72), (72, 168), (168, None)]
PLANE_MIN_DEG = 5.0
T3B_MIN_M = 100e3


def b_of(e, ts):
    return ts + 600.0 * math.floor((e - ts) / 600.0 + 0.5)


def normal(row):
    i, w = math.radians(float(row["INCLINATION"])), math.radians(float(row["RA_OF_ASC_NODE"]))
    return (math.sin(i) * math.sin(w), -math.sin(i) * math.cos(w), math.cos(i))


def plane_angle(r1, r2):
    a, b = normal(r1), normal(r2)
    c = max(-1.0, min(1.0, sum(x * y for x, y in zip(a, b))))
    return math.degrees(math.acos(c))


def partners(items):
    """items: [(idx, cat, group, row)]; returns {idx: (partner idx, partner row) or None} by T3b's rule."""
    order = sorted(items, key=lambda x: x[1])
    n = len(order)
    out = {}
    for k, (i, c, g, r) in enumerate(order):
        out[i] = None
        for s in range(1, n):
            j, c2, g2, r2 = order[(k + s) % n]
            if g2 != g and plane_angle(r, r2) > PLANE_MIN_DEG:
                out[i] = (j, r2)
                break
    return out


def cell_of(h):
    for lo, hi in CELLS:
        if h >= lo and (hi is None or h < hi):
            return (lo, hi)
    return None


def summary(rows_by_track):
    """{track: {"n": .., "t1_bad": .., "t3b_bad": .., "cells": {label: [n, median km, 90th km]}}}"""
    out = {}
    for tn, rr in rows_by_track.items():
        d = {"n": len(rr), "t1_bad": sum(1 for v in rr if not v["t1"]),
             "t3b_bad": sum(1 for v in rr if v["t3b"] is False), "t3b_none": sum(1 for v in rr if v["t3b"] is None),
             "cells": {}}
        for cell in CELLS:
            sel = [v["miss"] for v in rr if cell_of(v["horizon_h"]) == cell]
            lab = "%s-%s h" % (cell[0], "" if cell[1] is None else cell[1])
            d["cells"][lab] = [len(sel), round(H.median(sel) / 1e3, 3) if sel else None,
                               round(H.quant(sel, 0.9) / 1e3, 3) if sel else None]
        out[tn] = d
    return out


# ------------------------------------------------------------------ the track's states, from the run folder

class RunTrack:
    """A service track's states at its boundaries, read from the run folder (as this host sees it): the base INIT at
    k = 0, piece k - 1's record (the manifest's first good row of kind run, held to its SHA-256) after."""

    def __init__(self, root, run, d, stage_dir):
        self.root, self.run, self.d = root, run, d
        self.name, self.fmt, self.n, self.esz = d["name"], d["fmt"], d["lanes"], d["esz"]
        bp = d["base"]
        if not os.path.isabs(bp):       # the stage's base read from this host's copy of the stage when it has one
            bp = os.path.join(stage_dir, bp[3:]) if (bp.startswith("in/") and stage_dir) else os.path.join(root, bp)
        self.base = L.read(bp)
        if L.sha256_bytes(self.base) != d["base_sha256"]:
            raise SystemExit("track %s: the base INIT read here is not the service's" % self.name)
        self.rows = {}
        self.cache = {}

    def refresh(self):
        p = os.path.join(self.root, self.run, "manifest.tsv")
        if not os.path.exists(p):
            return
        for ln in open(p, encoding="ascii"):
            if ln.startswith("#") or not ln.strip():
                continue
            q = ln.rstrip("\n").split("\t")
            if len(q) != 18 or q[1] != self.name or q[13] != "run":
                continue
            pc = int(q[2])
            if pc not in self.rows:
                self.rows[pc] = {"record": q[4], "sha": q[5], "marks": q[7], "marks_sha": q[8], "marked": int(q[10]),
                                 "init_sha": q[14], "runs_sha": q[15], "attempt": int(q[3])}

    def recorded(self):
        """the last boundary k recorded in a row (pieces 0 .. k - 1 all recorded)"""
        k = 0
        while k in self.rows:
            k += 1
        return k

    def record(self, p):
        if p not in self.cache:
            r = self.rows[p]
            b = L.read(os.path.join(self.root, r["record"]))
            if L.sha256_bytes(b) != r["sha"]:
                raise RuntimeError("track %s piece %d: the record does not match the manifest" % (self.name, p))
            if len(self.cache) > 24:
                self.cache.pop(min(self.cache))
            self.cache[p] = b
        return self.cache[p]

    def words(self, k, l):
        w = L.NST * self.esz
        if k == 0:
            nscr = len(self.base) // (self.n * self.esz)
            o = l * nscr * self.esz
            return [self.base[o + i * self.esz:o + (i + 1) * self.esz] for i in range(L.NST)]
        rec = self.record(k - 1)
        _r, _s, so, _lo = L.records(rec, self.n, self.esz)[0]
        return [rec[so + l * w + i * self.esz:so + l * w + (i + 1) * self.esz] for i in range(L.NST)]

    def state(self, k, l):
        ws = self.words(k, l)
        t = L.dec_int(ws[0], self.fmt)
        v = [L.to_f64(x, self.fmt) for x in ws[1:]]
        return t, v[:3], v[3:]


# ------------------------------------------------------------------ the live checker

class Checker:
    """The companion's live checks: slots are added as they land; checks run when the tracks have recorded b."""

    def __init__(self, c, tracks, ts, seed_meta, seed_files, out, log):
        self.c, self.tracks, self.ts, self.out, self.log = c, tracks, float(ts), out, log
        self.meta = seed_meta
        self.dir = os.path.join(out, "checks")
        self.work = os.path.join(out, "checks", "work")
        os.makedirs(self.work, exist_ok=True)
        self.jars = sorted(os.path.join(c["boxin"], "jars", j) for j in os.listdir(os.path.join(c["boxin"], "jars"))
                           if j.endswith(".jar"))
        self.state_path = os.path.join(self.dir, "state.json")
        if os.path.exists(self.state_path):
            st = json.load(open(self.state_path, "rb"))
            self.last = {int(k): Fraction(v) for k, v in st["last"].items()}
            self.pending = st["pending"]
            self.slots = st["slots"]
            self.done = {tn: v for tn, v in st["done"].items()}
            self.batches = st.get("batches", 0)
        else:
            self.last = {}
            byc = {}
            for g, p in seed_files.items():
                for r in H.read_gp(p, g):
                    byc.setdefault(int(r["NORAD_CAT_ID"]), []).append(r)
            for i, d in seed_meta.items():
                cand = [r for r in byc.get(int(d["cat"]), []) if r["EPOCH"] == d["epoch"] and r["EPHEMERIS_TYPE"] == "0"]
                if cand:
                    self.last[i] = H.epoch_tdb(cand[0])
            self.pending, self.slots, self.batches = [], [], 0
            self.done = {t.name: [] for t in tracks}
            self.save()
        self.decayed = {}          # track -> {lane: first boundary k below}
        self.marked = {}           # track -> {lane: first piece marked, not replayed equal}
        self.void_from = {}        # track -> first piece voided by a replay's difference

    def save(self):
        st = {"last": {str(k): str(v) for k, v in self.last.items()}, "pending": self.pending, "slots": self.slots,
              "done": self.done, "batches": self.batches}
        tmp = self.state_path + ".tmp"
        with open(tmp, "w", encoding="ascii", newline="\n") as f:
            json.dump(st, f)
        os.replace(tmp, self.state_path)

    def add_slot(self, j, sdir):
        """the slot's eligible sets, queued (with T3b's partners fixed over the slot's eligible list)"""
        new = {}
        for g in H.GROUPS:
            p = os.path.join(sdir, "gp-%s.csv" % g)
            if os.path.exists(p):
                for r in H.read_gp(p, g):
                    if r["EPHEMERIS_TYPE"] != "0":
                        continue
                    c = int(r["NORAD_CAT_ID"])
                    if c in new and H.epoch_tdb(new[c][1]) >= H.epoch_tdb(r):
                        continue
                    new[c] = (g, r)
        el = []
        for i in sorted(self.meta):
            x = new.get(int(self.meta[i]["cat"]))
            if x is None or i not in self.last:
                continue
            ex = H.epoch_tdb(x[1])
            e = float(ex)
            if not ex > self.last[i] or ex < self.ts:
                continue
            el.append((i, int(self.meta[i]["cat"]), x[0], x[1], ex))
        pmap = partners([(i, c, g, r) for i, c, g, r, e in el])
        for i, c, g, r, ex in el:
            e = float(ex)
            eq = H.quantize(ex)
            b = b_of(eq, self.ts)
            pr = pmap[i]
            self.pending.append({"slot": j, "idx": i, "cat": c, "group": g, "row": r, "e": e, "e_q": float(eq), "b": b,
                                 "k": int(round((b - self.ts) / 600.0)),
                                 "horizon_h": (e - float(H.epoch_tdb({"EPOCH": self.meta[i]["epoch"]}))) / 3600.0,
                                 "seed_epoch": self.meta[i]["epoch"], "partner": pr[0] if pr else None,
                                 "prow": pr[1] if pr else None})
            self.last[i] = ex
        self.slots.append({"slot": j, "eligible": len(el)})
        self.save()
        self.log.w("CHECKS slot %d: %d eligible sets queued (T3b partners for %d)" % (j, len(el),
                                                                                    sum(1 for x in pmap.values() if x)))
        return len(el)

    def ready(self, states):
        """the waiting checks every running track has recorded (states: {track: (recorded k, running)})"""
        out = []
        for p in self.pending:
            if all((not v[1]) or v[0] >= p["k"] for v in states.values()):
                out.append(p)
        return out

    def run(self, states, plant=None):
        """Check what is ready. states: {track name: (recorded boundary, running, state)}. Returns the checks done."""
        todo = self.ready(states)
        if not todo:
            return 0
        self.batches += 1
        todo.sort(key=lambda p: (p["slot"], p["idx"]))
        items = [("N%d_%d" % (p["slot"], p["idx"]), p["row"], [p["b"], p["b"] + 1.0]) for p in todo]
        items += [("P%d_%d" % (p["slot"], p["idx"]), p["prow"], [p["b"]]) for p in todo if p["prow"] is not None]
        tag = "b%04d" % self.batches
        pv = HC.decode(self.c["java"], self.jars, os.path.join(self.c["boxin"], "orekit"),
                       os.path.join(self.c["boxin"], "tests", "f5_sgp4.js"), items, self.work, tag, self.log)
        for p in todo:
            key = "%d_%d" % (p["slot"], p["idx"])
            d, dp = pv.get("N" + key), pv.get("P" + key)
            row = {"slot": p["slot"], "idx": p["idx"], "cat": p["cat"], "group": p["group"], "seed_epoch": p["seed_epoch"],
                   "new_epoch": p["row"]["EPOCH"], "e_q": p["e_q"], "b": p["b"], "k": p["k"], "horizon_h": p["horizon_h"],
                   "partner": p["partner"], "tracks": {}}
            for t in self.tracks:
                l = p["idx"]
                k = p["k"]
                run = states[t.name][1]
                if not run and states[t.name][0] < k:
                    st = {"status": "beyond" if states[t.name][2] == "done" else "stopped"}
                elif l in self.decayed.get(t.name, {}) and self.decayed[t.name][l] <= k:
                    st = {"status": "decayed"}
                elif l in self.marked.get(t.name, {}) and self.marked[t.name][l] < k:
                    st = {"status": "marked"}
                elif t.name in self.void_from and self.void_from[t.name] < k:
                    st = {"status": "void"}
                elif d is None:
                    st = {"status": "refused"}
                else:
                    tq, pos, vel = t.state(k, l)
                    if tq is None or tq[0] != tq[1] * p["b"]:
                        raise RuntimeError("track %s lane %d: t at boundary %d is not b" % (t.name, l, k))
                    if plant and plant[0] == (t.name, p["slot"], p["idx"]):
                        pos = [pos[0] + plant[1], pos[1], pos[2]]
                    if not all(math.isfinite(x) for x in pos + vel):
                        st = {"status": "notfinite"}
                    else:
                        dist, ricv, t1err, vn = HC.miss(pos, d[0], d[1])
                        t3 = None
                        if dp is not None:
                            t3 = H.dist(pos, dp[0][:3])
                        st = {"status": "checked", "miss": dist, "ric": ricv, "t1err": t1err, "vn": vn,
                              "t1": t1err <= 0.01 * vn, "t3b_m": t3, "t3b": (t3 > T3B_MIN_M) if t3 is not None else None}
                        self.done[t.name].append({"miss": dist, "horizon_h": p["horizon_h"], "t1": st["t1"],
                                                  "t3b": st["t3b"]})
                row["tracks"][t.name] = st
            self.write_row(row)
        keys = {(p["slot"], p["idx"]) for p in todo}
        self.pending = [p for p in self.pending if (p["slot"], p["idx"]) not in keys]
        self.save()
        return len(todo)

    def write_row(self, r):
        p = os.path.join(self.dir, "slot%02d.tsv" % r["slot"])
        names = [t.name for t in self.tracks]
        if not os.path.exists(p):
            head = ["slot", "idx", "cat", "group", "seed_epoch", "new_epoch", "e_q", "b", "k", "horizon_h", "partner"]
            for n in names:
                head += ["%s_%s" % (n, x) for x in ("status", "miss_m", "R_m", "A_m", "C_m", "t1err_m", "v_ms", "t1",
                                                    "t3b_m", "t3b")]
            Q.append(p, "# q_check slot %d: per check (seed index; per-object: the ledger only)" % r["slot"])
            Q.append(p, "\t".join(head))
        q = [str(r["slot"]), str(r["idx"]), str(r["cat"]), r["group"], r["seed_epoch"], r["new_epoch"],
             float.hex(r["e_q"]), float.hex(r["b"]), str(r["k"]), "%.4f" % r["horizon_h"],
             "" if r["partner"] is None else str(r["partner"])]
        for n in names:
            s = r["tracks"][n]
            if s["status"] == "checked":
                q += ["checked", "%.3f" % s["miss"]] + ["%.3f" % x for x in s["ric"]] + [
                    "%.6f" % s["t1err"], "%.3f" % s["vn"], "pass" if s["t1"] else "FAIL",
                    "" if s["t3b_m"] is None else "%.1f" % s["t3b_m"],
                    "none" if s["t3b"] is None else ("pass" if s["t3b"] else "FAIL")]
            else:
                q += [s["status"]] + [""] * 9
        Q.append(p, "\t".join(q))

    def summary(self):
        d = summary(self.done)
        d["_slots"] = len(self.slots)
        d["_waiting"] = len(self.pending)
        return d


# ------------------------------------------------------------------ mode t3b-h: T3b on DEBRIS-H's recorded slots

def mode_t3b_h(cfg, a):
    import m_check as MC
    log = Q.open_log(cfg, "q_t3b_h", SCRIPT, __doc__.split("THE LIVE CHECK", 1)[1],
                     extra=[os.path.join(HERE, m) for m in ("h_check.py", "m_check.py", "m_lib.py")])
    out = os.path.join(cfg["dq"], "q1", "t3b-h-%s" % a.tag)
    if os.path.exists(out):
        raise SystemExit("the output folder exists: a new tag each time")
    work = os.path.join(out, "work")
    os.makedirs(work)
    root = os.path.join(cfg["ledger"], "debris-h", "box", "r2")
    box = MC.Box(root, "svc", cfg["downloads"], os.path.join(cfg["boxin"], "orekit", "tai-utc.dat"))
    slots = [j for j in box.slots if j <= 8]
    T = MC.j3_track({"ledger": cfg["ledger"]}, "fp64")
    elig = MC.eligible(box, slots)
    jars = sorted(os.path.join(cfg["boxin"], "jars", j) for j in os.listdir(os.path.join(cfg["boxin"], "jars"))
                  if j.endswith(".jar"))
    nchk = nbad1 = nbad3 = nnone = 0
    angles_min = []
    first = None
    rows = []
    for j in slots:
        el = []
        for i, r, e in elig.get(j, []):
            if i not in T.lane:
                continue
            c = int(box.meta[i]["cat"])
            g = box.meta[i]["group"]
            el.append((i, c, g, r, e))
        if not el:
            log.w("slot %d: 0 eligible checks among J3's lanes" % j)
            continue
        pm = partners([(i, c, g, r) for i, c, g, r, e in el])
        plan = []
        for i, c, g, r, e in el:
            b = b_of(e, T.ts)
            k = int(round((b - T.ts) / 600.0))
            if k > T.kmax():
                continue
            tq, pos, vel = T.state(k, T.lane[i])
            plan.append((i, c, g, r, e, b, k, pos))
        items = [("N%d" % i, r, [b, b + 1.0]) for i, c, g, r, e, b, k, pos in plan]
        items += [("P%d" % i, pm[i][1], [b]) for i, c, g, r, e, b, k, pos in plan if pm[i]]
        pv = HC.decode(cfg["java"], jars, os.path.join(cfg["boxin"], "orekit"), os.path.join(cfg["boxin"], "tests",
                                                                                              "f5_sgp4.js"),
                       items, work, "t3bh_s%02d" % j, log)
        sb = s3 = sn = 0
        for i, c, g, r, e, b, k, pos in plan:
            d = pv.get("N%d" % i)
            if d is None:
                continue
            dist, ricv, t1err, vn = HC.miss(pos, d[0], d[1])
            nchk += 1
            if not t1err <= 0.01 * vn:
                nbad1 += 1
                sb += 1
            if first is None:
                first = (j, i, r, b, pos, dist)
            if pm[i] is None:
                nnone += 1
                sn += 1
                continue
            angles_min.append(plane_angle(r, pm[i][1]))
            dpv = pv.get("P%d" % i)
            t3 = H.dist(pos, dpv[0][:3]) if dpv else None
            if t3 is None or not t3 > T3B_MIN_M:
                nbad3 += 1
                s3 += 1
            rows.append((j, i, pm[i][0] if pm[i] else -1, dist, t3))
        log.w("slot %d: %d checks; T1 outside 1%%: %d; no T3b partner: %d; T3b within 100 km: %d" % (
            j, len(plan), sb, sn, s3))
    log.check(nchk > 0 and nbad1 == 0, "T1 on DEBRIS-H's first-day slots with J3's binary64 track: %d checks, %d outside "
              "1%%" % (nchk, nbad1))
    log.check(nchk > 0 and nbad3 == 0, "T3b's pairing on the same checks: %d with a partner, every one more than 100 km "
              "from its partner's SGP4 at b (failures %d); without a partner %d; the least plane angle of a pair %.2f deg"
              % (nchk - nnone, nbad3, nnone, min(angles_min) if angles_min else float("nan")))
    log.check(min(angles_min) > PLANE_MIN_DEG if angles_min else False, "every pair's planes differ by more than 5 deg")
    # C-Q4
    j, i, r, b, pos, dist0 = first
    items = [("BROKEN", r, [b, b + 61.0]), ("SHIFT", r, [b + 60.0, b + 61.0]), ("RIGHT", r, [b, b + 1.0])]
    pv = HC.decode(cfg["java"], jars, os.path.join(cfg["boxin"], "orekit"), os.path.join(cfg["boxin"], "tests",
                                                                                          "f5_sgp4.js"),
                   items, work, "cq4", log)
    _d1, _r1, t1b, vnb = HC.miss(pos, pv["BROKEN"][0], pv["BROKEN"][1])
    d2, _r2, t1s, vns = HC.miss(pos, pv["SHIFT"][0], pv["SHIFT"][1])
    d3, _r3, t1r, vnr = HC.miss(pos, pv["RIGHT"][0], pv["RIGHT"][1])
    log.check(not t1b <= 0.01 * vnb, "C-Q4 (control) the first check's instants b and b + 61 s (the 1-s pair broken by "
              "60 s): T1 error %.1f m against 1%% of |v| %.1f m/s: T1 FAILS, as it must" % (t1b, 0.01 * vnb))
    log.w("C-Q4 the instants shifted together (b + 60, b + 61 s): T1 error %.6f m (%s), the miss %.1f km against %.1f km "
          "at b (MEASURED; T1 cannot see a common shift: the reference is compared with itself)" % (
              t1s, "passes" if t1s <= 0.01 * vns else "fails", d2 / 1e3, d3 / 1e3))
    log.check(t1r <= 0.01 * vnr, "C-Q4 the same check at b and b + 1 s passes T1 (%.6f m)" % t1r)
    with open(os.path.join(out, "t3b_h.tsv"), "x", encoding="ascii", newline="\n") as f:
        f.write("# q_check t3b-h: per check (seed index; per-object: the ledger only)\nslot\tidx\tpartner\tmiss_m\tt3b_m\n")
        for j, i, pp, dist, t3 in rows:
            f.write("%d\t%d\t%d\t%.3f\t%s\n" % (j, i, pp, dist, "" if t3 is None else "%.1f" % t3))
    log.w("per-check table <ledger>/debris-q/q1/t3b-h-%s/t3b_h.tsv sha256 %s" % (a.tag, H.sha256(os.path.join(out,
                                                                                                           "t3b_h.tsv"))))
    return log.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["t3b-h"])
    ap.add_argument("--cfg", required=True)
    ap.add_argument("--tag", default="r1")
    a = ap.parse_args()
    cfg = Q.cfg_load(a.cfg)
    H.load_leaps(os.path.join(cfg["boxin"], "orekit", "tai-utc.dat"))
    return mode_t3b_h(cfg, a)


if __name__ == "__main__":
    sys.exit(main())
