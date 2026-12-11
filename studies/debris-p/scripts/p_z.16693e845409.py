"""p_z.py - cft-debris DEBRIS-P: Z's source and its compiles ("The design" section 1).

cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-P, 2026-12-08. New; it calls
tests/o_gen.py (DEBRIS-O's, cft-debris's own, MIT) unchanged, and starts tests/p_compile.py (a copy of
tests/o_compile.py) once a compile.

Modes:
  gen     Z's source: tests/o_gen.py's program at degree 20, layout LF (bank: bands, scal, srpc; lane: grav, de,
          frame), 28 bands, frame degrees 7 and 3, radiation pressure on, declared binary64, as DEBRIS-O's harness
          wrote (a) (tests/o_harness.py gen_system); written to studies/debris-p/systems/ and held to (a)'s source,
          studies/debris-o/systems/program-d20-LF.cftl, byte for byte. Also the part systems for O3 (DEBRIS-O's rule,
          tests/o_harness.py part_list, with Z in F's place): grav at degree 20 (new), and the seven others held to
          DEBRIS-O's sources.
  launch  Z's compiles, one process each (tests/p_compile.py), started through subprocess's creationflags at
          Windows' BELOW_NORMAL_PRIORITY_CLASS (0x4000); each process's priority class is read back from outside
          (OpenProcess, GetPriorityClass) and logged; each capped at --cap CPU-s by cycles (p_compile's watchdog).
          This process waits (it sleeps, polling every 5 s) and logs each start and end, wall clock to the second,
          and each process's CPU by cycles every --every seconds into a status file in the scratch.
          --formats names which of Z's compiles (fp64, fp128, fp256, grav256) to start; the gravity part is started
          only when named.

usage:
  python -I -B p_z.py gen --repo <repo>
  python -I -B p_z.py launch --repo <repo> --scratch <scratch> --py <python.exe> --formats fp64,fp128,fp256
                      [--cap 21600] [--every 60]
          (--formats names any of fp64, fp128, fp256 and grav256, the gravity part at binary256, at most three)
  python -I -B p_z.py launch ... --tsv FILE --logdir DIR [--src-override FILE --target T]
          (a rehearsal: stems "rehearsal-...", images in <scratch>/work/rehearsal-images, kept out of the record)
"""
import argparse
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i_lib  # noqa: E402  (DEBRIS-I's, reused unchanged)
import o_gen  # noqa: E402  (DEBRIS-O's, reused unchanged)

SCRIPT = os.path.abspath(__file__)
MODULES = [os.path.join(HERE, m) for m in ("o_gen.py", "i_lib.py", "p_compile.py")]
LF = "bank:bands,scal,srpc;lane:grav,de,frame"     # DEBRIS-O's layout LF (tests/o_harness.py LAYOUTS)
DM, DO, NB = 7, 3, 28                               # tests/o_vals.py DM, DO; 28 bands
A_SHA = "b2d061b291f1abc6700a313ce51352904590546bd21169bc6e3447d562b2b0f8"   # (a)'s source (studies/debris-o/compiles.tsv)
OTHERS = ("central", "tides", "bodies", "frame", "drag", "shadow", "srp")
TARGET = "sw:4096"
BELOW_NORMAL = 0x4000

GEN_CRIT = """gen: Z's source, fixed before it is written.
 (1) Z = tests/o_gen.py program(degree 20, "fp64", 28 bands, frame degrees 7 and 3, layout LF, radiation pressure on),
     as tests/o_harness.py's gen_system wrote (a); its bytes equal studies/debris-o/systems/program-d20-LF.cftl's,
     whose SHA-256 is (a)'s row's in studies/debris-o/compiles.tsv (b2d061b2...b0f8); its .json equals (a)'s .json;
 (2) Z has 94 params and 1,752 lane params (DEBRIS-O's (a): 1,752 lane params);
 (3) each of the seven parts that do not depend on the degree (central, tides, bodies, frame, drag, shadow, srp),
     generated at degree 20, equals DEBRIS-O's part-<p>-d8.cftl in every line but the first (the comment, which names
     the degree), and generated at degree 8 equals it byte for byte; so DEBRIS-O's O3 results for those parts carry
     over by their sources' SHA-256;
 (4) the gravity part at degree 20 (part-grav-d20.cftl) is written; it is new;
 C-Z1 (control): Z's bytes with one byte changed must fail (1)'s comparison; equal = control FAILED."""


def write_if_new(path, text, info, log):
    data = text.encode("ascii")
    if os.path.exists(path):
        if open(path, "rb").read() != data:
            raise SystemExit("%s exists with other bytes: a source is never overwritten" % path)
        log.w("%s: exists, same bytes" % os.path.basename(path))
        return
    o_gen.write(path, text, info)
    log.w("%s: written" % os.path.basename(path))


def mode_gen(a):
    repo = a.repo
    sysd = os.path.join(repo, "studies", "debris-p", "systems")
    osys = os.path.join(repo, "studies", "debris-o", "systems")
    os.makedirs(sysd, exist_ok=True)
    log = i_lib.Log(os.path.join(repo, "studies", "debris-p", "logs"), "zgen", SCRIPT, [GEN_CRIT],
                    keep_dir=os.path.join(repo, "studies", "debris-p", "scripts"), modules=MODULES)
    text, info = o_gen.program(20, "fp64", NB, DM, DO, LF, True)
    zp = os.path.join(sysd, "program-d20-LF.cftl")
    write_if_new(zp, text, info, log)
    ap_ = os.path.join(osys, "program-d20-LF.cftl")
    zb, ab = open(zp, "rb").read(), open(ap_, "rb").read()
    log.w("Z  %s sha256 %s, %d bytes" % ("studies/debris-p/systems/program-d20-LF.cftl", i_lib.sha256_bytes(zb),
                                         len(zb)))
    log.w("(a) %s sha256 %s, %d bytes" % ("studies/debris-o/systems/program-d20-LF.cftl", i_lib.sha256_bytes(ab),
                                          len(ab)))
    log.check(zb == ab and i_lib.sha256_bytes(zb) == A_SHA, "(1) Z's source equals (a)'s byte for byte, SHA-256 %s"
              % A_SHA)
    log.check(open(zp + ".json", "rb").read() == open(ap_ + ".json", "rb").read(), "(1) Z's .json equals (a)'s")
    log.check(len(info["params"]) == 94 and len(info["lanes"]) == 1752,
              "(2) Z: %d params, %d lane params (94 and 1,752)" % (len(info["params"]), len(info["lanes"])))
    for p in OTHERS:
        t20, _i20 = o_gen.part(p, 20, "fp64", NB, DM, DO)
        t8, i8 = o_gen.part(p, 8, "fp64", NB, DM, DO)
        ob = open(os.path.join(osys, "part-%s-d8.cftl" % p), "rb").read()
        l20, lo = t20.encode("ascii").split(b"\n"), ob.split(b"\n")
        diff = [k for k in range(max(len(l20), len(lo))) if k >= len(l20) or k >= len(lo) or l20[k] != lo[k]]
        ok = diff == [0] and t8.encode("ascii") == ob
        log.check(ok, "(3) part %s: at degree 20 differs from DEBRIS-O's part-%s-d8.cftl (sha256 %s) in line(s) %s "
                  "only; at degree 8 equal byte for byte: %s" % (p, p, i_lib.sha256_bytes(ob),
                                                                 [k + 1 for k in diff], t8.encode("ascii") == ob))
    tg, ig = o_gen.part("grav", 20, "fp64", NB, DM, DO)
    gp = os.path.join(sysd, "part-grav-d20.cftl")
    write_if_new(gp, tg, ig, log)
    log.check(os.path.exists(gp), "(4) part-grav-d20.cftl written: sha256 %s, %d lane params, %d outputs" % (
        i_lib.sha256_file(gp), len(ig["lanes"]), len(ig["state"])))
    planted = bytearray(zb)
    k = len(planted) // 2
    planted[k] = planted[k] ^ 0x01
    log.w("C-Z1: byte %d of Z's source changed (0x%02x -> 0x%02x)" % (k, zb[k], planted[k]))
    log.check(not (bytes(planted) == ab), "C-Z1 (control) the planted source fails (1)'s comparison")
    sys.exit(1 if log.close() else 0)


class Procs:
    """OpenProcess / GetPriorityClass / QueryProcessCycleTime on another process (Windows)."""

    def __init__(self):
        import ctypes
        import ctypes.wintypes as w
        self.ct = ctypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
        k.OpenProcess.restype = w.HANDLE
        k.GetPriorityClass.argtypes = [w.HANDLE]
        k.GetPriorityClass.restype = w.DWORD
        k.QueryProcessCycleTime.argtypes = [w.HANDLE, ctypes.POINTER(ctypes.c_ulonglong)]
        k.CloseHandle.argtypes = [w.HANDLE]
        self.k = k
        self.h = {}

    def open(self, pid):
        h = self.k.OpenProcess(0x1000, False, pid)      # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            raise SystemExit("OpenProcess %d failed" % pid)
        self.h[pid] = h

    def priority(self, pid):
        c = self.k.GetPriorityClass(self.h[pid])
        return c

    def cycles_s(self, pid):
        c = self.ct.c_ulonglong(0)
        self.k.QueryProcessCycleTime(self.h[pid], self.ct.byref(c))
        return c.value / 2.5e9


LAUNCH_CRIT = """launch: Z's compiles (the plan's "The design" section 1 and decision 4; the lead's orders of 2026-12-08 17:45 to
17:55), fixed before any starts.
 - Each compile is one process, tests/p_compile.py, on studies/debris-p/systems/program-d20-LF.cftl (Z) or
   part-grav-d20.cftl (the gravity part, binary256 only, started only when named), --target sw:4096, --steps 40, by the
   cftc of cft-fp256's archive at 9e8ff270 extracted in the scratch; capped at the cap below in CPU-s by cycles
   (QueryProcessCycleTime / 2.5e9, BELIEVED); each is recorded in studies/debris-p/compiles.tsv by p_compile.py with
   its start and end to the second, local, whatever its outcome: compiled, refused (by cftc's name), or not
   determined at its cap.
 - Each is started with creationflags BELOW_NORMAL_PRIORITY_CLASS (0x4000); its class is read back from outside
   after it starts, and a process not at 0x4000 is stopped by its PID at once and logged FAIL.
 - At most three long compiles at once; this process starts no other.
 - The checks below: each process started, at below-normal priority; each ended with exit 0 (compiled), 3 (refused)
   or 9 (not determined), and its row is in compiles.tsv. The outcome itself is not a check: it is recorded."""


def mode_launch(a):
    repo, scratch = a.repo, a.scratch
    tsv = a.tsv or os.path.join(repo, "studies", "debris-p", "compiles.tsv")
    logdir = a.logdir or os.path.join(repo, "studies", "debris-p", "logs")
    kept = None if a.logdir else os.path.join(repo, "studies", "debris-p", "scripts")
    log = i_lib.Log(logdir, "zlaunch", SCRIPT, [LAUNCH_CRIT], keep_dir=kept, modules=MODULES)
    sysd = os.path.join(repo, "studies", "debris-p", "systems")
    img = os.path.join(scratch, "images")
    work = os.path.join(scratch, "work")
    os.makedirs(img, exist_ok=True)
    os.makedirs(work, exist_ok=True)
    fp = os.path.join(scratch, "fp256", "python")
    jobs = []
    for f in [x for x in a.formats.split(",") if x]:
        if f == "grav256":
            jobs.append(("part-grav-d20.cftl", "fp256", "z-grav-d20-fp256-sw4096", "P-Z grav (b)"))
        else:
            jobs.append(("program-d20-LF.cftl", f, "z-d20-LF-%s-sw4096" % f, "P-Z"))
    if a.tsv:           # a rehearsal: its stems and images are kept apart from Z's
        jobs = [(a.src_override or j[0], j[1], "rehearsal-" + j[2], j[3] + " rehearsal") for j in jobs]
        img = os.path.join(work, "rehearsal-images")
        os.makedirs(img, exist_ok=True)
    elif a.src_override:
        raise SystemExit("--src-override is a rehearsal's (with --tsv and --logdir)")
    if len(jobs) > 3:
        raise SystemExit("at most three long compiles at once")
    log.w("cap %.0f CPU-s by cycles each; target %s; %d compiles: %s" % (a.cap, TARGET if not a.target else a.target,
                                                                      len(jobs), ", ".join(j[2] for j in jobs)))
    pr = Procs()
    run = {}
    for srcname, fmt, stem, probe in jobs:
        src = os.path.join(sysd, srcname) if not os.path.isabs(srcname) else srcname
        outp = os.path.join(work, "%s.%s.out" % (stem, time.strftime("%Y%m%d-%H%M%S")))
        cmd = [a.py, "-I", "-B", os.path.join(HERE, "p_compile.py"), "--fp256", fp, "--repo", repo, "--src", src,
               "--fmt", fmt, "--target", a.target or TARGET, "--stem", stem, "--img", img, "--cap", "%.0f" % a.cap,
               "--probe", probe, "--steps", "40"]
        if a.tsv:
            cmd += ["--tsv", a.tsv]
        fo = open(outp, "w", encoding="ascii", errors="replace", newline="\n")
        p = subprocess.Popen(cmd, stdout=fo, stderr=subprocess.STDOUT, creationflags=BELOW_NORMAL)
        started = time.strftime("%Y-%m-%d %H:%M:%S %z")
        pr.open(p.pid)
        time.sleep(0.5)
        c = pr.priority(p.pid)
        ok = (c == BELOW_NORMAL)
        log.check(ok, "started %s: pid %d at %s, priority class read from outside 0x%x (%s); cap %.0f CPU-s; "
                  "source %s sha256 %s, %s" % (stem, p.pid, started, c, "BELOW_NORMAL" if ok else "NOT below-normal",
                                               a.cap, srcname if not os.path.isabs(srcname) else "<override>",
                                               i_lib.sha256_file(src), fmt))
        if not ok:
            p.kill()
            log.w("pid %d stopped: not at below-normal priority" % p.pid)
            continue
        run[p.pid] = {"p": p, "stem": stem, "fo": fo, "out": outp, "start": started, "t0": time.time()}
    status = os.path.join(work, "zlaunch.status.txt")
    last = 0.0
    while run:
        time.sleep(5)
        now = time.time()
        if now - last >= a.every:
            last = now
            lines = ["%s" % time.strftime("%Y-%m-%d %H:%M:%S %z")]
            for pid, r in sorted(run.items()):
                cs = pr.cycles_s(pid)
                lines.append("%s pid %d started %s: %.1f CPU-s by cycles, %.0f s wall, mean %.3f CPU-s a wall s" % (
                    r["stem"], pid, r["start"], cs, now - r["t0"], cs / max(now - r["t0"], 1)))
            with open(status, "w", encoding="ascii", newline="\n") as f:
                f.write("\n".join(lines) + "\n")
        for pid in list(run):
            r = run[pid]
            rc = r["p"].poll()
            if rc is None:
                continue
            cs = pr.cycles_s(pid)
            ended = time.strftime("%Y-%m-%d %H:%M:%S %z")
            r["fo"].close()
            tail = [ln for ln in open(r["out"], encoding="ascii", errors="replace").read().splitlines() if ln.strip()]
            log.check(rc in (0, 3, 9), "ended %s: pid %d, exit %d (0 compiled, 3 refused, 9 not determined at the "
                      "cap), at %s (seen by this process; started %s), %.1f CPU-s by cycles" % (
                          r["stem"], pid, rc, ended, r["start"], cs))
            for ln in tail[-2:]:
                log.w("  " + ln.replace(repo.replace("\\", "/"), "<repo>").replace(repo, "<repo>")
                      .replace(scratch.replace("\\", "/"), "<scratch>").replace(scratch, "<scratch>"))
            del run[pid]
    sys.exit(1 if log.close() else 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("gen", "launch"))
    ap.add_argument("--repo", required=True)
    ap.add_argument("--scratch")
    ap.add_argument("--py")
    ap.add_argument("--formats", default="fp64,fp128,fp256")
    ap.add_argument("--cap", type=float, default=21600.0)
    ap.add_argument("--every", type=float, default=60.0)
    ap.add_argument("--tsv")
    ap.add_argument("--logdir")
    ap.add_argument("--target")
    ap.add_argument("--src-override")
    a = ap.parse_args()
    a.repo = os.path.abspath(a.repo)
    if a.mode == "gen":
        mode_gen(a)
    else:
        if (a.tsv is None) != (a.logdir is None):
            raise SystemExit("a rehearsal names both --tsv and --logdir")
        mode_launch(a)


if __name__ == "__main__":
    main()
