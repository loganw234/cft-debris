"""p_load.py - cft-debris DEBRIS-P: phase 2's reading of the desktop's other load beside the card's timed runs of
2026-12-10/11 (P3, P4 Z, P5, P4 F, P4 S), from the lead's desktop sampler w1 (DEBRIS-N's tests/n_winsampler.ps1:
samples.tsv, one row about every 10 s) and the runs' own records in a copy-back folder (p_gpu.sh back).

cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-P on 2026-12-11, after the runs' data
existed: a measurement with no pass condition. It judges nothing by itself; it prints, for each run and for each of the
other loads the lead listed, what the records show, and the build report judges from those lines.

usage: python -I -B p_load.py --w1 <the sampler's folder> --gpu <the copy-back folder> --logs <the log folder>
       --names-out <map file, outside the study> [--names-in <map file>] [--kept <the kept-scripts folder>]
       [--set thu|w2] [--only <out folders>] [--compare <another copy-back's out folder>] [--p3 "<start>,<end>"|none]
"""
import argparse
import bisect
import csv
import datetime as dt
import json
import os
import statistics as st
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i_lib  # noqa: E402

SCRIPT = os.path.abspath(__file__)
TZ = dt.timezone(dt.timedelta(hours=-7))     # the desktop's local time on 2026-12-10/11 (MST)
WIN = 600.0                                  # P5's windows: 600 s of wall time from the release byte (the harness's)

# The other loads the lead listed for the window (relayed 2026-12-11 00:2x), local times as relayed; "end" None where the
# lead gave no end. Each is marked against the sampler's rows and the runs' calls; none is judged before its lines exist.
EVENTS = [
    ("overseer", "the Overseer's night plan (Logan's Q32): a desktop collection of about 124 s at below normal from about "
                 "16:04, then tools at their own priority", "2026-12-10 16:04:00", "2026-12-10 16:06:04"),
    ("overseer-after", "the hour after the Overseer's collection (its tools' end not given)", "2026-12-10 16:06:04",
     "2026-12-10 17:06:04"),
    ("rebound-g2", "cft-REBOUND's G2 launcher: two ssh calls every 5 minutes, then a copy-back of a few MB",
     "2026-12-10 14:30:00", "2026-12-10 17:31:00"),
    ("openphy-slip1", "OpenPHY's first slip: a busy-wait holding one desktop core", "2026-12-10 19:21:08",
     "2026-12-10 19:24:13"),
    ("rebound-g4", "cft-REBOUND's G4 timings on the RX 7600, driven by ssh from the desktop", "2026-12-10 22:45:00",
     "2026-12-11 02:45:00"),
    ("openphy-slip2", "OpenPHY's second slip: sleep 2; date loops and tail --pid waits", "2026-12-10 22:50:00",
     "2026-12-11 00:10:04"),
    ("cleanmgr", "Windows' Disk Cleanup (cleanmgr, the SilentCleanup task)", "2026-12-10 23:58:46",
     "2026-12-11 00:05:36"),
]

CRIT = """load (phase 2, desktop, read only): a measurement, no pass condition, written after the data existed:
 for each card run of the copy-back's P4 and P5 records (out/p4-<P>.NNN/p4.json, out/p5.NNN/p5.json): its wall interval
    (wall_go to wall_done), R and X as the harness recorded them; the sampler's rows inside it (k >= 2): the desktop's
    other load ("others", processors) median and largest, "busy" median, and the leading other processes by their mean
    share; its timed calls of full chunk (the calls file, kind "call", lanes the run's most common): median and 90th
    percentile in wall ms, each call's monotonic ns put on the wall clock by the run's (monotonic, wall) pairs (linear
    between pairs), and the run's monotonic-over-wall rate;
 for P5's runs, each 600-s window of wall time from the release byte: its full calls' median wall ms and the others median;
 for each other load listed (EVENTS, the lead's times): the runs it overlaps, and for each, its full calls ending inside
    against those ending outside (median wall ms, the ratio), and the others median inside and outside;
 by process name (procs.tsv's cpu rows, each a process's processors over its sample; a window's mean is their sum over
    its samples / its samples), in the windows BYNAME (local): the sum, the ten largest, and the largest rises against
    the first window (added 2026-12-11 after load.001 showed others near 9.5 processors from 16:20 to 17:40);
 the card's other users (added 2026-12-11 after load.002, for the same reason): gpu.tsv's rows on the card's adapter
    (meta.json's card_luid) of every process but vmwp (the WSL VM, whose card work is the runs'), by name and engine
    type: the first and last sample at 1 % or more, the samples, the mean; each name with 30 or more such samples is then
    marked against the runs as an EVENT "card:<name>" from its first to its last such sample; every run's line carries
    the sampler's card_named (the card's busiest engine's use by named processes other than the VM) median and largest;
 each run's full calls' mean wall ms beside the median, and every call's (full and partial) wall seconds over the run's
    wall seconds, the card's share of the run (added 2026-12-11 after load.003: P5's medians sat below P4's at equal R);
 privacy (added 2026-12-11 after load.004, which named the desktop's own applications in a log bound for a public
    repository): a process whose name is not in SYSTEM (Windows' own processes, the shell's tools, WSL, Docker and this
    round's own) is named other-app-N in every line, N in the order first met; the map of those names is written only to
    --names-out, outside the study, and the log carries its SHA-256. No figure changes;
 the rerun (added 2026-12-11 07:5x, at the lead's request, for P4 Z binary256 run again on 12-11 06:40-07:42 with the
    sampler w2): --set w2 takes the lead's relayed desktop touches of that morning as EVENTS (a time given as "near" is
    taken as a window of 1 or 2 minutes about it, an ESTIMATE), BYNAME windows before and during the card work, and
    ten-minute bins from 06:20 to 07:50; --set thu (the default) is everything above, unchanged; --only restricts the runs
    to the out folders named; --names-in carries an earlier pseudonym map forward, so that a name keeps its N and a new
    name takes the next; the card's users below 1 % are listed too, with their largest share; --compare prints, for each
    run with the same tag in another copy-back's out folder, both records' R and X and both runs' full-call mean wall ms,
    and their ratios (COMPUTED)."""

SYSTEM = set("""System|Secure System|Registry|Memory Compression|svchost|WmiPrvSE|dwm|explorer|MsMpEng|MpDefenderCoreService|
NisSrv|SecurityHealthService|csrss|lsass|LsaIso|services|smss|wininit|winlogon|fontdrvhost|sihost|taskhostw|ctfmon|
RuntimeBroker|dllhost|audiodg|spoolsv|SearchIndexer|SearchHost|SearchFilterHost|SearchProtocolHost|
StartMenuExperienceHost|ShellExperienceHost|TextInputHost|ApplicationFrameHost|backgroundTaskHost|TiWorker|
TrustedInstaller|MoUsoCoreWorker|WUDFHost|WerFault|conhost|OpenConsole|WindowsTerminal|Taskmgr|cleanmgr|DismHost|
MpCmdRun|unsecapp|dasHost|sppsvc|upfc|smartscreen|ngen|ngentask|wlanext|cmd|powershell|python|pythonw|conda|bash|sh|ssh|
grep|sleep|date|tail|awk|sed|cut|sort|uniq|head|cat|cp|rm|mkdir|ls|find|tar|tee|touch|tr|wc|xargs|du|diff|cmp|basename|
cygpath|cygwin-console-helper|timeout|sha256sum|git|taskkill|tasklist|PING|claude|node|wsl|wslhost|wslrelay|wslservice|
vmwp|vmcompute|vmmemWSL|vmms|com.docker.backend|com.docker.build|Docker Desktop|docker-sandbox""".split("|"))
SYSTEM = set(x.strip() for x in SYSTEM)
ALIAS = {}


def nm(name):
    if name in SYSTEM:
        return name
    if name not in ALIAS:
        ALIAS[name] = "other-app-%d" % (len(ALIAS) + 1)
    return ALIAS[name]

BYNAME = [("15:40-16:00", "2026-12-10 15:40:00", "2026-12-10 16:00:00"),
          ("16:20-17:40", "2026-12-10 16:20:00", "2026-12-10 17:40:00"),
          ("17:50-18:20", "2026-12-10 17:50:00", "2026-12-10 18:20:00"),
          ("19:20-20:20", "2026-12-10 19:20:00", "2026-12-10 20:20:00"),
          ("22:50-00:10", "2026-12-10 22:50:00", "2026-12-11 00:10:04")]

# The rerun's morning (the lead's relay of 2026-12-11 07:4x: the peers' own accounts, through the desk).
EVENTS_W2 = [
    ("openphy-aibox-start", "OpenPHY: an aibox start", "2026-12-11 06:25:20", "2026-12-11 06:25:30"),
    ("undertone-commands", "Undertone: three one-second commands", "2026-12-11 06:26:45", "2026-12-11 06:26:50"),
    ("openphy-script", "OpenPHY: an agent's short script near 06:27 (taken as 06:26:30 to 06:27:30)",
     "2026-12-11 06:26:30", "2026-12-11 06:27:30"),
    ("undertone-box-prep", "Undertone: its box prep", "2026-12-11 06:28:13", "2026-12-11 06:28:24"),
    ("openphy-greps", "OpenPHY: two greps near 07:00 (taken as 06:59:00 to 07:01:00)", "2026-12-11 06:59:00",
     "2026-12-11 07:01:00"),
]
BYNAME_W2 = [("before the card work 06:22-06:40", "2026-12-11 06:22:00", "2026-12-11 06:40:06"),
             ("the card work 06:40-07:42", "2026-12-11 06:40:06", "2026-12-11 07:42:04")]
SETS = {"thu": (EVENTS, BYNAME, ("2026-12-10 14:30:00", "2026-12-11 00:20:00")),
        "w2": (EVENTS_W2, BYNAME_W2, ("2026-12-11 06:20:00", "2026-12-11 07:50:00"))}


def byname(w1, log, wins_spec=BYNAME):
    wins = [(n, epoch_local(a), epoch_local(b)) for n, a, b in wins_spec]
    kw, nk = {}, defaultdict(int)
    for r in csv.DictReader(open(os.path.join(w1, "samples.tsv"), newline="", encoding="utf-8"), delimiter="\t"):
        if int(r["k"]) < 2:
            continue
        t = dt.datetime.fromisoformat(r["utc"].replace("Z", "+00:00")).timestamp()
        ws = [n for n, a, b in wins if a <= t < b]
        if ws:
            kw[int(r["k"])] = ws
            for n in ws:
                nk[n] += 1
    tot = {n: defaultdict(float) for n, _a, _b in wins}
    for q in csv.DictReader(open(os.path.join(w1, "procs.tsv"), newline="", encoding="utf-8"), delimiter="\t"):
        if q["kind"] != "cpu" or not q["cpus"]:
            continue
        for n in kw.get(int(q["k"]), ()):
            tot[n][nm(q["name"])] += float(q["cpus"])
    mean = {n: {k: v / nk[n] for k, v in d.items()} for n, d in tot.items() if nk[n]}
    base = wins[0][0]
    log.w("procs.tsv SHA-256 %s; mean processors by process name (samples a window: %s)" % (
        i_lib.sha256_file(os.path.join(w1, "procs.tsv")), dict(nk)))
    for n, _a, _b in wins:
        if n not in mean:
            continue
        top = sorted(mean[n].items(), key=lambda kv: -kv[1])[:10]
        log.w("BYNAME %s: all processes %.2f; largest %s" % (n, sum(mean[n].values()),
                                                         ", ".join("%s %.2f" % kv for kv in top)))
        if n != base:
            names = set(mean[n]) | set(mean[base])
            d = sorted(((mean[n].get(k, 0) - mean[base].get(k, 0), k) for k in names), reverse=True)
            log.w("  against %s, largest rises: %s; largest falls: %s" % (
                base, ", ".join("%s %+.2f" % (k, v) for v, k in d[:6]), ", ".join("%s %+.2f" % (k, v) for v, k in d[-4:])))


def epoch_local(s):
    return dt.datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=TZ).timestamp()


def hm(t):
    return dt.datetime.fromtimestamp(t, TZ).strftime("%H:%M:%S")


def read_samples(w1):
    out = []
    for r in csv.DictReader(open(os.path.join(w1, "samples.tsv"), newline="", encoding="utf-8"), delimiter="\t"):
        if int(r["k"]) < 2:
            continue
        t = dt.datetime.fromisoformat(r["utc"].replace("Z", "+00:00")).timestamp()
        tops = {}
        for part in (r["top_others"] or "").split(";"):
            if "=" in part:
                who, v = part.rsplit("=", 1)
                k = nm(who.split(":")[0])
                tops[k] = tops.get(k, 0.0) + float(v)
        out.append((t, float(r["others"]), float(r["busy"]), tops, float(r["card_named"] or 0)))
    out.sort(key=lambda x: x[0])
    return out


def window(samples, t0, t1):
    i, j = bisect.bisect_left(samples, (t0,)), bisect.bisect_right(samples, (t1, float("inf")))
    return samples[i:j]


def load_line(rows):
    if not rows:
        return "no sampler rows", None
    oth = [r[1] for r in rows]
    tops = defaultdict(float)
    for r in rows:
        for k, v in r[3].items():
            tops[k] += v / len(rows)
    lead = ", ".join("%s %.2f" % kv for kv in sorted(tops.items(), key=lambda kv: -kv[1])[:4])
    cn = [r[4] for r in rows]
    return ("others median %.2f, largest %.2f, busy median %.2f (%d rows); the card's named users median %.2f, largest "
            "%.2f; leading others %s" % (st.median(oth), max(oth), st.median(r[2] for r in rows), len(rows),
                                         st.median(cn), max(cn), lead)), st.median(oth)


def card_users(w1, log):
    luid = json.load(open(os.path.join(w1, "meta.json"), "rb"))["card_luid"]
    kt = {}
    for r in csv.DictReader(open(os.path.join(w1, "samples.tsv"), newline="", encoding="utf-8"), delimiter="\t"):
        kt[int(r["k"])] = dt.datetime.fromisoformat(r["utc"].replace("Z", "+00:00")).timestamp()
    agg = {}
    for q in csv.DictReader(open(os.path.join(w1, "gpu.tsv"), newline="", encoding="utf-8"), delimiter="\t"):
        if q["luid"] != luid or q["name"] == "vmwp" or not q["pct"] or int(q["k"]) < 2:
            continue
        v = float(q["pct"])
        g = agg.setdefault((nm(q["name"]), q["engtype"]),
                           {"n": 0, "sum": 0.0, "n1": 0, "k0": None, "k1": None, "max": 0.0, "npos": 0})
        g["n"] += 1
        g["sum"] += v
        g["max"] = max(g["max"], v)
        g["npos"] += v > 0
        if v >= 1.0:
            g["n1"] += 1
            g["k0"] = int(q["k"]) if g["k0"] is None else g["k0"]
            g["k1"] = int(q["k"])
    log.w("gpu.tsv SHA-256 %s; the card's adapter %s; its users but vmwp, by name and engine type:" % (
        i_lib.sha256_file(os.path.join(w1, "gpu.tsv")), luid))
    found = {}
    for (name, eng), g in sorted(agg.items(), key=lambda kv: (-kv[1]["n1"], -kv[1]["max"], kv[0])):
        if not g["n1"]:
            if g["npos"]:
                log.w("  CARD %s %s: 0 samples at 1 %% or more; %d samples above 0 of %d, largest %.3f %%" % (
                    name, eng, g["npos"], g["n"], g["max"]))
            continue
        log.w("  CARD %s %s: %d samples at 1 %% or more, from %s to %s local; %d samples in all, mean %.2f %%" % (
            name, eng, g["n1"], hm(kt[g["k0"]]), hm(kt[g["k1"]]), g["n"], g["sum"] / g["n"]))
        if g["n1"] >= 30:
            a0, a1 = found.get(name, (kt[g["k0"]], kt[g["k1"]]))
            found[name] = (min(a0, kt[g["k0"]]), max(a1, kt[g["k1"]]))
    return [("card:" + n, "%s on the card's adapter (found by this reading, not on the lead's list)" % n, a0, a1 + 10.0)
            for n, (a0, a1) in sorted(found.items())]


def calls_wall(path, pts):
    """The full-chunk timed calls: [(wall end, wall ms)], and the run's most common lane count."""
    mono = [p[0] for p in pts]
    wall = [p[1] for p in pts]

    def w(t):
        k = min(max(bisect.bisect_right(mono, t) - 1, 0), len(mono) - 2)
        return wall[k] + (t - mono[k]) * (wall[k + 1] - wall[k]) / (mono[k + 1] - mono[k])
    rows = []
    with open(path, encoding="ascii") as f:
        hdr = None
        for ln in f:
            if ln.startswith("#"):
                continue
            c = ln.rstrip("\n").split("\t")
            if hdr is None:
                hdr = c
                continue
            if c[0] == "call":
                t0, ns, lanes = int(c[hdr.index("t0_ns")]), int(c[hdr.index("ns")]), int(c[hdr.index("lanes")])
                rows.append((lanes, w(t0), w(t0 + ns)))
    full = st.mode([r[0] for r in rows])
    calls_wall.busy_s = sum(b - a for (L, a, b) in rows)
    return [(b, (b - a) * 1e3) for (L, a, b) in rows if L == full], full


def pct(v, q):
    s = sorted(v)
    return s[min(len(s) - 1, int(q * len(s)))]


def compare(log, runs, cdir):
    """Each run beside the run of the same tag in another copy-back's out folder (COMPUTED from the two records)."""
    fn = "p5.json" if os.path.basename(os.path.normpath(cdir)).startswith("p5.") else "p4.json"
    cj = json.load(open(os.path.join(cdir, fn), "rb"))
    pf = set((x[3]["program"], x[3]["fmt"]) for x in runs)
    other = {r["tag"]: r for r in cj["rows"] if r.get("wall_go") is not None and (r["program"], r["fmt"]) in pf}
    log.w("COMPARE against %s (%s SHA-256 %s): %d runs there" % (
        os.path.basename(os.path.normpath(cdir)), fn, i_lib.sha256_file(os.path.join(cdir, fn)), len(other)))
    for (t0, t1, d, r, calls, full, _b) in runs:
        o = other.get(r["tag"])
        if o is None:
            log.w("  %s: no run of that tag there" % r["tag"])
            continue
        oc, ofull = calls_wall(os.path.join(cdir, o["tag"] + ".calls.tsv"), o["wall_pts"])
        m, om = st.mean(c[1] for c in calls), st.mean(c[1] for c in oc)
        log.w("  %s (%d lanes): here R %.4f, X %.1f, full-call mean %.1f ms (%s); there R %.4f, X %.1f, full-call mean "
              "%.1f ms (%s, %s local); R here / there %.4f, X here / there %.4f, mean there / here %.4f" % (
                  r["tag"], r["lanes"], r["R"], r["X"], m, "valid" if r.get("valid") else "VOID", o["R"], o["X"], om,
                  "valid" if o.get("valid") else "VOID", hm(o["wall_go"]), r["R"] / o["R"], r["X"] / o["X"], om / m))
    for tag in sorted(set(other) - set(x[3]["tag"] for x in runs)):
        o = other[tag]
        log.w("  %s (%d lanes) there only: R %.4f, X %.1f (%s, %s local)" % (
            tag, o["lanes"], o["R"], o["X"], "valid" if o.get("valid") else "VOID", hm(o["wall_go"])))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--w1", required=True)
    ap.add_argument("--gpu", required=True)
    ap.add_argument("--logs", required=True)
    ap.add_argument("--kept")
    ap.add_argument("--p3", default="2026-12-10 14:40:15,2026-12-10 14:42:41")
    ap.add_argument("--cpu-ledger")
    ap.add_argument("--names-out", required=True, help="the map of other-app-N to process names: outside the study")
    ap.add_argument("--names-in", help="an earlier map, carried forward (outside the study)")
    ap.add_argument("--set", default="thu", choices=sorted(SETS))
    ap.add_argument("--only", help="the out folders to read, comma-separated (default all)")
    ap.add_argument("--compare", help="another copy-back's out folder: its runs of the same tag, set beside these")
    a = ap.parse_args()
    cpu = i_lib.Cpu("p_load", a.cpu_ledger)
    log = i_lib.Log(a.logs, "load", SCRIPT, [CRIT], keep_dir=a.kept, modules=[os.path.join(HERE, "i_lib.py")])
    events, bynames, (bin0, bin1) = SETS[a.set]
    log.w("set %s; out folders %s; compare %s" % (a.set, a.only or "all", "given" if a.compare else "none"))
    if a.names_in:
        for ln in open(a.names_in, encoding="utf-8"):
            alias, name = ln.rstrip("\n").split("\t")
            ALIAS[name] = alias
        assert sorted(int(v.split("-")[-1]) for v in ALIAS.values()) == list(range(1, len(ALIAS) + 1))
        log.w("names carried forward: %d, from a map outside the study, SHA-256 %s" % (
            len(ALIAS), i_lib.sha256_file(a.names_in)))
    samples = read_samples(a.w1)
    log.w("sampler: samples.tsv SHA-256 %s, %d rows (k >= 2) from %s to %s local" % (
        i_lib.sha256_file(os.path.join(a.w1, "samples.tsv")), len(samples), hm(samples[0][0]), hm(samples[-1][0])))
    out = os.path.join(a.gpu, "out")
    runs = []
    only = [x for x in (a.only or "").split(",") if x]
    for d in sorted(os.listdir(out)):
        fn = "p5.json" if d.startswith("p5.") else ("p4.json" if d.startswith("p4-") else None)
        if not fn or (only and d not in only):
            continue
        jd = json.load(open(os.path.join(out, d, fn), "rb"))
        for r in jd["rows"]:
            if r.get("wall_go") is None:
                continue
            calls, full = calls_wall(os.path.join(out, d, r["tag"] + ".calls.tsv"), r["wall_pts"])
            runs.append((r["wall_go"], r["wall_done"], d, r, calls, full, calls_wall.busy_s))
    runs.sort(key=lambda x: x[0])
    if only:
        assert sorted(set(x[2] for x in runs)) == sorted(only), "an --only folder holds no run"
    if a.p3 == "none":
        p3a = p3b = 0.0
    else:
        p3a, p3b = [epoch_local(x) for x in a.p3.split(",")]
        log.w("P3 (p3.001, 34 points): %s to %s local: %s" % (hm(p3a), hm(p3b),
                                                               load_line(window(samples, p3a, p3b))[0]))
    for (t0, t1, d, r, calls, full, busy_s) in runs:
        ms = [c[1] for c in calls]
        pts = r["wall_pts"]
        rate = (pts[-1][0] - pts[0][0]) / 1e9 / (pts[-1][1] - pts[0][1])
        log.w("RUN %s/%s %s %s %d lanes, %s to %s local: R %.4f, X %.1f, %s; calls of %d lanes: %d, median %.1f ms, 90th "
              "percentile %.1f ms, mean %.1f ms (wall); every call's wall over the run's %.4f; monotonic over wall %.4f; %s" % (
                  d, r["tag"], r["program"], r["fmt"], r["lanes"], hm(t0), hm(t1), r["R"] or 0, r["X"] or 0,
                  "valid" if r.get("valid") else "VOID", full, len(ms), st.median(ms), pct(ms, 0.9), st.mean(ms),
                  busy_s / (t1 - t0), rate,
                  load_line(window(samples, t0, t1))[0]))
        if d.startswith("p5."):
            k = 0
            while t0 + k * WIN < t1:
                a_, b_ = t0 + k * WIN, min(t1, t0 + (k + 1) * WIN)
                wm = [c[1] for c in calls if a_ <= c[0] < b_]
                log.w("  P5 window %d (%s to %s): %d full calls, median %.1f ms, mean %.1f ms (wall); %s" % (
                    k + 1, hm(a_), hm(b_), len(wm), st.median(wm) if wm else float("nan"),
                    st.mean(wm) if wm else float("nan"),
                    load_line(window(samples, a_, b_))[0]))
                k += 1
    if a.compare:
        compare(log, runs, a.compare)
    evs = [(n, w, epoch_local(s0), epoch_local(s1)) for (n, w, s0, s1) in events] + card_users(a.w1, log)
    for (name, what, e0, e1) in evs:
        hit = [x for x in runs if x[0] < e1 and x[1] > e0]
        inside = load_line(window(samples, e0, e1))
        log.w("EVENT %s, %s to %s local: %s; the sampler inside: %s" % (name, hm(e0), hm(e1), what, inside[0]))
        if not hit and not (p3a < e1 and p3b > e0):
            log.w("  no card run overlaps it")
        if p3a < e1 and p3b > e0:
            log.w("  overlaps P3 (%s to %s)" % (hm(p3a), hm(p3b)))
        for (t0, t1, d, r, calls, full, _b) in hit:
            ins = [c[1] for c in calls if e0 <= c[0] < e1]
            outs = [c[1] for c in calls if not (e0 <= c[0] < e1)]
            lo = load_line([s for s in window(samples, t0, t1) if not (e0 <= s[0] < e1)])
            log.w("  %s/%s (%s %s %d lanes, %s to %s): calls ending inside %d, median %s ms; outside %d, median %s ms; "
                  "ratio %s; others median inside %s, outside %s" % (
                      d, r["tag"], r["program"], r["fmt"], r["lanes"], hm(t0), hm(t1), len(ins),
                      "%.1f" % st.median(ins) if ins else "-", len(outs), "%.1f" % st.median(outs) if outs else "-",
                      "%.4f" % (st.median(ins) / st.median(outs)) if ins and outs else "-",
                      "%.2f" % inside[1] if inside[1] is not None else "-", "%.2f" % lo[1] if lo[1] is not None else "-"))
    log.w("ten-minute bins of the sampler (others median, largest; busy median) from %s to %s local:" % (
        bin0[11:16], bin1[11:16]))
    t = epoch_local(bin0)
    while t < epoch_local(bin1):
        rows = window(samples, t, t + 600)
        if rows:
            log.w("  %s %s" % (hm(t)[:5], load_line(rows)[0]))
        t += 600
    byname(a.w1, log, bynames)
    with open(a.names_out, "w", encoding="utf-8", newline="\n") as f:
        f.write("".join("%s\t%s\n" % (v, k) for k, v in sorted(ALIAS.items(), key=lambda kv: int(kv[1].split("-")[-1]))))
    log.w("names: %d processes named other-app-N; their map is written outside the study, SHA-256 %s" % (
        len(ALIAS), i_lib.sha256_file(a.names_out)))
    log.close()
    cpu.close()


if __name__ == "__main__":
    main()
