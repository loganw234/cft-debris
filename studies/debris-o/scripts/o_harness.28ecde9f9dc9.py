"""o_harness.py - cft-debris DEBRIS-O: the gates' harness. It reads O0's programs (studies/debris-o/programs.json, which
its mode route writes from studies/debris-o/compiles.tsv by "The design" section 4), compiles their part systems, fills
their values, runs the driver, holds the executor to the reference interpreter (O2) and the programs to M1 (O3, O4),
and writes the logs. Standard library only where it runs on the box (modes box-*); the desktop's modes use the
archive's cft_golden (the reference interpreter and the golden softfloat) and mpmath.

cft-debris, MIT licence (see LICENSE at the repository root). A copy of tests/i_harness.py (DEBRIS-I's, 2026-11-23,
cft-debris's own, MIT), made by DEBRIS-O on 2026-12-07. Its changes:
  - the programs are O0's, S and F, each at its own degree, layout and depth (the manifest's), from tests/o_gen.py's
    sources (declared binary64; each compile names its format) and tests/o_vals.py's values;
  - every lane carries cram (Cr A/m, the seed's) beside bc; the shared lane params are all the others;
  - compiles go through tests/o_compile.py (one process, capped, one row in studies/debris-o/compiles.tsv);
  - M1's side is tests/o_m1i.c (kern's parts shadow and srp; --cr), and M1's native64 runs with --cr wherever the
    plan holds an agreement (O3, O4, O7); O6's rates keep I5's kinds (native64 without --cr);
  - the gates: O1 (mode o1), O2 (o2, o2parts), O3 (o3 for I2's parts (a) to (f); o3gh for (g) the shadow's geometry
    and (h) radiation pressure, the plan's section 6), O4 (o4d on the desktop; box-o4 on the box), O5 (o5), O6 (calib,
    box-o6), and the box's run folder (stage); DEBRIS-I's one-off modes are not carried.
DEBRIS-D's studies/debris-d/q2/q2_first_test.py (cft-debris's own, MIT) is the model of O2's comparison and its
marked-lane rule, as it was of I1's.

usage: python -I -B o_harness.py <mode> --cfg CFG.json [options]
  CFG.json names every path: repo, scratch, fp256 (the extracted archive), downloads, frame_table, test_seed, seed,
  bin (the folder of o_m1i and i_run), py (the desktop's Python), tools, ledger, bash, build_log, cpu_ledger. No path is
  written in this script.
"""
import argparse
import json
import math
import os
import struct
import subprocess
import sys
import time
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i_lib  # noqa: E402  (DEBRIS-I's, reused unchanged)
import o_vals as V  # noqa: E402

SCRIPT = os.path.abspath(__file__)
MODULES = [os.path.join(HERE, m) for m in ("o_vals.py", "o_gen.py", "i_lib.py", "o_compile.py")]
WIDTH = V.ESZ
STEPS_SEG = 40
DEPTH = 512             # the part systems' depth (sw:512); a program's own is its manifest's
TARGET = "sw:512"
OWN = ("bc", "cram")    # each lane's own lane params, from the seed; every other lane param is shared by the run
LAYOUTS = {"LF": "bank:bands,scal,srpc;lane:grav,de,frame",      # O0's three layouts (tests/o_probe.py)
           "L1": "bank:grav,bands,scal,srpc;lane:de,frame",
           "L2": "bank:grav,scal,srpc;lane:bands,de,frame"}
M1EXE = "o_m1i"


def cfg_load(path):
    c = json.load(open(path, "rb"))
    for k in ("repo", "scratch", "fp256", "downloads", "frame_table", "test_seed", "seed", "bin", "py"):
        if k not in c:
            raise SystemExit("cfg: %s missing" % k)
    c["logs"] = os.path.join(c["repo"], "studies", "debris-o", "logs")
    c["kept"] = os.path.join(c["repo"], "studies", "debris-o", "scripts")
    c["systems"] = os.path.join(c["repo"], "studies", "debris-o", "systems")
    c["programs"] = os.path.join(c["repo"], "studies", "debris-o", "programs.json")
    c["work"] = os.path.join(c["scratch"], "work")
    c["img"] = os.path.join(c["scratch"], "images")
    for k in ("work", "img", "systems"):
        os.makedirs(c[k], exist_ok=True)
    return c


def exe(cfg, name):
    p = os.path.join(cfg["bin"], name)
    return p + ".exe" if sys.platform == "win32" else p


def m1env(cfg):
    e = dict(os.environ)
    d = cfg["downloads"].replace("\\", "/")
    e["M1_DOWNLOADS"] = d if d.endswith("/") else d + "/"
    return e


def cr_args(kind):
    """M1's native kinds with libcft's exp, sin, cos, asin and acos (--cr), the plan's section 7: native64 only."""
    return ["--cr"] if kind == "native64" else []


# ------------------------------------------------------------------ systems and compiles

def gen_system(cfg, kind, name=None, **kw):
    """Write a generated source into studies/debris-o/systems/ (data-free, declared binary64: each compile names its
    format) and return (path, info, stem). A source is never overwritten with other bytes."""
    import o_gen
    if kind == "program":
        N, lay = kw["degree"], kw["layout"]
        text, info = o_gen.program(N, "fp64", 28, V.DM, V.DO, LAYOUTS[lay], True)
        stem = name or "program-d%d-%s" % (N, lay)
    else:
        N, plant = kw["degree"], kw.get("plant")
        text, info = o_gen.part(kind, N, "fp64", 28, V.DM, V.DO, plant)
        stem = name or "part-%s-d%d%s" % (kind, N, ("-" + plant) if plant else "")
    path = os.path.join(cfg["systems"], stem + ".cftl")
    data = text.encode("ascii")
    if os.path.exists(path) and open(path, "rb").read() != data:
        raise SystemExit("%s exists with other bytes: a source is never overwritten" % path)
    if not os.path.exists(path):
        o_gen.write(path, text, info)
    return path, info, stem


def compile_sys(cfg, src, fmt, target, stem, steps=STEPS_SEG, cap=600.0, log=None, probe="O-part"):
    """cftc at the pin on one source, through tests/o_compile.py (one process, capped in CPU-s by cycles): one row in
    studies/debris-o/compiles.tsv whatever the result; the compile's own lines (source and image SHA-256) logged."""
    cmd = [cfg["py"], "-I", "-B", os.path.join(HERE, "o_compile.py"), "--fp256", os.path.join(cfg["fp256"], "python"),
           "--repo", cfg["repo"], "--src", src, "--fmt", fmt, "--target", target, "--stem", stem, "--img", cfg["img"],
           "--cap", "%.0f" % cap, "--probe", probe, "--steps", str(steps)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    out = [ln for ln in (r.stdout + r.stderr).strip().splitlines() if ln.strip()]
    if log:
        for ln in out:
            log.w("  " + ln.replace(cfg["repo"].replace("\\", "/"), "<repo>").replace(cfg["repo"], "<repo>"))
    man = None
    if r.returncode == 0:
        man = json.load(open(os.path.join(cfg["img"], stem + ".manifest.json"), "rb"))
    return r.returncode, man, {"result": out[-1] if out else ""}


def need_image(cfg, src, fmt, stem, log, target=TARGET, cap=600.0, probe="O-part", compile_ok=True):
    """The image of src at fmt, compiled once: reuse an image whose manifest names this source's SHA-256."""
    mp = os.path.join(cfg["img"], stem + ".manifest.json")
    if os.path.exists(mp):
        man = json.load(open(mp, "rb"))
        if man["source"]["sha256"] == i_lib.sha256_file(src) and man["format"] == fmt and \
                man["target"]["name"] == target:
            log.w("image %s: reused (manifest names source %s); image %s" % (
                stem, man["source"]["sha256"], i_lib.sha256_file(os.path.join(cfg["img"], stem + ".cftp"))))
            return man
    if not compile_ok:
        raise SystemExit("image %s is not compiled: a program's compile is O0's, never this harness's" % stem)
    rc, man, row = compile_sys(cfg, src, fmt, target, stem, cap=cap, log=log, probe=probe)
    if rc != 0:
        raise SystemExit("compile of %s: %s" % (stem, row["result"]))
    return man


def programs(cfg):
    return json.load(open(cfg["programs"], "rb"))


def get_program(cfg, P, fmt, log):
    """Program P (S or F) at fmt: O0's source (checked by its SHA-256) and O0's image (never compiled here)."""
    pr = programs(cfg)["programs"][P]
    src, info, _s = gen_system(cfg, "program", degree=pr["degree"], layout=pr["layout"])
    if i_lib.sha256_file(src) != pr["source_sha256"]:
        raise SystemExit("program %s: the source is not programs.json's" % P)
    stem = pr["images"].get(fmt)
    if not stem:
        raise SystemExit("program %s has no image at %s in programs.json" % (P, fmt))
    man = need_image(cfg, src, fmt, stem, log, target=pr["target"], compile_ok=False)
    prog = Program(cfg, src, info, man, fmt, stem)
    prog.name = P
    return prog


# ------------------------------------------------------------------ the route (the plan's "The design" section 4)

ROUTE_CRIT = """route: "The design" section 4, applied to O0's records (studies/debris-o/compiles.tsv), fixed before O0:
 route A when (a) (the full model, degree 20, layout LF, binary64, sw:2048) compiled: F is the full model at sw:2048;
 route B when (a) was refused or not determined at its cap: F is the highest degree (b) compiled (layout LF, binary64,
    sw:2048); while (a) runs, route B's F is built (marked provisional) and set aside if (a) then compiles;
 S is the highest degree (c) compiled at binary256 at sw:512; if L1 and L2 reach the same degree, L1;
 if (b) compiled no degree, F is not built; if F's degree is not above S's, only S is built; if (c) compiled degree 7
    in neither layout, S is not built.
 Each program's images are the rows of compiles.tsv that compiled its source (by SHA-256) for its target, one a format
 (the latest). Only a compile that compiled shows that a degree fits; refused and not determined are reported as they
 came."""


def read_compiles(repo):
    import csv
    with open(os.path.join(repo, "studies", "debris-o", "compiles.tsv"), newline="", encoding="ascii") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def src_meta(cfg, rel):
    p = os.path.join(cfg["repo"], rel)
    info = json.load(open(p + ".json", "rb"))
    return p, info


def mode_route(cfg, a):
    log = i_lib.Log(cfg["logs"], "route", SCRIPT, [ROUTE_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    rows = read_compiles(cfg["repo"])
    log.w("compiles.tsv SHA-256 %s, %d rows" % (i_lib.sha256_file(os.path.join(cfg["repo"], "studies", "debris-o",
                                                                                "compiles.tsv")), len(rows)))

    def deg(r):
        return json.load(open(os.path.join(cfg["repo"], r["source"] + ".json"), "rb"))["degree"]

    def lay(r):
        return r["stem"].split("-")[2]
    ra = [r for r in rows if r["probe"] == "O0(a)"]
    if not ra:
        route, a_res = "B-provisional", "(a) has no row yet: it is running"
    elif ra[-1]["result"] == "compiled":
        route, a_res = "A", "(a) compiled"
    else:
        route, a_res = "B", "(a): %s" % ra[-1]["result"][:200]
    log.w("O0 (a): %s -> route %s" % (a_res, route))
    rb = [r for r in rows if r["probe"] == "O0(b)"]
    for r in rb:
        log.w("O0 (b) d%d: %s, %s CPU-s by cycles" % (deg(r), r["result"][:160], r["cpu_cycles_s"]))
    rc = [r for r in rows if r["probe"] == "O0(c)"]
    for r in rc:
        log.w("O0 (c) d%d %s %s: %s, %s CPU-s by cycles" % (deg(r), lay(r), r["format"], r["result"][:160],
                                                         r["cpu_cycles_s"]))
    progs = {}
    # S
    best = {}
    for r in rc:
        if r["format"] == "fp256" and r["result"] == "compiled":
            best[lay(r)] = max(best.get(lay(r), 0), deg(r))
    if best.get("L1", 0) < 7 and best.get("L2", 0) < 7:
        log.w("S: degree 7 compiled in neither layout: S is not built")
    else:
        top = max(best.values())
        sl = "L1" if best.get("L1") == top else "L2"
        progs["S"] = {"degree": top, "layout": sl, "target": "sw:512", "depth": 512}
        log.w("S: degree %d, layout %s (L1 reached %s, L2 %s)" % (top, sl, best.get("L1"), best.get("L2")))
    # F
    if route == "A":
        progs["F"] = {"degree": 20, "layout": "LF", "target": "sw:2048", "depth": 2048}
    else:
        db = [deg(r) for r in rb if r["result"] == "compiled"]
        if not db:
            log.w("F: (b) compiled no degree: F is not built")
        else:
            progs["F"] = {"degree": max(db), "layout": "LF", "target": "sw:2048", "depth": 2048}
    if "F" in progs and "S" in progs and progs["F"]["degree"] <= progs["S"]["degree"]:
        log.w("F: degree %d is not above S's %d: only S is built" % (progs["F"]["degree"], progs["S"]["degree"]))
        del progs["F"]
    for P, pr in progs.items():
        src, info, _s = gen_system(cfg, "program", degree=pr["degree"], layout=pr["layout"])
        pr["source"] = os.path.relpath(src, cfg["repo"]).replace("\\", "/")
        pr["source_sha256"] = i_lib.sha256_file(src)
        pr["images"] = {}
        for r in rows:
            if r["source_sha256"] == pr["source_sha256"] and r["target"] == pr["target"] and r["result"] == "compiled":
                pr["images"][r["format"]] = r["stem"]
        for fmt, stem in sorted(pr["images"].items()):
            man = json.load(open(os.path.join(cfg["img"], stem + ".manifest.json"), "rb"))
            if man["source"]["sha256"] != pr["source_sha256"] or man["target"]["scratch_depth"] != pr["depth"]:
                raise SystemExit("image %s: its manifest is not the program's" % stem)
            pr.setdefault("cftp_sha256", {})[fmt] = i_lib.sha256_file(os.path.join(cfg["img"], stem + ".cftp"))
        log.w("%s: degree %d, layout %s (%s), %s; source %s SHA-256 %s; images %s" % (
            P, pr["degree"], pr["layout"], LAYOUTS[pr["layout"]], pr["target"], pr["source"], pr["source_sha256"],
            "; ".join("%s %s (%s)" % (f, s, pr["cftp_sha256"][f]) for f, s in sorted(pr["images"].items()))))
    out = {"route": route, "a": a_res, "programs": progs, "written": time.strftime("%Y-%m-%d %H:%M:%S %z")}
    p = cfg["programs"]
    n = 1
    while os.path.exists(p):                # programs.json is replaced only after its last version is kept
        kept = os.path.join(os.path.dirname(p), "programs.%03d.json" % n)
        if not os.path.exists(kept):
            os.replace(p, kept)
            log.w("the earlier programs.json kept as %s" % os.path.basename(kept))
            break
        n += 1
    with open(p, "w", encoding="ascii", newline="\n") as f:
        json.dump(out, f, indent=1, sort_keys=True)
        f.write("\n")
    log.w("programs.json SHA-256 %s: route %s, programs %s" % (i_lib.sha256_file(p), route, sorted(progs)))
    sys.exit(1 if log.close() else 0)


FWIDE_CRIT = """fwide: F's binary128 and binary256 compiles on route B ("The design" section 4): each capped at twice the CPU time
(by cycles) of F's binary64 compile in compiles.tsv, and at least 600 CPU-s; one compile at a time, each one process
(tests/o_compile.py). A format refused or not determined is reported as it came, and F's gates run at the formats that
compiled."""


def mode_fwide(cfg, a):
    log = i_lib.Log(cfg["logs"], "fwide", SCRIPT, [FWIDE_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    pj = programs(cfg)
    if not pj["route"].startswith("B") or "F" not in pj["programs"]:
        raise SystemExit("fwide is route B's, with an F")
    pr = pj["programs"]["F"]
    rows = read_compiles(cfg["repo"])
    r64 = [r for r in rows if r["stem"] == pr["images"]["fp64"]][-1]
    cap = max(2.0 * float(r64["cpu_cycles_s"]), 600.0)
    log.w("F: degree %d, %s; binary64's compile %s took %s CPU-s by cycles: each cap %.0f CPU-s" % (
        pr["degree"], pr["target"], r64["stem"], r64["cpu_cycles_s"], cap))
    src = os.path.join(cfg["repo"], pr["source"])
    for fmt in [f for f in a.formats.split(",") if f in ("fp128", "fp256")]:
        stem = "fB-d%d-%s-%s-%s" % (pr["degree"], pr["layout"], fmt, pr["target"].replace(":", ""))
        log.w("%s start %s, cap %.0f CPU-s" % (time.strftime("%H:%M:%S"), stem, cap))
        rc, man, row = compile_sys(cfg, src, fmt, pr["target"], stem, cap=cap, log=log, probe="F route B")
        log.w("%s end %s: exit %d (0 compiled, 3 refused, 9 not determined at the cap)" % (
            time.strftime("%H:%M:%S"), stem, rc))
    sys.exit(1 if log.close() else 0)


# ------------------------------------------------------------------ the frame (M1's) and a run's values

def stage_times(T0, T1):
    return [T0 + Fraction(15, 2) * j for j in range(int((T1 - T0) / Fraction(15, 2)) + 1)]


def m1_frames(cfg, times, tag):
    """M1's frame_at at cft256 at each time (m1i frames): {t: [12 Fractions]}."""
    tp = os.path.join(cfg["work"], "%s.times.txt" % tag)
    op = os.path.join(cfg["work"], "%s.frames.txt" % tag)
    with open(tp, "w", newline="\n") as f:
        for t in times:
            f.write(float(t).hex() + "\n")
            if Fraction(float(t)) != t:
                raise SystemExit("a time not exact in binary64")
    r = subprocess.run([exe(cfg, M1EXE), "frames", "cft256", "--table", cfg["frame_table"], "--times", tp, "--out", op],
                       capture_output=True, text=True, env=m1env(cfg))
    if r.returncode:
        raise SystemExit("m1i frames: %s" % r.stderr)
    return V.read_frames(op)


class Program:
    """A compiled system with its slots and its static values at one format."""

    def __init__(self, cfg, src, info, man, fmt, stem):
        self.cfg, self.src, self.info, self.man, self.fmt, self.stem = cfg, src, info, man, fmt, stem
        _m, self.bank_slot, self.scr_slot, self.nscr, self.nstate = V.manifest_slots(
            os.path.join(cfg["img"], stem + ".manifest.json"))
        self.esz = WIDTH[fmt]
        self.base_bank = open(os.path.join(cfg["img"], stem + ".bank"), "rb").read()
        self.nconst = len(self.base_bank) // self.esz
        self.lane_names = [e["name"] for e in man["scratch"]["layout"] if e["kind"] != "state"]
        self.state_names = [e["name"] for e in man["scratch"]["layout"] if e["kind"] == "state"]
        self.vals = V.Vals(os.path.join(cfg["fp256"], "python"), fmt, cfg["downloads"],
                           os.path.join(cfg["repo"], "src", "m1_consts.h"), max(info.get("degree", 2), 2))
        self._graph = None
        self.depth = man["target"]["scratch_depth"]
        self.name = None

    def graph(self):
        if self._graph is None:
            sys.path.insert(0, os.path.join(self.cfg["fp256"], "python"))
            from cft_golden import lang
            self.lang = lang
            self._graph = lang.compile_text(open(self.src, "rb").read(), os.path.basename(self.src), self.fmt).graph
            if [p[0] for p in self._graph.param] != self.info["params"] or \
                    [x[0] for x in self._graph.lane] != self.info["lanes"]:
                raise SystemExit("the graph's params are not the generator's")
        return self._graph

    def run_values(self, T0, fit):
        """Every value of a run starting at T0: the static ones, DE421's block at T0 and the frame's fit."""
        v = dict(self.vals.v)
        de, where = self.vals.de_block(T0)
        v.update(de)
        if fit is not None:
            v.update(self.vals.frame_block(fit))
        return v, where

    def bank_params(self, v):
        return {name: v[name] for name in self.bank_slot}

    def bank(self, v):
        return V.bank_bytes(self.base_bank, self.esz, self.bank_slot, v)


def enc(prog, x):
    return prog.vals.q(Fraction(x))


def is_nan(fm, bits, sf):
    return sf.is_nan(fm, bits)


def same(prog, a, b):
    """The NaN rule: equal bits, or both NaN."""
    sf = prog.vals.sf
    return all((x == y) or (sf.is_nan(prog.vals.fm, x) and sf.is_nan(prog.vals.fm, y)) for x, y in zip(a, b))


def lanes_init(prog, rows, T0, extra=None):
    """INIT: each lane's state (t, then the seed's x..vz) and lane params (bc and cram from the seed's row; shared
    ones 0). rows are the seed's rows (idx, T_s, [6], bc, cram)."""
    out = []
    for k, row in enumerate(rows):
        st = [enc(prog, T0)] + [enc(prog, Fraction(x)) for x in row[2]]
        lp = []
        for nm in prog.lane_names:
            if nm == "bc":
                lp.append(enc(prog, Fraction(row[3])))
            elif nm == "cram":
                lp.append(enc(prog, Fraction(row[4])))
            elif extra and nm in extra[k]:
                lp.append(extra[k][nm])
            else:
                lp.append(0)
        out.append(st + lp)
    return out


def run_driver(prog, tag, runs_spec, init, n):
    """Write RUNS and INIT, run i_run, read the segments and marks."""
    cfg = prog.cfg
    shared = [prog.scr_slot[nm] for nm in prog.lane_names if nm in runs_spec[0]["shared"]]
    shared_names = [nm for nm in prog.lane_names if nm in runs_spec[0]["shared"]]
    runs = []
    tslot = prog.scr_slot.get("t")
    for r in runs_spec:
        runs.append((r["nseg"], tslot if r.get("t_enc") is not None else None, r.get("t_enc") or 0, r["bank"],
                     [r["shared"][nm] for nm in shared_names]))
    rp = os.path.join(cfg["work"], tag + ".runs.bin")
    ip = os.path.join(cfg["work"], tag + ".init.bin")
    V.write_runs(rp, prog.esz, prog.nconst, prog.nscr, prog.nstate, shared, runs)
    V.write_init(ip, prog.esz, init)
    pre = os.path.join(cfg["work"], tag)
    r = subprocess.run([exe(cfg, "i_run"), "run", "--image", os.path.join(cfg["img"], prog.stem + ".cftp"), "--runs", rp,
                        "--init", ip, "--lanes", str(n), "--depth", str(prog.depth), "--out", pre],
                       capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("i_run %s: exit %d: %s" % (tag, r.returncode, r.stderr))
    segs = V.read_segs(pre + ".seg.bin", n, prog.nstate, prog.esz)
    marks = V.read_marks(pre + ".marks.bin", prog.nscr, prog.nstate, prog.esz)
    return segs, marks, r.stdout, {"runs": i_lib.sha256_file(rp), "init": i_lib.sha256_file(ip),
                                   "segs": i_lib.sha256_file(pre + ".seg.bin")}


FIT_CACHE = {}


def program_runs_spec(prog, T_starts, nseg, log=None):
    """Each run's bank, shared lane params and t: values at T0, the frame fitted over the run's stage times."""
    spec = []
    for T0 in T_starts:
        T1 = T0 + STEPS_SEG * 15 * nseg
        if (T0, T1) in FIT_CACHE:          # the fit is exact rationals: the same block's fit serves every format
            fit = FIT_CACHE[(T0, T1)]
        else:
            times = stage_times(T0, T1)
            fr = m1_frames(prog.cfg, times, "%s-frame-%d" % (prog.stem, int(T0)))
            fit = FIT_CACHE[(T0, T1)] = V.frame_fit(T0, T1, fr)
        v, where = prog.run_values(T0, fit)
        shared = {nm: v[nm] for nm in prog.lane_names if nm not in OWN}
        spec.append({"T0": T0, "nseg": nseg, "bank": prog.bank(v), "shared": shared, "values": v,
                     "t_enc": enc(prog, T0), "where": where, "fit": fit})
        if log:
            log.w("run at t = %s s: DE421 %s; frame fit over %d stage times, tc %s"
                  % (T0, " ".join("%s rec %d sub %d" % (k, w[0], w[1]) for k, w in where.items()),
                     len(stage_times(T0, T1)), fit["tc"]))
    return spec


def interp_lane(prog, state, lane_vals, bankv, steps):
    """lang.run of one lane: (state, flags)."""
    g = prog.graph()
    rr = prog.lang.run(g, [state], steps, lane_params=[lane_vals], param_bits=bankv)
    return rr.states[0], int(rr.flags)


def lane_vector(prog, spec_run, init_lane):
    """The lane params as the driver writes them at a run's start: the shared ones, the lane's own from INIT."""
    out = []
    for j, nm in enumerate(prog.lane_names):
        out.append(spec_run["shared"][nm] if nm in spec_run["shared"] else init_lane[prog.nstate + j])
    return out


# ------------------------------------------------------------------ O2 (I1)

O2_CRIT = """O2 (DEBRIS-I's I1, for each program): the program against its definition (cftc's reference interpreter, lang.run, at
cft-fp256 9e8ff270). Runs: 16 lanes (8 for a program deeper than sw:512), the test seed's indices 0.. at its T_s
(2026-11-17 00:00 TDB), 160 steps of 15 s in two runs of 80, each run two segments of 40; each run's values (DE421's
sub-interval at the run's start, the frame's fit over the run's own 161 stage times) filled by the driver; bc and cram
each lane's own, from the seed; the state carried across the run boundary, every shared lane param rewritten.
(a) after every segment, every unmarked lane's state equals lang.run's from the same boundary state with the same
    values, bit for bit (the NaN rule: NaN results agree as NaNs), and its lane byte has [7:5] clear and [4:0] equal to
    lang.run's five flags for that lane and segment; a marked lane (bit 7) is replayed by lang.run, its guess counted and
    compared, never required, and the replay's state carried on;
(b) t at every boundary equals the run's start + 600 s x the segment, exactly;
(c) every mark is counted, by run and segment.
C3 (control): lang.run on lanes 0 and 1 for the first segment with GM's encoding one up (as the run's value) must differ
    from the executor's unplanted state in at least one value; identical = control FAILED.
C4 (control, binary64 only): the executor's run 1, segment 1 given the Moon's coefficients of the following sub-interval
    must change every lane's state; any lane unchanged = control FAILED.
S at binary32, binary64, binary128 and binary256; F at binary64, binary128 and binary256 (the plan's section 11)."""


def mode_o2(cfg, a):
    P = a.program
    fmts = a.formats.split(",")
    pr = programs(cfg)["programs"][P]
    nl = a.nlanes or (16 if pr["depth"] <= 512 else 8)
    smoke = a.nruns != 2
    log = i_lib.Log(cfg["logs"] if not smoke else cfg["work"], ("o2_%s" if not smoke else "o2smoke_%s") % P,
                    SCRIPT, [O2_CRIT], keep_dir=cfg["kept"] if not smoke else None, modules=MODULES)
    rows = V.read_seed(cfg["test_seed"])
    log.w("test seed %s sha256 %s: %d objects, T_s %s" % (os.path.basename(cfg["test_seed"]),
                                                         i_lib.sha256_file(cfg["test_seed"]), len(rows), rows[0][1]))
    lanes = rows[:nl]
    T_s = Fraction(rows[0][1])
    for fmt in fmts:
        log.w("")
        log.w("== O2 %s at %s: degree %d, layout %s, %s, %d lanes ==" % (P, fmt, pr["degree"], pr["layout"],
                                                                        pr["target"], nl))
        prog = get_program(cfg, P, fmt, log)
        log.w("source %s sha256 %s; image %s.cftp sha256 %s; depth %d" % (
            os.path.relpath(prog.src, cfg["repo"]).replace("\\", "/"), i_lib.sha256_file(prog.src), prog.stem,
            i_lib.sha256_file(os.path.join(cfg["img"], prog.stem + ".cftp")), prog.depth))
        spec = program_runs_spec(prog, [T_s, T_s + 1200][:a.nruns], 2 if a.nruns == 2 else 1, log)
        init = lanes_init(prog, lanes, T_s)
        segs, marks, out, hashes = run_driver(prog, "o2-%s" % prog.stem, spec, init, len(lanes))
        log.w("driver: runs %s init %s segments %s" % (hashes["runs"], hashes["init"], hashes["segs"]))
        for ln in out.splitlines():
            if ln.startswith("seg ") or ln.startswith("REPORT"):
                log.w("  " + ln)
        t0 = time.process_time()
        ok_a, ok_b, nmark, wrong = True, True, 0, 0
        cur = [list(init[k][:prog.nstate]) for k in range(len(lanes))]
        si = 0
        for ri, run in enumerate(spec):
            bankv = prog.bank_params(run["values"])
            for s in range(1, run["nseg"] + 1):
                r_, s_, st, lb = segs[si]
                si += 1
                if (r_, s_) != (ri, s):
                    raise SystemExit("segment order")
                t_expect = enc(prog, run["T0"] + 600 * s)
                for k in range(len(lanes)):
                    lv = lane_vector(prog, run, init[k])
                    ref, fl = interp_lane(prog, cur[k], lv, bankv, STEPS_SEG)
                    byte = lb[k]
                    if byte & 0x80:
                        nmark += 1
                        if not same(prog, st[k], ref):
                            wrong += 1
                        log.w("  mark: run %d segment %d lane %d (test seed index %d); guess %s" % (
                            ri + 1, s, k, lanes[k][0], "equal" if same(prog, st[k], ref) else "WRONG"))
                        cur[k] = ref
                        continue
                    if not same(prog, st[k], ref):
                        ok_a = False
                        log.w("  (a) run %d segment %d lane %d: the state differs from lang.run's" % (ri + 1, s, k))
                    if (byte & 0xE0) or (byte & 0x1F) != (fl & 0x1F):
                        ok_a = False
                        log.w("  (a) run %d segment %d lane %d: lane byte 0x%02x, lang.run flags 0x%02x" % (
                            ri + 1, s, k, byte, fl))
                    if st[k][0] != t_expect:
                        ok_b = False
                    cur[k] = st[k]
        log.w("lang.run: %d lane-segments of %d steps in %.1f CPU-s (process time)" % (
            len(lanes) * si, STEPS_SEG, time.process_time() - t0))
        log.check(ok_a, "O2 %s %s (a) every lane equals lang.run bit for bit, states and lane flags, %d segments x %d "
                  "lanes" % (P, fmt, si, len(lanes)))
        log.check(ok_b, "O2 %s %s (b) t exact at every boundary" % (P, fmt))
        log.w("O2 %s %s (c) marks: %d in %d lane-segments (driver's file: %d); wrong guesses %d" % (
            P, fmt, nmark, len(lanes) * si, len(marks), wrong))
        log.check(nmark == len(marks), "O2 %s %s (c) every mark the lane bytes show is in the driver's marks file" % (
            P, fmt))
        # C3: GM one up, lanes 0 and 1, the first segment
        bankv = prog.bank_params(spec[0]["values"])
        gm_bits = bankv.get("gm", None)
        if gm_bits is None:
            raise SystemExit("C3: gm is not in the bank of %s" % prog.stem)
        planted = dict(bankv)
        planted["gm"] = gm_bits + 1
        nd = 0
        for k in (0, 1):
            ref, _fl = interp_lane(prog, list(init[k][:prog.nstate]), lane_vector(prog, spec[0], init[k]), planted,
                                   STEPS_SEG)
            nd += sum(1 for x, y in zip(ref, segs[0][2][k]) if x != y)
        log.w("C3: GM's encoding 0x%x -> 0x%x; %d of %d values differ from the executor's" % (
            gm_bits, gm_bits + 1, nd, 2 * prog.nstate))
        log.check(nd > 0, "O2 %s %s C3 (control) the planted interpreter differs from the executor" % (P, fmt))
        # C4: the Moon's next sub-interval, binary64
        if fmt == "fp64":
            r0 = dict(spec[0])
            where = r0["where"]["mo"]
            nxt = prog.vals.de.coeffs(V.SER["mo"], *(prog.vals.de.locate(V.SER["mo"], where[3])[:2]))
            sh = dict(r0["shared"])
            for c in range(3):
                for i, x in enumerate(nxt[c]):
                    sh["mo%d_%d" % (c, i)] = prog.vals.b64(x)
            r0["shared"] = sh
            r0["nseg"] = 1
            segs4, _m4, _o4, _h4 = run_driver(prog, "o2-%s-c4" % prog.stem, [r0], init, len(lanes))
            changed = sum(1 for k in range(len(lanes)) if segs4[0][2][k] != segs[0][2][k])
            log.w("C4: the Moon's coefficients of the sub-interval from %s s; %d of %d lanes changed" % (
                where[3], changed, len(lanes)))
            log.check(changed == len(lanes), "O2 %s %s C4 (control) every lane's state changed" % (P, fmt))
    sys.exit(1 if log.close() else 0)


# ------------------------------------------------------------------ the part systems: inputs and values

B_MOON = Fraction(3024000)      # 2026-11-20 00:00 TDB, a Moon sub-interval boundary of DE421 (s from JD 2461329.5)
I2_SEED = 0x44454252495332      # the PRNG's seed for I2's inputs, fixed before any data


class Rng:
    """DEBRIS-E's splitmix64 and its draws (tests/m1run.c), in Python."""

    def __init__(self, seed):
        self.s = seed & 0xFFFFFFFFFFFFFFFF

    def u64(self):
        self.s = (self.s + 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF
        z = self.s
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & 0xFFFFFFFFFFFFFFFF
        return z ^ (z >> 31)

    def u(self):
        return (self.u64() >> 11) * 2.0 ** -53

    def rng(self, a, b):
        return a + (b - a) * self.u()

    def dir(self, rad):
        import math
        zz = 2.0 * self.u() - 1.0
        ph = 6.283185307179586 * self.u()
        sq = math.sqrt(1.0 - zz * zz)
        return [rad * sq * math.cos(ph), rad * sq * math.sin(ph), rad * zz]


def i2_inputs(cfg, n_rand=936):
    """I2's inputs (binary64), fixed before the data: for each part, n_rand lanes by DEBRIS-E's E1 recipes and the test
    seed's 64; (d) 1,000 stage times about the Moon's boundary; (e) I3's desktop stage times and 100 blocks x 10."""
    rows = V.read_seed(cfg["test_seed"])
    T_s = Fraction(rows[0][1])
    R = Rng(I2_SEED)
    out = {}
    # (a), (b): |r| 6,600 to 8,000 km, direction uniform (E1's grav); then the seed's r
    out["central"] = [{"x": a[0], "y": a[1], "z": a[2]} for a in (R.dir(R.rng(6.6e6, 8.0e6)) for _ in range(n_rand))]
    out["central"] += [{"x": r[2][0], "y": r[2][1], "z": r[2][2]} for r in rows]
    out["grav"] = [{"rbx": a[0], "rby": a[1], "rbz": a[2]} for a in (R.dir(R.rng(6.6e6, 8.0e6)) for _ in range(n_rand))]
    out["grav"] += [{"rbx": r[2][0], "rby": r[2][1], "rbz": r[2][2]} for r in rows]
    # (c): r as (b); the Sun 1.47e11 to 1.52e11 m and the Moon 3.56e8 to 4.07e8 m away, directions uniform (E1's third);
    # the seed's 64 lanes with their own r and M1's Sun and Moon at T_s (filled by the caller from m1i kern bodies)
    td = []
    for _ in range(n_rand):
        a, sn, mn = R.dir(R.rng(6.6e6, 8.0e6)), R.dir(R.rng(1.47e11, 1.52e11)), R.dir(R.rng(3.56e8, 4.07e8))
        td.append({"x": a[0], "y": a[1], "z": a[2], "is0": sn[0], "is1": sn[1], "is2": sn[2],
                   "im0": mn[0], "im1": mn[1], "im2": mn[2]})
    out["tides"] = td
    out["tides_seed_r"] = [r[2][:3] for r in rows]
    # (f): 100 to 1,100 km up, v 7.0 to 8.0 km/s, directions uniform, bc 0.002 to 0.05 m2/kg (E1's drag)
    dr = []
    for _ in range(n_rand):
        a, v, bc = R.dir(6378136.3 + R.rng(1.0e5, 1.1e6)), R.dir(R.rng(7.0e3, 8.0e3)), R.rng(0.002, 0.05)
        dr.append({"x": a[0], "y": a[1], "z": a[2], "vx": v[0], "vy": v[1], "vz": v[2], "bc": bc})
    dr += [{"x": r[2][0], "y": r[2][1], "z": r[2][2], "vx": r[2][3], "vy": r[2][4], "vz": r[2][5], "bc": r[3]} for r in rows]
    out["drag"] = dr
    # (d): 500 stage times in [B - 2 d, B), 499 in (B, B + 2 d], and B itself; multiples of 7.5 s
    ts = []
    for _ in range(500):
        ts.append(B_MOON - Fraction(15, 2) * (1 + int(R.u() * 23039)))
    for _ in range(499):
        ts.append(B_MOON + Fraction(15, 2) * (1 + int(R.u() * 23039)))
    ts.append(B_MOON)
    out["bodies"] = [{"t": t} for t in ts]
    # (e): every stage time of I3's desktop runs (2 hours from DEBRIS-H's T_s, each run its own block), then 100 hour
    # blocks across the frame table's window, 10 stage times in each
    srows_t = Fraction(V.read_seed(cfg["seed"])[0][1])
    fe = []
    for b in range(2):
        T0 = srows_t + 3600 * b
        for t in stage_times(T0, T0 + 3600):
            fe.append({"t": t, "block": (T0, T0 + 3600)})
    ft = V.read_ftab(cfg["frame_table"])
    lo = int((Fraction(ft["t0"]) + 3 * Fraction(ft["h"])) / 3600) + 1
    hi = int((Fraction(ft["t0"]) + (ft["nk"] - 4) * Fraction(ft["h"])) / 3600) - 2
    for _ in range(100):
        T0 = Fraction(3600 * (lo + int(R.u() * (hi - lo))))
        for _k in range(10):
            fe.append({"t": T0 + Fraction(15, 2) * int(R.u() * 481), "block": (T0, T0 + 3600)})
    out["frame"] = fe
    out["_T_s"] = T_s
    return out


def part_values(prog, part, inp, fits=None, de_cache=None):
    """A part lane's lane params (name -> encoding): its inputs and its data."""
    vv = prog.vals
    d = {}
    for k, x in inp.items():
        if k not in ("block", "tag"):
            d[k] = enc(prog, Fraction(x))
    if part in ("central", "tides", "grav", "drag", "shadow", "srp"):
        for nm in prog.lane_names:
            if nm not in d:
                d[nm] = vv.v[nm]
    elif part == "bodies":
        key = inp["t"]
        if de_cache is not None and key in de_cache:
            de = de_cache[key]
        else:
            de, _w = vv.de_block(inp["t"])
            if de_cache is not None:
                de_cache[key] = de
        d.update(de)
        d["fem"], d["km"] = vv.v["fem"], vv.v["km"]
    elif part == "frame":
        d.update(vv.frame_block(fits[inp["block"]]))
    missing = [nm for nm in prog.lane_names if nm not in d]
    if missing:
        raise SystemExit("part %s: no value for %s" % (part, missing[:5]))
    return d


def part_target(cfg, part, degree):
    """sw:512 for every part system, except grav at a program's degree, which compiles at that program's own target:
    its field is lane params, and grav at F's degree 12 needs 782 scratch slots a lane (3 state, 595 lane params, 184
    spills), past sw:512's 512 (cftc refused it, scratch-capacity: o2_parts.001.log, 2026-12-07 09:40)."""
    if part == "grav":
        for _P, pr in sorted(programs(cfg)["programs"].items()):
            if pr["degree"] == degree:
                return pr["target"]
    return TARGET


def part_program(cfg, part, fmt, log, degree, plant=None):
    """A part system at fmt: degree is the program's (it shapes grav alone; the others name it in a comment)."""
    src, info, stem0 = gen_system(cfg, part, degree=degree, plant=plant)
    stem = "%s-%s" % (stem0, fmt)
    man = need_image(cfg, src, fmt, stem, log, target=part_target(cfg, part, degree))
    prog = Program(cfg, src, info, man, fmt, stem)
    log.w("part %s %s%s: source %s sha256 %s; image sha256 %s; %d lane params, %d outputs" % (
        part, fmt, (" PLANT " + plant) if plant else "", os.path.relpath(src, cfg["repo"]).replace("\\", "/"),
        i_lib.sha256_file(src), i_lib.sha256_file(os.path.join(cfg["img"], stem + ".cftp")), len(prog.lane_names),
        len(info["state"])))
    return prog


def frame_fits(cfg, blocks, tag):
    """The frame's fit for each block (T0, T1): M1's frame at the block's stage times, fitted exactly."""
    times = sorted(set(t for (T0, T1) in blocks for t in stage_times(T0, T1)))
    fr = m1_frames(cfg, times, tag)
    return {b: V.frame_fit(b[0], b[1], fr) for b in blocks}, fr


def part_init(prog, lane_vals):
    return [[0] * prog.nstate + [lv[nm] for nm in prog.lane_names] for lv in lane_vals]


def part_run(prog, tag, lane_vals, nruns=1, nseg=1):
    init = part_init(prog, lane_vals)
    spec = [{"nseg": nseg, "bank": prog.base_bank, "shared": {}, "t_enc": None} for _ in range(nruns)]
    return run_driver(prog, tag, spec, init, len(lane_vals)) + (init,)


def m1_bodies_at(cfg, kind, times, tag):
    """M1's geocentric Sun and Moon (kern bodies) at the times, as binary64 floats when the kind is native64."""
    ip = os.path.join(cfg["work"], tag + ".in")
    op = os.path.join(cfg["work"], tag + ".out")
    with open(ip, "w", newline="\n") as f:
        for i, t in enumerate(times):
            f.write("%d %016x\n" % (i, struct.unpack("<Q", struct.pack("<d", float(t)))[0]))
    r = subprocess.run([exe(cfg, M1EXE), "kern", "bodies", kind, "--table", cfg["frame_table"], "--in", ip, "--out", op],
                       capture_output=True, text=True, env=m1env(cfg))
    if r.returncode:
        raise SystemExit("m1i kern bodies: %s" % r.stderr)
    out = []
    for raw in open(op, "rb"):
        line = raw.decode("ascii")
        if line.startswith("#"):
            continue
        w = line.split()
        out.append([struct.unpack("<d", struct.pack("<Q", int(x, 16)))[0] for x in w[1:7]])
    return out


def seed_tides(cfg, inp):
    """The seed's 64 tide lanes: their r, and M1's Sun and Moon at T_s (native64's binary64 values)."""
    sm = m1_bodies_at(cfg, "native64", [inp["_T_s"]], "i2-bodies-Ts")[0]
    for r in inp["tides_seed_r"]:
        inp["tides"].append({"x": r[0], "y": r[1], "z": r[2], "is0": sm[0], "is1": sm[1], "is2": sm[2],
                             "im0": sm[3], "im1": sm[4], "im2": sm[5]})
    del inp["tides_seed_r"]


def drag_omega(cfg, inp):
    """Omega for every (f) lane: M1's frame Omega at the test seed's T_s (cft256), rounded once to binary64."""
    T_s = inp["_T_s"]
    frT = m1_frames(cfg, [T_s], "i2-om")
    om = [float(frT[T_s][9 + e]) for e in range(3)]
    for ln in inp["drag"]:
        ln["io0"], ln["io1"], ln["io2"] = om
    return om


M1_IN = {"central": ["x", "y", "z"], "grav": ["rbx", "rby", "rbz"],
         "tides": ["x", "y", "z", "is0", "is1", "is2", "im0", "im1", "im2"], "bodies": ["t"], "frame": ["t"],
         "drag": ["x", "y", "z", "vx", "vy", "vz", "bc"], "shadow": ["x", "y", "z", "is0", "is1", "is2"],
         "srp": ["x", "y", "z", "is0", "is1", "is2", "cram"]}
PART_LETTER = {"central": "a", "grav": "b", "tides": "c", "bodies": "d", "frame": "e", "drag": "f", "shadow": "g",
               "srp": "h"}


def hex64(x):
    return "%016x" % struct.unpack("<Q", struct.pack("<d", float(x)))[0]


def m1_kern(cfg, part, kind, lanes, tag, om=None, nmax=7):
    """M1's kernel (o_m1i kern; native64 with --cr) at the lanes' inputs: per lane, its outputs' encodings in the kind; and the files' hashes."""
    ip = os.path.join(cfg["work"], tag + ".in")
    op = os.path.join(cfg["work"], tag + ".out")
    with open(ip, "w", newline="\n") as f:
        for i, ln in enumerate(lanes):
            f.write("%d %s\n" % (i, " ".join(hex64(ln[k]) for k in M1_IN[part])))
    cmd = [exe(cfg, M1EXE), "kern", part, kind, "--table", cfg["frame_table"], "--in", ip, "--out", op,
           "--nmax", str(nmax)] + cr_args(kind)
    if om is not None:
        cmd += ["--om"] + [hex64(x) for x in om]
    r = subprocess.run(cmd, capture_output=True, text=True, env=m1env(cfg))
    if r.returncode:
        raise SystemExit("m1i kern %s %s: %s" % (part, kind, r.stderr))
    out, model = [], ""
    for raw in open(op, "rb"):
        line = raw.decode("ascii")
        if line.startswith("# model"):
            model = line[2:].strip()
        if line.startswith("#"):
            continue
        out.append([int(x, 16) for x in line.split()[1:]])
    return out, i_lib.sha256_file(ip), i_lib.sha256_file(op), model


class Cmp:
    """The comparison of one part: program (format fmt) against M1 (the matching kind), component by component."""

    def __init__(self, prog, m1fmt):
        self.prog = prog
        sf, C, F = V.golden(os.path.join(prog.cfg["fp256"], "python"))
        self.C, self.sf, self.fp, self.fm = C, sf, F[prog.fmt], F[m1fmt]

    def vals(self, fm, bits):
        """None for a NaN; ("inf", bits) for an infinity (DEBRIS-O: value_of refuses one); else the exact value."""
        k = self.sf.unpack(fm, bits).kind
        if k == self.sf.NAN:
            return None
        if k == self.sf.INF:
            return ("inf", bits)
        return self.C.value_of(fm, bits)

    def diffs(self, P, M):
        """[(lane, component, |p - m| or None for a NaN pair, |m|)]; a NaN on one side alone is an infinite difference."""
        out = []
        for i, (pl, ml) in enumerate(zip(P, M)):
            for c, (pb, mb) in enumerate(zip(pl, ml)):
                pv, mv = self.vals(self.fp, pb), self.vals(self.fm, mb)
                if pv is None and mv is None:
                    out.append((i, c, None, Fraction(0)))
                elif isinstance(pv, tuple) or isinstance(mv, tuple):     # an infinity: equal bits agree
                    out.append((i, c, None if pv == mv else float("inf"),
                                Fraction(0) if (mv is None or isinstance(mv, tuple)) else abs(mv)))
                elif pv is None or mv is None:
                    out.append((i, c, float("inf"), Fraction(0) if mv is None else abs(mv)))
                else:
                    out.append((i, c, abs(pv - mv), abs(mv)))
        return out


def rel_check(dl, ncomp, k):
    """|p - m| <= 2^-k x the component's largest |m| over the inputs: (ok, worst share, count over)."""
    big = [Fraction(0)] * ncomp
    for (_i, c, _d, a) in dl:
        big[c] = max(big[c], a)
    worst, over = 0.0, 0
    for (_i, c, d, _a) in dl:
        if d is None:
            continue
        tol = big[c] / Fraction(2) ** k
        if d == float("inf") or d > tol:
            over += 1
        if tol > 0 and d != float("inf"):
            worst = max(worst, float(d / tol))
        elif d == float("inf"):
            worst = float("inf")
    return over == 0, worst, over


def abs_check(dl, tol_of_c):
    worst, over = 0.0, 0
    for (_i, c, d, _a) in dl:
        if d is None:
            continue
        t = tol_of_c(c)
        if d == float("inf") or d > t:
            over += 1
        worst = max(worst, float("inf") if d == float("inf") else float(d / t))
    return over == 0, worst, over


def ulps64(prog, P, M):
    """binary64 differences in ulps of M1's value: (median, largest, count nonzero)."""
    import math
    us = []
    for pl, ml in zip(P, M):
        for pb, mb in zip(pl, ml):
            p = struct.unpack("<d", struct.pack("<Q", pb))[0]
            m = struct.unpack("<d", struct.pack("<Q", mb))[0]
            if (math.isnan(p) and math.isnan(m)) or p == m:
                us.append(0.0)
                continue
            if m == 0:
                us.append(0.0 if p == 0 else float("inf"))
                continue
            e = math.frexp(abs(m))[1]
            us.append(abs(p - m) / 2.0 ** (e - 53))
    us.sort()
    return (us[len(us) // 2] if us else 0.0), (us[-1] if us else 0.0), sum(1 for u in us if u)


O2P_CRIT = """O2 (part systems; DEBRIS-I's I1 for its parts): each part system of the programs (central, grav at each
program's degree, tides, bodies, frame, drag, and DEBRIS-O's shadow and srp; maps whose inputs and data are lane
params) against lang.run, at binary32, binary64, binary128 and binary256: 16 lanes (the test seed's first 16 for
central, grav, tides, drag, shadow and srp, the last three with M1's Sun at T_s and the seed's own cram; the first 16
stage times for bodies and frame), two runs of two segments of 40 steps, every lane param rewritten by the driver at
each run's start; criterion (a) of O2 (states bit for bit by the NaN rule, lane bytes [7:5] clear and [4:0] the
definition's flags; a marked lane replayed, its guess counted)."""


def part_list(cfg):
    """(part, degree) for every part system: grav at each program's degree, the others once at S's."""
    pr = programs(cfg)["programs"]
    dS = pr["S"]["degree"]
    out = [("central", dS)] + [("grav", pr[P]["degree"]) for P in ("S", "F") if P in pr] + \
        [(p, dS) for p in ("tides", "bodies", "frame", "drag", "shadow", "srp")]
    return out


def seed_gh(cfg, inp):
    """The test seed's 64 lanes of shadow and srp: their r, M1's Sun at T_s (from seed_tides), their own cram."""
    rows = V.read_seed(cfg["test_seed"])
    t64 = inp["tides"][-64:]
    inp["shadow"] = [{k: t[k] for k in ("x", "y", "z", "is0", "is1", "is2")} for t in t64]
    inp["srp"] = [dict(x, cram=r[4]) for x, r in zip(inp["shadow"], rows)]


def mode_o2parts(cfg, a):
    fmts = a.formats.split(",")
    log = i_lib.Log(cfg["logs"], "o2_parts", SCRIPT, [O2P_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    inp = i2_inputs(cfg)
    seed_tides(cfg, inp)
    drag_omega(cfg, inp)
    seed_gh(cfg, inp)
    fits = None
    for part, deg in part_list(cfg):
        if a.parts and part not in a.parts.split(","):
            continue
        lanes = inp[part][-64:][:16] if part not in ("bodies", "frame") else inp[part][:16]
        if part == "frame":
            fits, _fr = frame_fits(cfg, sorted(set(x["block"] for x in lanes)), "o2p-frame")
        for fmt in fmts:
            prog = part_program(cfg, part, fmt, log, deg)
            lv = [part_values(prog, part, x, fits) for x in lanes]
            segs, marks, out, hashes, init = part_run(prog, "o2p-%s" % prog.stem, lv, nruns=2, nseg=2)
            log.w("driver: runs %s init %s segments %s" % (hashes["runs"], hashes["init"], hashes["segs"]))
            ok, nmark, wrong = True, 0, 0
            cur = [list(r[:prog.nstate]) for r in init]
            for (r_, s_, st, lb) in segs:
                for k in range(len(lanes)):
                    ref, fl = interp_lane(prog, cur[k], init[k][prog.nstate:], {}, STEPS_SEG)
                    if lb[k] & 0x80:
                        nmark += 1
                        wrong += 0 if same(prog, st[k], ref) else 1
                        cur[k] = ref
                        continue
                    if not same(prog, st[k], ref) or (lb[k] & 0xE0) or (lb[k] & 0x1F) != (fl & 0x1F):
                        ok = False
                        log.w("  run %d segment %d lane %d: differs (byte 0x%02x, flags 0x%02x)" % (r_ + 1, s_, k, lb[k], fl))
                    cur[k] = st[k]
            log.check(ok and nmark == len(marks), "O2 part %s d%d %s (a): %d lane-segments equal lang.run, marks %d "
                      "(file %d), wrong guesses %d" % (part, deg, fmt, len(segs) * len(lanes), nmark, len(marks), wrong))
    sys.exit(1 if log.close() else 0)


O3_CRIT = """O3 (a) to (f): DEBRIS-I's I2, part by part against M1's kernels (src/ at commit 1646c96, tests/o_m1i.c kern; M1's
model switches: central, degrees 2..N, the Sun, the Moon, drag through 28 bands, frame = 1 with DEBRIS-H's table), with
grav (b) at each program's degree N and the other parts once; M1's native64 with --cr (libcft's transcendentals, the
plan's section 7).
Inputs (I2's, fixed in this script, PRNG seed I2_SEED): 936 lanes by DEBRIS-E's E1 recipes and the test seed's 64, for
(a), (b), (c) and (f); (d) 1,000 stage times: 500 in [B - 2 d, B), 499 in (B, B + 2 d], and B = 2026-11-20 00:00 TDB
itself, where the Moon's sub-interval changes and M1 takes the later one; (e) every stage time of the desktop's O4 runs
(2 one-hour blocks from DEBRIS-H's T_s) and 100 one-hour blocks drawn across the frame table's window, 10 stage times
each, each block its own run's fit. Each part by its part system on the executor (one segment) at binary64, binary128
and binary256, and by M1's kernel at cft64, cft128 and cft256, with native64 --cr beside.
Criteria, (a) to (d) and (f): at binary256, |program - M1| <= 2^-200 x the component's largest |M1| over the inputs; at
binary128 the same with 2^-80. At binary64: a measurement in ulps of M1's value (median and largest), against cft64 and
against native64 --cr.
Criterion (e) at binary256: every element of M within 1e-12 of M1's frame_at, and Omega within 1e-14 rad/s, at every
stage time listed. (At binary64 and binary128 the same differences are reported.)
Controls, each at binary256 unless named, each on the stated lanes, each of which must FAIL the criterion of its part:
 C5 c2_2 (C22) scaled by (1 + 2^-100) fails (b) (first 100 lanes), at each program's degree;
 C6 gm scaled by (1 + 2^-100) fails (a) (first 100 lanes);
 C7 gmm (the Moon's GM) scaled by (1 + 2^-100) fails (c) (first 100 lanes);
 C8 each lane's largest Moon coefficient scaled by (1 + 2^-100) fails (d) (first 100 lanes);
 C9 rho0 of the band holding the most (f) inputs (at least 10, asserted) scaled by (1 + 2^-100) fails (f) on that
    band's inputs;
 C10 every C and S taken through binary64 (and P1, PZ0 from them) fails (b) at binary256 and at binary128 (first 100),
    at each program's degree;
 C11 the frame's block of the hour after fails (e) (the lanes of the first 10 of the 100 drawn blocks, in the order
    drawn).
 Before the data, each plant's movement is estimated from the inputs' ranges and the constants, and the script asserts
 that it exceeds its tolerance by at least 2^20 (I2's i2_margins, as corrected after DEBRIS-I's i2.001.log)."""


def mode_o3(cfg, a):
    log = i_lib.Log(cfg["logs"], "o3", SCRIPT, [O3_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    inp = i2_inputs(cfg)
    seed_tides(cfg, inp)
    blocks = sorted(set(x["block"] for x in inp["frame"]))
    s0 = Fraction(V.read_seed(cfg["seed"])[0][1])
    i3blocks = {(s0, s0 + 3600), (s0 + 3600, s0 + 7200)}
    c11blocks = []
    for x in inp["frame"]:      # C11's blocks: the first 10 of the 100 drawn, in the order drawn
        if x["block"] not in i3blocks and x["block"] not in c11blocks and len(c11blocks) < 10:
            c11blocks.append(x["block"])
    fits, _fr = frame_fits(cfg, blocks + [(b[0] + 3600, b[1] + 3600) for b in c11blocks], "o3-frame")
    T_s = inp["_T_s"]
    om = drag_omega(cfg, inp)
    h_in = i_lib.sha256_bytes(json.dumps({k: [{kk: str(vv) for kk, vv in x.items()} for x in v]
                                          for k, v in inp.items() if not k.startswith("_")}, sort_keys=True).encode())
    log.w("inputs: SHA-256 %s (all parts' lanes, as text); Omega for (f) M1's at T_s %s (binary64), its three "
          "encodings' SHA-256 %s (an Earth-orientation value: never in a repository log)" % (
              h_in, T_s, i_lib.sha256_bytes(" ".join(hex64(x) for x in om).encode())))
    i2_margins(cfg, log)
    results = {}
    pmeta = {}
    for part, deg in part_list(cfg):
        if part in ("shadow", "srp"):
            continue
        lanes = inp[part]
        for fmt, kind in (("fp64", "cft64"), ("fp128", "cft128"), ("fp256", "cft256")):
            prog = part_program(cfg, part, fmt, log, deg)
            dec = {}
            lv = [part_values(prog, part, x, fits, dec) for x in lanes]
            segs, _marks, out, hashes, _init = part_run(prog, "o3-%s" % prog.stem, lv)
            P = segs[0][2]
            nmk = sum(1 for b in segs[0][3] if b & 0x80)
            M, hi, ho, model = m1_kern(cfg, part, kind, lanes, "o3-m1-%s-d%d-%s" % (part, deg, kind),
                                       om if part == "drag" else None, nmax=deg)
            pmeta[(part, deg, fmt)] = (prog, lv)
            results[(part, deg, fmt)] = (P, M)
            log.w("(%s) %s d%d: program %s image %s depth %d, %d lanes, marks %d; M1 %s (%s), inputs %s, outputs %s" % (
                PART_LETTER[part], part, deg, fmt, i_lib.sha256_file(os.path.join(cfg["img"], prog.stem + ".cftp")),
                prog.depth, len(lanes), nmk, kind, model, hi, ho))
            cm = Cmp(prog, fmt)
            dl = cm.diffs(P, M)
            ncomp = len(P[0])
            if part == "frame":
                ok, worst, over = abs_check(dl, lambda c: Fraction(1, 10 ** 12) if c < 9 else Fraction(1, 10 ** 14))
                mx = max((d for (_i, c, d, _a) in dl if d is not None and c < 9), default=0)
                mo = max((d for (_i, c, d, _a) in dl if d is not None and c >= 9), default=0)
                log.w("  (e) %s: largest |M - M1| %.3e, |Omega - M1| %.3e rad/s; share of the bound %.3f; over %d" % (
                    fmt, float(mx), float(mo), worst, over))
                if fmt == "fp256":
                    log.check(ok, "O3 (e) binary256: M within 1e-12 and Omega within 1e-14 rad/s of M1's frame_at at "
                              "all %d stage times" % len(lanes))
            elif fmt in ("fp256", "fp128"):
                k = 200 if fmt == "fp256" else 80
                ok, worst, over = rel_check(dl, ncomp, k)
                nz = sum(1 for (_i, _c, d, _a) in dl if d)
                log.check(ok, "O3 (%s) %s d%d %s: |program - M1| <= 2^-%d of each component's largest |M1|; largest "
                          "share %.3g, values differing %d of %d" % (PART_LETTER[part], part, deg, fmt, k, worst, nz,
                                                                     len(dl)))
            else:
                med, big, nz = ulps64(prog, P, M)
                Mn, _hi2, _ho2, _m2 = m1_kern(cfg, part, "native64", lanes, "o3-m1-%s-d%d-native64" % (part, deg),
                                             om if part == "drag" else None, nmax=deg)
                med2, big2, nz2 = ulps64(prog, P, Mn)
                log.w("  (%s) %s d%d binary64: against cft64, ulps median %.3g largest %.3g (%d of %d differ); against "
                      "native64 --cr, median %.3g largest %.3g (%d differ)" % (
                          PART_LETTER[part], part, deg, med, big, nz, len(P) * ncomp, med2, big2, nz2))
    # --- the controls
    def ctl(name, part, deg, fmt, lanes_idx, plant, check):
        prog, lv = pmeta[(part, deg, fmt)]
        P0, M0 = results[(part, deg, fmt)]
        lv2 = [dict(lv[i]) for i in lanes_idx]
        for d in lv2:
            plant(prog, d)
        segs, _m, _o, _h, _i = part_run(prog, "o3-%s-%s" % (name, prog.stem), lv2)
        P = segs[0][2]
        M = [M0[i] for i in lanes_idx]
        dl = Cmp(prog, fmt).diffs(P, M)
        ok = check(dl, len(P[0]))
        log.check(not ok, "%s (control) %s d%d %s on %d lanes: the criterion FAILS, as it must" % (
            name, part, deg, fmt, len(lanes_idx)))

    first = list(range(100))
    relchk = lambda k: (lambda dl, nc: rel_check(dl, nc, k)[0])     # noqa: E731
    gdeg = [d for (p, d) in part_list(cfg) if p == "grav"]
    dS = programs(cfg)["programs"]["S"]["degree"]

    def p_c22(prog, d):
        d["c2_2"] = scaled(prog, d["c2_2"])
    for dg in gdeg:
        ctl("C5", "grav", dg, "fp256", first, p_c22, relchk(200))

    def p_gm(prog, d):
        d["gm"] = scaled(prog, d["gm"])
    ctl("C6", "central", dS, "fp256", first, p_gm, relchk(200))

    def p_gmm(prog, d):
        d["gmm"] = scaled(prog, d["gmm"])
    ctl("C7", "tides", dS, "fp256", first, p_gmm, relchk(200))

    def p_moon(prog, d):
        names = ["mo%d_%d" % (c, i) for c in range(3) for i in range(prog.vals.de.ipt[V.SER["mo"]][1])]
        big = max(names, key=lambda nm: abs(prog.vals.value(d[nm])))
        d[big] = scaled(prog, d[big])
    ctl("C8", "bodies", dS, "fp256", first, p_moon, relchk(200))

    prog_f, lv_f = pmeta[("drag", dS, "fp256")]
    rr = [Fraction(math_hyp(x)) - prog_f.vals.value(prog_f.vals.v["rearth"]) for x in inp["drag"]]
    bh = [prog_f.vals.value(prog_f.vals.v["bh%d" % b]) for b in range(28)]
    band = [max(b for b in range(28) if bh[b] <= h) if h >= 0 else 0 for h in rr]
    counts = {}
    for b in band:
        counts[b] = counts.get(b, 0) + 1
    bstar = max(sorted(counts), key=lambda b: counts[b])
    log.w("C9: band %d holds the most (f) inputs, %d (by the inputs' heights above rearth)" % (bstar, counts[bstar]))
    log.check(counts[bstar] >= 10, "C9's band holds at least 10 inputs")

    def p_band(prog, d):
        d["br%d" % bstar] = scaled(prog, d["br%d" % bstar])
    ctl("C9", "drag", dS, "fp256", [i for i, b in enumerate(band) if b == bstar], p_band, relchk(200))

    for dg in gdeg:
        for fmt, k in (("fp256", 200), ("fp128", 80)):
            prog_g, _lv = pmeta[("grav", dg, fmt)]
            via64 = prog_g.vals.grav(prog_g.vals.Cs, prog_g.vals.Ss,
                                     conv=lambda s_, pg=prog_g: pg.vals.q(Fraction(float(V.dec(s_)))))

            def p_64(prog, d, via64=via64):
                for nm, x in via64.items():
                    if nm[0] in "cs" and nm[1].isdigit() or nm.startswith("p1_") or nm.startswith("pz_"):
                        d[nm] = x
            ctl("C10-%s" % fmt, "grav", dg, fmt, first, p_64, relchk(k))

    nxt = {b: fits[(b[0] + 3600, b[1] + 3600)] for b in c11blocks}
    idx11 = [i for i, x in enumerate(inp["frame"]) if x["block"] in c11blocks]
    prog_e, lv_e = pmeta[("frame", dS, "fp256")]
    lv11 = []
    for i in idx11:
        d = dict(lv_e[i])
        d.update(prog_e.vals.frame_block(nxt[inp["frame"][i]["block"]]))
        lv11.append(d)
    segs, _m, _o, _h, _i = part_run(prog_e, "o3-C11-%s" % prog_e.stem, lv11)
    dl = Cmp(prog_e, "fp256").diffs(segs[0][2], [results[("frame", dS, "fp256")][1][i] for i in idx11])
    ok, _w, _o2 = abs_check(dl, lambda c: Fraction(1, 10 ** 12) if c < 9 else Fraction(1, 10 ** 14))
    log.check(not ok, "C11 (control) frame fp256 on %d lanes, the next hour's block: the criterion FAILS, as it must" % len(idx11))
    sys.exit(1 if log.close() else 0)


def i2_margins(cfg, log):
    """The controls' margins, before the data: each plant's movement estimated from the inputs' ranges and the constants,
    asserted to exceed its tolerance by at least 2^20. C10's plant moves every coefficient by its own binary64 rounding:
    its estimate is C20's relative rounding error (exact, from the .gfc's string) times C20's term at 8,000 km
    (1.5 J2 GM/r^2 (R/r)^2). (i2.001.log's version, i_harness.py 9353e38146bb, multiplied a fixed 2^-60 by a stray 1e-3, which
    made C10's binary128 margin fail its own assertion: corrected here, 2026-11-23 09:10, after i2.001.log.)"""
    GM, GMM, RE = 3.986004415e14, 4.9028e12, 6.3781363e6
    gm_s, re_s, Cs, _Ss = V.read_gfc(os.path.join(cfg["downloads"], "EIGEN6-C4.gfc", "EIGEN6-C4.gfc"), 2)
    c20 = V.dec(Cs[(2, 0)])
    rel20 = float(abs(Fraction(float(c20)) - c20) / abs(c20))
    j2term = 1.5 * 1.0826e-3 * GM / 8e6 ** 2 * (RE / 8e6) ** 2
    est = {"C5": (2 ** -100 * 3 * GM / 8e6 ** 2 * (RE / 8e6) ** 2 * 2.4e-6, 2 ** -200 * 1.5 * 1.0826e-3 * GM / 6.6e6 ** 2),
           "C6": (2 ** -100 * GM / 8e6 ** 2, 2 ** -200 * GM / 6.6e6 ** 2),
           "C7": (2 ** -100 * GMM * 6.6e6 / 4.07e8 ** 3, 2 ** -200 * 2 * GMM * 8e6 / 3.56e8 ** 3),
           "C8": (2 ** -100 * 1e7, 2 ** -200 * 1.52e11),
           "C9": (2 ** -100 * 0.002 * 3e-15 * 7e3 ** 2, 2 ** -200 * 0.05 * 1.3 * 9e3 ** 2),
           "C10b256": (rel20 * j2term, 2 ** -200 * 1.5 * 1.0826e-3 * GM / 6.6e6 ** 2),
           "C10b128": (rel20 * j2term, 2 ** -80 * 1.5 * 1.0826e-3 * GM / 6.6e6 ** 2),
           "C11": (1e-3, 1e-12)}
    log.w("C10's basis: C20's relative binary64 rounding error %.3e (exact, from the .gfc's string); C20's term at "
          "8,000 km %.3e m/s^2" % (rel20, j2term))
    for k, (mv, tol) in sorted(est.items()):
        log.check(mv > 2 ** 20 * tol, "margin %s: estimated movement %.3e against tolerance %.3e (ratio %.2e)" % (k, mv, tol, mv / tol))


def scaled(prog, bits, k=100):
    v = prog.vals.value(bits)
    return prog.vals.q(v * (1 + Fraction(1, 2 ** k)))


def math_hyp(x):
    import math
    return math.sqrt(x["x"] * x["x"] + x["y"] * x["y"] + x["z"] * x["z"])


# ------------------------------------------------------------------ O3 (g) and (h): the shadow and radiation pressure
# The plan's "The design" section 6, written here before any data. A, B, C are the Sun's and the Earth's apparent radii
# and their separation seen from the object, x = (C^2 + A^2 - B^2) / (2C), as M1's ph_srp computes them
# (src/m1_physics.h); here each at mpmath's 100 digits from the input's exact binary64 values and M1's constants'
# decimal strings (src/m1_consts.h: R_SUN, R_EARTH, P_SUN, AU_M).

GH_SEED = 0x4F33474853524550      # the PRNG's seed for (g) and (h)'s built inputs and their cram, fixed before any data
TWO = Fraction(2)
BAND = TWO ** -30                 # the band's half-width: 2^-30 (x/A and (C - x)/B; C from an edge, radians)
SHELL = TWO ** -24                # "at least 2^-24 A from every edge"
NU_TOL = TWO ** -4                # outside the band: |nu - nu_mp| <= 2^-4; on edges and the axis nu in [-2^-4, 1 + 2^-4]

GH_CRIT = """O3 (g) and (h), the plan's "The design" section 6 (draft 6), written here before the data.
Parts: (g) ph_shadow_geom's outputs sin A, sin B, cos C; (h) ph_srp's acceleration (3) and nu. Both sides read the same
inputs from one file: the state's position, the Sun's geocentric position, and cram. The program's side is O's part
systems shadow and srp (tests/o_gen.py, the program's own expressions; data as lane params, o_vals.py's values) on the
executor, one segment; M1's is tests/o_m1i.c kern shadow and srp at cft64, cft128 and cft256, and native64 with --cr.
Inputs (PRNG seed GH_SEED; per-object data, kept in the ledger's debris-o/, their SHA-256 here):
 - I2's 1,000 states (the 936 drawn by DEBRIS-E's E1 recipes for (c), each with its own Sun 1.47e11 to 1.52e11 m away,
   and the test seed's 64 with M1's Sun at T_s), cram drawn from 0.002 to 0.05 m^2/kg (the seed's own for its 64);
 - built, each between 100 and 40,000 km above R_EARTH unless named, the Sun drawn as above, the object at the angle
   from the anti-Sun axis that puts C where named (mpmath's findroot at 100 digits), then rounded to binary64:
   sunlit 100 (50 with C uniform from A + B + 0.01 to pi - 0.05; 10 from 2^-10 A to 0.01 above A + B, log-uniform;
   20 from 2^-12 A to 2^-10 A above it; 20 from 0.5 to 0.9 x 2^-30 above it, outside the band);
   penumbra 100 (80 with C = B - A + 2A u, u from 0.02 to 0.98; 10 from 2^-12 A to 2^-10 A inside each edge);
   umbra 100 (60 with C = (B - A) u, u from 0.001 to 0.98; 20 from 2^-12 A to 2^-10 A inside B - A; 20 from 0.5 to
   0.9 x 2^-30 inside it, outside the band);
   on the penumbra's edges, 10 with C = A + B and 10 with C = B - A; on the axis, C = 0, 10 in the umbra and 10 in the
   annular region (1.5 to 3 million km from the Earth's centre);
   annular, 1.5 to 3 million km: 20 with C = (A - B) u, u from 0.05 to 0.9 (inside the band); 10 from 0.5 to 0.9 x 2^-30
   inside A - B (outside the band).
 Asserted before the data, each input placed in mpmath at 100 digits from its rounded values: every input at least
 100 km above R_EARTH; at least 100 built inputs in each of sunlit, penumbra and umbra; at least 20 penumbra inputs
 from 2^-12 A to 2^-10 A from an edge; at least 10 sunlit and 10 umbra inputs outside the band and at least 2^-24 A from
 every edge; the edge inputs within 2^-24 A of their edge; the axis inputs with C under 2^-40 rad in their region; at
 least 20 annular inputs inside the band. A penumbra input outside the band lies within about 2^-30 A (A + B) / B of an
 edge (COMPUTED: x/A = 1 - dC B / (A (A + B)) near C = A + B, and alike near B - A), so no penumbra input is both
 outside the band and 2^-24 A from an edge; the plan's "at least 10 of each of the three regions" holds for two (a
 finding of the plan, reported), and the annular shell gives the clause "elsewhere" its inputs.
The band: a penumbra input is inside it when x/A and (C - x)/B lie in [-1 + 2^-30, 1 - 2^-30]; an input of another
 region when C lies at least 2^-30 from A + B, B - A and A - B. Regions in M1's order: sunlit if C >= A + B, umbra if
 C <= B - A, annular if C <= A - B, else penumbra. An input's distance from an edge: min |C - e| over the three.
Criteria, component by component, at each format:
 (g) every input: |program - M1| <= 2^-200 x the component's largest |M1| over the inputs at binary256, 2^-80 at
     binary128; at binary64 a measurement in ulps against cft64 and native64 --cr;
 (h) every input inside the band: the same with 2^-190 and 2^-70 (acceleration and nu); binary64 measured;
 outside the band, every input at least 2^-24 A from every edge: every output of both sides (program, M1 at the
     matching kind, and at binary64 M1 native64 --cr) finite; sunlit (by mpmath) nu exactly 1 on every side, umbra
     exactly 0; elsewhere |nu - nu_mp| <= 2^-4 on every side; each value differing reported with its input, no criterion;
 on the edges and the axis: every output finite on every side, and nu in [-2^-4, 1 + 2^-4] on every side;
 any other input nearer than 2^-24 A to an edge: reported, no criterion;
 the invalid flag: bit 0 of the program's lane byte (cft.h CFT_FLAG_INVALID = 1u << 0; the lane byte's [4:0] are the
     five IEEE flags, LANGUAGE.md) clear on every input of (g) and (h) at every format. M1 reports its flags only as one
     sticky OR over all lanes (o_m1i's "# cft_flags" line, cft kinds), so the assertion is on the program's lanes; M1's
     word is logged beside.
 Reported: the values differing, and (g)'s largest difference in units of 2^-237 of each value at binary256.
Controls at binary256, each of which must FAIL its criterion; each plant's movement, computed in mpmath from the
 inputs, is asserted to exceed its tolerance by at least 2^20 before the data:
 C-O1 psun x (1 + 2^-100) fails (h) on the sunlit inputs inside the band;
 C-O2 rsun x (1 + 2^-100) fails (h) on the penumbra inputs inside the band;
 C-O3 rearth x (1 + 2^-100) fails (g) on every input;
 C-O6 part srp compiled with x/A's clamp removed (the select kept with identical arms: o_gen's plant noclamp_xa) raises
      the invalid flag on the sunlit inputs and on the umbra inputs at least 2^-24 A from every edge: at least one of
      each (the plan expects every one), so the flag assertion FAILS on both."""


class GH:
    """The shadow's geometry and nu at mpmath's 100 digits."""

    def __init__(self, consts):
        import mpmath
        mpmath.mp.dps = 100
        self.M = mpmath
        self.rsun = mpmath.mpf(consts["R_SUN"])
        self.re = mpmath.mpf(consts["R_EARTH"])
        self.psun = mpmath.mpf(consts["P_SUN"])
        self.au = mpmath.mpf(consts["AU_M"])

    def geom(self, r, s, rsun=None, re=None):
        M = self.M
        rsun = self.rsun if rsun is None else rsun
        re = self.re if re is None else re
        r = [M.mpf(x) for x in r]
        s = [M.mpf(x) for x in s]
        d = [r[i] - s[i] for i in range(3)]
        rn = M.sqrt(sum(x * x for x in r))
        dn = M.sqrt(sum(x * x for x in d))
        A = M.asin(rsun / dn)
        B = M.asin(re / rn)
        cc = sum(r[i] * d[i] for i in range(3)) / (rn * dn)
        C = M.acos(max(min(cc, M.mpf(1)), M.mpf(-1)))
        return A, B, C, d, dn, rn

    @staticmethod
    def region(A, B, C):
        if C >= A + B:
            return "sunlit"
        if C <= B - A:
            return "umbra"
        if C <= A - B:
            return "annular"
        return "penumbra"

    def nu(self, A, B, C):
        M = self.M
        reg = self.region(A, B, C)
        if reg == "sunlit":
            return M.mpf(1)
        if reg == "umbra":
            return M.mpf(0)
        if reg == "annular":
            return 1 - (B * B) / (A * A)
        x = (C * C + A * A - B * B) / (C + C)
        y = M.sqrt(max(A * A - x * x, M.mpf(0)))
        ca = max(min(x / A, M.mpf(1)), M.mpf(-1))
        cb = max(min((C - x) / B, M.mpf(1)), M.mpf(-1))
        return 1 - (A * A * M.acos(ca) + B * B * M.acos(cb) - C * y) / (M.pi * A * A)

    def place(self, A, B, C):
        """(region, inside the band, distance from the nearest edge in radians, x/A, (C - x)/B)."""
        M = self.M
        reg = self.region(A, B, C)
        dist = min(abs(C - (A + B)), abs(C - (B - A)), abs(C - (A - B)))
        lim = 1 - M.mpf(BAND.numerator) / BAND.denominator
        xa = cb = None
        if reg == "penumbra":
            x = (C * C + A * A - B * B) / (C + C)
            xa, cb = x / A, (C - x) / B
            inside = (-lim <= xa <= lim) and (-lim <= cb <= lim)
        else:
            inside = dist >= M.mpf(BAND.numerator) / BAND.denominator
        return reg, inside, dist, xa, cb

    def accel(self, r, s, cram, rsun=None, psun=None):
        """a = nu psun cram (au / |d|)^2 d / |d| and nu, M1's formula at 100 digits."""
        A, B, C, d, dn, _rn = self.geom(r, s, rsun)
        nu = self.nu(A, B, C)
        k = (self.psun if psun is None else psun) * self.M.mpf(cram) * (self.au / dn) ** 2 * nu / dn
        return [k * x for x in d], nu


def gh_unit(R, M):
    v = R.dir(1.0)
    v = [M.mpf(x) for x in v]
    n = M.sqrt(sum(x * x for x in v))
    return [x / n for x in v]


def gh_build(gh, R, tag, rho_lo, rho_hi, target, axis=False):
    """One built input: the Sun drawn 1.47e11 to 1.52e11 m away (binary64), the object at distance rho from the Earth's
    centre in the plane of the anti-Sun axis e1 and a drawn e2, at the angle where C equals target(A, B) (mpmath's
    findroot at 100 digits; axis: angle 0), rounded to binary64."""
    M = gh.M
    s = R.dir(R.rng(1.47e11, 1.52e11))
    rho = M.mpf(R.rng(rho_lo, rho_hi))
    sm = [M.mpf(x) for x in s]
    sn = M.sqrt(sum(x * x for x in sm))
    e1 = [-x / sn for x in sm]
    w = gh_unit(R, M)
    dot = sum(w[i] * e1[i] for i in range(3))
    e2 = [w[i] - dot * e1[i] for i in range(3)]
    n2 = M.sqrt(sum(x * x for x in e2))
    e2 = [x / n2 for x in e2]

    def pos(al):
        return [rho * (M.cos(al) * e1[i] + M.sin(al) * e2[i]) for i in range(3)]
    if axis:
        al = M.mpf(0)
    else:
        def f(al):
            A, B, C, _d, _dn, _rn = gh.geom_mp(pos(al), sm)
            return C - target(A, B)
        A0, B0, _C0, _d, _dn, _rn = gh.geom_mp(pos(M.mpf(1)), sm)
        a0 = target(A0, B0)
        al = M.findroot(f, (a0, a0 * (1 + M.mpf(10) ** -6) + M.mpf(10) ** -12), solver="secant", tol=M.mpf(10) ** -180,
                        maxsteps=200)
    r = [float(x) for x in pos(al)]
    return {"tag": tag, "x": r[0], "y": r[1], "z": r[2], "is0": s[0], "is1": s[1], "is2": s[2],
            "cram": R.rng(0.002, 0.05)}


def geom_mp(self, r, s):
    """geom on mpf vectors already at 100 digits (the builder's), without rounding them."""
    M = self.M
    d = [r[i] - s[i] for i in range(3)]
    rn = M.sqrt(sum(x * x for x in r))
    dn = M.sqrt(sum(x * x for x in d))
    A = M.asin(self.rsun / dn)
    B = M.asin(self.re / rn)
    cc = sum(r[i] * d[i] for i in range(3)) / (rn * dn)
    C = M.acos(max(min(cc, M.mpf(1)), M.mpf(-1)))
    return A, B, C, d, dn, rn


GH.geom_mp = geom_mp


def gh_inputs(cfg, inp):
    """(g) and (h)'s inputs: I2's 1,000 (inp["tides"], the seed's 64 last, with their Sun) and the built ones."""
    import mpmath as M
    consts, _b = V.read_consts(os.path.join(cfg["repo"], "src", "m1_consts.h"))
    gh = GH(consts)
    R = Rng(GH_SEED)
    rows = V.read_seed(cfg["test_seed"])
    out = []
    for i, t in enumerate(inp["tides"]):
        seed = i >= len(inp["tides"]) - 64
        out.append({"tag": "i2-seed" if seed else "i2", "x": t["x"], "y": t["y"], "z": t["z"], "is0": t["is0"],
                    "is1": t["is1"], "is2": t["is2"],
                    "cram": rows[i - (len(inp["tides"]) - 64)][4] if seed else R.rng(0.002, 0.05)})
    lo, hi = 6378136.3 + 1.0e5, 6378136.3 + 4.0e7
    far_lo, far_hi = 1.5e9, 3.0e9
    tw = lambda f: M.mpf(f.numerator) / f.denominator      # noqa: E731
    b30, b10, b12 = tw(BAND), tw(TWO ** -10), tw(TWO ** -12)

    def u(a, b):
        return M.mpf(R.rng(a, b))

    def logu(a, b):
        return M.exp(M.log(a) + (M.log(b) - M.log(a)) * M.mpf(R.u()))
    for _ in range(50):
        uu = u(0, 1)
        out.append(gh_build(gh, R, "sunlit", lo, hi, lambda A, B, uu=uu: A + B + 0.01 + uu * (M.pi - 0.05 - (A + B + 0.01))))
    for _ in range(10):
        lu = M.mpf(R.u())
        out.append(gh_build(gh, R, "sunlit", lo, hi, lambda A, B, lu=lu: A + B + M.exp(M.log(b10 * A) + (M.log(M.mpf("0.01")) - M.log(b10 * A)) * lu)))
    for _ in range(20):
        q = u(0, 1)
        out.append(gh_build(gh, R, "sunlit-near", lo, hi, lambda A, B, q=q: A + B + A * (b12 + (b10 - b12) * q)))
    for _ in range(20):
        q = u(0.5, 0.9)
        out.append(gh_build(gh, R, "sunlit-shell", lo, hi, lambda A, B, q=q: A + B + q * b30))
    for _ in range(80):
        q = u(0.02, 0.98)
        out.append(gh_build(gh, R, "penumbra", lo, hi, lambda A, B, q=q: B - A + 2 * A * q))
    for k in range(20):
        q = u(0, 1)
        if k % 2 == 0:
            out.append(gh_build(gh, R, "penumbra-near", lo, hi, lambda A, B, q=q: A + B - A * (b12 + (b10 - b12) * q)))
        else:
            out.append(gh_build(gh, R, "penumbra-near", lo, hi, lambda A, B, q=q: B - A + A * (b12 + (b10 - b12) * q)))
    for _ in range(60):
        q = u(0.001, 0.98)
        out.append(gh_build(gh, R, "umbra", lo, hi, lambda A, B, q=q: (B - A) * q))
    for _ in range(20):
        q = u(0, 1)
        out.append(gh_build(gh, R, "umbra-near", lo, hi, lambda A, B, q=q: B - A - A * (b12 + (b10 - b12) * q)))
    for _ in range(20):
        q = u(0.5, 0.9)
        out.append(gh_build(gh, R, "umbra-shell", lo, hi, lambda A, B, q=q: B - A - q * b30))
    for _ in range(10):
        out.append(gh_build(gh, R, "edge-sunlit", lo, hi, lambda A, B: A + B))
    for _ in range(10):
        out.append(gh_build(gh, R, "edge-umbra", lo, hi, lambda A, B: B - A))
    for _ in range(10):
        out.append(gh_build(gh, R, "axis-umbra", lo, hi, None, axis=True))
    for _ in range(10):
        out.append(gh_build(gh, R, "axis-annular", far_lo, far_hi, None, axis=True))
    for _ in range(20):
        q = u(0.05, 0.9)
        out.append(gh_build(gh, R, "annular", far_lo, far_hi, lambda A, B, q=q: (A - B) * q))
    for _ in range(10):
        q = u(0.5, 0.9)
        out.append(gh_build(gh, R, "annular-shell", far_lo, far_hi, lambda A, B, q=q: A - B - q * b30))
    # place every input (its rounded values) at 100 digits
    for x in out:
        r, s = (x["x"], x["y"], x["z"]), (x["is0"], x["is1"], x["is2"])
        A, B, C, _d, _dn, rn = gh.geom(r, s)
        reg, inside, dist, _xa, _cb = gh.place(A, B, C)
        x["_A"], x["_B"], x["_C"] = A, B, C
        x["_region"], x["_inside"], x["_dist"] = reg, inside, dist
        x["_shell"] = (not inside) and dist >= tw(SHELL) * A
        x["_alt"] = rn - gh.re
        x["_nu"] = gh.nu(A, B, C)
    return out, gh


def gh_assert(log, gin):
    """The inputs' counts and places, asserted before any data."""
    import mpmath as M
    tw = lambda f: M.mpf(f.numerator) / f.denominator      # noqa: E731

    def cnt(f):
        return sum(1 for x in gin if f(x))
    low = min(x["_alt"] for x in gin)
    log.check(low >= 1.0e5, "(g)(h) inputs: every one at least 100 km above R_EARTH (lowest %.1f km); %d inputs" % (
        float(low) / 1e3, len(gin)))
    built = [x for x in gin if not x["tag"].startswith("i2")]
    for reg in ("sunlit", "penumbra", "umbra"):
        n = cnt(lambda x, reg=reg: x in built and x["tag"].split("-")[0] == reg and x["_region"] == reg)
        log.check(n >= 100, "(g)(h) inputs: %d built %s inputs placed %s (at least 100)" % (n, reg, reg))
    n = cnt(lambda x: x["_region"] == "penumbra" and tw(TWO ** -12) * x["_A"] <= x["_dist"] <= tw(TWO ** -10) * x["_A"])
    log.check(n >= 20, "(g)(h) inputs: %d penumbra inputs from 2^-12 A to 2^-10 A from an edge (at least 20)" % n)
    for reg in ("sunlit", "umbra", "penumbra", "annular"):
        n = cnt(lambda x, reg=reg: x["_region"] == reg and x["_shell"])
        if reg in ("sunlit", "umbra"):
            log.check(n >= 10, "(g)(h) inputs: %d %s inputs outside the band and at least 2^-24 A from every edge "
                      "(at least 10)" % (n, reg))
        else:
            log.w("(g)(h) inputs: %d %s inputs outside the band and at least 2^-24 A from every edge%s" % (
                n, reg, " (none can be: see the criteria)" if reg == "penumbra" else ""))
    for tag in ("edge-sunlit", "edge-umbra"):
        xs = [x for x in gin if x["tag"] == tag]
        ok = len(xs) >= 10 and all(x["_dist"] < tw(SHELL) * x["_A"] for x in xs)
        log.check(ok, "(g)(h) inputs: %d on the edge %s, each within 2^-24 A of it (largest distance %.3e rad; "
                  "regions %s)" % (len(xs), "C = A + B" if tag == "edge-sunlit" else "C = B - A",
                                   float(max(x["_dist"] for x in xs)), sorted(set(x["_region"] for x in xs))))
    for tag, reg in (("axis-umbra", "umbra"), ("axis-annular", "annular")):
        xs = [x for x in gin if x["tag"] == tag]
        ok = len(xs) >= 10 and all(x["_C"] < M.mpf(2) ** -40 and x["_region"] == reg for x in xs)
        log.check(ok, "(g)(h) inputs: %d on the axis in the %s region, C under 2^-40 rad (largest C %.3e)" % (
            len(xs), reg, float(max(x["_C"] for x in xs))))
    n = cnt(lambda x: x["_region"] == "annular" and x["_inside"] and not x["tag"].startswith("axis"))
    log.check(n >= 20, "(g)(h) inputs: %d annular inputs inside the band, off the axis (at least 20)" % n)
    by = {}
    for x in gin:
        k = (x["tag"], x["_region"], "in" if x["_inside"] else ("shell" if x["_shell"] else "near"))
        by[k] = by.get(k, 0) + 1
    log.w("(g)(h) inputs by tag, region and place (in the band / outside it, at least 2^-24 A from edges / nearer): "
          + "; ".join("%s %s %s %d" % (k + (v,)) for k, v in sorted(by.items())))


def gh_margins(log, gh, gin):
    """The controls' margins, before the data: each plant's movement at 100 digits from the inputs, against its
    tolerance; asserted to exceed it by 2^20."""
    import mpmath as M
    k100 = 1 + M.mpf(2) ** -100
    sun = [x for x in gin if x["_region"] == "sunlit" and x["_inside"]]
    pen = [x for x in gin if x["_region"] == "penumbra" and x["_inside"]]

    def acc(x, **kw):
        return gh.accel((x["x"], x["y"], x["z"]), (x["is0"], x["is1"], x["is2"]), x["cram"], **kw)
    # C-O1: psun on the sunlit inputs inside the band; its tolerance from the same lanes' largest |M1|, as checked
    base = [acc(x) for x in sun]
    pl = [acc(x, psun=gh.psun * k100) for x in sun]
    big = [max(abs(b[0][c]) for b in base) for c in range(3)] + [max(abs(b[1]) for b in base)]
    mv = max(abs(p[0][c] - b[0][c]) / (big[c] * M.mpf(2) ** -190) for p, b in zip(pl, base) for c in range(3))
    log.check(mv >= 2 ** 20, "margin C-O1: psun x (1 + 2^-100) on %d sunlit inputs moves a by %.3e of (h)'s tolerance "
              "(at least 2^20)" % (len(sun), float(mv)))
    # C-O2: rsun on the penumbra inputs inside the band
    base = [acc(x) for x in pen]
    pl = [acc(x, rsun=gh.rsun * k100) for x in pen]
    big = [max(abs(b[0][c]) for b in base) for c in range(3)] + [max(abs(b[1]) for b in base)]
    mv = M.mpf(0)
    for p, b in zip(pl, base):
        for c in range(3):
            mv = max(mv, abs(p[0][c] - b[0][c]) / (big[c] * M.mpf(2) ** -190))
        mv = max(mv, abs(p[1] - b[1]) / (big[3] * M.mpf(2) ** -190))
    log.check(mv >= 2 ** 20, "margin C-O2: rsun x (1 + 2^-100) on %d penumbra inputs moves (h) by %.3e of its "
              "tolerance (at least 2^20)" % (len(pen), float(mv)))
    # C-O3: rearth in (g), every input: sin B moves
    sb = [gh.re / M.sqrt(M.mpf(x["x"]) ** 2 + M.mpf(x["y"]) ** 2 + M.mpf(x["z"]) ** 2) for x in gin]
    mv = max(s * (k100 - 1) for s in sb) / (max(sb) * M.mpf(2) ** -200)
    log.check(mv >= 2 ** 20, "margin C-O3: rearth x (1 + 2^-100) moves sin B by %.3e of (g)'s tolerance (at least "
              "2^20)" % float(mv))


def gh_write_inputs(cfg, gin, log):
    """The inputs, per-object data, to the ledger's debris-o/ (never the repository); their SHA-256 logged."""
    d = os.path.join(cfg["ledger"], "debris-o")
    os.makedirs(d, exist_ok=True)
    n = 1
    while os.path.exists(os.path.join(d, "o3gh_inputs.%03d.tsv" % n)):
        n += 1
    p = os.path.join(d, "o3gh_inputs.%03d.tsv" % n)
    with open(p, "x", encoding="ascii", newline="\n") as f:
        f.write("# DEBRIS-O O3 (g)(h) inputs: lane, tag, region, place, distance/A, x y z sx sy sz cram (binary64 hex)\n")
        for i, x in enumerate(gin):
            f.write("%d\t%s\t%s\t%s\t%.6e\t%s\n" % (i, x["tag"], x["_region"],
                                                   "in" if x["_inside"] else ("shell" if x["_shell"] else "near"),
                                                   float(x["_dist"] / x["_A"]),
                                                   " ".join(hex64(x[k]) for k in M1_IN["srp"])))
    log.w("(g)(h) inputs written to the ledger as debris-o/%s, SHA-256 %s (%d lanes)" % (
        os.path.basename(p), i_lib.sha256_file(p), len(gin)))


def finite(sf, fm, bits):
    return sf.unpack(fm, bits).kind not in (sf.INF, sf.NAN)


def m1_flags_word(cfg, tag):
    """M1's sticky flags word (o_m1i's footer), one OR over all the run's lanes."""
    for raw in open(os.path.join(cfg["work"], tag + ".out"), "rb"):
        line = raw.decode("ascii")
        if line.startswith("# cft_flags"):
            return line.split()[-1]
    return "-"


def mode_o3gh(cfg, a):
    import mpmath as M
    log = i_lib.Log(cfg["logs"], "o3gh", SCRIPT, [GH_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    degS = programs(cfg)["programs"]["S"]["degree"]
    inp = i2_inputs(cfg)
    seed_tides(cfg, inp)
    gin, gh = gh_inputs(cfg, inp)
    gh_assert(log, gin)
    gh_margins(log, gh, gin)
    gh_write_inputs(cfg, gin, log)
    n = len(gin)
    tw = lambda f: M.mpf(f.numerator) / f.denominator      # noqa: E731
    inside = [i for i in range(n) if gin[i]["_inside"]]
    shell = [i for i in range(n) if gin[i]["_shell"] and not gin[i]["tag"].startswith(("edge", "axis"))]
    edgeax = [i for i in range(n) if gin[i]["tag"].startswith(("edge", "axis"))]
    near = [i for i in range(n) if not gin[i]["_inside"] and not gin[i]["_shell"] and i not in edgeax]
    log.w("(h) inside the band: %d inputs; outside it and at least 2^-24 A from every edge: %d; on the edges and the "
          "axis: %d; others nearer than 2^-24 A to an edge (no criterion): %d" % (len(inside), len(shell), len(edgeax),
                                                                                   len(near)))
    lanes_g = [{k: x[k] for k in M1_IN["shadow"]} for x in gin]
    lanes_h = [{k: x[k] for k in M1_IN["srp"]} for x in gin]
    keep = {}
    for fmt, kind in (("fp64", "cft64"), ("fp128", "cft128"), ("fp256", "cft256")):
        log.w("")
        log.w("== (g) and (h) at %s, M1 %s ==" % (fmt, kind))
        pg = part_program(cfg, "shadow", fmt, log, degS)
        ph = part_program(cfg, "srp", fmt, log, degS)
        lvg = [part_values(pg, "shadow", x) for x in lanes_g]
        lvh = [part_values(ph, "srp", x) for x in lanes_h]
        sg, _m, _o, hg, _i = part_run(pg, "o3gh-%s" % pg.stem, lvg)
        sh_, _m, _o, hh, _i = part_run(ph, "o3gh-%s" % ph.stem, lvh)
        Pg, Bg, Ph, Bh = sg[0][2], sg[0][3], sh_[0][2], sh_[0][3]
        kinds = [kind] + (["native64"] if fmt == "fp64" else [])
        Mg, Mh = {}, {}
        for kd in kinds:
            Mg[kd], hi, ho, model = m1_kern(cfg, "shadow", kd, lanes_g, "o3gh-m1-shadow-%s" % kd, nmax=degS)
            log.w("M1 shadow %s%s: inputs %s outputs %s; flags word %s" % (kd, " --cr" if cr_args(kd) else "", hi, ho,
                                                                          m1_flags_word(cfg, "o3gh-m1-shadow-%s" % kd)))
            Mh[kd], hi, ho, model = m1_kern(cfg, "srp", kd, lanes_h, "o3gh-m1-srp-%s" % kd, nmax=degS)
            log.w("M1 srp %s%s: inputs %s outputs %s; flags word %s" % (kd, " --cr" if cr_args(kd) else "", hi, ho,
                                                                       m1_flags_word(cfg, "o3gh-m1-srp-%s" % kd)))
        log.w("program: shadow segments %s, srp segments %s; marks %d and %d" % (
            hg["segs"], hh["segs"], sum(1 for b in Bg if b & 0x80), sum(1 for b in Bh if b & 0x80)))
        keep[fmt] = (pg, ph, lvg, lvh, Pg, Ph, Mg, Mh)
        cg, ch = Cmp(pg, fmt), Cmp(ph, fmt)
        # (g), every input
        dl = cg.diffs(Pg, Mg[kind])
        nz = sum(1 for (_i, _c, d, _a) in dl if d)
        if fmt in ("fp256", "fp128"):
            k = 200 if fmt == "fp256" else 80
            ok, worst, over = rel_check(dl, 3, k)
            log.check(ok, "O3 (g) %s: |program - M1| <= 2^-%d of each component's largest |M1| on all %d inputs; largest "
                      "share %.3g; values differing %d of %d" % (fmt, k, n, worst, nz, len(dl)))
            if fmt == "fp256":
                u = max((float(d / (am * Fraction(2) ** -237)) for (_i, _c, d, am) in dl if d and am), default=0.0)
                log.w("  (g) binary256: largest difference %.3g units of 2^-237 of its value" % u)
        else:
            for kd in kinds:
                med, big, nz2 = ulps64(pg, Pg, Mg[kd])
                log.w("  (g) binary64 against %s%s: ulps median %.3g largest %.3g (%d of %d differ)" % (
                    kd, " --cr" if cr_args(kd) else "", med, big, nz2, 3 * n))
        # (h), inside the band
        Pi, Mi = [Ph[i] for i in inside], [Mh[kind][i] for i in inside]
        dl = ch.diffs(Pi, Mi)
        nz = sum(1 for (_i, _c, d, _a) in dl if d)
        if fmt in ("fp256", "fp128"):
            k = 190 if fmt == "fp256" else 70
            ok, worst, over = rel_check(dl, 4, k)
            log.check(ok, "O3 (h) %s: |program - M1| <= 2^-%d of each component's largest |M1| on the %d inputs inside "
                      "the band; largest share %.3g; values differing %d of %d" % (fmt, k, len(inside), worst, nz,
                                                                                   len(dl)))
        else:
            for kd in kinds:
                med, big, nz2 = ulps64(ph, Pi, [Mh[kd][i] for i in inside])
                log.w("  (h) binary64 inside the band against %s%s: ulps median %.3g largest %.3g (%d of %d differ)" % (
                    kd, " --cr" if cr_args(kd) else "", med, big, nz2, 4 * len(inside)))
        for (i, c, d, _a) in dl:
            if d:
                j = inside[i]
                log.w("  (h) %s differs: lane %d (%s, %s), component %d, |p - m| %.3e" % (
                    fmt, j, gin[j]["tag"], gin[j]["_region"], c, float(d) if d != float("inf") else d))
        # outside the band, at least 2^-24 A from every edge
        sides = [("program", ph, Ph)] + [("M1 " + kd, ph, Mh[kd]) for kd in kinds]
        bad = []
        for i in shell:
            reg = gin[i]["_region"]
            for nm, pp, vals in sides:
                fm = pp.vals.fm
                if not all(finite(pp.vals.sf, fm, b) for b in vals[i]):
                    bad.append((i, nm, "not finite"))
                    continue
                nu = pp.vals.value(vals[i][3])
                if reg == "sunlit" and nu != 1:
                    bad.append((i, nm, "sunlit nu %r" % float(nu)))
                elif reg == "umbra" and nu != 0:
                    bad.append((i, nm, "umbra nu %r" % float(nu)))
                elif reg not in ("sunlit", "umbra") and abs(M.mpf(nu.numerator) / nu.denominator - gin[i]["_nu"]) > tw(NU_TOL):
                    bad.append((i, nm, "%s nu %r, mpmath %s" % (reg, float(nu), M.nstr(gin[i]["_nu"], 12))))
            if Ph[i] != Mh[kind][i]:
                log.w("  outside the band, lane %d (%s, %s, %.3e A from an edge): program and M1 %s differ (finding, no "
                      "criterion)" % (i, gin[i]["tag"], reg, float(gin[i]["_dist"] / gin[i]["_A"]), kind))
        for b in bad:
            log.w("  outside the band: lane %d %s: %s" % b)
        log.check(not bad, "O3 (h) %s outside the band, %d inputs at least 2^-24 A from every edge: finite on every side, "
                  "sunlit nu exactly 1, umbra exactly 0, elsewhere within 2^-4 of mpmath's (sides %s)" % (
                      fmt, len(shell), ", ".join(s[0] for s in sides)))
        # the edges and the axis
        bad = []
        for i in edgeax:
            for nm, pp, vals in sides:
                fm = pp.vals.fm
                if not all(finite(pp.vals.sf, fm, b) for b in vals[i]):
                    bad.append((i, nm, "not finite"))
                    continue
                nu = pp.vals.value(vals[i][3])
                if not (-NU_TOL <= nu <= 1 + NU_TOL):
                    bad.append((i, nm, "nu %r" % float(nu)))
            gs = [("program", pg, Pg)] + [("M1 " + kd, pg, Mg[kd]) for kd in kinds]
            for nm, pp, vals in gs:
                if not all(finite(pp.vals.sf, pp.vals.fm, b) for b in vals[i]):
                    bad.append((i, nm + " (g)", "not finite"))
        for b in bad:
            log.w("  edges and axis: lane %d %s: %s" % b)
        log.check(not bad, "O3 (g)(h) %s on the edges and the axis, %d inputs: every output finite on every side, nu in "
                  "[-2^-4, 1 + 2^-4]" % (fmt, len(edgeax)))
        diffn = sum(1 for i in near if Ph[i] != Mh[kind][i])
        log.w("  nearer than 2^-24 A to an edge, not built on one (no criterion): %d inputs, %d differing from M1 %s" % (
            len(near), diffn, kind))
        # the invalid flag, the program's lanes
        fg = [i for i in range(n) if Bg[i] & 0x01]
        fh = [i for i in range(n) if Bh[i] & 0x01]
        log.check(not fg and not fh, "O3 (g)(h) %s the invalid flag (lane byte bit 0) clear on every input: (g) %d raised, "
                  "(h) %d raised, of %d" % (fmt, len(fg), len(fh), n))
        for i in (fg + fh)[:20]:
            log.w("  invalid raised: lane %d (%s, %s)" % (i, gin[i]["tag"], gin[i]["_region"]))
    # --- the controls, binary256
    pg, ph, lvg, lvh, Pg, Ph, Mg, Mh = keep["fp256"]

    def ctl(name, prog, part, lv, M0, idx, nm, check):
        lv2 = [dict(lv[i]) for i in idx]
        for d in lv2:
            d[nm] = scaled(prog, d[nm])
        segs, _m, _o, _h, _i = part_run(prog, "o3gh-%s-%s" % (name, prog.stem), lv2)
        dl = Cmp(prog, "fp256").diffs(segs[0][2], [M0[i] for i in idx])
        ok = check(dl)
        log.check(not ok, "%s (control) %s x (1 + 2^-100), %s fp256 on %d lanes: the criterion FAILS, as it must" % (
            name, nm, part, len(idx)))
    sun_in = [i for i in inside if gin[i]["_region"] == "sunlit"]
    pen_in = [i for i in inside if gin[i]["_region"] == "penumbra"]
    ctl("C-O1", ph, "srp", lvh, Mh["cft256"], sun_in, "psun", lambda dl: rel_check(dl, 4, 190)[0])
    ctl("C-O2", ph, "srp", lvh, Mh["cft256"], pen_in, "rsun", lambda dl: rel_check(dl, 4, 190)[0])
    ctl("C-O3", pg, "shadow", lvg, Mg["cft256"], list(range(n)), "rearth", lambda dl: rel_check(dl, 3, 200)[0])
    # C-O6: x/A's clamp removed
    pp = part_program(cfg, "srp", "fp256", log, degS, plant="noclamp_xa")
    lv6 = [part_values(pp, "srp", x) for x in lanes_h]
    s6, _m, _o, h6, _i = part_run(pp, "o3gh-C-O6-%s" % pp.stem, lv6)
    b6 = s6[0][3]
    sun_sh = [i for i in range(n) if gin[i]["_region"] == "sunlit" and gin[i]["_dist"] >= tw(SHELL) * gin[i]["_A"]]
    umb_sh = [i for i in range(n) if gin[i]["_region"] == "umbra" and gin[i]["_dist"] >= tw(SHELL) * gin[i]["_A"]]
    ns = sum(1 for i in sun_sh if b6[i] & 1)
    nu_ = sum(1 for i in umb_sh if b6[i] & 1)
    nus = sum(1 for i in range(n) if Ph[i][3] != s6[0][2][i][3])
    log.w("C-O6: segments %s; invalid raised on %d of %d sunlit and %d of %d umbra inputs at least 2^-24 A from every "
          "edge; nu changed on %d lanes of %d" % (h6["segs"], ns, len(sun_sh), nu_, len(umb_sh), nus, n))
    log.check(ns >= 1 and nu_ >= 1, "C-O6 (control) x/A's clamp removed, srp fp256: the invalid-flag assertion FAILS on "
              "the sunlit inputs and on the umbra inputs, as it must")
    sys.exit(1 if log.close() else 0)


# ------------------------------------------------------------------ I3

I3_DRAW_SEED = 20261123          # the draw's seed, fixed before the data
BANDS_KM = ((None, 400), (400, 600), (600, 800), (800, None))
I3_EXCLUDE = {1595: "E0003: M1 (DEBRIS-H's A256) decayed it at step 1396, 5.8 h after T_s; a lane that re-enters "
                    "leaves the model's domain, and I3's tolerance bounds rounding and the frame, not a re-entry"}


def perigee_km(state):
    """The osculating two-body perigee height above 6,378.137 km, from a binary64 state (GM of EIGEN-6C4)."""
    import math
    mu = 3.986004415e14
    r, v = state[:3], state[3:]
    rn = math.sqrt(sum(x * x for x in r))
    v2 = sum(x * x for x in v)
    h = [r[1] * v[2] - r[2] * v[1], r[2] * v[0] - r[0] * v[2], r[0] * v[1] - r[1] * v[0]]
    vxh = [v[1] * h[2] - v[2] * h[1], v[2] * h[0] - v[0] * h[2], v[0] * h[1] - v[1] * h[0]]
    e = [vxh[i] / mu - r[i] / rn for i in range(3)]
    en = math.sqrt(sum(x * x for x in e))
    a = 1.0 / (2.0 / rn - v2 / mu)
    return (a * (1.0 - en) - 6378137.0) / 1000.0


def band_of(hp):
    for b, (lo, hi) in enumerate(BANDS_KM):
        if (lo is None or hp >= lo) and (hi is None or hp < hi):
            return b
    raise SystemExit("no band")


def i3_sample(cfg, log=None):
    """Decision 6: 64 of DEBRIS-H's seed, 16 a perigee band (under 400, 400 to 600, 600 to 800, 800 km and over), drawn
    by random.Random(I3_DRAW_SEED) from each band's eligible objects in index order; a band short of 16 gives all it has
    and the rest come from the nearest band with objects to spare (the lower band on a tie). Before the draw: the
    objects of I3_EXCLUDE, and every object whose state and bc equal a lower index's bit for bit (docked vehicles share
    element sets, DEBRIS-F's narrowing 11), are set aside."""
    import random
    rows = V.read_seed(cfg["seed"])
    seen, dup = {}, set()
    for r in rows:
        key = (tuple(r[2]), r[3])
        if key in seen:
            dup.add(r[0])
        else:
            seen[key] = r[0]
    elig = [[] for _ in BANDS_KM]
    for r in rows:
        if r[0] in I3_EXCLUDE or r[0] in dup:
            continue
        elig[band_of(perigee_km(r[2]))].append(r[0])
    R = random.Random(I3_DRAW_SEED)
    take = [min(16, len(e)) for e in elig]
    short = 64 - sum(take)
    while short > 0:
        for b in range(len(BANDS_KM)):
            if take[b] < 16:
                for dist in range(1, len(BANDS_KM)):
                    cands = [x for x in (b - dist, b + dist) if 0 <= x < len(BANDS_KM) and len(elig[x]) > take[x]]
                    if cands:
                        take[cands[0]] += 1
                        short -= 1
                        break
                break
        else:
            break
    picks = [sorted(R.sample(elig[b], take[b])) for b in range(len(BANDS_KM))]
    if log:
        log.w("I3 sample: seed %s sha256 %s, %d objects; set aside: %d duplicates of a lower index, and %s" % (
            os.path.basename(cfg["seed"]), i_lib.sha256_file(cfg["seed"]), len(rows), len(dup),
            "; ".join("index %d (%s)" % kv for kv in sorted(I3_EXCLUDE.items()))))
        log.w("I3 sample: eligible by band %s; drawn %s (random.Random(%d))" % (
            [len(e) for e in elig], take, I3_DRAW_SEED))
    return picks, rows


def build_program_runs(prog, T0, nruns, nseg, rows_sel, tag, frame_shift=None):
    """The runs file (hour blocks from T0, each its own DE421 sub-interval and frame fit) and the INIT file of the
    selected seed rows. frame_shift: {run index: block offset} gives that run another block's fit (C13)."""
    T_starts = [T0 + 3600 * k for k in range(nruns)]
    spec = program_runs_spec(prog, T_starts, nseg)
    if frame_shift:
        for ri, off in frame_shift.items():
            src = spec[ri + off]
            v = dict(spec[ri]["values"])
            v.update(prog.vals.frame_block(src["fit"]))
            spec[ri]["shared"] = {nm: v[nm] for nm in prog.lane_names if nm not in OWN}
            spec[ri]["bank"] = prog.bank(v)
    init = lanes_init(prog, rows_sel, T0)
    cfg = prog.cfg
    shared_names = [nm for nm in prog.lane_names if nm in spec[0]["shared"]]
    shared = [prog.scr_slot[nm] for nm in shared_names]
    runs = [(r["nseg"], prog.scr_slot["t"], r["t_enc"], r["bank"], [r["shared"][nm] for nm in shared_names]) for r in spec]
    rp = os.path.join(cfg["work"], tag + ".runs.bin")
    ip = os.path.join(cfg["work"], tag + ".init.bin")
    V.write_runs(rp, prog.esz, prog.nconst, prog.nscr, prog.nstate, shared, runs)
    V.write_init(ip, prog.esz, init)
    return rp, ip, spec, init


def drive(cfg, prog, rp, ip, n, prefix):
    r = subprocess.run([exe(cfg, "i_run"), "run", "--image", os.path.join(cfg["img"], prog.stem + ".cftp"), "--runs", rp,
                        "--init", ip, "--lanes", str(n), "--depth", str(prog.depth), "--out", prefix],
                       capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("i_run: exit %d: %s" % (r.returncode, r.stderr))
    return r.stdout


def m1_traj(cfg, kind, idx, nsteps, out, extra=()):
    cmd = [exe(cfg, M1EXE), "traj", kind, "--table", cfg["frame_table"], "--seed",
           "%s:%s" % (cfg["seed"], i_lib.sha256_file(cfg["seed"])), "--idx", ",".join(str(i) for i in idx),
           "--nsteps", str(nsteps), "--every", "40", "--out", out] + list(extra)
    r = subprocess.run(cmd, capture_output=True, text=True, env=m1env(cfg))
    if r.returncode:
        raise SystemExit("o_m1i traj %s: %s" % (kind, r.stderr))


# ------------------------------------------------------------------ O4 on the desktop (I3's form)

O4D_CRIT = """O4 on the desktop (a functional test only, no control; the full run is the box's): 8 of I3's 64 (the first 2
drawn in each band), 2 hours from DEBRIS-H's T_s (480 steps, two one-hour runs of 6 segments); each program (S, and F
where built) at binary64, binary128 and binary256 where its image compiled, against M1 set to that program's forces
(o_m1i traj --model prog --nmax N --srp 1: central, degrees 2..N, the Sun, the Moon, 28-band drag, radiation pressure
with the conical shadow, frame = 1) at native64 --cr, cft64, cft128 and cft256, from the seed's binary64 states and cram
at T_s.
Criterion (tests/i_analyze.py's, DEBRIS-I's, reused unchanged): |program at p - M1 at the matching kind| <=
64 n 2^-p S + T_frame at every boundary and object, S = 7e6 m and T_frame = 1e-3 m for positions, S = 8e3 m/s and
T_frame = 1e-6 m/s for velocities; binary64 / native64 --cr reported beside; t equals M1's host stage time at every
boundary, exactly. Every mark is replayed by lang.run before its state is used; a criterion is evaluated only on unmarked
or replayed-equal states.
Measurements: the share of each tolerance used (median and largest); binary64 against binary256, position, at 1 and 2
hours."""


def mode_o4d(cfg, a):
    import i_analyze as A
    log = i_lib.Log(cfg["logs"], "o4_desktop", SCRIPT, [O4D_CRIT], keep_dir=cfg["kept"],
                    modules=MODULES + [os.path.join(HERE, "i_analyze.py")])
    picks, rows = i3_sample(cfg, log)
    sel = sorted([p[0] for p in picks] + [p[1] for p in picks])
    log.w("desktop objects: 8 (2 a band), seed indices %s" % sel)
    rows_sel = [rows[i] for i in sel]
    T0 = Fraction(rows[0][1])
    nsteps = 480
    steps = list(range(40, nsteps + 1, 40))
    pj = programs(cfg)
    for P in [p for p in ("S", "F") if p in pj["programs"] and (not a.program or p == a.program)]:
        pr = pj["programs"][P]
        N = pr["degree"]
        log.w("")
        log.w("== %s: degree %d, layout %s, %s ==" % (P, N, pr["layout"], pr["target"]))
        precs = {}
        fmts = [f for f in ("fp64", "fp128", "fp256") if f in pr["images"]]
        for fmt in fmts:
            prog = get_program(cfg, P, fmt, log)
            rp, ip, spec, init = build_program_runs(prog, T0, 2, 6, rows_sel, "o4d-%s" % prog.stem)
            pre = os.path.join(cfg["work"], "o4d-%s" % prog.stem)
            drive(cfg, prog, rp, ip, len(sel), pre)
            rec, lb = A.read_prog_segs(pre + ".seg.bin", sel, prog.nstate, prog.esz)
            marks = V.read_marks(pre + ".marks.bin", prog.nscr, prog.nstate, prog.esz)
            log.w("program %s %s: image %s, runs %s, init %s, segments %s; marks %d" % (
                P, fmt, i_lib.sha256_file(os.path.join(cfg["img"], prog.stem + ".cftp")), i_lib.sha256_file(rp),
                i_lib.sha256_file(ip), i_lib.sha256_file(pre + ".seg.bin"), len(marks)))
            for (r_, s_, l_, pre_s, post_s) in marks:
                run = spec[r_]
                ref, _fl = interp_lane(prog, pre_s[:prog.nstate], pre_s[prog.nstate:], prog.bank_params(run["values"]),
                                       40)
                eq = same(prog, ref, post_s)
                log.w("  mark run %d seg %d lane %d (index %d): replayed, %s" % (r_ + 1, s_, l_, sel[l_],
                                                                                "equal" if eq else "DIFFERS"))
                if not eq:
                    raise SystemExit("a replay differs: the lane's later states are void; the redo is not built for "
                                     "the desktop test")
            precs[fmt] = rec
        m1recs = {}
        for kind in ("native64", "cft64", "cft128", "cft256"):
            op = os.path.join(cfg["work"], "o4d-m1-%s-%s.txt" % (P, kind))
            m1_traj(cfg, kind, sel, nsteps, op, ["--model", "prog", "--nmax", str(N), "--srp", "1"] + cr_args(kind))
            m1recs[kind], _k = A.read_m1_traj(op)
            log.w("M1 %s%s --model prog --nmax %d --srp 1: output sha256 %s" % (
                kind, " --cr" if cr_args(kind) else "", N, i_lib.sha256_file(op)))
        for fmt in fmts:
            for kind in ([A.KIND_OF[fmt]] + (["native64"] if fmt == "fp64" else [])):
                fails, shares, tbad, nanp = A.i3_compare(precs[fmt], fmt, m1recs[kind], A.FMT_OF_KIND[kind], steps, sel,
                                                         A.P_OF[fmt])
                med, big, n = A.stats(shares)
                text = ("O4 desktop %s %s against %s: %d values at %d boundaries x %d objects; share of the tolerance "
                        "median %.3g, largest %.3g; t mismatches %d; NaN pairs %d; over %d" % (
                            P, fmt, kind, n, len(steps), len(sel), med, big, len(tbad), nanp, len(fails)))
                if kind == A.KIND_OF[fmt]:
                    log.check(not fails and not tbad, text)
                else:
                    log.w("(beside) " + text)
        if "fp64" in precs and "fp256" in precs:
            for n in (240, 480):
                d = [A.pos_diff(precs["fp64"][(i, n)][1:4], "fp64", precs["fp256"][(i, n)][1:4], "fp256") for i in sel]
                med, big, _n = A.stats(d)
                log.w("%s binary64 against binary256 at %d h: position difference median %.3e m, largest %.3e m "
                      "(8 objects)" % (P, n // 240, med, big))
    sys.exit(1 if log.close() else 0)


# ------------------------------------------------------------------ O1 (I0's desktop half, one archive)

ARCHIVES = {"9e8ff270": "7814576d5d4d23fa4c1797553a32cd19b4e1d4c8f2d67fb7faecc9cfecb1c4bb"}   # lead.md's
I0_KINDS = [("native32", []), ("native64", []), ("native32", ["--cr"]), ("native64", ["--cr"]), ("cft32", []),
            ("cft64", []), ("cft128", []), ("cft256", [])]
# DEBRIS-I's I0 (studies/debris-i/logs/i0_desktop.001.log and box/logs/box_i0.*.log, both archives equal): the SHA-256
# of m1i traj's 112 state lines for the test seed's objects 0..15, 240 steps, M1's full model, at each kind
I0_LINES = {"native32": "e323798725e0b97262d7585751f43a0cf379cf6ee208edf5f6ed8c6513209c45",
            "native64": "920aa6868114b2142fc3f591a7bdf8a6a1149b526c09fb6f234cf94acccff2ed",
            "native32-cr": "e323798725e0b97262d7585751f43a0cf379cf6ee208edf5f6ed8c6513209c45",
            "native64-cr": "920aa6868114b2142fc3f591a7bdf8a6a1149b526c09fb6f234cf94acccff2ed",
            "cft32": "e323798725e0b97262d7585751f43a0cf379cf6ee208edf5f6ed8c6513209c45",
            "cft64": "920aa6868114b2142fc3f591a7bdf8a6a1149b526c09fb6f234cf94acccff2ed",
            "cft128": "57b3cd71ecd7f46e070d5585aaae6287ffd6fe8108f069a01af722bcb81ee8ea",
            "cft256": "4a102ec432f5b970ed59e04f6fedcd4e414c10249bc28549564a81dbb0149811"}

O1_CRIT = """O1: the pin and the builds (the desktop's half; the box's is the lead's, modes box-build and box-o1). M1's
equality across libcft's two archives is not repeated (the plan's section 5): the archive and src/ are unchanged since
DEBRIS-I's I0 showed it, and O1 checks both by hash.
 P1 the archive's SHA-256 equals lead.md's (9e8ff270 7814576d...);
 P2 every member of the archive equals its file in the extracted tree, byte for byte (so libcft, cftc and the
    interpreter come from the archive); files beyond the members are the build's outputs, counted;
 P3 src/ is byte-identical to commit 1646c96 (tests/build_o.sh check against studies/debris-i/src_1646c96.sha256, its
    S1), every source's SHA-256 printed; the build's log (tests/build_o.sh) is kept, and the binaries in use carry the
    SHA-256 their build printed;
 P4o o_m1i (src/ and tests/o_m1i.c on this libcft) reproduces DEBRIS-I's I0: for the test seed's objects 0..15, 240
    steps, M1's full model, at native32, native64, native32 --cr, native64 --cr, cft32, cft64, cft128 and cft256, the
    SHA-256 of its 112 state lines equals the one DEBRIS-I's I0 printed for that kind (I0_LINES, from
    studies/debris-i/logs/i0_desktop.001.log);
 C1 (control) a copy of src/ with one byte of m1_consts.h changed must FAIL P3's check, naming m1_consts.h;
 C2 (control) the cft64 run with object 3's x one binary64 ulp up must FAIL P4o's equality, in object 3's lines and in
    no other object's."""


def tar_check(tar_path, tree):
    """Every regular member of the tar equals the file under tree (git archive's layout, no top folder)."""
    import tarfile
    n, bad = 0, []
    with tarfile.open(tar_path) as t:
        for m in t:
            if not m.isfile():
                continue
            n += 1
            data = t.extractfile(m).read()
            p = os.path.join(tree, m.name)
            if not os.path.isfile(p) or open(p, "rb").read() != data:
                bad.append(m.name)
    nfiles = sum(len(f) for _d, _s, f in os.walk(tree))
    return n, nfiles, bad


def traj_lines(path):
    return [ln for ln in open(path, "rb").read().decode("ascii").splitlines() if ln.startswith("S ")]


def fwd(p):
    return p.replace(chr(92), "/")


def mode_o1(cfg, a):
    import shutil
    log = i_lib.Log(cfg["logs"], "o1_desktop", SCRIPT, [O1_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    for c, sha in ARCHIVES.items():
        tp = os.path.join(cfg["tools"], "cft-fp256-%s.tar" % c)
        h = i_lib.sha256_file(tp)
        log.check(h == sha, "P1 archive %s SHA-256 %s equals lead.md's" % (c, h))
        n, nf, bad = tar_check(tp, cfg["fp256"])
        log.check(not bad and n > 2000, "P2 tree %s: %d archive members, each equal to its extracted file (%d differ or "
                  "are missing); the tree holds %d files, the rest the build's outputs" % (c, n, len(bad), nf))
        log.w("libcft.a from %s: SHA-256 %s" % (c, i_lib.sha256_file(os.path.join(cfg["fp256"], "host", "libcft.a"))))
    bsh = fwd(os.path.join(HERE, "build_o.sh"))
    bash = cfg.get("bash", "bash")
    exp = fwd(os.path.join(cfg["repo"], "studies", "debris-i", "src_1646c96.sha256"))
    r = subprocess.run([bash, bsh, "check", fwd(os.path.join(cfg["repo"], "src")), exp], capture_output=True, text=True)
    for ln in r.stdout.splitlines():
        log.w("  " + ln)
    log.check(r.returncode == 0 and "CRITERION S1 PASS (18 files)" in r.stdout,
              "P3 src/ equals commit 1646c96 (build_o.sh check; build_o.sh SHA-256 %s)" % i_lib.sha256_file(bsh))
    bl = cfg["build_log"]
    txt = open(bl, "rb").read().decode("ascii", "replace")
    log.w("build log %s SHA-256 %s; its criteria: %s" % (os.path.basename(bl), i_lib.sha256_file(bl), ", ".join(
        x for x in txt.splitlines() if x.startswith("CRITERION") or x.startswith("BUILD"))))
    log.check("BUILD PASS" in txt, "P3 the build log ends in BUILD PASS")
    for exe_name in ("o_m1i", "i_run"):
        got = i_lib.sha256_file(exe(cfg, exe_name))
        log.check(got in txt, "P3 %s: SHA-256 %s is the one its build printed" % (exe_name, got))
    tmp = os.path.join(cfg["work"], "o1-c1-src")
    if os.path.exists(tmp):
        raise SystemExit("%s exists: C1 never overwrites" % tmp)
    shutil.copytree(os.path.join(cfg["repo"], "src"), tmp)
    p = os.path.join(tmp, "m1_consts.h")
    b = bytearray(open(p, "rb").read())
    b[100] ^= 0x01
    open(p, "wb").write(bytes(b))
    r = subprocess.run([bash, bsh, "check", fwd(tmp), exp], capture_output=True, text=True)
    named = [ln.split()[1] for ln in r.stdout.splitlines() if ln.endswith("DIFFERS")]
    log.check(r.returncode != 0 and named == ["m1_consts.h"], "C1 (control) one byte of m1_consts.h changed: the check "
              "FAILS, naming %s" % named)
    seed = cfg["test_seed"]
    ss = "%s:%s" % (seed, i_lib.sha256_file(seed))
    idx = ",".join(str(i) for i in range(16))
    outs = {}
    for kind, extra in I0_KINDS:
        name = kind + ("-cr" if extra else "")
        op = os.path.join(cfg["work"], "o1-%s.txt" % name)
        cmd = [exe(cfg, M1EXE), "traj", kind, "--table", cfg["frame_table"], "--seed", ss, "--idx", idx, "--nsteps", "240",
               "--every", "40", "--out", op, "--model", "full"] + extra
        r = subprocess.run(cmd, capture_output=True, text=True, env=m1env(cfg))
        if r.returncode:
            raise SystemExit("o_m1i %s: %s" % (name, r.stderr))
        outs[name] = op
        la = traj_lines(op)
        h = i_lib.sha256_bytes("\n".join(la).encode())
        log.check(h == I0_LINES[name] and len(la) == 16 * 7, "P4o %s: %d state lines, SHA-256 of the lines %s, DEBRIS-I's "
                  "I0 %s" % (name, len(la), h, I0_LINES[name]))
    op = os.path.join(cfg["work"], "o1-cft64-plant3.txt")
    cmd = [exe(cfg, M1EXE), "traj", "cft64", "--table", cfg["frame_table"], "--seed", ss, "--idx", idx, "--nsteps", "240",
           "--every", "40", "--out", op, "--model", "full", "--plant-x", "3"]
    r = subprocess.run(cmd, capture_output=True, text=True, env=m1env(cfg))
    la, lb = traj_lines(op), traj_lines(outs["cft64"])
    diff_obj = sorted(set(x.split()[1] for x, y in zip(la, lb) if x != y))
    log.check(diff_obj == ["3"], "C2 (control) object 3's x one ulp up: P4o's equality FAILS in object 3 alone (objects "
              "differing: %s)" % diff_obj)
    sys.exit(1 if log.close() else 0)


# ------------------------------------------------------------------ O5 (DEBRIS-I's I4)

O5_CRIT = """O5 (DEBRIS-I's I4): the authorities, through the programs' own route (O's part systems, O2's images).
(a) testpo.421: every point whose pair the ephemeris part computes - (target, centre) = (10, 3), (3, 10), (11, 3) and
    (3, 11), coordinates 1 to 3, inside DE421's coverage - by part (d) at binary64 and at binary256, at the point's
    epoch (t = (JED - 2461329.5) x 86400 s; the sub-interval M1's floor rule takes), the value in AU being the part's
    metres divided exactly by 1,000 x DE421's AU (km): |value - testpo's| <= 1e-13 AU at every point (E5's tolerance).
    Control (E5's P2b): the Moon's coefficient c_0 of the coordinate the first Moon point tests, in that point's lane,
    raised by 1e-3 km: that point must FAIL.
(b) Lasser et al.'s direct tides of the Sun and the Moon, at every tenth of the 2,880 epochs (288): the epoch's time as
    M1's lasser3 forms it (TT = GPS + 51.184 s, TDB - TT two-term, binary64), part (d) at that time, then part (c) at
    the CRF position (the file's decimal strings, rounded once) with part (d)'s Sun and Moon, at binary64 and binary256:
    max over the epochs of |a - a_Lasser| (the norm) < 1e-11 m/s^2 for the Sun and for the Moon (E4's tolerance).
    Control: the Moon's GM scaled by (1 + 1e-3) must FAIL the Moon's tide.
(c) reported, no criterion: the program's central term plus degrees 2..N at each program's degree N (parts (a), (b)) at Lasser et al.'s TRF
    positions, against their degree-180 field (02gravityfield_itrf.txt: degrees 2..180, the central term added here by
    part (a), as E4's T1 compared degrees 2..180): the difference is truncation."""


def read_testpo(path, de):
    rows, started = [], False
    for raw in open(path, "rb"):
        line = raw.decode("ascii", "replace")
        w = line.split()
        if not started:
            if w and w[0] == "EOT":
                started = True
            continue
        if len(w) < 7:
            continue
        try:
            t, c, x = int(w[3]), int(w[4]), int(w[5])
            jed = Fraction(w[2])
        except ValueError:
            continue
        if (t, c) not in ((10, 3), (3, 10), (11, 3), (3, 11)) or not 1 <= x <= 3:
            continue
        if not (Fraction(de.ss[0]) <= jed <= Fraction(de.ss[1])):
            continue
        rows.append((jed, t, c, x, Fraction(w[6])))
    return rows


def read_lasser_rows(path):
    out = []
    for raw in open(path, "rb"):
        w = raw.decode("ascii", "replace").split()
        if len(w) >= 4 and not w[0].startswith("#") and w[0][0].isdigit():
            try:
                out.append([w[0]] + [Fraction(x) for x in w[1:4]] + w[1:4])
            except ValueError:
                pass
    return out


def tdb_minus_tt(jd):
    import math
    g = (357.53 + 0.98560028 * (jd - 2451545.0)) * (3.141592653589793 / 180.0)
    return 0.001657 * math.sin(g) + 0.000014 * math.sin(2.0 * g)


def mode_o5(cfg, a):
    import math
    dS = programs(cfg)["programs"]["S"]["degree"]
    log = i_lib.Log(cfg["logs"], "o5", SCRIPT, [O5_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    dl = cfg["downloads"]
    tp = os.path.join(dl, "testpo.421", "testpo.421")
    log.w("inputs: testpo.421 %s; 00orbit_icrf.txt %s; 03directTideSun_icrf.txt %s; 03directTideMoon_icrf.txt %s; "
          "00orbit_itrf.txt %s; 02gravityfield_itrf.txt %s" % tuple(i_lib.sha256_file(os.path.join(dl, n, n)) for n in (
              "testpo.421", "00orbit_icrf.txt", "03directTideSun_icrf.txt", "03directTideMoon_icrf.txt",
              "00orbit_itrf.txt", "02gravityfield_itrf.txt")))
    for fmt in ("fp64", "fp256"):
        pb = part_program(cfg, "bodies", fmt, log, dS)
        de = pb.vals.de
        au_m = Fraction(de.au_km) * 1000
        pts = read_testpo(tp, de)
        epochs = sorted(set(p[0] for p in pts))
        ts = {j: (j - Fraction(4922659, 2)) * 86400 for j in epochs}
        cache = {}
        lv = [part_values(pb, "bodies", {"t": ts[j]}, None, cache) for j in epochs]
        segs, _m, _o, h, _i = part_run(pb, "i4a-%s" % pb.stem, lv)
        out = {j: segs[0][2][k] for k, j in enumerate(epochs)}

        def value(p, o):
            jed, t, c, x, _v = p
            body = o[x - 1] if (t, c) in ((11, 3), (3, 11)) else o[3 + x - 1]
            v = pb.vals.value(body) / au_m
            return -v if t == 3 else v
        worst = max(abs(value(p, out[p[0]]) - p[4]) for p in pts)
        log.check(worst <= Fraction(1, 10 ** 13), "O5 (a) %s: %d testpo points (%d epochs), largest |value - testpo| %.3e AU <= 1e-13"
                  % (fmt, len(pts), len(epochs), float(worst)))
        # P2b
        first = next(p for p in pts if 10 in (p[1], p[2]))
        k = epochs.index(first[0])
        d = dict(lv[k])
        nm = "mo%d_0" % (first[3] - 1)
        d[nm] = pb.vals.q(pb.vals.value(d[nm]) + Fraction(1, 1000))
        segs2, _m, _o, _h, _i = part_run(pb, "i4a-p2b-%s" % pb.stem, [d])
        bad = abs(value(first, segs2[0][2][0]) - first[4])
        log.check(bad > Fraction(1, 10 ** 13), "O5 (a) %s control P2b: the Moon's c_0 of coordinate %d raised 1e-3 km at JED %s: "
                  "|value - testpo| %.3e AU FAILS 1e-13" % (fmt, first[3], first[0], float(bad)))
    # (b) the tides
    orb = read_lasser_rows(os.path.join(dl, "00orbit_icrf.txt", "00orbit_icrf.txt"))
    LS = read_lasser_rows(os.path.join(dl, "03directTideSun_icrf.txt", "03directTideSun_icrf.txt"))
    LM = read_lasser_rows(os.path.join(dl, "03directTideMoon_icrf.txt", "03directTideMoon_icrf.txt"))
    log.check(len(orb) == len(LS) == len(LM) == 2880, "the benchmark files hold 2,880 epochs each")
    eps = list(range(0, 2880, 10))
    for fmt in ("fp64", "fp256"):
        pb = part_program(cfg, "bodies", fmt, log, dS)
        pt = part_program(cfg, "tides", fmt, log, dS)
        tt = []
        for e in eps:
            sec = 30.0 * e + 51.184
            sec += tdb_minus_tt(2454650.5 + sec / 86400.0)
            tt.append(Fraction(float(Fraction(-577065600) + Fraction(sec))))
        cache = {}
        lvb = [part_values(pb, "bodies", {"t": t}, None, cache) for t in tt]
        segs, _m, _o, _h, _i = part_run(pb, "i4b-bodies-%s" % pb.stem, lvb)
        bod = segs[0][2]

        def tide_lanes(gmm_scale=None):
            lanes = []
            for k, e in enumerate(eps):
                d = {"x": pt.vals.d(orb[e][4]), "y": pt.vals.d(orb[e][5]), "z": pt.vals.d(orb[e][6])}
                for i in range(3):
                    d["is%d" % i] = bod[k][i]
                    d["im%d" % i] = bod[k][3 + i]
                d["gms"], d["gmm"] = pt.vals.v["gms"], pt.vals.v["gmm"]
                if gmm_scale:
                    d["gmm"] = pt.vals.q(pt.vals.value(d["gmm"]) * gmm_scale)
                lanes.append(d)
            return lanes
        for tag, sc in (("", None), ("-ctl", 1 + Fraction(1, 1000))):
            segs, _m, _o, _h, _i = part_run(pt, "i4b-tides%s-%s" % (tag, pt.stem), tide_lanes(sc))
            res = segs[0][2]
            ws = wm = 0.0
            for k, e in enumerate(eps):
                a = [pt.vals.value(x) for x in res[k]]
                ds = math.sqrt(float(sum((a[i] - LS[e][1 + i]) ** 2 for i in range(3))))
                dm = math.sqrt(float(sum((a[3 + i] - LM[e][1 + i]) ** 2 for i in range(3))))
                ws, wm = max(ws, ds), max(wm, dm)
            if not tag:
                log.check(ws < 1e-11, "O5 (b) %s Sun: max |da| %.3e m/s^2 < 1e-11 over %d epochs" % (fmt, ws, len(eps)))
                log.check(wm < 1e-11, "O5 (b) %s Moon: max |da| %.3e m/s^2 < 1e-11 over %d epochs" % (fmt, wm, len(eps)))
            else:
                log.check(wm > 1e-11, "O5 (b) %s control: the Moon's GM x (1 + 1e-3): max |da| %.3e m/s^2 FAILS 1e-11" % (fmt, wm))
    # (c) truncation, reported
    orbt = read_lasser_rows(os.path.join(dl, "00orbit_itrf.txt", "00orbit_itrf.txt"))
    LG = read_lasser_rows(os.path.join(dl, "02gravityfield_itrf.txt", "02gravityfield_itrf.txt"))
    for fmt, dg in [("fp64", d_) for (p_, d_) in part_list(cfg) if p_ == "grav"]:
        pg = part_program(cfg, "grav", fmt, log, dg)
        lanes = [{"rbx": None} for _ in eps]
        lv = []
        for e in eps:
            d = {"rbx": pg.vals.d(orbt[e][4]), "rby": pg.vals.d(orbt[e][5]), "rbz": pg.vals.d(orbt[e][6])}
            for nm in pg.lane_names:
                d.setdefault(nm, pg.vals.v.get(nm))
            lv.append(d)
        segs, _m, _o, _h, _i = part_run(pg, "i4c-%s" % pg.stem, lv)
        w = 0.0
        for k, e in enumerate(eps):
            a = [pg.vals.value(x) for x in segs[0][2][k]]
            w = max(w, math.sqrt(float(sum((a[i] - LG[e][1 + i]) ** 2 for i in range(3)))))
        log.w("O5 (c) reported, %s: degrees 2..%d against Lasser et al.'s 2..180 at %d TRF epochs: largest |da| %.3e m/s^2 "
              "(truncation, no criterion)" % (fmt, dg, len(eps), w))
    sys.exit(1 if log.close() else 0)


# ------------------------------------------------------------------ the box's modes (standard library only)
# They work from a run folder ROOT holding in/ (what tests/i_harness.py stage wrote, its EXPECTED.sha256 beside it), and
# write build/, logs/ and out/ beside in/, never overwriting a log and deleting nothing. Every path is relative to
# ROOT, so no home folder reaches a log. Per-object outputs (states) go to out/: they go to the ledger, never to the
# repository; a log holds hashes, counts and aggregates, and names an object only by its index in DEBRIS-H's seed.

def box_paths(root):
    p = {"root": root, "in": os.path.join(root, "in"), "build": os.path.join(root, "build"),
         "logs": os.path.join(root, "logs"), "out": os.path.join(root, "out")}
    for k in ("build", "logs", "out"):
        os.makedirs(p[k], exist_ok=True)
    return p


def box_log(p, name, crit):
    return i_lib.Log(p["logs"], name, SCRIPT, [crit], keep_dir=None, modules=MODULES)


def box_expected(p, log):
    """B0: every file in in/EXPECTED.sha256 has its SHA-256 (asserted before anything runs)."""
    bad, n = [], 0
    for line in open(os.path.join(p["in"], "EXPECTED.sha256"), "rb").read().decode("ascii").splitlines():
        h, rel = line.split(None, 1)
        rel = rel.lstrip("*")
        n += 1
        f = os.path.join(p["in"], rel)
        if not os.path.isfile(f) or i_lib.sha256_file(f) != h:
            bad.append(rel)
    log.check(not bad and n > 0, "B0 the %d staged files carry the SHA-256 of in/EXPECTED.sha256 (%d differ or are missing%s)"
              % (n, len(bad), (": " + ", ".join(bad[:5])) if bad else ""))
    return not bad


def box_env(p):
    e = dict(os.environ)
    e["M1_DOWNLOADS"] = os.path.join(p["in"], "dl") + "/"
    return e


def box_bin(p, c, name):
    return os.path.join(p["build"], "m1-%s" % c, name + (".exe" if sys.platform == "win32" else ""))


BOX_BUILD_CRIT = """box-build: the builds (O1's box half).
 B0 every staged file carries its SHA-256 (in/EXPECTED.sha256);
 B1 the archive's SHA-256 equals lead.md's (9e8ff270 7814576d...);
 B2 the archive extracts into build/cft-fp256-9e8ff270/ (Python's tarfile, a regular file or a folder for every member,
    no member outside the folder), and libcft.a builds there by make -C host CC=gcc libcft.a, one job;
 B3 M1 (src/, byte-identical to commit 1646c96: build_o.sh's S1), o_m1i and i_run build against that libcft by
    tests/build_o.sh (its criteria S1, B1 to B4: gcc -dumpmachine x86_64-linux-gnu, every source hashed, vfmadd and no
    fma or sqrt calls in the native objects, every compile and link succeeding);
 C1 (control, first) build_o.sh's source check on a copy of src/ with one byte of m1_consts.h changed must FAIL."""


def box_build(p):
    import shutil
    import tarfile
    log = box_log(p, "box_build", BOX_BUILD_CRIT)
    if not box_expected(p, log):
        sys.exit(log.close() or 1)
    tmp = os.path.join(p["build"], "c1-src")
    if not os.path.exists(tmp):
        shutil.copytree(os.path.join(p["in"], "src"), tmp)
        f = os.path.join(tmp, "m1_consts.h")
        b = bytearray(open(f, "rb").read())
        b[100] ^= 0x01
        open(f, "wb").write(bytes(b))
    r = subprocess.run(["bash", os.path.join(p["in"], "tests", "build_o.sh"), "check", tmp,
                        os.path.join(p["in"], "src_1646c96.sha256")], capture_output=True, text=True)
    named = [ln.split()[1] for ln in r.stdout.splitlines() if ln.endswith("DIFFERS")]
    log.check(r.returncode != 0 and named == ["m1_consts.h"], "C1 (control) one byte of m1_consts.h changed: the check "
              "FAILS, naming %s" % named)
    for c, sha in ARCHIVES.items():
        tp = os.path.join(p["in"], "cft-fp256-%s.tar" % c)
        log.check(i_lib.sha256_file(tp) == sha, "B1 archive %s SHA-256 %s" % (c, sha))
        dest = os.path.join(p["build"], "cft-fp256-%s" % c)
        if not os.path.exists(dest):
            os.makedirs(dest)
            with tarfile.open(tp) as t:
                for m in t.getmembers():
                    if m.name.startswith("/") or ".." in m.name.split("/"):
                        raise SystemExit("a member outside the folder: %s" % m.name)
                    if not (m.isfile() or m.isdir()):
                        continue
                    t.extract(m, dest)
        r = subprocess.run(["make", "-C", os.path.join(dest, "host"), "CC=gcc", "libcft.a"], capture_output=True, text=True)
        log.w("make libcft.a (%s): exit %d; %s" % (c, r.returncode, (r.stdout + r.stderr).strip().splitlines()[-1:]))
        lib = os.path.join(dest, "host", "libcft.a")
        log.check(r.returncode == 0 and os.path.isfile(lib), "B2 libcft.a built from %s: SHA-256 %s" % (
            c, i_lib.sha256_file(lib) if os.path.isfile(lib) else "-"))
        out = os.path.join(p["build"], "m1-%s" % c)
        r = subprocess.run(["bash", os.path.join(p["in"], "tests", "build_o.sh"), "build", os.path.join(dest, "host"), out,
                            os.path.join(p["in"], "src"), os.path.join(p["in"], "tests"),
                            os.path.join(p["in"], "src_1646c96.sha256")], capture_output=True, text=True)
        for ln in (r.stdout + r.stderr).splitlines():
            log.w("  " + ln.replace(p["root"], "<root>"))
        log.check(r.returncode == 0 and "BUILD PASS" in r.stdout, "B3 build_o.sh against %s's libcft: BUILD PASS" % c)
    sys.exit(1 if log.close() else 0)


BOX_O1_CRIT = """box-o1: O1 and R1 on the box (after box-build).
 P4o o_m1i on the box reproduces DEBRIS-I's I0: the test seed's objects 0..15, 240 steps, M1's full model, frame = 1,
    at native32, native64, native32 --cr, native64 --cr, cft32, cft64, cft128 and cft256: the SHA-256 of the 112 state
    lines equals DEBRIS-I's I0 value for that kind (I0_LINES, which both archives and both machines gave);
 C2 (control) the cft64 run with object 3's x one binary64 ulp up must FAIL P4o, in object 3 alone;
 R1 O2's runs repeated on the box's executor (i_run on 9e8ff270's libcft): for every staged O2 case (each program at
    its formats and every part system at four), the segment file's SHA-256 equals the desktop's
    (in/o2/EXPECTED-segs.sha256): states and lane bytes, bit for bit."""


def box_o1(p, width):
    log = box_log(p, "box_o1", BOX_O1_CRIT)
    if not box_expected(p, log):
        sys.exit(log.close() or 1)
    seed = os.path.join(p["in"], "testseed1.txt")
    ss = "%s:%s" % (seed, i_lib.sha256_file(seed))
    table = os.path.join(p["in"], "frame_h0.bin")
    od = os.path.join(p["out"], "o1")
    os.makedirs(od, exist_ok=True)
    jobs, keys = [], []
    for kind, extra in I0_KINDS:
        name = kind + ("-cr" if extra else "")
        op = os.path.join(od, "o1-%s.txt" % name)
        jobs.append(([box_bin(p, "9e8ff270", M1EXE), "traj", kind, "--table", table, "--seed", ss, "--idx", "0-15",
                      "--nsteps", "240", "--every", "40", "--out", op, "--model", "full"] + extra, box_env(p), None))
        keys.append((name, op))
    op_c2 = os.path.join(od, "o1-cft64-plant3.txt")
    jobs.append(([box_bin(p, "9e8ff270", M1EXE), "traj", "cft64", "--table", table, "--seed", ss, "--idx", "0-15",
                  "--nsteps", "240", "--every", "40", "--out", op_c2, "--model", "full", "--plant-x", "3"], box_env(p),
                 None))
    codes = parallel(jobs, width, log)
    log.check(all(c[0] == 0 for c in codes), "every M1 run exits 0 (%d runs)" % len(codes))
    out = dict(keys)
    for name, op in keys:
        la = traj_lines(op)
        h = i_lib.sha256_bytes("\n".join(la).encode())
        log.check(h == I0_LINES[name] and len(la) == 16 * 7, "P4o %s: %d state lines, SHA-256 of the lines %s" % (
            name, len(la), h))
    la, lb = traj_lines(op_c2), traj_lines(out["cft64"])
    diff = sorted(set(x.split()[1] for x, y in zip(la, lb) if x != y))
    log.check(diff == ["3"], "C2 (control) object 3's x one ulp up: P4o FAILS in object 3 alone (%s)" % diff)
    exp = {}
    for line in open(os.path.join(p["in"], "o2", "EXPECTED-segs.sha256"), "rb").read().decode("ascii").splitlines():
        h, case = line.split()
        exp[case] = h
    jobs, cases = [], []
    for case in sorted(exp):
        meta = json.load(open(os.path.join(p["in"], "o2", case + ".json"), "rb"))
        pre = os.path.join(od, "r1-" + case)
        jobs.append(([box_bin(p, "9e8ff270", "i_run"), "run", "--image", os.path.join(p["in"], "img", meta["image"]),
                      "--runs", os.path.join(p["in"], "o2", case + ".runs.bin"), "--init",
                      os.path.join(p["in"], "o2", case + ".init.bin"), "--lanes", str(meta["lanes"]), "--depth",
                      str(meta["depth"]), "--out", pre], None, None))
        cases.append((case, pre))
    codes = parallel(jobs, width, log)
    for (case, pre), (rc, err) in zip(cases, codes):
        got = i_lib.sha256_file(pre + ".seg.bin") if rc == 0 else "-"
        log.check(rc == 0 and got == exp[case], "R1 %s: the box's segments %s, the desktop's %s" % (case, got, exp[case]))
    sys.exit(1 if log.close() else 0)


BOX_O4_CRIT = """box-o4: O4's full run (a day of I3's 64 objects), the controls' M1 runs and O7's; the criteria are evaluated on
the desktop in phase 2, after every mark is replayed there. This mode runs and records:
 each program (in/o4/plan.json: S, and F where built) at each format its image compiled (binary64, binary128,
    binary256), the 64 objects in 8 batches of 8 lanes, 24 one-hour runs of 6 segments from DEBRIS-H's T_s; every
    boundary state and lane byte (out/o4/prog-*.seg.bin), every mark with its boundary state (out/o4/prog-*.marks.bin);
 M1 at each program's forces (o_m1i --model prog --nmax N --srp 1) at native64 --cr, cft64, cft128 and cft256, 5,760
    steps, every 40;
 the controls' M1 runs at cft256: C-O4 (--srp 0) and C-O5 (--nmax N - 1) for each program, and C-O5b (--nmax 7) when a
    program is above degree 8 (one run serving every program); identical runs are made once;
 O7's runs, for each program short of the full model: M1's full model (--model full) at native64 --cr and cft64;
 each run at nice 19, at most W at once; asserted here: every run exits 0, every output's SHA-256 is logged, and the
 marks are counted by program, format and batch."""


def box_o4(p, width):
    log = box_log(p, "box_o4", BOX_O4_CRIT)
    if not box_expected(p, log):
        sys.exit(log.close() or 1)
    plan = json.load(open(os.path.join(p["in"], "o4", "plan.json"), "rb"))
    od = os.path.join(p["out"], "o4")
    os.makedirs(od, exist_ok=True)
    seed = os.path.join(p["in"], "seed1.txt")
    ss = "%s:%s" % (seed, i_lib.sha256_file(seed))
    table = os.path.join(p["in"], "frame_h0.bin")
    jobs, what = [], []
    for b in plan["batches"]:     # the slowest runs first: M1 at cft256, then the programs at binary256
        idx = ",".join(str(i) for i in b["idx"])
        for r in plan["m1_runs"]:
            op = os.path.join(od, "m1-%s-b%d.txt" % (r["name"], b["n"]))
            jobs.append(([box_bin(p, "9e8ff270", M1EXE), "traj", r["kind"], "--table", table, "--seed", ss, "--idx", idx,
                          "--nsteps", "5760", "--every", "40", "--out", op] + r["args"], box_env(p), None))
            what.append(op)
        for P, pr in sorted(plan["programs"].items()):
            for fmt in ("fp256", "fp128", "fp64"):
                if fmt not in pr["image"]:
                    continue
                pre = os.path.join(od, "prog-%s-%s-b%d" % (P, fmt, b["n"]))
                jobs.append(([box_bin(p, "9e8ff270", "i_run"), "run", "--image",
                              os.path.join(p["in"], "img", pr["image"][fmt]), "--runs",
                              os.path.join(p["in"], "o4", pr["runs"][fmt]), "--init",
                              os.path.join(p["in"], "o4", b["init"][P][fmt]), "--lanes", str(len(b["idx"])), "--depth",
                              str(pr["depth"]), "--out", pre], None, pre + ".stdout.txt"))
                what.append(pre)
    order = sorted(range(len(jobs)), key=lambda i: (0 if "cft256" in os.path.basename(what[i]) else
                                                    1 if "fp256" in os.path.basename(what[i]) else 2, i))
    jobs, what = [jobs[i] for i in order], [what[i] for i in order]
    t0 = time.time()
    codes = parallel(jobs, width, log)
    log.w("%d runs in %.0f s of wall time, at most %d at once, nice 19" % (len(jobs), time.time() - t0, width))
    log.check(all(c[0] == 0 for c in codes), "every run exits 0 (%d runs)" % len(codes))
    marks = {}
    for (rc, _e), w in zip(codes, what):
        bn = os.path.basename(w)
        if bn.startswith("prog-"):
            for suf in (".seg.bin", ".marks.bin"):
                log.w("output %s%s SHA-256 %s, %d bytes" % (bn, suf, i_lib.sha256_file(w + suf), os.path.getsize(w + suf)))
            _x, P, fmt, _b = bn.split("-")
            rec = 12 + plan["programs"][P]["nscr"][fmt] * V.ESZ[fmt] + 7 * V.ESZ[fmt]
            marks[(P, fmt)] = marks.get((P, fmt), 0) + os.path.getsize(w + ".marks.bin") // rec
        else:
            log.w("output %s SHA-256 %s" % (bn, i_lib.sha256_file(w)))
    for (P, fmt), n in sorted(marks.items()):
        log.w("marks of %s at %s: %d lane-segments" % (P, fmt, n))
    sys.exit(1 if log.close() else 0)


def parallel(jobs, width, log=None, nice=19):
    """Run the jobs (argv lists, env) at most `width` at once, each at nice 19 on Linux; returns their exit codes."""
    running, codes, todo = [], {}, list(enumerate(jobs))
    while todo or running:
        while todo and len(running) < width:
            i, (argv, env, outp) = todo.pop(0)
            pre = (lambda: os.nice(nice)) if sys.platform != "win32" else None
            fo = open(outp, "wb") if outp else subprocess.DEVNULL
            running.append((i, subprocess.Popen(argv, env=env, stdout=fo, stderr=subprocess.PIPE, preexec_fn=pre), fo))
        for (i, pr, fo) in list(running):
            if pr.poll() is not None:
                err = pr.stderr.read().decode("utf-8", "replace").strip()
                codes[i] = (pr.returncode, err[-300:])
                if fo is not subprocess.DEVNULL:
                    fo.close()
                running.remove((i, pr, fo))
                if log and pr.returncode:
                    log.w("job %d exit %d: %s" % (i, pr.returncode, err[-300:]))
        time.sleep(0.2)
    return [codes[i] for i in range(len(jobs))]


# ---- I5: DEBRIS-G's worker machinery (tests/g_harness.py's Worker, run_group, stat_busy and validate, cft-debris's own,
#      MIT), adapted to the two drivers' REPORT lines

def stat_busy():
    with open("/proc/stat", encoding="ascii") as f:
        v = [int(x) for x in f.readline().split()[1:9]]
    return v[0] + v[1] + v[2] + v[5] + v[6] + v[7], time.monotonic_ns()


class Worker:
    def __init__(self, name, argv, cpu, env=None):
        import threading
        self.name, self.argv, self.cpu = name, argv, cpu
        self.lines, self.errs = [], []
        self.ev = {k: threading.Event() for k in ("READY", "TIMED_DONE", "DONE", "EOF")}
        self.rep = {}
        pre = (lambda: os.nice(19)) if sys.platform != "win32" else None
        self.p = subprocess.Popen([str(x) for x in argv], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, bufsize=0, preexec_fn=pre, env=env)
        if cpu is not None and sys.platform != "win32":
            os.sched_setaffinity(self.p.pid, {cpu})
        self.t1 = threading.Thread(target=self._rd, daemon=True)
        self.t2 = threading.Thread(target=self._rde, daemon=True)
        self.t1.start()
        self.t2.start()

    def _rd(self):
        for raw in iter(self.p.stdout.readline, b""):
            ln = raw.decode("ascii", "replace").rstrip("\r\n")
            self.lines.append(ln)
            if ln in self.ev:
                self.ev[ln].set()
            if ln.startswith("REPORT "):
                k, _, v = ln[7:].partition(" ")
                self.rep[k] = v
        for e in self.ev.values():
            e.set()

    def _rde(self):
        for raw in iter(self.p.stderr.readline, b""):
            self.errs.append(raw.decode("utf-8", "replace").rstrip("\r\n"))

    def send(self, b):
        try:
            self.p.stdin.write(b)
            self.p.stdin.flush()
        except OSError:
            pass


def ivr(rep, k, default=None):
    try:
        return int(rep[k])
    except (KeyError, ValueError):
        return default


def run_group(argvs, cpus, envs=None, timeout=3600):
    """Start every worker, wait for every READY, release them together, wait for every TIMED_DONE, read /proc/stat, send
    Q, collect the reports (aggregates only)."""
    envs = envs or [None] * len(argvs)
    ws = [Worker("w%02d" % i, a, c, e) for i, (a, c, e) in enumerate(zip(argvs, cpus, envs))]
    res = {"ok": True}
    try:
        dead = time.time() + timeout
        for w in ws:
            while not w.ev["READY"].wait(0.5):
                if time.time() > dead:
                    raise RuntimeError("timeout waiting for READY")
            if "READY" not in w.lines:
                raise RuntimeError("worker %s ended before READY: %s" % (w.name, " | ".join(w.errs[-3:])))
        lin = sys.platform != "win32"
        j0, s0 = stat_busy() if lin else (0, 0)
        t_rel = time.monotonic_ns() if lin else 0
        for w in ws:
            w.send(b"G")
        for w in ws:
            while not w.ev["TIMED_DONE"].wait(0.5):
                if time.time() > dead:
                    raise RuntimeError("timeout waiting for TIMED_DONE")
            if "TIMED_DONE" not in w.lines:
                raise RuntimeError("worker %s ended before TIMED_DONE: %s" % (w.name, " | ".join(w.errs[-3:])))
        j1, s1 = stat_busy() if lin else (0, 0)
        for w in ws:
            w.send(b"Q")
        for w in ws:
            w.ev["EOF"].wait(600)
            w.p.wait(timeout=600)
    finally:
        for w in ws:
            if w.p.poll() is None:
                w.p.kill()   # by its PID: this harness started it
    res["workers"] = [dict(w.rep, exit=w.p.returncode, errs=w.errs[-3:]) for w in ws]
    res["t_release"] = t_rel
    st = [ivr(r, "t_start_ns") for r in res["workers"]]
    en = [ivr(r, "t_end_ns") for r in res["workers"]]
    if all(x is not None for x in st + en):
        res["wall_s"] = (max(en) - min(st)) / 1e9
    if sys.platform != "win32" and res.get("wall_s"):
        cpu_w = sum(ivr(r, "cpu_end_ns", 0) - ivr(r, "cpu_start_ns", 0) for r in res["workers"]) / 1e9
        busy = (j1 - j0) / os.sysconf("SC_CLK_TCK")
        wall = (s1 - s0) / 1e9
        res["foreign_share"] = max(0.0, busy - cpu_w) / (36.0 * wall)
        res["busy_cpu_s"], res["stat_wall_s"] = busy, wall
    return res


def validate(res, cpus, min_wall=60.0, load_cap=0.02):
    """DEBRIS-G's V1 to V6 (V6 at I5's 60 s): the names of the failed criteria."""
    f = []
    wr = res["workers"]
    if not all(r["exit"] == 0 and r.get("final_states_sha256") for r in wr):
        f.append("exit")
    for r in wr:
        s = ivr(r, "t_start_ns")
        if s is None or not (0 <= s - res["t_release"] <= 50_000_000):
            f.append("release_within_50ms")
            break
    for r in wr:
        if ivr(r, "cpu_start_ns", 0) - ivr(r, "cpu_ready_ns", 0) >= 10_000_000:
            f.append("cpu_before_release")
            break
    for r in wr:
        dt = ivr(r, "t_end_ns", 0) - ivr(r, "t_start_ns", 0)
        cu = ivr(r, "cpu_end_ns", 0) - ivr(r, "cpu_start_ns", 0)
        if dt <= 0 or cu < 0.95 * dt:
            f.append("cpu_share")
            break
    if sys.platform != "win32":
        for r, c in zip(wr, cpus):
            if r.get("affinity_start") != str(c) or r.get("affinity_end") != str(c) or ivr(r, "cpu_at_start") != c \
                    or ivr(r, "cpu_at_end") != c:
                f.append("pinning")
                break
        if res.get("foreign_share") is None or res["foreign_share"] > load_cap:
            f.append("foreign_load")
    if res.get("wall_s") is None or res["wall_s"] < min_wall:
        f.append("wall_time")
    return f


BOX_O6_CRIT = """box-o6: O6, the rates on the box (a measurement; in one sensitive window). Fixed here before the data
(the plan's section 10, I5's form):
 configurations (in/o6/plan.json): each program (S, and F where built) at binary64, binary128 and binary256 (the
    staged images); M1 at each program's forces (o_m1i rate --model prog --nmax N --srp 1) at native64, cft64, cft128
    and cft256 (I5's kinds: native64 without --cr, so that its rates compare with I5's); and M1's full model
    (--model full) at cft256; W = 1, 18 and 36 workers, worker w on CPU w (as DEBRIS-G's G4), each carrying one 64-lane
    batch: DEBRIS-H's seed objects 64w .. 64w + 63; each worker at nice 19;
 durations: each configuration's runs or steps are in in/o6/plan.json, fixed from the desktop's functional rates
    (mode calib) before the box's data, each run with one worker aiming at 70 s at the desktop's rate; M1 runs from the
    initial states, as I5 did;
 validity (DEBRIS-G's V1 to V6): every worker exits 0; each read its release within 50 ms and began no earlier; under
    10 ms of CPU before its release; CPU for at least 95% of its timed wall time; on its own CPU from start to end; the
    foreign load from /proc/stat at most 2% over the run; the run's wall time at least 60 s. A run failing the foreign
    load alone is repeated once; failing again, it is void;
 check D: worker 0's final-state SHA-256 is equal across W = 1, 18 and 36, for each configuration;
 statistics: X = object-seconds summed over the workers / the wall time from the first start to the last end (a rate,
    object-seconds a second); for each configuration, X at each W; the ratios are rates against rates.
 order: every W=1 run first (each program's beside M1's at its forces, M1's full model last), then every W=18 run in
    that order, then every W=36 run; each run's aggregates are appended to logs/box_o6.runs.<time>.jsonl as it ends;
 If the window ends first, the runs left are reported not run (the lead books a second window: decision 5);
 --only names the configurations to run."""


def box_o6(p, only=None):
    log = box_log(p, "box_o6", BOX_O6_CRIT)
    if not box_expected(p, log):
        sys.exit(log.close() or 1)
    plan = json.load(open(os.path.join(p["in"], "o6", "plan.json"), "rb"))
    seed = os.path.join(p["in"], "seed1.txt")
    ss = "%s:%s" % (seed, i_lib.sha256_file(seed))
    table = os.path.join(p["in"], "frame_h0.bin")
    od = os.path.join(p["out"], "o6")
    os.makedirs(od, exist_ok=True)
    rows = []
    # The order (the lead's, 2026-12-07 10:45): every W=1 run first, each program's beside M1's at its forces, M1's full
    # model last; then every W=18 run in that order; then every W=36 run. A window that ends early leaves the scaling
    # runs, not the single-worker ratios.
    sel = [c for c in plan["configs"] if not only or c["name"] in only]

    def okey(c):
        part = c["name"].split("-")
        return (1, "", 0) if part[1] == "full" else (0, part[1], 0 if part[0] == "prog" else 1)
    sel.sort(key=okey)
    order = [(c, W) for W in (1, 18, 36) for c in sel]
    refs = {}
    # the per-run aggregates, one JSON line a run, appended as each run ends (a window stopped early keeps its runs)
    jp = os.path.join(p["logs"], "box_o6.runs.%s.jsonl" % time.strftime("%Y%m%d-%H%M%S"))
    jf = open(jp, "x", encoding="ascii", newline="\n")
    for cfgn, W in order:
        cpus = list(range(W))
        argvs = []
        for w in range(W):
            tag = "%s-W%d-w%02d" % (cfgn["name"], W, w)
            if cfgn["driver"] == "m1i":
                argvs.append([box_bin(p, "9e8ff270", M1EXE), "rate", cfgn["kind"], "--table", table, "--seed", ss,
                              "--first", str(64 * w), "--count", "64", "--lanes", "64", "--steps", str(cfgn["steps"]),
                              "--out", od, "--tag", tag] + cfgn["args"])
            else:
                argvs.append([box_bin(p, "9e8ff270", "i_run"), "rate", "--image",
                              os.path.join(p["in"], "img", cfgn["image"]), "--runs",
                              os.path.join(p["in"], "o6", cfgn["runs"]), "--init",
                              os.path.join(p["in"], "o6", cfgn["init"] % w), "--lanes", "64", "--depth",
                              str(cfgn["depth"]), "--out", os.path.join(od, tag)])
        for attempt in (1, 2):
            res = run_group(argvs, cpus, [box_env(p) if cfgn["driver"] == "m1i" else None] * len(argvs))
            f = validate(res, cpus)
            wr = res["workers"]
            if cfgn["driver"] == "m1i":
                objsec = sum(float(r.get("objsec", 0)) for r in wr)
            else:
                objsec = sum(64 * 15.0 * 40 * ivr(r, "segments_done", 0) for r in wr)
            X = objsec / res["wall_s"] if res.get("wall_s") else None
            log.w("RUN %s W=%d (try %d): wall %.2f s, object-seconds %.0f, X %s obj-s/s, foreign load %s, marks %s; "
                  "validity %s; worker 0 final states %s" % (
                      cfgn["name"], W, attempt, res.get("wall_s") or -1, objsec, "%.1f" % X if X else "-",
                      "%.3f%%" % (100 * res["foreign_share"]) if res.get("foreign_share") is not None else "NA",
                      sum(ivr(r, "marks", 0) for r in wr), "VALID" if not f else "FAILED " + ",".join(f),
                      wr[0].get("final_states_sha256")))
            if f == ["foreign_load"] and attempt == 1:
                continue
            break
        h0 = wr[0].get("final_states_sha256")
        if cfgn["name"] not in refs:
            refs[cfgn["name"]] = h0
        log.check(h0 == refs[cfgn["name"]], "D %s W=%d: worker 0's final-state SHA-256 equals W=1's (%s)" % (
            cfgn["name"], W, h0))
        rows.append({"name": cfgn["name"], "W": W, "X": X, "wall_s": res.get("wall_s"), "valid": not f, "failed": f,
                     "foreign_share": res.get("foreign_share"), "objsec": objsec})
        jf.write(json.dumps(rows[-1], sort_keys=True) + "\n")
        jf.flush()
    jf.close()
    log.w("per-run aggregates: %s SHA-256 %s" % (os.path.basename(jp), i_lib.sha256_file(jp)))
    for r in rows:
        log.w("FIG %s W=%d: X %s obj-s/s (%s)" % (r["name"], r["W"], "%.1f" % r["X"] if r["X"] else "-",
                                                 "valid" if r["valid"] else "void: " + ",".join(r["failed"])))
    sys.exit(1 if log.close() else 0)


# ------------------------------------------------------------------ the box's inputs (desktop: calib, stage)

O6_KINDS = ("native64", "cft64", "cft128", "cft256")
O6_FMTS = ("fp64", "fp128", "fp256")
O6_TARGET_S = 70.0      # each run's wall time at the desktop's functional rate, before the speed factor below
# Box/desktop speed factors (box rate / desktop rate), READ: DEBRIS-I's I5, its stage's est_wall_s_desktop
# (debris-i/box-stage/r1/in/i5/plan.json in the ledger) over its W=1 wall on the box (studies/debris-i/box/logs/
# box_i5.001.log): prog-fp64 81.0 / 94.97 s, prog-fp128 70.5 / 75.82, prog-fp256 89.9 / 99.48, m1-native64 70.0 / 67.00,
# m1-cft64 70.0 / 86.06, m1-cft128 70.0 / 81.39, m1-cft256 125.1 / 143.45 (that run at I5's floor, its estimate made for it)
I5_SPEED = {"I5 prog-fp64": 81.0 / 94.97, "I5 prog-fp128": 70.5 / 75.82, "I5 prog-fp256": 89.9 / 99.48,
            "I5 m1-native64": 70.0 / 67.00, "I5 m1-cft64": 70.0 / 86.06, "I5 m1-cft128": 70.0 / 81.39,
            "I5 m1-cft256": 125.1 / 143.45}
G4_FULL_CFT256_W1 = 299.0   # M1's full model at cft256, W=1, L=64, on the box (READ: studies/DEBRIS-G-build.md:56)
G4_FULL_CFT256_W18 = 4176.0 / 18   # the same at W=18, a worker's share (READ: the same line)
# A configuration's W=18 and W=36 runs against its W=1 run, on the box (COMPUTED from box_i5.001.log's 21 runs, the
# means over I5's 7 configurations): W=18 1.285 times, W=36 2.665 times the W=1 wall time
I5_W18, I5_W36 = 1.285, 2.665


def protocol_run(argv, env=None):
    """One worker of the READY / G / TIMED_DONE / Q protocol on the desktop: its REPORT lines."""
    w = Worker("cal", argv, None, env)
    for ev in ("READY", "TIMED_DONE"):
        w.ev[ev].wait(3600)
        if ev not in w.lines:
            raise SystemExit("calibration worker ended before %s: %s" % (ev, w.errs[-3:]))
        if ev == "READY":
            w.send(b"G")
    w.send(b"Q")
    w.ev["EOF"].wait(600)
    w.p.wait()
    return w.rep


def m1_configs(pj):
    """O6's M1 configurations: each program's forces at the four kinds, and the full model at cft256."""
    out = []
    for P, pr in sorted(pj["programs"].items()):
        for kind in O6_KINDS:
            out.append({"name": "m1-%s-%s" % (P, kind), "kind": kind,
                        "args": ["--model", "prog", "--nmax", str(pr["degree"]), "--srp", "1"]})
    out.append({"name": "m1-full-cft256", "kind": "cft256", "args": ["--model", "full"]})
    return out


CALIB_CRIT = """calib: the desktop's functional rates, used ONLY to fix O6's durations (and the box runs' ESTIMATEs) before the
box's data, never reported as a measurement (the desktop is shared): one 64-lane batch of DEBRIS-H's seed (objects
0..63), each program at binary64, binary128 and binary256 for one segment of 40 steps, and M1 at each program's forces
(o_m1i rate --model prog --nmax N --srp 1) at native64 (2,000 steps), cft64, cft128 and cft256 (40 steps), and M1's full
model at cft256 (40 steps), each through the drivers' READY / G / TIMED_DONE / Q protocol, one worker, unpinned. Each
rate is object-seconds a second of that worker's timed region."""


def mode_calib(cfg, a):
    log = i_lib.Log(cfg["logs"], "calib", SCRIPT, [CALIB_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    rows = V.read_seed(cfg["seed"])
    T0 = Fraction(rows[0][1])
    pj = programs(cfg)
    rates = {}
    for P, pr in sorted(pj["programs"].items()):
        for fmt in O6_FMTS:
            if fmt not in pr["images"]:
                continue
            prog = get_program(cfg, P, fmt, log)
            rp, ip, _spec, _init = build_program_runs_n(prog, T0, 1, 1, rows[:64], "calib-%s" % prog.stem)
            rep = protocol_run([exe(cfg, "i_run"), "rate", "--image", os.path.join(cfg["img"], prog.stem + ".cftp"),
                                "--runs", rp, "--init", ip, "--lanes", "64", "--depth", str(prog.depth), "--out",
                                os.path.join(cfg["work"], "calib-%s" % prog.stem)])
            wall = (int(rep["t_end_ns"]) - int(rep["t_start_ns"])) / 1e9
            rates["prog-%s-%s" % (P, fmt)] = 64 * 600.0 / wall
            log.w("program %s %s: one segment of 40 steps, 64 lanes, %.3f s timed: %.1f object-seconds a second "
                  "(functional)" % (P, fmt, wall, rates["prog-%s-%s" % (P, fmt)]))
    ss = "%s:%s" % (cfg["seed"], i_lib.sha256_file(cfg["seed"]))
    for c in m1_configs(pj):
        steps = 2000 if c["kind"] == "native64" else 40
        rep = protocol_run([exe(cfg, M1EXE), "rate", c["kind"], "--table", cfg["frame_table"], "--seed", ss, "--first",
                            "0", "--count", "64", "--lanes", "64", "--steps", str(steps), "--out", cfg["work"], "--tag",
                            "calib-%s" % c["name"]] + c["args"], env=m1env(cfg))
        wall = (int(rep["t_end_ns"]) - int(rep["t_start_ns"])) / 1e9
        rates[c["name"]] = float(rep["objsec"]) / wall
        log.w("M1 %s (%s): %d steps, 64 lanes, %.3f s timed: %.1f object-seconds a second (functional)" % (
            c["name"], " ".join(c["args"]), steps, wall, rates[c["name"]]))
    jp = os.path.join(cfg["work"], "calib-rates.json")
    with open(jp, "w", encoding="ascii", newline="\n") as f:
        json.dump(rates, f, indent=1)
    log.w("rates written to the scratch's calib-rates.json, SHA-256 %s" % i_lib.sha256_file(jp))
    sys.exit(1 if log.close() else 0)


def build_program_runs_n(prog, T0, nruns, nseg, rows_sel, tag):
    """build_program_runs for runs of nseg segments (1 h when nseg is 6)."""
    T_starts = [T0 + 600 * nseg * k for k in range(nruns)]
    spec = program_runs_spec(prog, T_starts, nseg)
    init = lanes_init(prog, rows_sel, T0)
    cfg = prog.cfg
    shared_names = [nm for nm in prog.lane_names if nm in spec[0]["shared"]]
    shared = [prog.scr_slot[nm] for nm in shared_names]
    runs = [(r["nseg"], prog.scr_slot["t"], r["t_enc"], r["bank"], [r["shared"][nm] for nm in shared_names]) for r in spec]
    rp = os.path.join(cfg["work"], tag + ".runs.bin")
    ip = os.path.join(cfg["work"], tag + ".init.bin")
    V.write_runs(rp, prog.esz, prog.nconst, prog.nscr, prog.nstate, shared, runs)
    V.write_init(ip, prog.esz, init)
    return rp, ip, spec, init


STAGE_CRIT = """stage: the box's run folder in/ (written once: refused if it exists), every file listed in in/EXPECTED.sha256:
tests/ (o_harness.py, i_lib.py, o_vals.py, o_gen.py, o_compile.py, i_analyze.py, build_o.sh, i_run.c, o_m1i.c), src/
(the 18 files, checked against src_1646c96.sha256 first), the archive 9e8ff270 (checked against lead.md's SHA-256),
dl/ (EIGEN6-C4.gfc, lnxp1900p2053.421, header.421), frame_h0.bin, DEBRIS-H's seed and test seed, img/ (the images the
desktop compiled and O2 held), o2/ (each O2 case's runs and INIT files and the desktop's segment SHA-256), o4/ (the
sample's 8 batches, each program's 24 hour runs at each format, the M1 runs: O4's, the controls' and O7's), o6/ (the
plan: each configuration's runs, workers' INIT files or steps, fixed here from the desktop's functional rates).
ESTIMATEs of the box's wall time, from the desktop's functional rates (calib) times 1.5 to 2.5 (the box's thread
BELIEVED slower, as DEBRIS-I's plan took it), are logged for O4's full run and O6's window."""


def o4_m1_runs(pj):
    """O4's M1 runs over each batch: each program's forces at four kinds; C-O4 and C-O5 at cft256 for each program;
    C-O5b (degree 7) when a program is above degree 8; O7's full model at native64 --cr and cft64 for a program short
    of it. Identical runs once."""
    runs, seen = [], {}

    def add(name, kind, args):
        key = (kind, tuple(args))
        if key in seen:
            seen[key]["serves"].append(name)
            return
        r = {"name": name, "kind": kind, "args": args, "serves": [name]}
        seen[key] = r
        runs.append(r)
    progs = pj["programs"]
    for P, pr in sorted(progs.items()):
        N = pr["degree"]
        for kind in ("cft256", "cft128", "cft64", "native64"):
            add("%s-%s" % (P, kind), kind, ["--model", "prog", "--nmax", str(N), "--srp", "1"] + cr_args(kind))
        add("%s-CO4" % P, "cft256", ["--model", "prog", "--nmax", str(N), "--srp", "0"])
        add("%s-CO5" % P, "cft256", ["--model", "prog", "--nmax", str(N - 1), "--srp", "1"])
    if any(pr["degree"] > 8 for pr in progs.values()):
        add("CO5b", "cft256", ["--model", "prog", "--nmax", "7", "--srp", "1"])
    if any(pr["degree"] < 20 for pr in progs.values()):
        for kind in ("native64", "cft64"):
            add("full-%s" % kind, kind, ["--model", "full"] + cr_args(kind))
    return runs


def mode_stage(cfg, a):
    import shutil
    out = os.path.abspath(a.root)
    if os.path.exists(out):
        raise SystemExit("%s exists: stage writes a new folder only" % out)
    log = i_lib.Log(cfg["logs"], "stage", SCRIPT, [STAGE_CRIT], keep_dir=cfg["kept"],
                    modules=MODULES + [os.path.join(HERE, "i_analyze.py")])
    pj = programs(cfg)
    log.w("programs.json SHA-256 %s: route %s, programs %s" % (i_lib.sha256_file(cfg["programs"]), pj["route"],
                                                                sorted(pj["programs"])))
    ind = os.path.join(out, "in")
    for d in ("tests", "src", "dl", "img", "o2", "o4", "o6"):
        os.makedirs(os.path.join(ind, d))
    for n in ("o_harness.py", "i_lib.py", "o_vals.py", "o_gen.py", "o_compile.py", "i_analyze.py", "build_o.sh", "i_run.c",
              "o_m1i.c"):
        shutil.copyfile(os.path.join(HERE, n), os.path.join(ind, "tests", n))
        log.w("tests/%s SHA-256 %s" % (n, i_lib.sha256_file(os.path.join(HERE, n))))
    exp = os.path.join(cfg["repo"], "studies", "debris-i", "src_1646c96.sha256")
    want = dict((l.split()[1], l.split()[0]) for l in open(exp, encoding="ascii"))
    for n, h in want.items():
        sp = os.path.join(cfg["repo"], "src", n)
        if i_lib.sha256_file(sp) != h:
            raise SystemExit("src/%s is not commit 1646c96's" % n)
        shutil.copyfile(sp, os.path.join(ind, "src", n))
    shutil.copyfile(exp, os.path.join(ind, "src_1646c96.sha256"))
    for c, sha in ARCHIVES.items():
        tp = os.path.join(cfg["tools"], "cft-fp256-%s.tar" % c)
        if i_lib.sha256_file(tp) != sha:
            raise SystemExit("archive %s is not lead.md's" % c)
        shutil.copyfile(tp, os.path.join(ind, "cft-fp256-%s.tar" % c))
    for n in ("EIGEN6-C4.gfc", "lnxp1900p2053.421", "header.421"):
        os.makedirs(os.path.join(ind, "dl", n))
        shutil.copyfile(os.path.join(cfg["downloads"], n, n), os.path.join(ind, "dl", n, n))
    shutil.copyfile(cfg["frame_table"], os.path.join(ind, "frame_h0.bin"))
    shutil.copyfile(cfg["seed"], os.path.join(ind, "seed1.txt"))
    shutil.copyfile(cfg["test_seed"], os.path.join(ind, "testseed1.txt"))

    def put_img(stem):
        if not os.path.exists(os.path.join(ind, "img", stem + ".cftp")):
            shutil.copyfile(os.path.join(cfg["img"], stem + ".cftp"), os.path.join(ind, "img", stem + ".cftp"))
    # O2's cases
    cases = []
    for fn in sorted(os.listdir(cfg["work"])):
        if fn.endswith(".runs.bin") and (fn.startswith("o2-") or fn.startswith("o2p-")) and "-c4" not in fn:
            case = fn[:-len(".runs.bin")]
            cases.append((case, case.split("-", 1)[1]))
    exp_lines = []
    for case, stem in cases:
        seg = os.path.join(cfg["work"], case + ".seg.bin")
        shutil.copyfile(os.path.join(cfg["work"], case + ".runs.bin"), os.path.join(ind, "o2", case + ".runs.bin"))
        shutil.copyfile(os.path.join(cfg["work"], case + ".init.bin"), os.path.join(ind, "o2", case + ".init.bin"))
        put_img(stem)
        man = json.load(open(os.path.join(cfg["img"], stem + ".manifest.json"), "rb"))
        esz = WIDTH[man["format"]]
        lanes = os.path.getsize(os.path.join(cfg["work"], case + ".init.bin")) // (man["scratch"]["in"] * esz)
        with open(os.path.join(ind, "o2", case + ".json"), "w", encoding="ascii", newline="\n") as f:
            json.dump({"image": stem + ".cftp", "lanes": lanes, "format": man["format"],
                       "depth": man["target"]["scratch_depth"]}, f)
        exp_lines.append("%s %s" % (i_lib.sha256_file(seg), case))
    logged = set()
    for fn in os.listdir(cfg["logs"]):
        if fn.startswith("o2_") and fn.endswith(".log"):
            for ln in open(os.path.join(cfg["logs"], fn), encoding="ascii"):
                if ln.startswith("driver: runs "):
                    logged.add(ln.split()[-1])
    for ln in exp_lines:
        if ln.split()[0] not in logged:
            raise SystemExit("O2 case %s: its segment file's SHA-256 is in no O2 log" % ln.split()[1])
    with open(os.path.join(ind, "o2", "EXPECTED-segs.sha256"), "w", encoding="ascii", newline="\n") as f:
        f.write("\n".join(exp_lines) + "\n")
    log.w("O2 cases staged: %d (%s)" % (len(cases), ", ".join(c for c, _s in cases)))
    # O4
    picks, rows = i3_sample(cfg, log)
    sample = sorted(i for p_ in picks for i in p_)
    T0 = Fraction(rows[0][1])
    batches = [{"n": b, "idx": sample[8 * b:8 * b + 8], "init": {}} for b in range(8)]
    plan4 = {"programs": {}, "batches": batches, "T_s": str(T0), "runs_per_day": 24, "seg_per_run": 6,
             "m1_runs": o4_m1_runs(pj)}
    progs = {}
    for P, pr in sorted(pj["programs"].items()):
        pp = {"degree": pr["degree"], "depth": pr["depth"], "image": {}, "runs": {}, "nscr": {}}
        for fmt in O6_FMTS:
            if fmt not in pr["images"]:
                continue
            prog = get_program(cfg, P, fmt, log)
            progs[(P, fmt)] = prog
            put_img(prog.stem)
            rp, _ip0, _spec, _init = build_program_runs_n(prog, T0, 24, 6, [rows[i] for i in batches[0]["idx"]],
                                                          "o4box-%s" % prog.stem)
            shutil.copyfile(rp, os.path.join(ind, "o4", "runs-%s-%s.bin" % (P, fmt)))
            pp["image"][fmt], pp["runs"][fmt], pp["nscr"][fmt] = prog.stem + ".cftp", "runs-%s-%s.bin" % (P, fmt), prog.nscr
            for b in batches:
                ip = os.path.join(ind, "o4", "init-%s-%s-b%d.bin" % (P, fmt, b["n"]))
                V.write_init(ip, prog.esz, lanes_init(prog, [rows[i] for i in b["idx"]], T0))
                b["init"].setdefault(P, {})[fmt] = os.path.basename(ip)
            log.w("O4 %s %s: image %s, 24 runs of 6 segments, runs file SHA-256 %s" % (P, fmt, prog.stem,
                                                                                    i_lib.sha256_file(rp)))
        plan4["programs"][P] = pp
    with open(os.path.join(ind, "o4", "plan.json"), "w", encoding="ascii", newline="\n") as f:
        json.dump(plan4, f, indent=1)
    log.w("O4 M1 runs (each over the 8 batches): %s" % "; ".join("%s %s %s (serves %s)" % (
        r["name"], r["kind"], " ".join(r["args"]), ",".join(r["serves"])) for r in plan4["m1_runs"]))
    lp = os.path.join(cfg["ledger"], "debris-o", "o4_sample.tsv")
    if not os.path.exists(lp):
        with open(lp, "w", encoding="ascii", newline="\n") as f:
            f.write("# DEBRIS-O O4's sample (I3's draw): seed index, perigee band (0 <400, 1 400-600, 2 600-800, "
                    "3 >=800 km), batch\n")
            for b in batches:
                for i in b["idx"]:
                    f.write("%d\t%d\t%d\n" % (i, band_of(perigee_km(rows[i][2])), b["n"]))
    log.w("O4 sample in the ledger (debris-o/o4_sample.tsv), SHA-256 %s; 64 objects, 8 batches of 8" %
          i_lib.sha256_file(lp))
    # O6
    rates = json.load(open(os.path.join(cfg["work"], "calib-rates.json"), "rb"))
    configs = []
    est_total = 0.0
    # Each run aims at O6_TARGET_S at the desktop's rate (the plan's section 10), in whole segments of 40 steps for a
    # program (K segments, in runs of at most 6 from T0) and whole steps for M1, with no floor of one hour: I5's floor
    # (one 6-segment block, 240 M1 steps) made the M1 runs at cft256 12 to 14 times the aim at O's forces and O6's
    # window 284 min at the desktop's rates (stage.001.log, 2026-12-07 10:37), against the plan's about 2 hours.
    # V6 voids a run under 60 s on the box, so each run aims at 70 s times the largest box/desktop speed factor known
    # (the lead's rule, 2026-12-07 10:45, taken for every configuration so that a desktop reading low today for every
    # kind, as it does for the full model, still leaves each box run at 70 s or more).
    speed = dict(I5_SPEED)
    speed["m1-full-cft256 (G4 W=1 against today's calib)"] = G4_FULL_CFT256_W1 / rates["m1-full-cft256"]
    fmax = max(speed.values())
    tgt = O6_TARGET_S * max(1.0, fmax)
    log.w("O6's box/desktop speed factors (box rate / desktop rate): %s; the largest %.3f, so each run aims at %.1f s at "
          "the desktop's rate" % ("; ".join("%s %.3f" % kv for kv in sorted(speed.items())), fmax, tgt))
    for (P, fmt), prog in sorted(progs.items()):
        r = rates["prog-%s-%s" % (P, fmt)]
        K = max(1, int(math.ceil(tgt * r / (64 * 600.0))))
        nruns = int(math.ceil(K / 6.0))
        nseg = int(math.ceil(K / float(nruns)))
        rp, _ip, _spec, _init = build_program_runs_n(prog, T0, nruns, nseg, rows[:64], "o6-%s" % prog.stem)
        shutil.copyfile(rp, os.path.join(ind, "o6", "runs-%s-%s.bin" % (P, fmt)))
        for w in range(36):
            V.write_init(os.path.join(ind, "o6", "init-%s-%s-w%02d.bin" % (P, fmt, w)), prog.esz,
                         lanes_init(prog, rows[64 * w:64 * w + 64], T0))
        est = nruns * nseg * 64 * 600.0 / r
        est_total += est * (1 + 1 + 2)
        configs.append({"name": "prog-%s-%s" % (P, fmt), "driver": "i_run", "image": prog.stem + ".cftp",
                        "runs": "runs-%s-%s.bin" % (P, fmt), "init": "init-%s-%s-w%%02d.bin" % (P, fmt),
                        "depth": prog.depth, "nruns": nruns, "nseg": nseg, "desktop_rate": r,
                        "est_wall_s_desktop": est})
    for c in m1_configs(pj):
        r = rates[c["name"]]
        S = max(1, int(math.ceil(tgt * r / (64 * 15.0))))
        est = S * 64 * 15.0 / r
        est_total += est * (1 + 1 + 2)
        configs.append(dict(c, driver="m1i", steps=S, desktop_rate=r, est_wall_s_desktop=est))
    plan6 = {"configs": configs, "basis": "durations from the desktop's functional rates (calib log), each run about "
             "%.1f s at those rates (70 s x the largest box/desktop speed factor known, %.3f); W = 36 counted twice" % (
                 tgt, fmax), "est_window_min_desktop_rates": est_total / 60.0}
    with open(os.path.join(ind, "o6", "plan.json"), "w", encoding="ascii", newline="\n") as f:
        json.dump(plan6, f, indent=1)
    log.w("O6 plan: %s" % "; ".join("%s %s" % (c["name"], ("%d x %d segments" % (c["nruns"], c["nseg"])) if "nseg" in c
                                              else ("steps %d" % c["steps"])) for c in configs))
    # the box's window, from the records: each configuration's W=1 run at its own speed factor (I5's kind; the full
    # model's from G4), its W=18 and W=36 runs at I5's ratios; and the same with the largest factor for every run
    def own(c):
        nm = c["name"]
        if nm == "m1-full-cft256":
            return speed["m1-full-cft256 (G4 W=1 against today's calib)"]
        if nm.startswith("prog-"):
            return I5_SPEED["I5 prog-%s" % nm.split("-")[2]]
        return I5_SPEED["I5 m1-%s" % nm.split("-")[2]]
    w1_own = sum(c["est_wall_s_desktop"] / own(c) for c in configs)
    w1_max = sum(c["est_wall_s_desktop"] / fmax for c in configs)
    win = lambda w1: w1 * (1 + I5_W18 + I5_W36) / 60.0     # noqa: E731
    log.w("ESTIMATE O6's window on the box: %.0f min of runs at each configuration's own speed factor, %.0f min if the box "
          "runs %.3f times the desktop's rate for every configuration (W=1 runs %.0f and %.0f s in all; W=18 and W=36 at "
          "I5's %.3f and %.3f times W=1), before set-up and any run repeated for foreign load; %.0f min at the desktop's "
          "functional rates with W=36 counted twice (I5's form)" % (win(w1_own), win(w1_max), fmax, w1_own, w1_max, I5_W18,
                                                                     I5_W36, est_total / 60))
    # O4's ESTIMATE: every run's CPU time at the desktop's rates, packed on W workers
    W = 18
    G4_NAT64CR_W1, G4_NAT64CR_W18 = 3702.0, 51579.0 / 18    # M1's full model, native64 --cr, on the box (READ: G4)

    def o4_jobs(box):
        """Each run's seconds (8 objects, a day): at the desktop's functional rates (box False; native64 --cr, never
        calibrated on the desktop, at G4's W=1 box rate), or on the box (box True: cft256 and native64 --cr at G4's W=18
        share of a worker, the full model's, so an upper bound for the programs' forces; the rest at the desktop's rate
        times its I5 speed factor, over I5's W=18 slowing of 1.285)."""
        jobs = []
        for P, pr in plan4["programs"].items():
            for fmt in pr["image"]:
                r = rates["prog-%s-%s" % (P, fmt)]
                if box:
                    r = r * I5_SPEED["I5 prog-%s" % fmt] / I5_W18
                jobs += [8 * 86400.0 / r] * 8
        for run in plan4["m1_runs"]:
            # its desktop rate: the calibrated configuration of its kind at the nearest degree (the full model at cft64
            # at the highest program's degree, a lower bound on its cost: BELIEVED)
            if "full" in run["args"] and run["kind"] == "cft256":
                key = "m1-full-cft256"
            else:
                n = 20 if "full" in run["args"] else int(run["args"][run["args"].index("--nmax") + 1])
                P = min(pj["programs"], key=lambda q: abs(pj["programs"][q]["degree"] - n))
                key = "m1-%s-%s" % (P, run["kind"])
            if run["kind"] == "native64":       # O4's native64 runs carry --cr
                r = G4_NAT64CR_W18 if box else G4_NAT64CR_W1
            elif run["kind"] == "cft256" and box:
                r = G4_FULL_CFT256_W18
            else:
                r = rates[key] * (I5_SPEED["I5 m1-%s" % run["kind"]] / I5_W18 if box else 1.0)
            jobs += [8 * 86400.0 / r] * 8
        jobs.sort(reverse=True)
        lanes_t = [0.0] * W
        for j in jobs:
            k = lanes_t.index(min(lanes_t))
            lanes_t[k] += j
        return jobs, max(lanes_t)
    jobs, tot = o4_jobs(False)
    jobs_b, tot_b = o4_jobs(True)
    log.w("ESTIMATE O4's full run: %d runs on %d workers (longest-first packing); at the desktop's functional rates %.0f "
          "CPU-min in all and %.0f min of wall time; on the box's records (M1 at cft256 at G4's W=18 rate of the full "
          "model, %.0f object-s/s a worker; the rest at I5's speed factors and W=18 slowing) %.0f CPU-min and %.0f min of "
          "wall time; the longest single run %.0f min on the box" % (
              len(jobs), W, sum(jobs) / 60, tot / 60, G4_FULL_CFT256_W18, sum(jobs_b) / 60, tot_b / 60, jobs_b[0] / 60))
    # EXPECTED
    lines = []
    for dp, _dn, fns in os.walk(ind):
        for fn in sorted(fns):
            pth = os.path.join(dp, fn)
            lines.append("%s  %s" % (i_lib.sha256_file(pth), os.path.relpath(pth, ind).replace("\\", "/")))
    lines.sort(key=lambda s: s.split("  ", 1)[1])
    with open(os.path.join(ind, "EXPECTED.sha256"), "w", encoding="ascii", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    tot_b = sum(os.path.getsize(os.path.join(dp, fn)) for dp, _dn, fns in os.walk(out) for fn in fns)
    log.w("staged %d files, %d bytes; EXPECTED.sha256 SHA-256 %s" % (len(lines), tot_b,
                                                                     i_lib.sha256_file(os.path.join(ind, "EXPECTED.sha256"))))
    sys.exit(1 if log.close() else 0)


O5_DEGREES = None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode")
    ap.add_argument("--cfg")
    ap.add_argument("--program", default="")
    ap.add_argument("--formats", default="fp64")
    ap.add_argument("--nlanes", type=int, default=0)
    ap.add_argument("--nruns", type=int, default=2)
    ap.add_argument("--parts", default="")
    ap.add_argument("--root")
    ap.add_argument("--width", type=int, default=18)
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    if a.mode.startswith("box-"):
        p = box_paths(os.path.abspath(a.root))
        {"box-build": lambda: box_build(p), "box-o1": lambda: box_o1(p, a.width), "box-o4": lambda: box_o4(p, a.width),
         "box-o6": lambda: box_o6(p, [x for x in a.only.split(",") if x])}[a.mode]()
        return
    cfg = cfg_load(a.cfg)
    cpu = i_lib.Cpu("o_harness-%s-%s" % (a.mode, a.program), cfg.get("cpu_ledger"))
    try:
        fn = {"route": mode_route, "fwide": mode_fwide, "o1": mode_o1, "o2": mode_o2, "o2parts": mode_o2parts,
              "o3": mode_o3, "o3gh": mode_o3gh, "o4d": mode_o4d, "o5": mode_o5, "calib": mode_calib,
              "stage": mode_stage}.get(a.mode)
        if fn is None:
            raise SystemExit("no mode %s" % a.mode)
        fn(cfg, a)
    finally:
        cpu.close()


if __name__ == "__main__":
    main()
