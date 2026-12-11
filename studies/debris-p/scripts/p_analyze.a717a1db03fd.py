"""p_analyze.py - cft-debris DEBRIS-P: phase 2's evaluation of the box's records for Z (P1's O4 full run, its controls
and O6's rates), on the desktop, after the lead copied the box's run folder to the ledger.

cft-debris, MIT licence (see LICENSE at the repository root).
A COPY of tests/o_analyze.py (DEBRIS-O's, written 2026-12-07 before any of its box data existed; cft-debris's own, MIT),
made by DEBRIS-P on 2026-12-11. Z's box records existed (2026-12-09); this script had not read them. Its criteria are
DEBRIS-O's, unchanged (DEBRIS-P's plan, P1: "DEBRIS-O's, for Z, with Z in F's place"). Its changes, and nothing else:
  - DEBRIS-P's paths: the config through tests/p_o.py's cfg_load (logs, kept scripts, programs.json and images are
    studies/debris-p's and the scratch's); the sample and the per-object tables are the ledger's debris-p/;
  - the criteria's text names Z, and O7 is not run for Z (M1's full model is Z's forces: the code, as O wrote it, skips
    O7 at degree 20 when no full- runs are staged);
  - its CPU is logged to the config's CPU ledger.
tests/o_analyze.py stays as it was.

usage: python -I -B p_analyze.py phase2 --cfg CFG.json --stage <the box stage's in/> --out <the box's out/, the ledger's
       debris-p/box/out> --logs <the box's logs/, studies/debris-p/box/logs as the lead copied them>
"""
import argparse
import json
import os
import sys
import time
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i_lib  # noqa: E402
import i_analyze as A  # noqa: E402  (DEBRIS-I's: I3's criterion, read_prog_segs, read_m1_traj, pos_diff, rtn, stats)
import o_harness as H  # noqa: E402
import p_o as PO  # noqa: E402  (DEBRIS-P's: cfg_load with P's paths)
import o_vals as V  # noqa: E402

SCRIPT = os.path.abspath(__file__)
STEPS = list(range(40, 5761, 40))
MARGIN = 10          # a control's margin: its plant's effect in M1 alone passes 10 times I3's criterion somewhere
REDO_ASK = 10        # more than 10 lanes to redo: ask the lead (the brief)

PHASE2_CRIT = """Phase 2 (DEBRIS-O's, for DEBRIS-P's Z, on the desktop, from the box's records as the lead copied them), fixed
before the data (by DEBRIS-O, 2026-12-07)
(the plan's sections 7, 8 and 10; tests/i_analyze.py's I3 criterion unchanged):
M  every marks file of the box's program runs (out/o4/prog-*.marks.bin, out/o6/*.marks.bin) is read; each record is
   replayed by lang.run (the archive's reference interpreter) from its boundary state with its run's bank values; a
   lane whose replay differs is void from that segment on, and redone on the desktop (more than 10 such lanes: the
   lead is asked first). A criterion is evaluated only on unmarked or replayed-equal states.
O4 for each program in in/o4/plan.json (DEBRIS-P: Z alone) at each format its image compiled: |program - M1 at the program's forces,
   the matching kind| <= 64 n 2^-p S + T_frame at each of the 144 boundaries (every 40 steps of 5,760) for each of the
   64 objects, component by component (positions S = 7e6 m, T_frame = 1e-3 m; velocities S = 8e3 m/s, T_frame =
   1e-6 m/s); binary64 / cft64, binary128 / cft128, binary256 / cft256; binary64 / native64 --cr beside; t exact.
   Measurements: the share of each tolerance used (median, largest); binary64 against binary256 at 1, 6 and 24 h.
C  the controls at binary256, each margin asserted from M1 alone BEFORE the program's records are read: C-O4 (M1
   --srp 0 against --srp 1 at cft256) and C-O5 (M1 at degree N - 1 against N) must pass 10 times I3's criterion for
   at least one component of one object at one boundary; a control whose margin holds must then FAIL its criterion
   against the program at binary256 (at least one component over its tolerance) to be passed; a margin not met makes
   its control void, never passed; if C-O5 is void for a program above degree 8, C-O5b (M1 at degree 7) is judged in
   its place under the same rule.
O7 (DEBRIS-P: not run for Z, which is M1's full model) the gap (M1 alone, no criterion; a difference between two models, never an error): M1 at each program's forces
   against M1's full model, native64 --cr and cft64, at 1, 6 and 24 h: the median and largest position difference, its
   radial, along-track and cross-track parts (in the program-forces run's frame), and by perigee band (the ledger's
   debris-p/o4_sample.tsv).
O6 the rates (box_o6's runs files, logs/box_o6.runs.*.jsonl, one line a run; a second window's file read beside the
   first's): X per configuration and W, validity, foreign load; the ratios, each a rate against
   a rate: each program against M1 at its forces (binary64 / cft64, binary128 / cft128, binary256 / cft256; binary64 /
   native64 beside), each program at binary256 against M1's full model at cft256 (route A's like-for-like ratio when F
   is the full model), M1 at a program's forces against M1's full model at cft256; X(18) / (18 X(1)), X(36) / X(18).
Per-object tables go to the ledger's debris-p/phase2/, never the repository."""


def m1_files(plan, name, n):
    """The M1 run serving name (identical runs were made once, under their first name) for batch n."""
    for r in plan["m1_runs"]:
        if name in r["serves"]:
            return "m1-%s-b%d.txt" % (r["name"], n)
    raise KeyError(name)


def read_m1(run, plan, name):
    rec = {}
    for b in plan["batches"]:
        r_, _k = A.read_m1_traj(os.path.join(run["out"], "o4", m1_files(plan, name, b["n"])))
        rec.update(r_)
    return rec


def m1_shares(a, b, kfmt, objs, p_bits=237):
    """M1 against M1 (one kind): the largest share of I3's tolerance over components, boundaries and objects."""
    big = 0.0
    where = None
    for i in objs:
        for n in STEPS:
            ta, sa = a[(i, n)]
            tb, sb = b[(i, n)]
            for c in range(6):
                va, vb = A.decode(kfmt, sa[c]), A.decode(kfmt, sb[c])
                if va is None or vb is None or isinstance(va, float) or isinstance(vb, float):
                    continue
                S, TF = (A.S_POS, A.TF_POS) if c < 3 else (A.S_VEL, A.TF_VEL)
                tol = 64 * n * S / Fraction(2) ** p_bits + TF
                sh = float(abs(va - vb) / tol)
                if sh > big:
                    big, where = sh, (i, n, c)
    return big, where


def read_sample(path):
    out = {}
    for raw in open(path, "rb"):
        ln = raw.decode("ascii")
        if ln.startswith("#") or not ln.strip():
            continue
        i, b, n = ln.split()
        out[int(i)] = (int(b), int(n))
    return out


def phase2(cfg, a):
    log = i_lib.Log(cfg["logs"], "phase2", SCRIPT, [PHASE2_CRIT, A.__doc__], keep_dir=cfg["kept"],
                    modules=H.MODULES + [os.path.join(HERE, m) for m in ("i_analyze.py", "o_harness.py", "o_analyze.py",
                                                                         "p_o.py")])
    run = {"in": a.stage, "out": a.out, "logs": a.logs}
    plan = json.load(open(os.path.join(run["in"], "o4", "plan.json"), "rb"))
    sample = read_sample(os.path.join(cfg["ledger"], "debris-p", "o4_sample.tsv"))
    objs = sorted(sample)
    log.w("records: in/o4/plan.json SHA-256 %s; the sample %s (%d objects); programs %s" % (
        i_lib.sha256_file(os.path.join(run["in"], "o4", "plan.json")),
        i_lib.sha256_file(os.path.join(cfg["ledger"], "debris-p", "o4_sample.tsv")), len(objs), sorted(plan["programs"])))
    rows = V.read_seed(cfg["seed"])
    T0 = Fraction(rows[0][1])
    progs = {}
    for P, pp in sorted(plan["programs"].items()):
        for fmt in pp["image"]:
            progs[(P, fmt)] = H.get_program(cfg, P, fmt, log)
            log.check(i_lib.sha256_file(os.path.join(run["in"], "img", pp["image"][fmt])) ==
                      i_lib.sha256_file(os.path.join(cfg["img"], progs[(P, fmt)].stem + ".cftp")),
                      "image %s %s: the staged image equals the desktop's" % (P, fmt))
    # ---------------------------------------------------------------- M: the marks, replayed
    void = {}          # (P, fmt, idx) -> first void step
    nrec = 0
    for (P, fmt), prog in sorted(progs.items()):
        for b in plan["batches"]:
            mp = os.path.join(run["out"], "o4", "prog-%s-%s-b%d.marks.bin" % (P, fmt, b["n"]))
            marks = V.read_marks(mp, prog.nscr, prog.nstate, prog.esz)
            if not marks:
                continue
            _rp, _ip, spec, _init = H.build_program_runs_n(prog, T0, 24, 6, [rows[i] for i in b["idx"]],
                                                            "p2-%s-b%d" % (prog.stem, b["n"]))
            for (r_, s_, l_, pre_s, post_s) in marks:
                nrec += 1
                ref, _fl = H.interp_lane(prog, pre_s[:prog.nstate], pre_s[prog.nstate:],
                                         prog.bank_params(spec[r_]["values"]), 40)
                eq = H.same(prog, ref, post_s)
                idx = b["idx"][l_]
                step = 40 * (6 * r_ + s_ + 1)
                log.w("mark %s %s batch %d run %d seg %d lane %d (index %d): replayed, %s" % (
                    P, fmt, b["n"], r_ + 1, s_, l_, idx, "equal" if eq else "DIFFERS"))
                if not eq:
                    void[(P, fmt, idx)] = min(void.get((P, fmt, idx), 10 ** 9), step)
    o6m = 0
    od6 = os.path.join(run["out"], "o6")
    if os.path.isdir(od6):
        for fn in sorted(os.listdir(od6)):
            if fn.endswith(".marks.bin") and os.path.getsize(os.path.join(od6, fn)):
                o6m += 1
                log.w("O6 marks file %s holds marks (%d bytes): a rate is not an agreement; they are counted, not "
                      "replayed" % (fn, os.path.getsize(os.path.join(od6, fn))))
    log.w("M: %d marks replayed in O4's records; %d lanes void; O6 marks files with marks: %d" % (nrec, len(void), o6m))
    if len(void) > REDO_ASK:
        raise SystemExit("more than %d lanes to redo: ask the lead (the brief)" % REDO_ASK)
    if void:
        raise SystemExit("lanes to redo on the desktop: %s (the redo is phase 2's, by lang.run from the replayed state)"
                         % sorted(void))
    # ---------------------------------------------------------------- C: the controls' margins, M1 alone, first
    ctl = {}
    for P, pp in sorted(plan["programs"].items()):
        N = pp["degree"]
        base = read_m1(run, plan, "%s-cft256" % P)
        for cname in ("CO4", "CO5"):
            other = read_m1(run, plan, "%s-%s" % (P, cname))
            big, where = m1_shares(other, base, "fp256", objs)
            ok = big >= MARGIN
            log.w("margin C-%s for %s (degree %d): M1's plant against M1 at the program's forces, cft256: largest share "
                  "of I3's binary256 tolerance %.4g at %s; %s" % (cname.replace("CO", "O"), P, N, big, where,
                                                                 "met" if ok else "NOT met: the control is void"))
            ctl[(P, cname)] = (ok, other)
        if not ctl[(P, "CO5")][0] and N > 8:
            other = read_m1(run, plan, "CO5b")
            big, where = m1_shares(other, base, "fp256", objs)
            ok = big >= MARGIN
            log.w("margin C-O5b for %s: M1 at degree 7 against %d, cft256: largest share %.4g at %s; %s" % (
                P, N, big, where, "met" if ok else "NOT met: void"))
            ctl[(P, "CO5b")] = (ok, other)
    # ---------------------------------------------------------------- O4: the programs' records
    prec = {}
    for (P, fmt), prog in sorted(progs.items()):
        rec = {}
        for b in plan["batches"]:
            r_, _lb = A.read_prog_segs(os.path.join(run["out"], "o4", "prog-%s-%s-b%d.seg.bin" % (P, fmt, b["n"])),
                                       b["idx"], prog.nstate, prog.esz)
            rec.update(r_)
        prec[(P, fmt)] = rec
    per_obj = {}
    for (P, fmt), rec in sorted(prec.items()):
        for kind in [A.KIND_OF[fmt]] + (["native64"] if fmt == "fp64" else []):
            m1 = read_m1(run, plan, "%s-%s" % (P, kind))
            fails, shares, tbad, nanp = A.i3_compare(rec, fmt, m1, A.FMT_OF_KIND[kind], STEPS, objs, A.P_OF[fmt])
            med, big, n = A.stats(shares)
            text = ("O4 %s %s against %s%s: %d values at %d boundaries x %d objects; share of the tolerance median %.3g, "
                    "largest %.3g; t mismatches %d; NaN pairs %d; over %d" % (
                        P, fmt, kind, " --cr" if kind == "native64" else "", n, len(STEPS), len(objs), med, big,
                        len(tbad), nanp, len(fails)))
            if kind == A.KIND_OF[fmt]:
                log.check(not fails and not tbad and n == len(STEPS) * len(objs) * 6, text)
                for o in objs:
                    _f, sh, _t, _n = A.i3_compare(rec, fmt, m1, A.FMT_OF_KIND[kind], STEPS, [o], A.P_OF[fmt])
                    per_obj.setdefault((P, o), {})[fmt] = max(sh)
                for f_ in fails[:20]:
                    log.w("  over: %s" % (f_,))
            else:
                log.w("(beside) " + text)
        if fmt == "fp256":
            for cname in ("CO4", "CO5", "CO5b"):
                if (P, cname) not in ctl:
                    continue
                ok, other = ctl[(P, cname)]
                fails, _sh, _tb, _np = A.i3_compare(rec, fmt, other, "fp256", STEPS, objs, A.P_OF[fmt])
                if not ok:
                    log.w("C-%s for %s: VOID (its margin was not met); %d values over the tolerance" % (
                        cname.replace("CO", "O"), P, len(fails)))
                else:
                    log.check(len(fails) > 0, "C-%s for %s (control): the program at binary256 against M1's plant FAILS "
                              "I3's criterion (%d values over)" % (cname.replace("CO", "O"), P, len(fails)))
    for P in sorted(plan["programs"]):
        if (P, "fp64") in prec and (P, "fp256") in prec:
            for n in (240, 1440, 5760):
                d = [A.pos_diff(prec[(P, "fp64")][(i, n)][1:4], "fp64", prec[(P, "fp256")][(i, n)][1:4], "fp256")
                     for i in objs]
                med, big, k = A.stats(d)
                log.w("O4 measurement %s: binary64 against binary256 at %2d h: position median %.3e m, largest %.3e m "
                      "(%d objects)" % (P, n // 240, med, big, k))
    # ---------------------------------------------------------------- O7: the gap
    bands = sorted(set(b for b, _n in sample.values()))
    gap_rows = []
    for P, pp in sorted(plan["programs"].items()):
        if pp["degree"] >= 20 and not any(r["name"].startswith("full-") for r in plan["m1_runs"]):
            continue
        for kind in ("native64", "cft64"):
            fk = A.FMT_OF_KIND[kind]
            x, y = read_m1(run, plan, "%s-%s" % (P, kind)), read_m1(run, plan, "full-%s" % kind)
            for n in (240, 1440, 5760):
                d, R_, A_, C_ = [], [], [], []
                for i in objs:
                    s0, s1 = x[(i, n)][1], y[(i, n)][1]
                    d.append(A.pos_diff(s1[:3], fk, s0[:3], fk))
                    if d[-1] == d[-1]:
                        r, al, c = A.rtn(s0, fk, s1, fk)
                        R_.append(abs(r))
                        A_.append(abs(al))
                        C_.append(abs(c))
                    gap_rows.append((P, kind, n, i, d[-1]))
                med, big, k = A.stats(d)
                rm, rb, _ = A.stats(R_)
                am, ab, _ = A.stats(A_)
                cm, cb, _ = A.stats(C_)
                log.w("O7 %s (degree %d) against the full model, %s%s, at %2d h: position median %.4g m, largest %.4g m "
                      "(%d objects); radial median %.3g largest %.3g; along-track median %.3g largest %.3g; cross-track "
                      "median %.3g largest %.3g" % (P, pp["degree"], kind, " --cr" if kind == "native64" else "",
                                                    n // 240, med, big, k, rm, rb, am, ab, cm, cb))
                for bd in bands:
                    db = [d[j] for j, i in enumerate(objs) if sample[i][0] == bd]
                    m_, b_, k_ = A.stats(db)
                    log.w("O7 %s, %s, at %2d h, perigee band %d: median %.4g m, largest %.4g m (%d objects)" % (
                        P, kind, n // 240, bd, m_, b_, k_))
    pdir = os.path.join(cfg["ledger"], "debris-p", "phase2")
    os.makedirs(pdir, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    p1 = os.path.join(pdir, "o4_per_object.%s.tsv" % stamp)
    with open(p1, "x", encoding="ascii", newline="\n") as f:
        f.write("# program, seed index, band, largest share of I3's tolerance at fp64, fp128, fp256 (144 boundaries)\n")
        for (P, o), v in sorted(per_obj.items()):
            f.write("%s\t%d\t%d\t%s\n" % (P, o, sample[o][0], "\t".join("%.4g" % v[k] if k in v else "-"
                                                                       for k in ("fp64", "fp128", "fp256"))))
    p2 = os.path.join(pdir, "o7_per_object.%s.tsv" % stamp)
    with open(p2, "x", encoding="ascii", newline="\n") as f:
        f.write("# program, kind, step, seed index, |r_full - r_prog| (m)\n")
        for row in gap_rows:
            f.write("%s\t%s\t%d\t%d\t%.6g\n" % row)
    log.w("per-object tables in the ledger: %s %s, %s %s" % (os.path.basename(p1), i_lib.sha256_file(p1),
                                                            os.path.basename(p2), i_lib.sha256_file(p2)))
    # ---------------------------------------------------------------- O6: the rates
    lg = run["logs"]
    jp = sorted(f for f in os.listdir(lg) if f.startswith("box_o6.runs.") and f.endswith(".jsonl")) if os.path.isdir(lg) \
        else []
    if not jp:
        log.w("O6: no runs file (the window has not been run)")
    for j in jp:
        rows6 = [json.loads(ln) for ln in open(os.path.join(lg, j), "rb").read().decode("ascii").splitlines() if ln.strip()]
        log.w("O6: %s SHA-256 %s, %d runs" % (j, i_lib.sha256_file(os.path.join(lg, j)), len(rows6)))
        X = {}
        for r in rows6:
            log.w("O6 X %s W=%d: %s obj-s/s (wall %s s, foreign load %s, %s)" % (
                r["name"], r["W"], "%.1f" % r["X"] if r["X"] else "-", r["wall_s"],
                "%.3f%%" % (100 * r["foreign_share"]) if r["foreign_share"] is not None else "NA",
                "valid" if r["valid"] else "void: " + ",".join(r["failed"])))
            if r["valid"] and r["X"]:
                X[(r["name"], r["W"])] = r["X"]
        for P in sorted(plan["programs"]):
            for fmt, kind in (("fp64", "cft64"), ("fp128", "cft128"), ("fp256", "cft256"), ("fp64", "native64")):
                for W in (1, 18, 36):
                    p_, m_ = X.get(("prog-%s-%s" % (P, fmt), W)), X.get(("m1-%s-%s" % (P, kind), W))
                    if p_ and m_:
                        log.w("O6 ratio %s W=%2d: program %s / M1 %s at its forces %.3f" % (P, W, fmt, kind, p_ / m_))
            for W in (1, 18, 36):
                p_, f_ = X.get(("prog-%s-fp256" % P, W)), X.get(("m1-full-cft256", W))
                m_ = X.get(("m1-%s-cft256" % P, W))
                if p_ and f_:
                    log.w("O6 ratio %s W=%2d: program binary256 / M1's full model at cft256 %.3f" % (P, W, p_ / f_))
                if m_ and f_:
                    log.w("O6 ratio %s W=%2d: M1 at the program's forces / M1's full model, both cft256, %.3f" % (
                        P, W, m_ / f_))
        for nm in sorted(set(r["name"] for r in rows6)):
            x1, x18, x36 = X.get((nm, 1)), X.get((nm, 18)), X.get((nm, 36))
            if x1 and x18 and x36:
                log.w("O6 %s: X(18)/(18 X(1)) %.3f, X(36)/X(18) %.3f" % (nm, x18 / (18 * x1), x36 / x18))
    sys.exit(1 if log.close() else 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("phase2",))
    ap.add_argument("--cfg", required=True)
    ap.add_argument("--stage", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--logs", required=True)
    a = ap.parse_args()
    cfg = PO.cfg_load(a.cfg)
    cpu = i_lib.Cpu("p_analyze-phase2", cfg.get("cpu_ledger"))
    try:
        phase2(cfg, a)
    finally:
        cpu.close()


if __name__ == "__main__":
    main()
