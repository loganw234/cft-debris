"""o_gh2.py - cft-debris DEBRIS-O: O3 (g) and (h) on penumbra inputs outside the plan's band and at least 2^-24 A from
every edge (the fix of 2026-12-08: verifier-O showed that such inputs exist, against o3gh.001.log's finding).

cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-O on 2026-12-08. It reuses
tests/o_harness.py's (g)(h) machinery unchanged (GH, gh_build, part_program, part_values, part_run, m1_kern, Cmp,
rel_check, ulps64, gh_write_inputs) by import; its inputs are its own construction, from its own seed.

usage: python -I -B tests/o_gh2.py --cfg CFG.json
"""
import argparse
import os
import sys
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i_lib  # noqa: E402
import o_harness as H  # noqa: E402
import o_vals as V  # noqa: E402

SCRIPT = os.path.abspath(__file__)
GH2_SEED = 0x4F33474832464958      # this script's PRNG seed, fixed before any data
N_EDGE = 12                        # inputs built inside each of the two penumbra edges

CRIT = """O3 (g) and (h) on penumbra inputs outside the band (the fix of 2026-12-08), written here before the data.
 The finding of o3gh.001.log (its criteria: "no penumbra input is both outside the band and 2^-24 A from an edge") rests
 on x/A alone. With x = (C^2 + A^2 - B^2) / (2C), to first order in the distance d from an edge (COMPUTED here by
 differentiating x/A and (C - x)/B in C):
   inside C = A + B, C = A + B - d:  1 - x/A = d B / (A (A + B)),   1 - (C - x)/B = d A / (B (A + B));
   inside C = B - A, C = B - A + d:  1 + x/A = d B / (A (B - A)),   1 - (C - x)/B = d A / (B (B - A)).
 The second argument's distance from 1 is (A/B)^2 times the first's, so when B >> A (every Earth orbit below about
 170,000 km) a penumbra input is outside the band, by (C - x)/B, for every d < 2^-30 B (B +- A) / A, which exceeds
 2^-24 A: such inputs exist, and o3gh.001's finding is false.
 Inputs (per-object data, the ledger's debris-o/o3gh_inputs.002.tsv; o3gh_inputs.001.tsv unchanged): N_EDGE built inside
 each penumbra edge by o_harness.gh_build (the Sun drawn 1.47e11 to 1.52e11 m away; the object between R_EARTH + 150 km
 and R_EARTH + 20,000 km; the angle placing C where named by mpmath's findroot at 100 digits; rounded to binary64; cram
 0.002 to 0.05 m^2/kg), with d = A 2^-23 (hi / (A 2^-23))^q, q uniform, hi = min(2^-15 A, 2^-31 B (B +- A) / A): half
 the band's limit, so rounding to binary64 cannot bring an input into the band.
 Asserted before the data, each input placed at 100 digits from its rounded values: every input at least 100 km above
 R_EARTH; every one in the penumbra, outside the band, and at least 2^-24 A from every edge; at least 10 such (the plan's
 "at least 10 of each region"); and for every input, the two first-order distances above equal the 100-digit
 1 - |x/A| and 1 - |(C - x)/B| to within a relative 10^-3 (the analysis checked on each input).
 Criteria, component by component, at binary64, binary128 and binary256, as o3gh.001's for these places:
   (g) every input: |program - M1| <= 2^-200 x the component's largest |M1| over the inputs at binary256, 2^-80 at
       binary128; at binary64 measured in ulps against cft64 and native64 --cr;
   (h) outside the band and at least 2^-24 A from every edge: every output of every side (program, M1 at the matching
       kind, and at binary64 M1 native64 --cr) finite; |nu - nu_mp| <= 2^-4 on every side (the penumbra is "elsewhere");
       each input where the program and M1 differ reported, no criterion;
   the invalid flag (bit 0 of the program's lane byte) clear on every input of (g) and (h) at every format.
 Control at binary256 (the plan's C-O3, on these inputs): rearth x (1 + 2^-100) must FAIL (g)'s criterion; its
 movement in sin B, at 100 digits, asserted first to exceed (g)'s tolerance by at least 2^20."""


def build(cfg, log):
    import mpmath as M
    consts, _b = V.read_consts(os.path.join(cfg["repo"], "src", "m1_consts.h"))
    gh = H.GH(consts)
    R = H.Rng(GH2_SEED)
    lo, hi = 6378136.3 + 1.5e5, 6378136.3 + 2.0e7
    t23, t15, t31 = M.mpf(2) ** -23, M.mpf(2) ** -15, M.mpf(2) ** -31
    out = []
    for k in range(2 * N_EDGE):
        q = M.mpf(R.u())
        if k % 2 == 0:
            def target(A, B, q=q):
                top = min(t15 * A, t31 * B * (B + A) / A)
                return A + B - A * t23 * (top / (A * t23)) ** q
            out.append(H.gh_build(gh, R, "pen-out-AB", lo, hi, target))
        else:
            def target(A, B, q=q):
                top = min(t15 * A, t31 * B * (B - A) / A)
                return B - A + A * t23 * (top / (A * t23)) ** q
            out.append(H.gh_build(gh, R, "pen-out-BA", lo, hi, target))
    tw = lambda f: M.mpf(f.numerator) / f.denominator      # noqa: E731
    worst = M.mpf(0)
    for x in out:
        r, s = (x["x"], x["y"], x["z"]), (x["is0"], x["is1"], x["is2"])
        A, B, C, _d, _dn, rn = gh.geom(r, s)
        reg, inside, dist, xa, cb = gh.place(A, B, C)
        x["_A"], x["_B"], x["_C"] = A, B, C
        x["_region"], x["_inside"], x["_dist"] = reg, inside, dist
        x["_shell"] = (not inside) and dist >= tw(H.SHELL) * A
        x["_alt"] = rn - gh.re
        x["_nu"] = gh.nu(A, B, C)
        if x["tag"] == "pen-out-AB":
            d = (A + B) - C
            pa, pb = d * B / (A * (A + B)), d * A / (B * (A + B))
        else:
            d = C - (B - A)
            pa, pb = d * B / (A * (B - A)), d * A / (B * (B - A))
        x["_d"], x["_ma"], x["_mb"] = d, (1 - abs(xa)) if xa is not None else None, (1 - abs(cb)) if cb is not None else None
        if xa is not None:
            worst = max(worst, abs(x["_ma"] / pa - 1), abs(x["_mb"] / pb - 1))
        x["_pa"], x["_pb"] = pa, pb
    return out, gh, worst


def main():
    import mpmath as M
    ap = argparse.ArgumentParser()
    ap.add_argument("--cfg", required=True)
    a = ap.parse_args()
    cfg = H.cfg_load(a.cfg)
    cpu = i_lib.Cpu("o_gh2", cfg.get("cpu_ledger"))
    try:
        run(cfg, M)
    finally:
        cpu.close()


def run(cfg, M):
    log = i_lib.Log(cfg["logs"], "o3gh", SCRIPT, [CRIT], keep_dir=cfg["kept"],
                    modules=H.MODULES + [os.path.join(HERE, "o_harness.py")])
    degS = H.programs(cfg)["programs"]["S"]["degree"]
    gin, gh, worst = build(cfg, log)
    n = len(gin)
    tw = lambda f: M.mpf(f.numerator) / f.denominator      # noqa: E731
    # ---- before the data: the inputs' places
    low = min(x["_alt"] for x in gin)
    log.check(low >= 1.0e5, "inputs: every one at least 100 km above R_EARTH (lowest %.1f km); %d inputs" % (
        float(low) / 1e3, n))
    for x in gin:
        log.w("  input %s: altitude %.1f km, B/A %.1f, d/A %.4e (2^%.2f), 1 - |x/A| %.4e, 1 - |(C - x)/B| %.4e "
              "(band 2^-30 = %.4e), %s, %s, nearest edge %.4e A" % (
                  x["tag"], float(x["_alt"]) / 1e3, float(x["_B"] / x["_A"]), float(x["_d"] / x["_A"]),
                  float(M.log(x["_d"] / x["_A"], 2)), float(x["_ma"]) if x["_ma"] is not None else -1,
                  float(x["_mb"]) if x["_mb"] is not None else -1, float(tw(H.BAND)), x["_region"],
                  "inside the band" if x["_inside"] else "outside the band", float(x["_dist"] / x["_A"])))
    shell = [i for i in range(n) if gin[i]["_region"] == "penumbra" and gin[i]["_shell"]]
    log.check(len(shell) == n, "inputs: every one in the penumbra, outside the band and at least 2^-24 A from every edge "
              "(%d of %d)" % (len(shell), n))
    log.check(len(shell) >= 10, "inputs: %d penumbra inputs outside the band and at least 2^-24 A from every edge (at "
              "least 10, the plan's count for each region)" % len(shell))
    log.check(worst <= M.mpf(10) ** -3, "the analysis on every input: the first-order distances of x/A and (C - x)/B from "
              "+-1 equal the 100-digit values within a relative %.3e (at most 1e-3)" % float(worst))
    by_edge = {}
    for x in gin:
        if x["_ma"] is not None:
            by_edge.setdefault(x["tag"], []).append(x)
    for tag, xs in sorted(by_edge.items()):
        log.w("  %s: %d inputs, d/A from %.3e to %.3e; 1 - |(C - x)/B| from %.3e to %.3e; 1 - |x/A| from %.3e to %.3e" % (
            tag, len(xs), float(min(x["_d"] / x["_A"] for x in xs)), float(max(x["_d"] / x["_A"] for x in xs)),
            float(min(x["_mb"] for x in xs)), float(max(x["_mb"] for x in xs)), float(min(x["_ma"] for x in xs)),
            float(max(x["_ma"] for x in xs))))
    # C-O3's margin, before the data
    k100 = 1 + M.mpf(2) ** -100
    sb = [gh.re / M.sqrt(M.mpf(x["x"]) ** 2 + M.mpf(x["y"]) ** 2 + M.mpf(x["z"]) ** 2) for x in gin]
    mv = max(s * (k100 - 1) for s in sb) / (max(sb) * M.mpf(2) ** -200)
    log.check(mv >= 2 ** 20, "margin C-O3: rearth x (1 + 2^-100) moves sin B by %.3e of (g)'s tolerance (at least 2^20)"
              % float(mv))
    H.gh_write_inputs(cfg, gin, log)
    # ---- the data
    lanes_g = [{k: x[k] for k in H.M1_IN["shadow"]} for x in gin]
    lanes_h = [{k: x[k] for k in H.M1_IN["srp"]} for x in gin]
    keep = {}
    for fmt, kind in (("fp64", "cft64"), ("fp128", "cft128"), ("fp256", "cft256")):
        log.w("")
        log.w("== (g) and (h) at %s, M1 %s ==" % (fmt, kind))
        pg = H.part_program(cfg, "shadow", fmt, log, degS)
        ph = H.part_program(cfg, "srp", fmt, log, degS)
        lvg = [H.part_values(pg, "shadow", x) for x in lanes_g]
        lvh = [H.part_values(ph, "srp", x) for x in lanes_h]
        sg, _m, _o, hg, _i = H.part_run(pg, "o3gh2-%s" % pg.stem, lvg)
        sh_, _m, _o, hh, _i = H.part_run(ph, "o3gh2-%s" % ph.stem, lvh)
        Pg, Bg, Ph, Bh = sg[0][2], sg[0][3], sh_[0][2], sh_[0][3]
        kinds = [kind] + (["native64"] if fmt == "fp64" else [])
        Mg, Mh = {}, {}
        for kd in kinds:
            Mg[kd], hi, ho, _model = H.m1_kern(cfg, "shadow", kd, lanes_g, "o3gh2-m1-shadow-%s" % kd, nmax=degS)
            log.w("M1 shadow %s%s: inputs %s outputs %s; flags word %s" % (
                kd, " --cr" if H.cr_args(kd) else "", hi, ho, H.m1_flags_word(cfg, "o3gh2-m1-shadow-%s" % kd)))
            Mh[kd], hi, ho, _model = H.m1_kern(cfg, "srp", kd, lanes_h, "o3gh2-m1-srp-%s" % kd, nmax=degS)
            log.w("M1 srp %s%s: inputs %s outputs %s; flags word %s" % (
                kd, " --cr" if H.cr_args(kd) else "", hi, ho, H.m1_flags_word(cfg, "o3gh2-m1-srp-%s" % kd)))
        log.w("program: shadow segments %s, srp segments %s; marks %d and %d" % (
            hg["segs"], hh["segs"], sum(1 for b in Bg if b & 0x80), sum(1 for b in Bh if b & 0x80)))
        keep[fmt] = (pg, lvg, Pg, Mg)
        cg = H.Cmp(pg, fmt)
        # (g), every input
        dl = cg.diffs(Pg, Mg[kind])
        nz = sum(1 for (_i, _c, d, _a) in dl if d)
        if fmt in ("fp256", "fp128"):
            k = 200 if fmt == "fp256" else 80
            ok, wst, _over = H.rel_check(dl, 3, k)
            log.check(ok, "O3 (g) %s: |program - M1| <= 2^-%d of each component's largest |M1| on all %d inputs; largest "
                      "share %.3g; values differing %d of %d" % (fmt, k, n, wst, nz, len(dl)))
        else:
            for kd in kinds:
                med, big, nz2 = H.ulps64(pg, Pg, Mg[kd])
                log.w("  (g) binary64 against %s%s: ulps median %.3g largest %.3g (%d of %d differ)" % (
                    kd, " --cr" if H.cr_args(kd) else "", med, big, nz2, 3 * n))
        # (h), outside the band, at least 2^-24 A from every edge
        sides = [("program", ph, Ph)] + [("M1 " + kd, ph, Mh[kd]) for kd in kinds]
        bad, wnu = [], 0.0
        for i in shell:
            for nm, pp, vals in sides:
                fm = pp.vals.fm
                if not all(H.finite(pp.vals.sf, fm, b) for b in vals[i]):
                    bad.append((i, nm, "not finite"))
                    continue
                nu = pp.vals.value(vals[i][3])
                e = abs(M.mpf(nu.numerator) / nu.denominator - gin[i]["_nu"])
                wnu = max(wnu, float(e))
                if e > tw(H.NU_TOL):
                    bad.append((i, nm, "penumbra nu %r, mpmath %s" % (float(nu), M.nstr(gin[i]["_nu"], 12))))
            if Ph[i] != Mh[kind][i]:
                log.w("  lane %d (%s, %.3e A from an edge): program and M1 %s differ (finding, no criterion)" % (
                    i, gin[i]["tag"], float(gin[i]["_dist"] / gin[i]["_A"]), kind))
        for b in bad:
            log.w("  outside the band: lane %d %s: %s" % b)
        log.check(not bad, "O3 (h) %s outside the band, %d penumbra inputs at least 2^-24 A from every edge: finite on "
                  "every side, nu within 2^-4 of mpmath's (largest |nu - nu_mp| %.3e; sides %s)" % (
                      fmt, len(shell), wnu, ", ".join(s[0] for s in sides)))
        diffn = sum(1 for i in shell if Ph[i] != Mh[kind][i])
        log.w("  (h) %s: program and M1 %s differ on %d of %d inputs (no criterion)" % (fmt, kind, diffn, len(shell)))
        if fmt == "fp64":
            for kd in kinds:
                med, big, nz2 = H.ulps64(ph, [Ph[i] for i in shell], [Mh[kd][i] for i in shell])
                log.w("  (h) binary64 outside the band against %s%s: ulps median %.3g largest %.3g (%d of %d differ; "
                      "no criterion)" % (kd, " --cr" if H.cr_args(kd) else "", med, big, nz2, 4 * len(shell)))
        fg = [i for i in range(n) if Bg[i] & 0x01]
        fh = [i for i in range(n) if Bh[i] & 0x01]
        log.check(not fg and not fh, "O3 (g)(h) %s the invalid flag (lane byte bit 0) clear on every input: (g) %d raised, "
                  "(h) %d raised, of %d" % (fmt, len(fg), len(fh), n))
    # ---- the control, binary256
    pg, lvg, Pg, Mg = keep["fp256"]
    lv2 = [dict(d) for d in lvg]
    for d in lv2:
        d["rearth"] = H.scaled(pg, d["rearth"])
    segs, _m, _o, _h, _i = H.part_run(pg, "o3gh2-C-O3-%s" % pg.stem, lv2)
    dl = H.Cmp(pg, "fp256").diffs(segs[0][2], Mg["cft256"])
    ok = H.rel_check(dl, 3, 200)[0]
    log.check(not ok, "C-O3 (control) rearth x (1 + 2^-100), shadow fp256 on %d lanes: the criterion FAILS, as it must"
              % n)
    sys.exit(1 if log.close() else 0)


if __name__ == "__main__":
    main()
