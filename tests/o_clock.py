"""cft-debris (MIT licence): DEBRIS-O's O-C, the clock check (the plan's section 9, draft 6).

A measurement with no pass condition, from the ledger's records only: wherever a record gives one span on both of
cft-gpu's clocks (CLOCK_MONOTONIC and the wall clock), the factor f = wall span / monotonic span. Its method and
statistics are fixed in CRIT below before any result is computed; nothing here opens a GPU or connects anywhere.

usage: python -I -B tests/o_clock.py --ledger <ledger root> --logs <dir> --kept <dir>
"""
import argparse
import calendar
import json
import math
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import i_lib  # noqa: E402

SCRIPT = os.path.abspath(__file__)

J2_LOG = "debris-j/gpu/r1/logs/gpu_j2.001.log"
J2_OUT = "debris-j/gpu/r1/out/j2.001"
J3_LOG = "debris-j/gpu/r1/logs/gpu_j3.001.log"
J3_OUT = "debris-j/gpu/r1/out/j3.001"
M_RUN = "debris-m/gpu/wk/wk"
STEP_S = 3.0       # cft-gpu's wall clock moved in steps of 2 to 3 s (DEBRIS-N's section 3)
SETUP_S = 1.0      # a j_run process's set-up varies by under 1 s (J2's wall-minus-monotonic excess, 0.88 to 1.48 s;
                   # READ from gpu_j2.001.log's run lines before this script was written)
HOUR_PIECES = 6    # pieces are 600 s apart, so 6 pieces make an hour

CRIT = """O-C, the clock check (DEBRIS-O plan, section 9): a measurement with no pass condition, from the ledger's
records only (paths below relative to the ledger). f = the wall-clock span / the CLOCK_MONOTONIC span of one span on
both of cft-gpu's clocks; f > 1 means the monotonic clock ran slow. The wall clock is taken as the one that kept real
time (DEBRIS-N's section 3, INFERRED for these earlier periods, not measured here).
 J-1 (the plan's form; J2's factor): for each J2 process that exited 0 (%(j2log)s; 15 processes), w = j_harness.py's
    wall time (its run line, time.time() around the process, printed to 0.1 s) and m = j_run's timed span (REPORT
    timed_end_ns - timed_start_ns in %(j2out)s/<tag>.stdout.txt); the model w = a_g + f m, ordinary least squares,
    one intercept a_g a format (the set-up), one common slope f; f's 95%% interval from the residuals (t at n - 4
    degrees of freedom). Each format's own fit (w = a + f m, n - 2 degrees of freedom) is reported beside.
 J-2 (a check, the J2 session's span): ordinary least squares of each J2 process's utc_start (j2.json, wall clock,
    whole seconds) on its timed_start_ns, over all 18 processes, and of utc_end on timed_end_ns; slope and 95%% interval.
 J-3 (J3, beyond section 9's list, under its rule "wherever a record gives one span on both clocks"): for each J3
    process (%(j3log)s), the bound f <= w / m (set-up >= 0) and the estimate f = (w - a_g) / m with a_g J-1's
    intercept for the format; uncertainty (%(step).0f s + %(setup).0f s) / m plus a_g's 95%% half-width / m.
 M-1 (DEBRIS-M's G tracks, %(mrun)s): for each track, each piece's successful attempt (manifest.tsv, kind run):
    launch_unix (m_gsvc.py's time.time() at the launch) against the attempt's timed_start_ns, and end_unix against
    timed_end_ns; ordinary least squares slope over the whole run, with its 95%% interval.
 M-2 (hour by hour): for each track and piece p with p + %(hp)d also recorded, f = (launch[p+%(hp)d] - launch[p]) /
    (ts[p+%(hp)d] - ts[p]) on the successful attempts; its uncertainty u = (%(step).0f s, the wall clock's largest
    step, + %(setup).0f s, the set-up's variation) / the monotonic span. Reported: the range and median of f, and the
    windows with |f - 1| > u.
 Corrections (where a factor departs from 1 by more than its uncertainty):
    J2's X (object-seconds a second on the monotonic span) becomes X / f with J-1's f, if |f - 1| > its 95%%
    half-width; J3's real-time factors likewise with J-3's estimate;
    DEBRIS-M's call times: every attempt's call_max (REPORT call_max_ns, and an ABORT line's time if larger) times
    the factor of the M-2 window of its track whose monotonic span contains its timed_start (the window whose middle
    is nearest; outside every window, the nearest window), where that window's |f - 1| > u; reported: DEBRIS-M's
    L1(c) figures recounted (attempts with a call of 1,000 ms or more, the longest call, the good pieces' largest
    call a track) before and after.
 Where no record carries a span on both clocks, the factor is "not determined", with that limit.""" % {
    "j2log": J2_LOG, "j2out": J2_OUT, "j3log": J3_LOG, "mrun": M_RUN, "step": STEP_S, "setup": SETUP_S,
    "hp": HOUR_PIECES}

T975 = [None, 12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.160, 2.145,
        2.131, 2.120, 2.110, 2.101, 2.093, 2.086, 2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042]


def t975(nu):
    if nu < len(T975):
        return T975[nu]
    z = 1.959964
    return z + (z ** 3 + z) / (4 * nu) + (5 * z ** 5 + 16 * z ** 3 + 3 * z) / (96 * nu * nu)


def ols_groups(groups):
    """groups: {g: [(x, y)]}; y = a_g + f x. Returns f, its 95% half-width, the intercepts, dof, residual sd."""
    sxx = sxy = 0.0
    means = {}
    n = 0
    for g, pts in groups.items():
        mx = sum(p[0] for p in pts) / len(pts)
        my = sum(p[1] for p in pts) / len(pts)
        means[g] = (mx, my)
        for x, y in pts:
            sxx += (x - mx) ** 2
            sxy += (x - mx) * (y - my)
        n += len(pts)
    f = sxy / sxx
    a = {g: my - f * mx for g, (mx, my) in means.items()}
    ssr = sum((y - a[g] - f * x) ** 2 for g, pts in groups.items() for x, y in pts)
    dof = n - len(groups) - 1
    s = math.sqrt(ssr / dof) if dof > 0 else float("nan")
    se = s / math.sqrt(sxx)
    hw = t975(dof) * se if dof > 0 else float("nan")
    # each intercept's 95% half-width: s * sqrt(1/n_g + mx_g^2 / sxx)
    a_hw = {g: (t975(dof) * s * math.sqrt(1.0 / len(groups[g]) + means[g][0] ** 2 / sxx) if dof > 0 else float("nan"))
            for g in groups}
    return {"f": f, "hw": hw, "a": a, "a_hw": a_hw, "dof": dof, "sd": s, "n": n}


def report_lines(path):
    rep, abort_ms = {}, None
    with open(path, "rb") as fh:
        for raw in fh:
            ln = raw.decode("ascii", "replace").rstrip("\r\n")
            if ln.startswith("REPORT "):
                k, _, v = ln[7:].partition(" ")
                rep[k] = v
            elif ln.startswith("ABORT "):
                m = re.search(r"took ([0-9.]+) ms", ln)
                if m:
                    abort_ms = float(m.group(1))
    return rep, abort_ms


def utc_epoch(s):
    return calendar.timegm(time.strptime(s, "%Y-%m-%d %H:%M:%S"))


def run_walls(log_path):
    out = {}
    pat = re.compile(r"^run (\S+): exit (\S+), wall ([0-9.]+) s;")
    with open(log_path, "rb") as fh:
        for raw in fh:
            m = pat.match(raw.decode("ascii", "replace"))
            if m:
                out[m.group(1)] = (m.group(2), float(m.group(3)))
    return out


def fmt_f(r):
    return "%.5f +/- %.5f (95%%, %d dof, n %d)" % (r["f"], r["hw"], r["dof"], r["n"])


def j_part(L, log):
    walls = run_walls(os.path.join(L, J2_LOG))
    rows = json.load(open(os.path.join(L, J2_OUT, "j2.json"), "rb"))["rows"]
    log.w("J2: %d run lines in the log, %d rows in j2.json" % (len(walls), len(rows)))
    groups, span_s, span_e, per = {}, [], [], []
    for r in rows:
        rep, _ab = report_lines(os.path.join(L, J2_OUT, r["tag"] + ".stdout.txt"))
        ts, te = int(rep["timed_start_ns"]), int(rep["timed_end_ns"])
        m = (te - ts) / 1e9
        rc, w = walls[r["tag"]]
        per.append((r["tag"], r["fmt"], rc, w, m))
        span_s.append((ts / 1e9, utc_epoch(r["utc_start"])))
        span_e.append((te / 1e9, utc_epoch(r["utc_end"])))
        if rc == "0":
            groups.setdefault(r["fmt"], []).append((m, w))
    for tag, fm, rc, w, m in per:
        log.w("  J2 %s: exit %s, wall %.1f s, monotonic %.3f s, w - m %.2f s" % (tag, rc, w, m, w - m))
    j1 = ols_groups(groups)
    log.w("FIG J-1 J2's factor (pooled, one intercept a format): f = %s; residual sd %.3f s" % (fmt_f(j1), j1["sd"]))
    for g in sorted(j1["a"]):
        log.w("  J-1 intercept %s: a = %.3f +/- %.3f s" % (g, j1["a"][g], j1["a_hw"][g]))
    for g in sorted(groups):
        r1 = ols_groups({g: groups[g]})
        log.w("FIG J-1 %s alone: f = %s, a = %.3f s" % (g, fmt_f(r1), r1["a"][g]))
    x0s, y0s = span_s[0]
    x0e, y0e = span_e[0]
    j2s = ols_groups({"s": [(x - x0s, y - y0s) for x, y in span_s]})
    j2e = ols_groups({"e": [(x - x0e, y - y0e) for x, y in span_e]})
    log.w("FIG J-2 the J2 session (%.0f s of monotonic time from the first timed start to the last): utc_start on "
          "timed_start: f = %s; utc_end on timed_end: f = %s" % (span_s[-1][0] - span_s[0][0], fmt_f(j2s), fmt_f(j2e)))
    # corrections of J2's X
    dep = abs(j1["f"] - 1) > j1["hw"]
    log.w("J-1: |f - 1| = %.5f %s its 95%% half-width %.5f: J2's X %s" % (
        abs(j1["f"] - 1), ">" if dep else "<=", j1["hw"], "corrected (X / f)" if dep else "not corrected"))
    for r in rows:
        if r["valid"]:
            log.w("  J2 X %s: %.1f obj-s/s on the monotonic span%s" % (
                r["tag"], r["X"], ", %.1f corrected" % (r["X"] / j1["f"]) if dep else ""))
    # J3
    walls3 = run_walls(os.path.join(L, J3_LOG))
    j3 = json.load(open(os.path.join(L, J3_OUT, "j3.json"), "rb"))
    rows3 = [dict(v, fmt=k) for k, v in sorted(j3["formats"].items())]
    j3res = {}
    for tag, (rc, w) in sorted(walls3.items()):
        fm = tag.split("-")[1]
        rep, _ab = report_lines(os.path.join(L, J3_OUT, tag + ".stdout.txt"))
        m = (int(rep["timed_end_ns"]) - int(rep["timed_start_ns"])) / 1e9
        a, ahw = j1["a"].get(fm), j1["a_hw"].get(fm)
        est = (w - a) / m
        u = (STEP_S + SETUP_S) / m + ahw / m
        j3res[fm] = (est, u)
        log.w("FIG J-3 %s: exit %s, wall %.1f s, monotonic %.3f s; bound f <= %.5f; estimate f = %.5f +/- %.5f "
              "(J-1's intercept %.3f s)" % (tag, rc, w, m, w / m, est, u, a))
    for r in rows3:
        fm = r.get("fmt")
        rf = r.get("realtime_factor")
        if fm in j3res and rf:
            est, u = j3res[fm]
            dep3 = abs(est - 1) > u
            log.w("  J3 %s: %.2f times real time on the monotonic span; %s" % (
                fm, rf, "%.2f corrected (/ f)" % (rf / est) if dep3 else "not corrected (|f - 1| <= u)"))
    return j1


def m_part(L, log):
    base = os.path.join(L, M_RUN)
    man = {}
    with open(os.path.join(base, "manifest.tsv"), "rb") as fh:
        hdr = None
        for raw in fh:
            ln = raw.decode("ascii").rstrip("\r\n")
            if ln.startswith("#"):
                hdr = ln[2:].split("\t")
                continue
            r = dict(zip(hdr, ln.split("\t")))
            if r["kind"] != "run":
                continue
            stdout = os.path.join(base, r["record"].replace("wk/", "", 1).replace(".seg.bin", ".stdout.txt"))
            rep, _ab = report_lines(stdout)
            man.setdefault(r["track"], {})[int(r["piece"])] = (
                float(r["launch_unix"]), float(r["end_unix"]), int(rep["timed_start_ns"]) / 1e9,
                int(rep["timed_end_ns"]) / 1e9)
    out = {}
    for tr in sorted(man):
        P = man[tr]
        ks = sorted(P)
        p0 = P[ks[0]]
        m1s = ols_groups({"s": [(P[k][2] - p0[2], P[k][0] - p0[0]) for k in ks]})
        m1e = ols_groups({"e": [(P[k][3] - p0[3], P[k][1] - p0[1]) for k in ks]})
        log.w("FIG M-1 %s: %d pieces over %.0f s of monotonic time; launch on timed_start: f = %s, residual sd %.3f s; "
              "end on timed_end: f = %s" % (tr, len(ks), P[ks[-1]][2] - p0[2], fmt_f(m1s), m1s["sd"], fmt_f(m1e)))
        wins = []
        for k in ks:
            if k + HOUR_PIECES in P:
                a, b = P[k], P[k + HOUR_PIECES]
                dm = b[2] - a[2]
                f = (b[0] - a[0]) / dm
                wins.append((k, a[2], b[2], f, (STEP_S + SETUP_S) / dm, a[0]))
        fs = sorted(w[3] for w in wins)
        over = [w for w in wins if abs(w[3] - 1) > w[4]]
        log.w("FIG M-2 %s: %d hour windows; f from %.5f to %.5f, median %.5f; u %.5f to %.5f; %d windows with |f - 1| > u"
              % (tr, len(wins), fs[0], fs[-1], fs[len(fs) // 2], min(w[4] for w in wins), max(w[4] for w in wins),
                 len(over)))
        # runs of consecutive windows over u, by local time of the window's start
        if over:
            spans, cur = [], [over[0]]
            for w in over[1:]:
                if w[0] == cur[-1][0] + 1:
                    cur.append(w)
                else:
                    spans.append(cur)
                    cur = [w]
            spans.append(cur)
            for sp in spans:
                log.w("  M-2 %s pieces %d to %d (window starts %s to %s local): f %.5f to %.5f" % (
                    tr, sp[0][0], sp[-1][0], time.strftime("%m-%d %H:%M", time.localtime(sp[0][5])),
                    time.strftime("%m-%d %H:%M", time.localtime(sp[-1][5])), min(w[3] for w in sp),
                    max(w[3] for w in sp)))
        out[tr] = (wins, P)
    # corrections of the call times, every attempt
    log.w("DEBRIS-M's L1(c) recounted, before and after the correction:")
    for tr in sorted(out):
        wins, P = out[tr]
        good_set = {}
        for k, v in P.items():
            good_set[k] = v
        d = os.path.join(base, "out", tr)
        n_att = n1000_b = n1000_a = 0
        longest_b = longest_a = 0.0
        good_b = good_a = 0.0
        n_corr = 0
        for fn in sorted(os.listdir(d)):
            if not fn.endswith(".stdout.txt"):
                continue
            m = re.match(r"p(\d+)\.a(\d+)\.stdout\.txt$", fn)
            rep, ab = report_lines(os.path.join(d, fn))
            if "timed_start_ns" not in rep:
                continue
            n_att += 1
            ts = int(rep["timed_start_ns"]) / 1e9
            cm = int(rep.get("call_max_ns", "0")) / 1e6
            if ab is not None:
                cm = max(cm, ab)
            inside = [w for w in wins if w[1] <= ts <= w[2]]
            pool = inside or wins
            w = min(pool, key=lambda w: abs((w[1] + w[2]) / 2 - ts))
            ca = cm * w[3] if abs(w[3] - 1) > w[4] else cm
            n_corr += ca != cm
            n1000_b += cm >= 1000.0
            n1000_a += ca >= 1000.0
            longest_b, longest_a = max(longest_b, cm), max(longest_a, ca)
            piece, att = int(m.group(1)), int(m.group(2))
            if piece in P and ab is None:
                good_b, good_a = max(good_b, cm), max(good_a, ca)
        log.w("FIG M-calls %s: %d attempts read, %d corrected; calls of 1,000 ms or more: %d before, %d after; the "
              "longest call %.1f ms before, %.1f after; the good attempts' largest call %.1f ms before, %.1f after" % (
                  tr, n_att, n_corr, n1000_b, n1000_a, longest_b, longest_a, good_b, good_a))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--logs", required=True)
    ap.add_argument("--kept", required=True)
    a = ap.parse_args()
    log = i_lib.Log(a.logs, "o_c", SCRIPT, [CRIT], keep_dir=a.kept, modules=[os.path.join(os.path.dirname(SCRIPT),
                                                                                          "i_lib.py")])
    for rel in (J2_LOG, J3_LOG, M_RUN + "/manifest.tsv"):
        log.w("input %s SHA-256 %s" % (rel, i_lib.sha256_file(os.path.join(a.ledger, rel))))
    j_part(a.ledger, log)
    m_part(a.ledger, log)
    log.close()


if __name__ == "__main__":
    main()
