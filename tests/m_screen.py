"""m_screen.py - cft-debris DEBRIS-M: the decay screen for the G tracks, on amd-arc-box (and, for gate M5, on the desktop).
Standard library only.

cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-M, 2026-11-24. It builds tests/m_screen.c
(DEBRIS-H's tests/m1h.c with RMIN raised by 25 km, and nothing else changed in its code) from the objects of DEBRIS-H's
H1 build (tests/h_build.py, cft-debris's own, MIT), at H1's flags, and runs it as H1 smoked m1h: unpaced, the clock map in
the past.

usage, from a root that holds in/ (tests/h_stage.py's), build/ (tests/h_build.py's, H1 passed) and m/ (this round's
folder: tests/m_screen.c, tests/m_screen.py and m/EXPECTED.sha256):
  python3 -I -B m/tests/m_screen.py build  <root>
  python3 -I -B m/tests/m_screen.py screen <root> --seed seed/seed1.txt --kend K --workers W --out screen/<tag>
          [--exe build/m_screen] [--track NAME]
The screen's list (<out>/screened.txt: "seed index, step, radius in m" for every object logged) is per-object data:
the ledger's, never the repository's. Its log (<out>/screen.NNN.log) holds counts and seed indices only.

CRITERIA (the plan's "Objects that decay"; fixed before any data):
 build: m/EXPECTED.sha256 holds for every file of m/; m_screen.c equals in/tests/m1h.c (the staged DEBRIS-H driver) but
   for its header comment's first lines and the RMIN line, which reads 6523137.0 (6,498,137 m + 25 km); it compiles and
   links at H1's flags against H1's objects and libcft.a; its SHA-256 is printed.
 screen: every seed object is carried from T_s through K steps of 15 s at native64 (M1's full model, frame = 1, the
   table in/frame_h0.bin), W workers each a contiguous slice in index order, nice 19, the clock map 10^6 s in the past
   so that no step waits; every worker exits 0 and logs every step 1..K; every D line (an object whose distance from
   the centre was not above m_screen's RMIN at a step's end) is listed; a worker's non-finite stop (exit 4) fails it.
"""
import argparse
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
WIN = sys.platform == "win32"
EXT = ".exe" if WIN else ""
GCC = "C:/msys64/mingw64/bin/gcc.exe" if WIN else "gcc"
O2 = ["-std=c11", "-O2", "-ffp-contract=off", "-Wall", "-Wextra"]
KINDS = ["native32", "native64", "cft32", "cft64", "cft128", "cft256"]
COMMON = ["m1_common", "gfc", "de421", "m1_ftab", "m1_nodes"]
RMIN_LINE_H = b"#define RMIN 6498137.0 /* 120 km above 6,378.137 km */"
RMIN_LINE_M = b"#define RMIN 6523137.0 /* DEBRIS-M's screen: m1h's 6,498,137 m (120 km above 6,378.137 km) + 25 km */"
HEADER_M_END = b" * Below this comment, DEBRIS-H's tests/m1h.c follows, unchanged but for the RMIN line.\n */\n"


def sha256(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


class Log:
    def __init__(self, d, name, crit):
        os.makedirs(d, exist_ok=True)
        k = 1
        while os.path.exists(os.path.join(d, "%s.%03d.log" % (name, k))):
            k += 1
        self.path = os.path.join(d, "%s.%03d.log" % (name, k))
        self.f = open(self.path, "x", encoding="utf-8", newline="\n")
        self.fails = 0
        self.w("# %s, written by m_screen.py (SHA-256 %s)" % (os.path.basename(self.path), sha256(os.path.abspath(__file__))))
        self.w("# started %s; python %s on %s" % (time.strftime("%Y-%m-%d %H:%M:%S %z"), sys.version.split()[0], sys.platform))
        self.w("# CRITERIA:")
        for ln in crit.strip("\n").splitlines():
            self.w("#   " + ln)

    def w(self, s):
        self.f.write(s + "\n")
        self.f.flush()
        print(s, flush=True)

    def check(self, ok, s):
        self.w(("PASS " if ok else "FAIL ") + s)
        self.fails += 0 if ok else 1
        return ok

    def close(self):
        self.w("# %s" % ("PASS" if not self.fails else "FAIL (%d)" % self.fails))
        self.f.close()
        return 1 if self.fails else 0


CRIT = __doc__.split("CRITERIA", 1)[1]


def m_vs_h(m_src, h_src):
    """m_screen.c against m1h.c: (equal but for the allowed lines, a description). m_screen.c is DEBRIS-M's header lines,
    ending HEADER_M_END, then m1h.c's text from its first line on, with the RMIN line replaced."""
    if HEADER_M_END not in m_src:
        return False, "no DEBRIS-M header end marker"
    head, body = m_src.split(HEADER_M_END, 1)
    want = h_src.replace(RMIN_LINE_H, RMIN_LINE_M)
    if h_src.count(RMIN_LINE_H) != 1:
        return False, "m1h.c's RMIN line is not found once"
    if body != want:
        a, b = body.splitlines(), want.splitlines()
        diff = [i for i in range(min(len(a), len(b))) if a[i] != b[i]][:3]
        return False, "the body differs from m1h.c with the RMIN line replaced (lines %s; %d against %d lines)" % (
            diff, len(a), len(b))
    return True, "header %d lines (DEBRIS-M's), then m1h.c's %d lines with only the RMIN line replaced" % (
        head.count(b"\n") + 1, want.count(b"\n"))


def cmd_build(a):
    os.chdir(a.root)
    log = Log("logs", "m_screen_build", CRIT)
    bad = []
    n = 0
    for ln in open("m/EXPECTED.sha256", encoding="ascii"):
        if not ln.strip():
            continue
        h, rel = ln.rstrip("\n").split("  ", 1)
        n += 1
        if not os.path.isfile(os.path.join("m", rel)) or sha256(os.path.join("m", rel)) != h:
            bad.append(rel)
    if not log.check(n > 0 and not bad, "m/EXPECTED.sha256: %d files, %d differ or are missing %s" % (n, len(bad), bad)):
        return log.close()
    ok, why = m_vs_h(open("m/tests/m_screen.c", "rb").read(), open("in/tests/m1h.c", "rb").read())
    if not log.check(ok, "m_screen.c (%s) against in/tests/m1h.c (%s): %s" % (
            sha256("m/tests/m_screen.c"), sha256("in/tests/m1h.c"), why)):
        return log.close()
    objs = ["build/obj/kind_%s.o" % k for k in sorted(KINDS)] + ["build/obj/%s.o" % c for c in COMMON]
    lib = "cft-fp256/host/libcft.a"
    miss = [p for p in objs + [lib, "build/m1h" + EXT] if not os.path.isfile(p)]
    if not log.check(not miss, "H1's objects, libcft.a and m1h present (%s)" % (miss or "all")):
        return log.close()
    env = dict(os.environ)
    if WIN:
        env["PATH"] = "C:/msys64/mingw64/bin;C:/msys64/usr/bin;" + env.get("PATH", "")
    for argv in ([GCC] + O2 + ["-Icft-fp256/host/include", "-Iin/src", "-c", "m/tests/m_screen.c", "-o", "build/obj/m_screen.o"],
                 [GCC, "-o", "build/m_screen" + EXT, "build/obj/m_screen.o"] + sorted(objs[:6]) + objs[6:] + [lib, "-lm"]):
        r = subprocess.run(argv, capture_output=True, text=True, env=env)
        log.w("# %s: exit %d %s" % (" ".join(argv[:1] + [x for x in argv[1:] if not x.startswith("build/obj/kind")]), r.returncode,
                                    (r.stdout + r.stderr).strip()[-300:]))
        if r.returncode:
            log.check(False, "the compile or link above failed")
            return log.close()
    log.check(True, "built build/m_screen%s sha256 %s (m1h%s sha256 %s beside)" % (EXT, sha256("build/m_screen" + EXT), EXT,
                                                                                    sha256("build/m1h" + EXT)))
    return log.close()


def read_seed_count(path):
    n, ts = 0, None
    for ln in open(path, encoding="ascii"):
        if ln.startswith("#") or not ln.strip():
            continue
        p = ln.split()
        if int(p[0]) != n:
            raise SystemExit("seed indices must run 0, 1, 2, ...")
        t = float.fromhex(p[3])
        ts = t if ts is None else ts
        if t != ts:
            raise SystemExit("one T_s for every object")
        n += 1
    return n, ts


def cmd_screen(a):
    os.chdir(a.root)
    out = a.out
    if os.path.exists(out):
        raise SystemExit("%s exists: a new folder each time" % out)
    os.makedirs(out)
    log = Log(out, "screen", CRIT)
    exe = a.exe + (EXT if not a.exe.endswith(EXT) else "")
    nobj, ts = read_seed_count(a.seed)
    W = max(1, min(a.workers, nobj))
    unix_ref = time.time() - 1e6
    log.w("# seed %s sha256 %s: %d objects, T_s %r; %s sha256 %s; K %d steps; workers %d; table in/frame_h0.bin sha256 %s" % (
        a.seed, sha256(a.seed), nobj, ts, exe, sha256(exe), a.kend, W, sha256("in/frame_h0.bin")))
    env = dict(os.environ)
    env["M1_DOWNLOADS"] = "in/dl/"
    base, extra = divmod(nobj, W)
    procs, first = [], 0
    for i in range(W):
        cnt = base + (1 if i < extra else 0)
        argv = [exe, "run", "--kind", "native64", "--table", "in/frame_h0.bin", "--track", a.track, "--run", out,
                "--first", first, "--count", cnt, "--lanes", 64, "--k0", 0, "--kend", a.kend, "--unix-ref", "%.6f" % unix_ref,
                "--t-ref", float.hex(ts), "--allow", 4, "--ckpt-every", a.kend, "--worker", i, "--nworkers", W,
                "--seed", "%s:%s" % (a.seed, sha256(a.seed))]
        kw = {"env": env, "stdout": subprocess.DEVNULL, "stderr": open(os.path.join(out, "w%02d.stderr.txt" % i), "xb")}
        if not WIN:
            kw["preexec_fn"] = lambda: os.setpriority(os.PRIO_PROCESS, 0, 19)
        # the program by its full path: Windows' CreateProcess does not resolve a relative one (h_lib.popen's rule)
        argv = [os.path.abspath(exe)] + argv[1:]
        procs.append((i, first, cnt, subprocess.Popen([str(x) for x in argv], **kw)))
        first += cnt
    t0 = time.time()
    for i, f, c, p in procs:
        p.wait()
    log.w("# the workers ran %.1f s of wall time (a functional figure, not a measurement)" % (time.time() - t0))
    rcs = [(i, p.returncode) for i, f, c, p in procs]
    D, last = [], {}
    sd = os.path.join(out, "steps", a.track)
    for fn in sorted(os.listdir(sd)):
        for ln in open(os.path.join(sd, fn), encoding="ascii"):
            q = ln.split()
            if q and q[0] == "D":
                D.append((int(q[2]), int(q[1]), float(q[3])))
            elif q and q[0] == "S":
                last[fn] = max(last.get(fn, 0), int(q[1]))
    allsteps = len(last) == W and all(v == a.kend for v in last.values())
    log.check(all(rc == 0 for _i, rc in rcs) and allsteps, "every worker exit 0 (%s) and its step log reaching step %d (%s)" % (
        [rc for _i, rc in rcs], a.kend, sorted(set(last.values()))))
    D.sort()
    with open(os.path.join(out, "screened.txt"), "x", encoding="ascii", newline="\n") as f:
        f.write("# m_screen's D lines: seed index, step, radius (m); seed sha256 %s, K %d (per-object: the ledger only)\n" % (
            sha256(a.seed), a.kend))
        for idx, k, r in D:
            f.write("%d %d %.3f\n" % (idx, k, r))
    log.w("SCREENED %d objects: seed indices %s" % (len(D), ",".join(str(x[0]) for x in D)))
    log.w("# screened.txt sha256 %s" % sha256(os.path.join(out, "screened.txt")))
    return log.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build", "screen"])
    ap.add_argument("root")
    ap.add_argument("--seed")
    ap.add_argument("--kend", type=int, default=14400)
    ap.add_argument("--workers", type=int, default=18)
    ap.add_argument("--out")
    ap.add_argument("--exe", default="build/m_screen")
    ap.add_argument("--track", default="S")
    a = ap.parse_args()
    if a.cmd == "build":
        return cmd_build(a)
    if not (a.seed and a.out):
        raise SystemExit("screen needs --seed and --out")
    return cmd_screen(a)


if __name__ == "__main__":
    sys.exit(main())
