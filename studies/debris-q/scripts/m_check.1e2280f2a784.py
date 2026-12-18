"""m_check.py - cft-debris DEBRIS-M: the G check, after the run, on the desktop: each G track's state at the piece boundary b
nearest each eligible new element set's epoch e, against SGP4 from that set at b; and gate M3 on DEBRIS-H's first day.

cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-M, 2026-11-24. The eligibility, the
reference, the miss and its parts, and T1 are DEBRIS-H's tests/h_check.py's (its decode() and miss() imported; h_lib's
readers, time scales and ric()), which follow DEBRIS-F's F6 (cft-debris's own, MIT).

usage: python -I -B tests/m_check.py m3 --cfg CFG.json [--tag T]
       python -I -B tests/m_check.py check --cfg CFG.json --box <the box's run root copy> --svc svc --gstage <card stage in/>
                --gbase <base folder> --grun <the G service's run copy> --tag T          (phase 2)
CFG.json: repo, scratch, ledger, downloads, java (the desktop's Java 8), boxin (a staged in/ of tests/h_stage.py: its
jars/, orekit/ and tests/f5_sgp4.js are the decoder's).

THE G CHECK (DEBRIS-M's plan, "The checks"; fixed before the data):
- ELIGIBLE sets are found as tests/h_check.py finds them, slot by slot for every slot the box checked (a check table
  checks/slotNN.tsv exists): the slot's four files, ephemeris type 0, for each catalogue number the latest epoch; an
  object's set is eligible if its epoch e is later than the last set checked for it (at first the seed's, then each
  earlier slot's checked rows) and no earlier than T_s. Objects not among the G track's lanes (left out by the screen, or
  by J3's rule for 1595) are counted and not checked; sets the box listed or found decayed are counted and not checked.
- b: the 600-s boundary of the G track nearest e (b = T_s + 600 round((e - T_s) / 600), ties to the later), |b - e| <=
  300 s; b beyond the track's last record is counted and not checked. The G state at b is the record ending at b (the
  base INIT's state at b = T_s); its t must equal b exactly. A lane marked in any piece up to b and not replayed equal
  (phase 2's replay list), or a state not finite, is left out and counted.
- THE REFERENCE: SGP4 from the new set at b and at b + 1 s (h_check.decode, tests/f5_sgp4.js, one JVM a slot, the
  slot's sets in seed index order); THE MISS: the GCRF distance of the G position (its binary64 rounding) from the
  reference, and its radial, along-track and cross-track parts (h_lib.ric in the reference's frame); T1 asserted for
  every check: the miss vector moves by the reference's velocity x 1 s within 1% of |v|.
- MEASURED, no pass condition: count, median and 90th percentile (the ceil(0.9 n)-th smallest) of the miss by the
  set's horizon e - e0 (under 6 h, 6 to 24 h, 1 to 2 d, 2 to 3 d, 3 to 7 d, 7 d and over), beside the box's A256, A64
  and (B) for the same checks (read from its tables, at e).
GATE M3 (on DEBRIS-H's first day, 2026-11-18 22:50 to 2026-11-19 22:50 TDB, slots 1 to 8; J3's records standing in
as a G track at binary64 and binary256: 2,687 lanes, DEBRIS-H's seed less index 1595):
 (a) for 20 checks drawn by random.Random(20261128) from the first day's, m_check's reference at b equals, bit for bit,
     h_check.decode called on a batch built here independently (the same sets in the same order at the same b and b +
     1 s, so the same JVM history); the input files' SHA-256 are compared too. One decoder serves both: (a) tests the
     wiring (the set, the instant, the parse) only;
 (b) the sets found eligible equal, slot by slot, the box's check tables' rows (checked, listed and decayed) less seed
     index 1595;
 C-M4 (control): x + 1,000 m planted in one G state (the first check of the first slot with checks, binary64): that
     check's miss vector moves by exactly (1,000, 0, 0) m (within 1e-6 m in each part) and no other check's miss
     changes.
"""
import argparse
import json
import math
import os
import random
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h_lib as H  # noqa: E402
import h_check as HC  # noqa: E402
import i_lib  # noqa: E402
import m_lib as L  # noqa: E402

SCRIPT = os.path.abspath(__file__)
MODULES = [os.path.join(HERE, m) for m in ("m_lib.py", "h_lib.py", "h_check.py", "i_lib.py")]
CELLS = [(0, 6), (6, 24), (24, 48), (48, 72), (72, 168), (168, None)]
DRAW_SEED = 20261128


class Redacted:
    """A log whose lines have the desktop's roots written as tokens (h_lib.run logs the decoder's full command line)."""

    def __init__(self, log, cfg):
        self.log = log
        self.pairs = []
        for k, tok in sorted((("ledger", "<ledger>"), ("repo", "<repo>"), ("scratch", "<scratch>"), ("downloads", "<downloads>")),
                             key=lambda x: -len(cfg[x[0]])):
            for form in (cfg[k], cfg[k].replace("\\", "/"), cfg[k].replace("/", "\\")):
                self.pairs.append((form, tok))

    def red(self, s):
        for a, b in self.pairs:
            s = s.replace(a, b)
        return s

    def w(self, s=""):
        return self.log.w(self.red(s))

    def check(self, ok, s):
        return self.log.check(ok, self.red(s))

    def close(self):
        return self.log.close()


def cfg_load(path):
    c = json.load(open(path, "rb"))
    for k in ("repo", "scratch", "ledger", "downloads", "java", "boxin"):
        if k not in c:
            raise SystemExit("cfg: %s missing" % k)
    c["logs"] = c.get("logs") or os.path.join(c["repo"], "studies", "debris-m", "logs")
    c["kept"] = c.get("kept") or os.path.join(c["repo"], "studies", "debris-m", "scripts")
    c["dm"] = c.get("dm") or os.path.join(c["ledger"], "debris-m")
    for k in ("logs", "kept"):
        os.makedirs(c[k], exist_ok=True)
    return c


# ------------------------------------------------------------------ the box's side

class Box:
    """A box run's copy: its service.json, seed_meta, S_H0 (or S_M0) files, slot files and check tables."""

    def __init__(self, root, svc, sh0_dir, leaps):
        self.root, self.svc = root, os.path.join(root, svc)
        self.cfg = json.load(open(os.path.join(self.svc, "service.json"), encoding="ascii"))
        H.load_leaps(leaps)
        self.ts = self.cfg["ts"]
        self.meta = HC.read_meta(os.path.join(root, self.cfg["seed_meta"]))
        self.sh0 = {}
        for g in H.GROUPS:
            for p in (os.path.join(sh0_dir, "gp-%s-SH0.csv" % g), os.path.join(sh0_dir, "gp-%s-SH0" % g, "gp-%s-SH0.csv" % g),
                      os.path.join(sh0_dir, "gp-%s-SM0.csv" % g), os.path.join(sh0_dir, "gp-%s-SM0" % g, "gp-%s-SM0.csv" % g)):
                if os.path.exists(p):
                    for r in H.read_gp(p, g):
                        self.sh0.setdefault(int(r["NORAD_CAT_ID"]), []).append(r)
                    break
        self.seedrow = {}
        for i, d in self.meta.items():
            cand = [r for r in self.sh0.get(int(d["cat"]), []) if r["EPOCH"] == d["epoch"] and r["EPHEMERIS_TYPE"] == "0"]
            if cand:
                self.seedrow[i] = cand[0]
        cdir = os.path.join(self.svc, "checks")
        self.slots = sorted(int(f[4:6]) for f in os.listdir(cdir) if f.startswith("slot") and f.endswith(".tsv"))

    def table(self, j):
        rows, head = {}, None
        for ln in open(os.path.join(self.svc, "checks", "slot%02d.tsv" % j), encoding="ascii"):
            if ln.startswith("#"):
                continue
            q = ln.rstrip("\n").split("\t")
            if head is None:
                head = q
                continue
            d = dict(zip(head, q))
            rows[int(d["idx"])] = d
        return rows

    def new_sets(self, j):
        new = {}
        for g in H.GROUPS:
            p = os.path.join(self.svc, "fetch", "slot%02d" % j, "gp-%s.csv" % g)
            if os.path.exists(p):
                for r in H.read_gp(p, g):
                    if r["EPHEMERIS_TYPE"] != "0":
                        continue
                    c = int(r["NORAD_CAT_ID"])
                    if c in new and H.epoch_tdb(new[c]) >= H.epoch_tdb(r):
                        continue
                    new[c] = r
        return new


def eligible(box, slots):
    """h_check's eligibility, slot by slot: {j: [(idx, row, e_q)]}, with `last` updated by the box's checked rows of
    each earlier slot (as h_check reads them)."""
    last = {i: H.epoch_tdb(box.seedrow[i]) for i in box.seedrow}
    out = {}
    for j in box.slots:
        tab = box.table(j)
        if j in slots:
            new = box.new_sets(j)
            el = []
            for i in sorted(box.meta):
                r = new.get(int(box.meta[i]["cat"]))
                if r is None or i not in last:
                    continue
                e = H.epoch_tdb(r)
                if not e > last[i] or e < box.ts:
                    continue
                el.append((i, r, H.quantize(e)))
            out[j] = el
        for i, d in tab.items():
            if d.get("status") == "checked":
                last[i] = max(last[i], H.epoch_tdb({"EPOCH": d["new_epoch"]}))
    return out


# ------------------------------------------------------------------ the G side

class GTrack:
    """A G track's states at its 600-s boundaries: records[k - 1] ends at T_s + 600 k; the base at T_s."""

    def __init__(self, name, fmt, ts, lanes_idx, base, recs, marked=None):
        self.name, self.fmt, self.ts = name, fmt, ts
        self.esz = L.ESZ[fmt]
        self.lane = {idx: l for l, idx in enumerate(lanes_idx)}
        self.n = len(lanes_idx)
        self.base = base
        self.recs = recs          # [record bytes] in boundary order
        self.marked = marked or {}  # lane -> first piece marked (not replayed equal)
        self.nscr = len(base) // (self.n * self.esz)

    def kmax(self):
        return len(self.recs)

    def state(self, k, l, plant_dx=0.0):
        """(t as an exact value, [x, y, z] and [vx, vy, vz] rounded to binary64) of lane l at boundary k."""
        w = L.NST * self.esz
        if k == 0:
            o = l * self.nscr * self.esz
            words = [self.base[o + i * self.esz:o + (i + 1) * self.esz] for i in range(L.NST)]
        else:
            rec = self.recs[k - 1]
            _r, _s, so, _lo = L.records(rec, self.n, self.esz)[0]
            words = [rec[so + l * w + i * self.esz:so + l * w + (i + 1) * self.esz] for i in range(L.NST)]
        t = L.dec_int(words[0], self.fmt)
        v = [L.to_f64(x, self.fmt) for x in words[1:]]
        if plant_dx:
            v[0] = v[0] + plant_dx
        return t, v[:3], v[3:]


def j3_track(cfg, fmt):
    """J3's records (DEBRIS-J, the ledger's copy) as a G track: 144 boundaries of 2,687 lanes (DEBRIS-H's seed less
    1595), the base from DEBRIS-J's staged base."""
    order = [i for i in range(2688) if i != 1595]
    seg = L.read(os.path.join(cfg["ledger"], "debris-j", "gpu", "r1", "out", "j3.001", "j3-%s.seg.bin" % fmt))
    esz = L.ESZ[fmt]
    rs = L.rec_size(len(order), esz)
    recs = [seg[k * rs:(k + 1) * rs] for k in range(len(seg) // rs)]
    jst = os.path.join(cfg["ledger"], "debris-j", "gpu-stage", "r1", "in")
    jplan = json.load(open(os.path.join(jst, "plan.json"), "rb"))
    full = L.read(os.path.join(jst, jplan["base"][fmt]["path"]))
    lane = jplan["base"][fmt]["lane_bytes"]
    base = b"".join(full[i * lane:(i + 1) * lane] for i in order)
    return GTrack("J3-%s" % fmt, fmt, float(L.T_S_H), order, base, recs)


def svc_track(groot, run, gbase, name, replayed_equal=()):
    """A G service's track from a copy of its root (tests/m_gpu.sh back's): each piece's record by the run's manifest
    (paths relative to the root; each record held to its hash), the lanes from the base folder's lanes.json; marks from
    the manifest, less the replayed-equal (piece, lane) pairs."""
    cfg = json.load(open(os.path.join(groot, run, "service.json"), encoding="ascii"))
    t = [x for x in cfg["tracks"] if x["name"] == name][0]
    info = json.load(open(os.path.join(gbase, "lanes.json"), encoding="ascii"))
    base = L.read(os.path.join(gbase, info["formats"][t["fmt"]]["init"]))
    if L.sha256_bytes(base) != t["base_sha256"]:
        raise SystemExit("%s: the base folder's INIT is not the service's" % name)
    recs, marked = {}, {}
    for ln in open(os.path.join(groot, run, "manifest.tsv"), encoding="ascii"):
        if ln.startswith("#") or not ln.strip():
            continue
        q = ln.rstrip("\n").split("\t")
        if q[1] != name or q[13] != "run" or int(q[2]) in recs:
            continue
        b = L.read(os.path.join(groot, q[4]))
        if L.sha256_bytes(b) != q[5]:
            raise SystemExit("%s piece %s: the record does not match the manifest" % (name, q[2]))
        recs[int(q[2])] = b
        if int(q[10]):
            mk = L.read(os.path.join(groot, q[7]))
            for (_r, s, l, _pre, _post) in L.marks_list(mk, t["nscr"], t["esz"]):
                if (int(q[2]), l) not in replayed_equal:
                    marked.setdefault(l, int(q[2]))
    k = 0
    seq = []
    while k in recs:
        seq.append(recs[k])
        k += 1
    return GTrack(name, t["fmt"], float(cfg["t_s"]), info["seed_idx"], base, seq, marked)


# ------------------------------------------------------------------ the check

def b_of(e, ts):
    return ts + 600.0 * math.floor((e - ts) / 600.0 + 0.5)


def g_check(box, slots, tracks, java, boxin, work, log, plant=None, pre=""):
    """Every eligible set of the given slots, for every G track: {track: {(j, idx): result}}, the counts, and the decode
    inputs' SHA-256 by (track, slot). `pre` prefixes the decoder's work files (a control's run writes its own)."""
    elig = eligible(box, slots)
    jars = sorted(os.path.join(boxin, "jars", j) for j in os.listdir(os.path.join(boxin, "jars")) if j.endswith(".jar"))
    res, counts, pins = {}, {}, {}
    for T in tracks:
        res[T.name] = {}
        c = counts[T.name] = {"eligible": 0, "not_a_lane": 0, "box_not_checked": 0, "beyond": 0, "marked": 0,
                              "not_finite": 0, "checked": 0, "t1_bad": 0, "orekit_refused": 0}
        for j in slots:
            tab = box.table(j)
            plan = []
            for i, r, e in elig.get(j, []):
                c["eligible"] += 1
                if i not in T.lane:
                    c["not_a_lane"] += 1
                    continue
                if tab.get(i, {}).get("status") != "checked":
                    c["box_not_checked"] += 1
                    continue
                b = b_of(e, T.ts)
                k = int(round((b - T.ts) / 600.0))
                if k > T.kmax() or abs(b - e) > 300.0:
                    c["beyond"] += 1
                    continue
                l = T.lane[i]
                if l in T.marked and T.marked[l] < k:
                    c["marked"] += 1
                    continue
                dx = plant[1] if plant and plant[0] == (T.name, j, i) else 0.0
                tq, pos, vel = T.state(k, l, dx)
                if tq is None or tq[0] / tq[1] != b:
                    raise SystemExit("%s: lane %d's t at boundary %d is not b = %r" % (T.name, l, k, b))
                if not all(math.isfinite(x) for x in pos + vel):
                    c["not_finite"] += 1
                    continue
                plan.append((i, r, e, b, k, pos))
            if not plan:
                continue
            items = [("N%d" % i, r, [b, b + 1.0]) for i, r, e, b, k, pos in plan]
            tag = "%s%s_s%02d" % (pre, T.name, j)
            pv = HC.decode(java, jars, os.path.join(boxin, "orekit"), os.path.join(boxin, "tests", "f5_sgp4.js"), items, work,
                           tag, log)
            pins[(T.name, j)] = L.sha256_file(os.path.join(work, "%s_pv_in.txt" % tag))
            for i, r, e, b, k, pos in plan:
                d = pv.get("N%d" % i)
                if d is None:
                    c["orekit_refused"] += 1
                    continue
                ref, ref1 = d[0], d[1]
                dist, ricv, t1err, vn = HC.miss(pos, ref, ref1)
                if not t1err <= 0.01 * vn:
                    c["t1_bad"] += 1
                c["checked"] += 1
                bt = tab[i]
                res[T.name][(j, i)] = {"e": e, "b": b, "k": k, "miss": dist, "ric": ricv, "ref": ref, "pos": pos,
                                       "dvec": [p_ - q_ for p_, q_ in zip(pos, ref)], "horizon_h": float(bt["horizon_h"]),
                                       "box": {m: float(bt["%s_m" % m]) if bt.get("%s_m" % m) else None
                                               for m in ("A256", "A64", "A64f", "B")}}
    return res, counts, pins, elig


def cell_of(h):
    for lo, hi in CELLS:
        if h >= lo and (hi is None or h < hi):
            return (lo, hi)
    return None


def report(log, res, title):
    for tname, rr in res.items():
        for cell in CELLS + [None]:
            sel = [v for v in rr.values() if cell is None or cell_of(v["horizon_h"]) == cell]
            lab = "all" if cell is None else "%s to %s h" % (cell[0], "inf" if cell[1] is None else cell[1])
            if not sel:
                log.w("MEASURED %s %s %s: n 0" % (title, tname, lab))
                continue
            line = "MEASURED %s %s %s: n %d; G median %.3f km, 90th %.3f km" % (
                title, tname, lab, len(sel), H.median([v["miss"] for v in sel]) / 1e3, H.quant([v["miss"] for v in sel], 0.9) / 1e3)
            for m in ("A256", "A64", "B"):
                xs = [v["box"][m] for v in sel if v["box"][m] is not None]
                if xs:
                    line += "; %s median %.3f, 90th %.3f" % (m, H.median(xs) / 1e3, H.quant(xs, 0.9) / 1e3)
            log.w(line)


# ------------------------------------------------------------------ M3

def mode_m3(cfg, a):
    log = Redacted(i_lib.Log(cfg["logs"], "m3", SCRIPT, [__doc__.split("THE G CHECK", 1)[1]], keep_dir=cfg["kept"],
                             modules=MODULES), cfg)
    cpu = i_lib.Cpu("m3", os.path.join(cfg["scratch"], "cpu.tsv"))
    out = os.path.join(cfg["dm"], "desktop", "m3-%s" % a.tag)
    if os.path.exists(out):
        raise SystemExit("the M3 folder exists: a new tag each time")
    work = os.path.join(out, "work")
    os.makedirs(work)
    root = os.path.join(cfg["ledger"], "debris-h", "box", "r2")
    box = Box(root, "svc", cfg["downloads"], os.path.join(cfg["boxin"], "orekit", "tai-utc.dat"))
    day_end = box.ts + 86400.0
    slot_due = lambda j: box.cfg["sh0_unix"] + 3 * 3600.0 * j  # noqa: E731
    t_end_unix = H.tdb_to_unix(day_end)
    slots = [j for j in box.slots if slot_due(j) <= t_end_unix]
    log.w("the box: DEBRIS-H's r2 (service.json sha256 %s); T_s %r; slots with check tables %s; the first day's: %s" % (
        H.sha256(os.path.join(box.svc, "service.json")), box.ts, box.slots, slots))
    log.w("seed objects %d; their sets found in S_H0: %d" % (len(box.meta), len(box.seedrow)))
    tracks = [j3_track(cfg, "fp64"), j3_track(cfg, "fp256")]
    for T in tracks:
        log.w("G track %s: %d lanes, %d boundaries after T_s (J3's records, %s)" % (T.name, T.n, T.kmax(), T.fmt))
    res, counts, pins, elig = g_check(box, slots, tracks, cfg["java"], cfg["boxin"], work, log)
    for tn, c in counts.items():
        log.w("counts %s: %s" % (tn, c))
    # (b)
    bad_b = []
    for j in slots:
        mine = {i for i, r, e in elig.get(j, [])}
        tab = box.table(j)
        theirs = {i for i, d in tab.items() if d.get("status") in ("checked", "listed", "decayed")}
        if mine - {1595} != theirs - {1595}:
            bad_b.append((j, sorted(mine ^ theirs)[:8]))
        log.w("slot %d: eligible found %d (less 1595: %d); the box's table rows checked, listed or decayed %d (less 1595: "
              "%d)" % (j, len(mine), len(mine - {1595}), len(theirs), len(theirs - {1595})))
    log.check(not bad_b, "M3(b) the sets found eligible equal the box's tables, slot by slot, less seed index 1595 (%s)" % (
        "equal" if not bad_b else bad_b))
    for tn, c in counts.items():
        log.check(c["t1_bad"] == 0 and c["checked"] > 0, "T1 %s: %d checks, the miss vector moved by v x 1 s within 1%% in "
                  "all but %d" % (tn, c["checked"], c["t1_bad"]))
    # (a)
    allk = sorted((j, i) for (j, i) in res["J3-fp64"])
    draw = sorted(random.Random(DRAW_SEED).sample(allk, 20))
    log.w("M3(a) draw: random.Random(%d).sample of %d first-day checks (J3-fp64): (slot, seed index) %s" % (
        DRAW_SEED, len(allk), draw))
    jars = sorted(os.path.join(cfg["boxin"], "jars", x) for x in os.listdir(os.path.join(cfg["boxin"], "jars")) if x.endswith(".jar"))
    bad_a, inputs_same = [], True
    for j in sorted({j for j, i in draw}):
        T = tracks[0]
        tab = box.table(j)
        new = box.new_sets(j)
        items = []
        for (jj, i), v in sorted(res[T.name].items(), key=lambda x: x[0][1]):
            if jj != j:
                continue
            row = new[int(box.meta[i]["cat"])]          # built here: the slot's latest type-0 set for the object
            assert tab[i]["new_epoch"] == row["EPOCH"]
            e = H.quantize(H.epoch_tdb(row))
            b = L.T_S_H + 600.0 * math.floor((e - L.T_S_H) / 600.0 + 0.5)
            items.append(("N%d" % i, row, [b, b + 1.0]))
        tag = "m3a_s%02d" % j
        pv = HC.decode(cfg["java"], jars, os.path.join(cfg["boxin"], "orekit"), os.path.join(cfg["boxin"], "tests", "f5_sgp4.js"),
                       items, work, tag, log)
        same_in = L.sha256_file(os.path.join(work, "%s_pv_in.txt" % tag)) == pins[(T.name, j)]
        inputs_same &= same_in
        for jj, i in draw:
            if jj != j:
                continue
            if pv.get("N%d" % i) is None or tuple(pv["N%d" % i][0]) != tuple(res[T.name][(j, i)]["ref"]):
                bad_a.append((j, i))
    log.check(not bad_a and inputs_same, "M3(a) 20 drawn checks: m_check's reference at b equals h_check.decode's on the "
              "independently built batch, bit for bit: %s; the decoder's input files equal: %s" % (
                  "all 20" if not bad_a else bad_a, inputs_same))
    # C-M4
    first = sorted(res["J3-fp64"])[0]
    T = tracks[0]
    res2, _c2, _p2, _e2 = g_check(box, [first[0]], [T], cfg["java"], cfg["boxin"], work, log,
                                  plant=((T.name, first[0], first[1]), 1000.0), pre="cm4_")
    moved, others = None, 0
    for key, v in res2[T.name].items():
        v0 = res[T.name][key]
        dd = [x - y for x, y in zip(v["dvec"], v0["dvec"])]
        if key == first:
            moved = dd
        elif v["dvec"] != v0["dvec"] or v["miss"] != v0["miss"]:
            others += 1
    ok = moved is not None and abs(moved[0] - 1000.0) <= 1e-6 and abs(moved[1]) <= 1e-6 and abs(moved[2]) <= 1e-6 and others == 0
    log.check(ok, "C-M4 (control) x + 1,000 m in seed index %d's G state at slot %d: its miss vector moved by %s m; other checks "
              "changed: %d (must be (1000, 0, 0) and 0)" % (first[1], first[0], ["%.9f" % x for x in moved] if moved else None,
                                                             others))
    report(log, res, "M3 first day")
    # per-object table: the ledger's
    with open(os.path.join(out, "m3_checks.tsv"), "x", encoding="ascii", newline="\n") as f:
        f.write("# m_check M3: per check (seed index, slot, b, the miss and its parts, the reference): per-object, the ledger only\n")
        f.write("track\tslot\tidx\te_q\tb\thorizon_h\tmiss_m\tR_m\tA_m\tC_m\tA256_m\tA64_m\tB_m\n")
        for tn, rr in res.items():
            for (j, i), v in sorted(rr.items()):
                f.write("%s\t%d\t%d\t%s\t%s\t%.4f\t%.3f\t%.3f\t%.3f\t%.3f\t%s\t%s\t%s\n" % (
                    tn, j, i, float.hex(v["e"]), float.hex(v["b"]), v["horizon_h"], v["miss"], v["ric"][0], v["ric"][1],
                    v["ric"][2], v["box"]["A256"], v["box"]["A64"], v["box"]["B"]))
    log.w("per-check table <ledger>/debris-m/desktop/m3-%s/m3_checks.tsv sha256 %s" % (
        a.tag, L.sha256_file(os.path.join(out, "m3_checks.tsv"))))
    cpu.close()
    sys.exit(1 if log.close() else 0)


CHECK_CRIT = """check (phase 2): THE G CHECK of this script's header for the weekend's G tracks (G64, G256), every slot the box
checked; the eligibility found here asserted equal, slot by slot, to the box's tables' rows (checked, listed, decayed)
less the objects that are not G lanes (the screen's); T1 asserted; the measurements by horizon beside the box's."""


def mode_check(cfg, a):
    log = Redacted(i_lib.Log(cfg["logs"], "gcheck", SCRIPT, [CHECK_CRIT, __doc__.split("THE G CHECK", 1)[1].split("GATE M3", 1)[0]],
                             keep_dir=cfg["kept"], modules=MODULES), cfg)
    cpu = i_lib.Cpu("gcheck", os.path.join(cfg["scratch"], "cpu.tsv"))
    out = os.path.join(cfg["dm"], "phase2", "gcheck-%s" % a.tag)
    if os.path.exists(out):
        raise SystemExit("the check's folder exists: a new tag each time")
    work = os.path.join(out, "work")
    os.makedirs(work)
    box = Box(a.box, a.svc, a.sh0 or os.path.join(a.box, "sh0"), os.path.join(cfg["boxin"], "orekit", "tai-utc.dat"))
    replayed = set()
    if a.replayed:
        for ln in open(a.replayed, encoding="ascii"):
            q = ln.split()
            if q and not ln.startswith("#") and q[-1] == "equal":
                replayed.add((int(q[1]), int(q[2])))
    tracks = [svc_track(a.groot, a.grun, a.gbase, n, replayed) for n in ("G64", "G256")]
    for T in tracks:
        log.w("G track %s: %d lanes, %d boundaries recorded; marked lanes not replayed equal: %d" % (
            T.name, T.n, T.kmax(), len(T.marked)))
        if T.ts != box.ts:
            raise SystemExit("the G track's T_s is not the box's")
    res, counts, pins, elig = g_check(box, box.slots, tracks, cfg["java"], cfg["boxin"], work, log)
    lanes = set(tracks[0].lane)
    bad = []
    for j in box.slots:
        mine = {i for i, r, e in elig.get(j, [])} & lanes
        theirs = {i for i, d in box.table(j).items() if d.get("status") in ("checked", "listed", "decayed")} & lanes
        if mine != theirs:
            bad.append((j, sorted(mine ^ theirs)[:8]))
    log.check(not bad, "the sets found eligible equal the box's tables, slot by slot, among the G lanes (%s)" % (bad or "equal"))
    for tn, c in counts.items():
        log.w("counts %s: %s" % (tn, c))
        log.check(c["t1_bad"] == 0, "T1 %s: %d checks, %d outside 1%%" % (tn, c["checked"], c["t1_bad"]))
    report(log, res, "weekend")
    with open(os.path.join(out, "gchecks.tsv"), "x", encoding="ascii", newline="\n") as f:
        f.write("# m_check check: per check (per-object: the ledger only)\n")
        f.write("track\tslot\tidx\te_q\tb\thorizon_h\tmiss_m\tR_m\tA_m\tC_m\tA256_m\tA64_m\tB_m\n")
        for tn, rr in res.items():
            for (j, i), v in sorted(rr.items()):
                f.write("%s\t%d\t%d\t%s\t%s\t%.4f\t%.3f\t%.3f\t%.3f\t%.3f\t%s\t%s\t%s\n" % (
                    tn, j, i, float.hex(v["e"]), float.hex(v["b"]), v["horizon_h"], v["miss"], v["ric"][0], v["ric"][1],
                    v["ric"][2], v["box"]["A256"], v["box"]["A64"], v["box"]["B"]))
    log.w("per-check table <ledger>/debris-m/phase2/gcheck-%s/gchecks.tsv sha256 %s" % (a.tag, L.sha256_file(os.path.join(out, "gchecks.tsv"))))
    cpu.close()
    sys.exit(1 if log.close() else 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["m3", "check"])
    ap.add_argument("--cfg", required=True)
    ap.add_argument("--tag", default="r1")
    ap.add_argument("--box", help="check: the box run root's copy (holding seed/ and the service folder)")
    ap.add_argument("--svc", default="svc")
    ap.add_argument("--sh0", help="check: the folder of S_M0's gp-<group>-SH0.csv files (default <box>/sh0)")
    ap.add_argument("--groot", help="check: the G root's copy (tests/m_gpu.sh back's destination)")
    ap.add_argument("--grun", default="wk", help="check: the G service's run folder within the root")
    ap.add_argument("--gbase", help="check: the base folder (tests/m_stage.py base's)")
    ap.add_argument("--replayed", help="check: phase 2's replay list (lines ending 'equal')")
    a = ap.parse_args()
    cfg = cfg_load(a.cfg)
    if a.mode == "check":
        if not (a.box and a.groot and a.gbase):
            raise SystemExit("check needs --box, --groot and --gbase")
        return mode_check(cfg, a)
    return mode_m3(cfg, a)


if __name__ == "__main__":
    main()
