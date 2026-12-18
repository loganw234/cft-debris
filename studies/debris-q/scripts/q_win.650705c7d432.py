"""q_win.py - cft-debris DEBRIS-Q: the Windows companion of the v1.0 service. On the desktop, at below-normal priority,
one process: it fetches CelesTrak's updates (tests/q_fetch.py), checks each slot's sets against the tracks' states
(tests/q_check.py), replays one drawn piece a track each hour and every mark (tests/q_replay.py), writes decays and
group changes to events.q.tsv, and writes its status file (wstatus.json), which the service folds into its own.

cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-Q, 2026-12-14.

usage: python -I -B tests/q_win.py run --cfg COMPANION.json [--until-done]
                (until <out>/STOP exists; with --until-done also once the service's status is final and every recorded
                piece is scanned, every full hour replayed and no check waits: for a copied-back run folder; exit 0)
       python -I -B tests/q_win.py stop --cfg COMPANION.json        (writes <out>/STOP.<pid>.<ns>)
       python -I -B tests/q_win.py status --cfg COMPANION.json
COMPANION.json (every path as the desktop sees it; nothing here is written into the repository):
  root      the service's root (manifest paths are relative to it): a local folder in tests, or a copy, or
            \\\\wsl.localhost\\cft-gpu\\<root> for a live run (read only: nothing is written there)
  run       the run folder's name;   stage: the stage in/ (default <root>/in)
  out       the companion's own folder (new or its own earlier one): fetch/, checks/, replays/, events.q.tsv,
            wstatus.json, logs/
  nrun, java, boxin, fp256, repo: the desktop's n_run.exe, Java 8, DEBRIS-H's staged in/ (jars, orekit, f5_sgp4.js),
            the cft-fp256 tree (cft_golden), the repository
  seed_files {group: path}: the seed fetch's four CSV files (the T_s - 2 h fetch the seed was made from); a stage
            without seed/ (Q2's, from DEBRIS-P's stage) runs with "fetch": {"enabled": false}: replays, marks and
            decays only, no checks or group changes
  fetch     {"t0_unix": slot 0's time (slot j is due at t0 + j slot_s, j >= 1), "slot_s": 10800, "spacing_s": 10,
            "base": null (live: celestrak.org) or a 127.0.0.1 URL (tests), "enabled": true, "last_slot": null or the
            last slot to attempt (the run's end)}
  tick_s    the loop's period (10)
  test      true for a desktop test (allows slot_s and spacing_s other than 10,800 and 10, a 127.0.0.1 base, and plants)
  plants    (tests only) {"decay": [{"track": T, "piece": p, "lane": l}], "replay_lane": {"track": T, "hour": h, "lane": l}}

THE RULES (fixed before any data; the parts' rules are in q_fetch.py, q_check.py and q_replay.py):
- One tick every tick_s: the fetch (the latest due slot, if any, up to last_slot), then the decays and marks of newly
  recorded pieces, then the hourly replays that are due (one at a time), then the checks that are ready, then
  wstatus.json.
- THE MARKS' REPLAY HELD TO THE EXECUTOR FIRST (DEBRIS-P's selftest), once a track, when its piece 0 is recorded: lanes
  0 and 1, one step from T_s on the desktop's n_run; the interpreter's step must equal the executor's record. A
  difference is an alert (the marks' replays of that track are not to be trusted).
- DECAYS (section 8): a lane of a track whose radius (|x, y, z| of its state rounded to binary64) is below 6,498,137 m
  at a recorded boundary is decayed from that boundary: one m1_decay row (the track named), its checks stop, the lane
  runs on, ignored. The scan covers every recorded piece once.
- GROUP CHANGES (section 8): at each good slot, each group's catalogue numbers against the last good slot's (at first
  the seed fetch's): a number gone is left_group, a new one joined_group; one row each in events.q.tsv, in
  events.tsv's columns (id Qnnnn, round DEBRIS-Q, kind, cat, name, intl, group, tracks, t_from_utc, t_to_utc, label,
  detail, evidence, related). The population stays fixed; the lead reviews every row.
- Alerts (a slot that ended or stopped, a replay or mark that differs, a decay) go to wstatus.json's alerts and the log.
- THE FETCH AFTER A FAULT (the fix of 2026-12-17; q_fetch.py's docstring has the rules): before it fetches, a tick marks
  every slot begun by an earlier process with no end row as interrupted (counted in wstatus's fetch_summary, alerted)
  and never requests it again. The tick loop below still catches any exception and ticks again; that cannot repeat a
  request, because q_fetch.run_slot makes a request only after the slot's durable begun row and refuses any slot
  already attempted, and a fault after the begun row writes STOP. Beyond those, in this process: the fetch has its own
  try (a fault in it is alerted as "companion fetch failed"), and fetch_max, the latest slot passed to run_slot, is set
  before the call, so no slot is passed twice even if the files could not be read or were changed. Fix 2: when
  run_slot returns held or refused (returned before any begun row and any request), fetch_max is put back to its
  earlier value, so a slot held by a 500's or 503's 15 minutes is fetched when the hold ends (q_fetch's rule); every
  other status, and an exception, leaves the bar at the slot.
"""
import argparse
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h_lib as H  # noqa: E402
import m_lib as L  # noqa: E402
import q_check as QC  # noqa: E402
import q_fetch as F  # noqa: E402
import q_lib as Q  # noqa: E402
import q_replay as R  # noqa: E402

SCRIPT = os.path.abspath(__file__)
EV_HEAD = "id\tround\tkind\tcat\tname\tintl\tgroup\ttracks\tt_from_utc\tt_to_utc\tlabel\tdetail\tevidence\trelated"
CRIT = __doc__.split("THE RULES", 1)[1]


def iso(u):
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(u)) + ".%dZ" % int((u % 1) * 10)


class Log:
    """The companion's numbered log in <out>/logs (run data: it may name paths)."""

    def __init__(self, d, c):
        os.makedirs(d, exist_ok=True)
        self.n, self.path = H.next_numbered(d, "qwin", ".log")
        self.f = open(self.path, "x", encoding="utf-8", newline="\n")
        self.fails = []
        self.w("# qwin.%03d.log, written by q_win.py sha256 %s; q_fetch %s, q_check %s, q_replay %s, q_lib %s" % (
            self.n, H.sha256(SCRIPT), H.sha256(os.path.join(HERE, "q_fetch.py"))[:16],
            H.sha256(os.path.join(HERE, "q_check.py"))[:16], H.sha256(os.path.join(HERE, "q_replay.py"))[:16],
            H.sha256(os.path.join(HERE, "q_lib.py"))[:16]))
        self.w("# config sha256 %s; started %s; pid %d" % (c["_sha"], Q.label(time.time()), os.getpid()))
        for ln in CRIT.strip("\n").splitlines():
            self.w("#   " + ln)

    def w(self, s=""):
        self.f.write("%s %s\n" % (Q.label(time.time()), s))
        self.f.flush()

    def check(self, ok, s):
        self.w(("PASS " if ok else "FAIL ") + s)
        return ok


class Companion:
    def __init__(self, cfgp):
        c = json.load(open(cfgp, "rb"))
        c["_sha"] = H.sha256(cfgp)
        self.c = c
        self.out = c["out"]
        os.makedirs(self.out, exist_ok=True)
        self.test = bool(c.get("test"))
        fe = c["fetch"]
        if not self.test:
            if fe.get("slot_s", F.SLOT_S) != F.SLOT_S or fe.get("spacing_s", F.SPACING_S) != F.SPACING_S or \
                    fe.get("base") is not None or c.get("plants"):
                raise SystemExit("a slot length, spacing, base or plant other than the live run's needs \"test\": true")
        self.root, self.run = c["root"], c["run"]
        self.stage = c.get("stage") or os.path.join(self.root, "in")
        self.log = Log(os.path.join(self.out, "logs"), c)
        self.svc = json.load(open(os.path.join(self.root, self.run, "service.json"), encoding="ascii"))
        self.plan = json.load(open(os.path.join(self.stage, "plan.json"), "rb"))
        H.load_leaps(os.path.join(c["boxin"], "orekit", "tai-utc.dat"))
        self.ts = float(self.svc["t_s"])
        self.tracks = [QC.RunTrack(self.root, self.run, d, self.stage) for d in self.svc["tracks"]]
        self.td = {d["name"]: d for d in self.svc["tracks"]}
        mp = os.path.join(self.stage, "seed", "seed_meta.tsv")
        if os.path.exists(mp):
            meta = HC_read_meta(mp)
        else:                       # a stage without a seed (Q2's, from DEBRIS-P's stage): replays and decays only
            if fe.get("enabled", True):
                raise SystemExit("the stage has no seed/seed_meta.tsv: the fetch and the checks need one (set "
                                 "\"fetch\": {\"enabled\": false} for replays and decays only)")
            meta = {}
        c.setdefault("seed_files", {})
        self.meta = meta
        self.names = {}             # catalogue number -> (name, international designator), from the seed fetch
        for g, sp in c["seed_files"].items():
            for r in H.read_gp(sp, g):
                self.names.setdefault(int(r["NORAD_CAT_ID"]), (r["OBJECT_NAME"], r["OBJECT_ID"]))
        self.checker = QC.Checker(c, self.tracks, self.ts, meta, c["seed_files"], self.out, self.log)
        self.st_path = os.path.join(self.out, "companion_state.json")
        if os.path.exists(self.st_path):
            self.st = json.load(open(self.st_path, "rb"))
        else:
            self.st = {"scanned": {t.name: 0 for t in self.tracks}, "decayed": {t.name: {} for t in self.tracks},
                       "replayed_hours": {t.name: [] for t in self.tracks}, "marks_done": {t.name: [] for t in self.tracks},
                       "void_from": {}, "marked_open": {t.name: {} for t in self.tracks}, "events": 0,
                       "groups_last": None, "alerts": [], "replays": {"done": 0, "equal": 0, "differ": 0},
                       "marks": {"done": 0, "equal": 0, "differ": 0}, "slots": {}}
        self.sync_checker()
        self.gold = None
        self.fetch_max = 0          # the latest slot passed to run_slot by this process: never passed again (the fix)
        self.log.w("root %s run %s stage %s; T_s %r; tracks %s; seed objects %d; fetch %s" % (
            self.root, self.run, self.stage, self.ts, [(t.name, t.fmt, t.n) for t in self.tracks], len(meta),
            json.dumps(fe)))

    # ---------------------------------------------------------------- state
    def save(self):
        tmp = self.st_path + ".tmp"
        with open(tmp, "w", encoding="ascii", newline="\n") as f:
            json.dump(self.st, f)
        os.replace(tmp, self.st_path)

    def sync_checker(self):
        self.checker.decayed = {tn: {int(l): k for l, k in v.items()} for tn, v in self.st["decayed"].items()}
        self.checker.marked = {tn: {int(l): p for l, p in v.items()} for tn, v in self.st["marked_open"].items()}
        self.checker.void_from = {tn: p for tn, p in self.st["void_from"].items()}

    def alert(self, s):
        self.st["alerts"].append({"time": time.time(), "what": s})
        self.log.w("ALERT %s" % s)

    def event(self, kind, cat, name, intl, group, tracks, t_from, t_to, detail, evidence, related=""):
        p = os.path.join(self.out, "events.q.tsv")
        if not os.path.exists(p):
            Q.append(p, EV_HEAD)
        self.st["events"] += 1
        eid = "Q%04d" % self.st["events"]
        Q.append(p, "\t".join([eid, "DEBRIS-Q", kind, str(cat), name, intl, group, tracks, t_from, t_to, "MEASURED",
                               detail.replace("\t", " "), evidence.replace("\t", " "), related]))
        self.log.w("EVENT %s %s cat %s group %s tracks %s" % (eid, kind, cat, group, tracks))
        return eid

    # ---------------------------------------------------------------- the fetch and group changes
    def group_files(self, j):
        if j is None:
            return dict(self.c["seed_files"])
        return {g: os.path.join(self.out, "fetch", "slot%02d" % j, "gp-%s.csv" % g) for g in H.GROUPS}

    def fetch(self):
        fe = self.c["fetch"]
        if not fe.get("enabled", True):
            return
        d = os.path.join(self.out, "fetch")
        now = time.time()
        # slots begun by an earlier process and never ended (the fix of 2026-12-17): marked interrupted, counted and
        # alerted; never requested again (q_fetch.attempted counts them; the next slot tries again when due)
        if os.path.isdir(d):
            for j, note in F.close_interrupted(d, now=time.time):
                self.st["slots"][str(j)] = {"status": "interrupted", "note": note, "time": now}
                self.alert("slot %d was interrupted: %s" % (j, note))
        if os.path.exists(os.path.join(d, "STOP")):
            if not self.st.get("stop_alerted"):
                self.st["stop_alerted"] = True
                self.alert("the fetcher is stopped (fetch/STOP): no request until a person removes it")
            return
        j = F.due_slot(d, fe["t0_unix"], fe.get("slot_s", F.SLOT_S), now)
        if j is None:
            return
        if fe.get("last_slot") is not None and j > fe["last_slot"]:
            return
        if j <= self.fetch_max:     # a third bar, in memory: whatever the disk says, this process tries a slot once
            if self.st.get("fetch_max_alerted") != j:
                self.st["fetch_max_alerted"] = j
                self.alert("slot %d: due again by the files, but this process already passed it to the fetcher; no "
                           "request (the slot record may be unreadable or changed)" % j)
            return
        prev = self.fetch_max
        self.fetch_max = j          # set before the call: if run_slot raises, the slot stays barred in this process
        status, note, alerts = F.run_slot(d, j, fe["t0_unix"], self.c["seed_files"], base=fe.get("base"),
                                          slot_s=fe.get("slot_s", F.SLOT_S), spacing_s=fe.get("spacing_s", F.SPACING_S))
        self.log.w("FETCH slot %d: %s %s" % (j, status, note))
        if status in ("refused", "held"):
            self.fetch_max = prev   # fix 2: no begun row and no request were made; the slot may be tried when it may
            return
        self.st["slots"][str(j)] = {"status": status, "note": note, "time": now}
        for a in alerts:
            self.alert(a)
        if status != "ok":
            return
        sdir = os.path.join(d, "slot%02d" % j)
        self.group_changes(j, sdir, d)
        self.checker.add_slot(j, sdir)

    def group_changes(self, j, sdir, d):
        prev = self.st["groups_last"]
        pf = self.group_files(prev)
        t_from = self.st["slots"][str(prev)]["time"] if prev is not None else os.path.getmtime(pf[H.GROUPS[0]])
        t_to = self.st["slots"][str(j)]["time"]
        seed_cat = {int(v["cat"]): i for i, v in self.meta.items()}
        for g in H.GROUPS:
            a = {int(r["NORAD_CAT_ID"]): r for r in H.read_gp(pf[g], g)}
            bp = os.path.join(sdir, "gp-%s.csv" % g)
            b = {int(r["NORAD_CAT_ID"]): r for r in H.read_gp(bp, g)}
            for kind, cats, src, frm in (("left_group", sorted(set(a) - set(b)), a, pf[g]),
                                         ("joined_group", sorted(set(b) - set(a)), b, bp)):
                for cat in cats:
                    r = src[cat]
                    where = ("seed index %d" % seed_cat[cat]) if cat in seed_cat else "not a seed object"
                    det = ("In %s and not in %s (%s). Its set there: epoch %s, mean motion %s rev/day, e %s, i %s deg." % (
                        "slot %d's fetch" % j if kind == "joined_group" else ("slot %d's fetch" % prev if prev else
                                                                               "the seed fetch"),
                        ("slot %d's" % prev if prev else "the seed fetch's") if kind == "joined_group" else
                        "slot %d's" % j, where, r["EPOCH"], r["MEAN_MOTION"], r["ECCENTRICITY"], r["INCLINATION"]))
                    ev = "fetch/slot%02d/gp-%s.csv sha256 %s; previous %s sha256 %s" % (
                        j, g, H.sha256(bp)[:16], ("fetch/slot%02d/gp-%s.csv" % (prev, g)) if prev is not None else
                        "the seed fetch's %s" % os.path.basename(pf[g]), H.sha256(pf[g])[:16])
                    self.event(kind, cat, r["OBJECT_NAME"], r["OBJECT_ID"], g, "-", iso(t_from), iso(t_to), det, ev)
        self.st["groups_last"] = j

    # ---------------------------------------------------------------- decays and marks
    def selftest(self, t):
        d = self.td[t.name]
        if self.gold is None:
            self.gold = R.golden(self.c["fp256"])
        man = os.path.join(self.stage, self.plan["formats"][d["fmt"]]["manifest"])
        res = R.selftest_mark(self.c, self.svc, d, self.stage, self.root, t.rows, man, self.gold,
                              os.path.join(self.out, "replays"), "selftest-%s.%d" % (t.name, time.time_ns()))
        ok = all(x[1] for x in res)
        self.st.setdefault("selftest", {})[t.name] = {"equal": ok, "lanes": [[x[0], x[1]] for x in res]}
        self.log.w("SELFTEST %s: the marks' replay held to the executor, lanes 0 and 1 of piece 0's first step: %s" % (
            t.name, ", ".join("lane %d %s (%.1f CPU-s)" % (x[0], "EQUAL" if x[1] else "DIFFERENT", x[2]) for x in res)))
        if not ok:
            self.alert("selftest %s: the marks' replay differs from the executor; its marks' replays are not trusted"
                       % t.name)
        self.save()

    def scan(self):
        plants = (self.c.get("plants") or {}).get("decay", []) if self.test else []
        for t in self.tracks:
            t.refresh()
            k = t.recorded()
            if k >= 1 and t.name not in self.st.get("selftest", {}):
                self.selftest(t)
            s = self.st["scanned"][t.name]
            while s < k:
                p = s
                rec = t.record(p)
                _r, _sg, so, _lo = L.records(rec, t.n, t.esz)[0]
                dec = self.st["decayed"][t.name]
                for l in range(t.n):
                    if str(l) in dec:
                        continue
                    tq, pos, vel = t.state(p + 1, l)
                    rad = math.sqrt(sum(x * x for x in pos))
                    planted = any(pl["track"] == t.name and pl["piece"] == p and pl["lane"] == l for pl in plants)
                    if planted:
                        rad = H.RMIN - 1000.0
                    if rad < H.RMIN or not math.isfinite(rad):
                        dec[str(l)] = p + 1
                        b = self.ts + 600.0 * (p + 1)
                        mt = self.meta.get(l, {"cat": "-", "epoch": "-", "group": "-"})
                        cat = mt["cat"]
                        nm, intl = self.names.get(int(cat), ("-", "-")) if cat != "-" else ("-", "-")
                        det = ("Seed index %d. At boundary %d (piece %d's end) it was %s m from the centre in %s%s; at "
                               "boundary %d above 6,498,137 m. A prediction, not an observation: M1's model from the "
                               "seed's set (epoch %s). The lane runs on, ignored; its checks stop." % (
                                   l, p + 1, p, "%.3f" % rad if math.isfinite(rad) else "not finite", t.name,
                                   " (PLANTED, a test)" if planted else "", p, mt["epoch"]))
                        self.event("m1_decay", cat, nm, intl, mt["group"], t.name,
                                   iso(float(H.tdb_to_unix(b - 600.0))), iso(float(H.tdb_to_unix(b))), det,
                                   "%s piece %d record sha256 %s" % (t.name, p, t.rows[p]["sha"][:16]))
                        self.alert("decay: %s lane %d (cat %s) below 120 km at boundary %d%s" % (
                            t.name, l, cat, p + 1, " (PLANTED)" if planted else ""))
                if t.rows[p]["marked"]:
                    self.marks(t, p)
                s += 1
                self.st["scanned"][t.name] = s
                self.save()
        self.sync_checker()

    def marks(self, t, p):
        d = self.td[t.name]
        if self.gold is None:
            self.gold = R.golden(self.c["fp256"])
        man = os.path.join(self.stage, self.plan["formats"][d["fmt"]]["manifest"])
        _init, runs = R.piece_inputs(self.svc, d, self.stage, self.root, t.rows, p)
        res = R.replay_marks(self.c, d, self.stage, self.root, t.rows, p, man, self.gold, runs)
        for rr, ss, ll, eq in res:
            self.st["marks"]["done"] += 1
            self.st["marks"]["equal" if eq else "differ"] += 1
            Q.append(os.path.join(self.out, "marks.tsv"), "%s\t%d\t%d\t%d\t%d\t%s" % (t.name, p, rr, ss, ll,
                                                                                       "equal" if eq else "DIFFERENT"))
            if not eq:
                self.st["marked_open"][t.name][str(ll)] = min(p, self.st["marked_open"][t.name].get(str(ll), p))
                self.alert("mark %s piece %d lane %d: the interpreter DIFFERS from the card" % (t.name, p, ll))
        self.log.w("MARKS %s piece %d: %d replayed, %d equal" % (t.name, p, len(res), sum(1 for x in res if x[3])))

    # ---------------------------------------------------------------- the hourly replays
    def replays(self):
        pl = (self.c.get("plants") or {}).get("replay_lane") if self.test else None
        for t in self.tracks:
            k = t.recorded()
            done = self.st["replayed_hours"][t.name]
            h = 0
            while 6 * (h + 1) <= k:
                if h not in done:
                    d = self.td[t.name]
                    p = Q.draw_piece(t.name, h)
                    lanes = Q.draw_lanes(t.n, d["chunk"], Q.replay_seed_str(t.name, h))
                    plant = pl["lane"] if (pl and pl["track"] == t.name and pl["hour"] == h) else None
                    tag = "%s-h%03d-p%04d.%d" % (t.name, h, p, int(time.time()))
                    r = R.replay_piece(self.c, self.svc, d, self.stage, self.root, t.rows, p, lanes,
                                       os.path.join(self.out, "replays"), tag, plant=plant)
                    self.st["replays"]["done"] += 1
                    self.st["replays"]["equal" if r["equal"] else "differ"] += 1
                    Q.append(os.path.join(self.out, "replays.tsv"), "%s\t%d\t%d\t%s\t%s\t%s\t%s\t%s" % (
                        t.name, h, p, ",".join(str(x) for x in lanes), "equal" if r["equal"] else "DIFFERENT",
                        r.get("why", ""), r["diffs"][:8], r.get("planted", "")))
                    self.log.w("REPLAY %s hour %d piece %d lanes %d: %s%s%s; %.1f s" % (
                        t.name, h, p, len(lanes), "EQUAL" if r["equal"] else "DIFFERENT",
                        (" (%s)" % r["why"]) if r.get("why") else "", (" diffs %s" % r["diffs"][:8]) if r["diffs"] else "",
                        r.get("wall", 0.0)))
                    if not r["equal"]:
                        self.st["void_from"][t.name] = min(p, self.st["void_from"].get(t.name, p))
                        self.alert("replay %s hour %d piece %d DIFFERS: %s%s; the track's states from piece %d on are "
                                   "void for the checks" % (t.name, h, p, r.get("why", ""), r["diffs"][:4], p))
                    done.append(h)
                    self.save()
                    self.sync_checker()
                    return      # one replay a tick
                h += 1

    # ---------------------------------------------------------------- checks and status
    def track_states(self):
        st = {}
        try:
            ss = json.load(open(os.path.join(self.root, self.run, "status.json"), encoding="ascii"))
            states = {n: v["state"] for n, v in ss["tracks"].items()}
        except (OSError, ValueError, KeyError):
            states = {}
        for t in self.tracks:
            state = states.get(t.name, "running")
            st[t.name] = (t.recorded(), state in ("running", "new", "rerun"), state)
        return st

    def status(self):
        sl = self.st["slots"]
        js = sorted(int(x) for x in sl)
        f = {"slots": len(js), "ok": sum(1 for x in sl.values() if x["status"] == "ok"),
             "ended": sum(1 for x in sl.values() if x["status"] == "ended"),
             "interrupted": sum(1 for x in sl.values() if x["status"] == "interrupted"),
             "faults": sum(1 for x in sl.values() if str(x.get("note", "")).startswith(
                 "fault")),
             "stopped": os.path.exists(os.path.join(self.out, "fetch", "STOP")),
             "last": ({"slot": js[-1], "status": sl[str(js[-1])]["status"], "note": sl[str(js[-1])]["note"]}
                      if js else None)}
        ck = self.checker.summary()
        ev = {}
        p = os.path.join(self.out, "events.q.tsv")
        if os.path.exists(p):
            for ln in open(p, encoding="utf-8"):
                q = ln.split("\t")
                if len(q) > 2 and q[0] != "id":
                    ev[q[2]] = ev.get(q[2], 0) + 1
        s = {"time": time.time(), "time_label": Q.label(time.time()), "pid": os.getpid(), "fetch_summary": f,
             "checks_summary": ck, "replays_summary": dict(self.st["replays"], marks=self.st["marks"],
                                                           void_from=self.st["void_from"]),
             "events_summary": ev, "alerts": self.st["alerts"]}
        tmp = os.path.join(self.out, "wstatus.json.tmp")
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(s, fh, indent=1)
        os.replace(tmp, os.path.join(self.out, "wstatus.json"))

    def idle(self):
        """--until-done: the service's status final, every recorded piece scanned, every full hour replayed, no check
        waiting, and no slot left to fetch"""
        try:
            fin = json.load(open(os.path.join(self.root, self.run, "status.json"), encoding="ascii")).get("final")
        except (OSError, ValueError):
            fin = False
        for t in self.tracks:
            t.refresh()
        fe = self.c["fetch"]
        fetch_done = (not fe.get("enabled", True)) or os.path.exists(os.path.join(self.out, "fetch", "STOP")) or (
            fe.get("last_slot") is not None and str(fe["last_slot"]) in self.st["slots"])
        return bool(fin) and fetch_done and not self.checker.pending and all(
            self.st["scanned"][t.name] >= t.recorded() and
            all(h in self.st["replayed_hours"][t.name] for h in range(t.recorded() // 6)) for t in self.tracks)

    def stopped(self):
        return any(n == "STOP" or n.startswith("STOP.") for n in os.listdir(self.out))

    def loop(self, until_done=False):
        tick = float(self.c.get("tick_s", 10.0))
        self.log.w("RUN: tick %g s" % tick)
        while not self.stopped():
            if until_done and self.idle():
                self.log.w("DONE (--until-done): every recorded piece scanned, every full hour replayed, no check waits")
                break
            t0 = time.time()
            try:
                self.fetch()
            except Exception as e:      # a fault in the fetch: alerted; it cannot repeat a request (the docstring)
                import traceback
                self.alert("companion fetch failed: %s: %s" % (type(e).__name__, e))
                self.log.w("TRACEBACK %s" % traceback.format_exc().replace("\n", " | "))
            try:
                self.scan()
                self.replays()
                n = self.checker.run(self.track_states())
                if n:
                    self.log.w("CHECKS %d done; summary %s" % (n, json.dumps(self.checker.summary())))
            except Exception as e:      # a fault in one tick is logged and alerted; the companion carries on
                import traceback
                self.alert("companion tick failed: %s: %s" % (type(e).__name__, e))
                self.log.w("TRACEBACK %s" % traceback.format_exc().replace("\n", " | "))
            self.save()
            self.status()
            time.sleep(max(0.5, tick - (time.time() - t0)))
        self.log.w("STOP file seen: the companion ends")
        self.status()
        return 0


def HC_read_meta(path):
    import h_check as HC
    return HC.read_meta(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "stop", "status"])
    ap.add_argument("--cfg", required=True)
    ap.add_argument("--until-done", action="store_true")
    a = ap.parse_args()
    c = json.load(open(a.cfg, "rb"))
    if a.cmd == "stop":
        p = os.path.join(c["out"], "STOP.%d.%d" % (os.getpid(), time.time_ns()))
        H.write_new(p, b"stop\n")
        print("wrote %s" % p)
        return 0
    if a.cmd == "status":
        p = os.path.join(c["out"], "wstatus.json")
        print(open(p, encoding="utf-8").read() if os.path.exists(p) else "no wstatus.json")
        return 0
    Q.below_normal()
    return Companion(a.cfg).loop(until_done=a.until_done)


if __name__ == "__main__":
    sys.exit(main())
