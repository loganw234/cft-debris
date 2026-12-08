"""o_probe.py - cft-debris DEBRIS-O: O0's probes (b) and (c), each compile one child process of tests/o_compile.py.

cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-O, 2026-12-07. O0 is a measurement
with no pass condition; its configurations are the plan's ("The design" section 3, draft 6), written below before
any data. (a), the full model, runs apart as one process (tests/o_compile.py), started first.

usage: python -I -B o_probe.py --chains b,c --fp256 <archive>/python --repo <repo> --img DIR --py PYTHON
The (b) and (c) chains run side by side, each one compile at a time, so this script and its children are at most 3
processes on the desktop, (a) the 4th.
"""
import argparse
import csv
import os
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i_lib  # noqa: E402  (DEBRIS-I's, reused unchanged)
import o_gen  # noqa: E402

SCRIPT = os.path.abspath(__file__)
LAYOUTS = {"LF": "bank:bands,scal,srpc;lane:grav,de,frame",      # the field as lane params, as (a)
           "L1": "bank:grav,bands,scal,srpc;lane:de,frame",      # DEBRIS-I's layout: the bands in the bank
           "L2": "bank:grav,scal,srpc;lane:bands,de,frame"}      # the bands as lane params

CRIT = """O0 (b) and (c), a measurement with no pass condition (the plan's "The design" section 3, draft 6). Every
program carries radiation pressure with the conical shadow and M1's 28 bands; the frame as polynomials of degrees 7
and 3; 40 steps a segment. Each compile is one process (tests/o_compile.py), capped in CPU-s by cycles; its outcome is
compiled (with its manifest's counts), refused (by cftc's name) or not determined at its cap, one row in
studies/debris-o/compiles.tsv. Layouts: LF = %(LF)s; L1 = %(L1)s; L2 = %(L2)s.
(b) sw:2048, binary64, layout LF (the field as lane params, the bands in the bank, as (a)):
    the anchor, degree 8, capped at 600 CPU-s; if it is refused or not determined, (b) stops there;
    then a bisection between L = 8 and U = 20, each compile capped at 1,800 CPU-s: the degree (L + U) // 2;
    compiled raises L to it, refused or not determined lowers U to it; it stops when U = L + 1, after 4 compiles,
    or when (a) has compiled (its row in compiles.tsv says compiled) before the next compile starts.
(c) sw:512, the field in the bank, binary256 first, each compile capped at 600 CPU-s:
    degrees 7 and 8 in L1, then in L2;
    if degree 8 compiles in a layout, degree 9 in it, then 10, while each compiles: at most 2 compiles more in all.
    Where both layouts compile degree 8, the 2 go to degree 9 in L1 and in L2, L1 first (DEBRIS-O's reading of
    "at most 2 compiles more", the plan's cost table counting 6 at binary256 in all);
    then the highest degree compiled at binary256, at binary64, binary128 and binary32, in its layout; if L1 and L2
    reach the same degree, L1 (the plan's section 4: S takes L1).
Recorded per compile: source and image SHA-256, cftc's command, CPU-s by cycles and by GetProcessTimes, wall time,
instructions (per step: alu, loads, stores; routine calls), bank (params + consts + routine words), scratch (state +
lane params + spills), depth and features.""" % LAYOUTS


def gen(repo, N, lay):
    path = os.path.join(repo, "studies", "debris-o", "systems", "program-d%d-%s.cftl" % (N, lay))
    text, info = o_gen.program(N, "fp64", 28, 7, 3, LAYOUTS[lay], True)
    data = text.encode("ascii")
    if os.path.exists(path):
        if open(path, "rb").read() != data:
            raise SystemExit("%s exists with other bytes: a source is never overwritten" % path)
    else:
        o_gen.write(path, text, info)
    return path, info


class Runner:
    def __init__(self, a, log):
        self.a, self.log, self.lock = a, log, threading.Lock()

    def w(self, s):
        with self.lock:
            self.log.w(s)

    def compile(self, probe, N, lay, fmt, target, cap):
        src, info = gen(self.a.repo, N, lay)
        stem = "%s-d%d-%s-%s-%s" % (probe.replace("(", "").replace(")", "").replace(" ", "").lower(), N, lay, fmt,
                                    target.replace(":", ""))
        self.w("%s start %s: degree %d, layout %s, %s, %s, cap %d CPU-s; source %s (%d params, %d lane params), "
               "sha256 %s" % (time.strftime("%H:%M:%S"), stem, N, lay, fmt, target, cap,
                              os.path.basename(src), len(info["params"]), len(info["lanes"]), i_lib.sha256_file(src)))
        r = subprocess.run([self.a.py, "-I", "-B", os.path.join(HERE, "o_compile.py"), "--fp256", self.a.fp256,
                            "--repo", self.a.repo, "--src", src, "--fmt", fmt, "--target", target, "--stem", stem,
                            "--img", self.a.img, "--cap", str(cap), "--probe", probe],
                           capture_output=True, text=True)
        out = (r.stdout + r.stderr).strip().splitlines()
        self.w("%s end %s (exit %d): %s" % (time.strftime("%H:%M:%S"), stem, r.returncode, out[-1] if out else ""))
        res = "compiled" if r.returncode == 0 else ("not determined" if r.returncode == 9 else "refused")
        if r.returncode not in (0, 3, 9):
            res = "exit %d" % r.returncode
        return res


def a_compiled(repo):
    tsv = os.path.join(repo, "studies", "debris-o", "compiles.tsv")
    if not os.path.exists(tsv):
        return False
    with open(tsv, newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            if row["probe"] == "O0(a)" and row["result"] == "compiled":
                return True
    return False


def chain_b(R):
    res = R.compile("O0(b)", 8, "LF", "fp64", "sw:2048", 600)
    R.w("(b) anchor, degree 8: %s" % res)
    if res != "compiled":
        R.w("(b) stops: the anchor is %s" % res)
        return None
    L, U, k = 8, 20, 0
    while U > L + 1 and k < 4:
        if a_compiled(R.a.repo):
            R.w("(b) stops: (a) has compiled")
            break
        mid = (L + U) // 2
        res = R.compile("O0(b)", mid, "LF", "fp64", "sw:2048", 1800)
        k += 1
        if res == "compiled":
            L = mid
        else:
            U = mid
        R.w("(b) bisection %d: degree %d %s; L = %d, U = %d" % (k, mid, res, L, U))
    R.w("(b) result: the highest degree compiled at sw:2048 is %d (U = %d, after %d bisection compiles)" % (L, U, k))
    return L


def chain_c(R):
    ok = {}
    for lay in ("L1", "L2"):
        for N in (7, 8):
            ok[(lay, N)] = R.compile("O0(c)", N, lay, "fp256", "sw:512", 600)
            R.w("(c) degree %d %s at binary256: %s" % (N, lay, ok[(lay, N)]))
    extra = 0
    best = {}
    for lay in ("L1", "L2"):
        best[lay] = max([N for N in (7, 8) if ok[(lay, N)] == "compiled"], default=None)
    climbing = [lay for lay in ("L1", "L2") if ok[(lay, 8)] == "compiled"]
    if len(climbing) == 2:
        for lay in climbing:
            res = R.compile("O0(c)", 9, lay, "fp256", "sw:512", 600)
            extra += 1
            R.w("(c) degree 9 %s at binary256: %s" % (lay, res))
            if res == "compiled":
                best[lay] = 9
    elif len(climbing) == 1:
        lay = climbing[0]
        for N in (9, 10):
            res = R.compile("O0(c)", N, lay, "fp256", "sw:512", 600)
            extra += 1
            R.w("(c) degree %d %s at binary256: %s" % (N, lay, res))
            if res != "compiled":
                break
            best[lay] = N
    R.w("(c) highest at binary256: L1 %s, L2 %s (%d compiles past degree 8)" % (best["L1"], best["L2"], extra))
    cand = [(N, lay) for lay, N in best.items() if N is not None]
    if not cand:
        R.w("(c) result: degree 7 compiled in neither layout; S is not built (the plan's section 4)")
        return None
    top = max(N for N, _l in cand)
    lay = "L1" if best["L1"] == top else "L2"
    R.w("(c) S: degree %d, layout %s" % (top, lay))
    for fmt in ("fp64", "fp128", "fp32"):
        res = R.compile("O0(c)", top, lay, fmt, "sw:512", 600)
        R.w("(c) S at %s: %s" % (fmt, res))
    return (top, lay)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--chains", default="b,c")
    ap.add_argument("--fp256", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--img", required=True)
    ap.add_argument("--py", required=True)
    a = ap.parse_args()
    log = i_lib.Log(os.path.join(a.repo, "studies", "debris-o", "logs"), "o0bc", SCRIPT, [CRIT],
                    keep_dir=os.path.join(a.repo, "studies", "debris-o", "scripts"),
                    modules=[os.path.join(HERE, m) for m in ("o_gen.py", "o_compile.py", "i_lib.py")])
    R = Runner(a, log)
    res = {}
    ths = []
    for ch in a.chains.split(","):
        fn = {"b": chain_b, "c": chain_c}[ch]
        th = threading.Thread(target=lambda ch=ch, fn=fn: res.__setitem__(ch, fn(R)))
        th.start()
        ths.append(th)
    for th in ths:
        th.join()
    log.w("O0 (b), (c): %s" % res)
    log.close()


if __name__ == "__main__":
    main()
