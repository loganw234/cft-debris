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
  python -I -B p_z.py launch ... --rehearsal --tsv FILE --logdir DIR [--src-override FILE --target T]
          (a rehearsal: stems "rehearsal-...", images in <scratch>/work/rehearsal-images, kept out of the record)
  python -I -B p_z.py launch ... --formats grav256 --cycles-hz HZ --machine aibox --tsv FILE --logdir DIR
          (2026-12-09: the gravity part on aibox, from its run folder; the rate from cycles-calib)
  Added 2026-12-09 for the gravity part's compile on aibox (the lead's order; Logan's word in chat, about 04:4x):
  python -I -B p_z.py cycles-calib --repo <repo> [--logdir DIR] [--secs 20]
          (cycles per wall second of one busy thread, and per GetProcessTimes second: the rate for --cycles-hz)
  python -I -B p_z.py stage-aibox --repo <repo> --root <ledger>/debris-p/aibox-stage/r1
          (the desktop: the aibox stage, <root>/in and its EXPECTED.sha256)
  python -I -B p_z.py prep --repo <root>/in --root <root> --tar <archive> [--cycles-hz HZ --machine aibox]
          (aibox: the stage held, the archive held and extracted to <root>/scratch/fp256, the host check)
  python -I -B p_z.py seal --repo <root>/in --root <root>
          (aibox, after the launch: <root>/SEALED.sha256 of logs/, out/ and the images)
  python -I -B p_z.py merge-aibox --repo <repo> --scratch <scratch> --copy <copy of the run folder>
                      [--tsv FILE --logdir DIR --img-into DIR --rehearsal]
          (the desktop: the copy held to its seal; the row to compiles.tsv, the logs filed, the image copied)
  python -I -B p_z.py stop --repo <repo> --scratch <scratch> --py <python.exe> --reason TEXT [--cap 21600]
          (the compiles the latest zlaunch log shows running, each held to its start and stopped by its PID with exit
          code 9; each recorded as not determined, with the reason, by p_compile.py --record-stopped; added
          2026-12-08 for the lead's 03:30 order)
  python -I -B p_z.py stop ... --launch-log FILE --tsv FILE --logdir DIR
          (its rehearsal, against dummies only: never a live compile)
  python -I -B p_z.py dummy --repo <repo> --out FILE [--max 900]
          (a stand-in process for that rehearsal: below-normal, sleeping, a heartbeat file each second)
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

    def __init__(self, hz=2.5e9):
        import ctypes
        import ctypes.wintypes as w
        self.hz = float(hz)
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
        return c.value / self.hz


LAUNCH_CRIT = """launch: Z's compiles (the plan's "The design" section 1 and decision 4; the lead's orders of 2026-12-08 17:45 to
17:55), fixed before any starts.
 - Each compile is one process, tests/p_compile.py, on studies/debris-p/systems/program-d20-LF.cftl (Z) or
   part-grav-d20.cftl (the gravity part, binary256 only, started only when named), --target sw:4096, --steps 40, by the
   cftc of cft-fp256's archive at 9e8ff270 extracted in the scratch; capped at the cap below in CPU-s by cycles
   (QueryProcessCycleTime / --cycles-hz: 2.5e9 on the desktop, BELIEVED; on another machine the rate its
   cycles-calib measured, passed by the lead); each is recorded in studies/debris-p/compiles.tsv by p_compile.py with
   its start and end to the second, local, whatever its outcome: compiled, refused (by cftc's name), or not
   determined at its cap.
 - Each is started with creationflags BELOW_NORMAL_PRIORITY_CLASS (0x4000); its class is read back from outside
   after it starts, and a process not at 0x4000 is stopped by its PID at once and logged FAIL.
 - At most three long compiles at once; this process starts no other.
 - The checks below: each process started, at below-normal priority; each ended with exit 0 (compiled), 3 (refused)
   or 9 (not determined), and its row is in compiles.tsv. The outcome itself is not a check: it is recorded.
 - On another machine (--machine, 2026-12-09: aibox, for the gravity part), the row goes to --tsv and the log to
   --logdir, both in that machine's run folder, outside --repo (the staged in/); the rate and the machine are in each
   start line and in the row; tests/p_z.py merge-aibox brings the row and the log to the record on the desktop.
 - A rehearsal (--rehearsal, with --tsv and --logdir) prefixes its stems with "rehearsal-" and keeps its images apart."""


def mode_launch(a):
    repo, scratch = a.repo, a.scratch
    if a.machine != "desktop" and not (a.tsv and a.logdir):
        raise SystemExit("on another machine the row and the log go to --tsv and --logdir, in its run folder")
    for x in (a.tsv, a.logdir):
        if x and a.machine != "desktop" and os.path.abspath(x).startswith(os.path.abspath(repo) + os.sep):
            raise SystemExit("%s is inside --repo (the staged in/, held by its EXPECTED.sha256): refused" % x)
    if a.rehearsal and not (a.tsv and a.logdir):
        raise SystemExit("a rehearsal names --tsv and --logdir")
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
    if a.rehearsal:     # a rehearsal: its stems and images are kept apart from Z's
        jobs = [(a.src_override or j[0], j[1], "rehearsal-" + j[2], j[3] + " rehearsal") for j in jobs]
        img = os.path.join(work, "rehearsal-images")
        os.makedirs(img, exist_ok=True)
    elif a.src_override:
        raise SystemExit("--src-override is a rehearsal's (--rehearsal, with --tsv and --logdir)")
    if len(jobs) > 3:
        raise SystemExit("at most three long compiles at once")
    log.w("cap %.0f CPU-s by cycles each, at %.6g cycles a CPU-s (--cycles-hz); machine %s; target %s; %d compiles: %s" % (
        a.cap, a.cycles_hz, a.machine, TARGET if not a.target else a.target, len(jobs), ", ".join(j[2] for j in jobs)))
    pr = Procs(a.cycles_hz)
    run = {}
    for srcname, fmt, stem, probe in jobs:
        src = os.path.join(sysd, srcname) if not os.path.isabs(srcname) else srcname
        outp = os.path.join(work, "%s.%s.out" % (stem, time.strftime("%Y%m%d-%H%M%S")))
        cmd = [a.py, "-I", "-B", os.path.join(HERE, "p_compile.py"), "--fp256", fp, "--repo", repo, "--src", src,
               "--fmt", fmt, "--target", a.target or TARGET, "--stem", stem, "--img", img, "--cap", "%.0f" % a.cap,
               "--probe", probe, "--steps", "40", "--cycles-hz", repr(a.cycles_hz), "--machine", a.machine]
        if a.tsv:
            cmd += ["--tsv", a.tsv]
        fo = open(outp, "w", encoding="ascii", errors="replace", newline="\n")
        p = subprocess.Popen(cmd, stdout=fo, stderr=subprocess.STDOUT, creationflags=BELOW_NORMAL)
        started = time.strftime("%Y-%m-%d %H:%M:%S %z")
        pr.open(p.pid)
        time.sleep(0.5)
        c = pr.priority(p.pid)
        ok = (c == BELOW_NORMAL)
        log.check(ok, "started %s: pid %d at %s, priority class read from outside 0x%x (%s); cap %.0f CPU-s at %.6g "
                  "cycles a CPU-s; machine %s; source %s sha256 %s, %s" % (
                      stem, p.pid, started, c, "BELOW_NORMAL" if ok else "NOT below-normal", a.cap, a.cycles_hz,
                      a.machine, srcname if not os.path.isabs(srcname) else "<override>", i_lib.sha256_file(src), fmt))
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


STOP_CRIT = """stop: Z's compiles still running at the time agreed (the lead's order of 2026-12-08, about 19:45: at 03:30 by
`date`, as agreed with cft-fp256 through the Overseer desk), each stopped at once by its PID; fixed before any stop.
 - The compiles are the ones the latest studies/debris-p/logs/zlaunch.NNN.log started and has not logged as ended.
 - Before a process is touched, its PID is held to that start: it is alive (exit code STILL_ACTIVE), its image is
   the Python named by --py, and its creation time is within 10 s of the start the log gives. A PID failing any of
   these is not touched, and is logged FAIL; one that has ended by itself (its image and creation time held, its
   end not yet in the launch log) is logged as such and not touched.
 - Each held process: its CPU by cycles is read (QueryProcessCycleTime / --cycles-hz), then it is stopped by
   TerminateProcess with exit code 9 (not determined), and the stop's local time is taken to the second. After it
   has ended (waited up to 15 s), its CPU by cycles is read again: that is the figure recorded.
 - Once every stopped process has ended, each gets its row in studies/debris-p/compiles.tsv through tests/p_compile.py
   --record-stopped (not determined, with the reason given, the stop's time and the CPU at the stop). It is not
   refused.
 - A rehearsal (--launch-log FILE --tsv FILE --logdir DIR, all three in the scratch) reads the launch log given in
   place of the latest zlaunch log, writes its rows to that tsv and its log to that folder, and is run only against
   dummy processes (mode dummy) named in a launch log written for it: never against a live compile (the lead's
   condition, 2026-12-08). Its control: a dummy named with a start outside its own creation window must be refused
   (logged FAIL, not touched) and must still be running afterwards."""


DUMMY_CRIT = """dummy: a stand-in process for the stop's rehearsal: it sets its own priority class to BELOW_NORMAL (0x4000), writes
"pid P at TIME" (local, to the second) to --out, then writes the time to --out.beat every second, for at most --max
seconds, and ends with exit 0. It computes nothing."""


def mode_dummy(a):
    import ctypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.GetCurrentProcess.restype = ctypes.c_void_p
    k.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    k.SetPriorityClass(k.GetCurrentProcess(), BELOW_NORMAL)
    with open(a.out, "x", encoding="ascii", newline="\n") as f:
        f.write("pid %d at %s\n" % (os.getpid(), time.strftime("%Y-%m-%d %H:%M:%S %z")))
    t0 = time.time()
    while time.time() - t0 < a.max:
        with open(a.out + ".beat", "w", encoding="ascii", newline="\n") as f:
            f.write("%s\n" % time.strftime("%Y-%m-%d %H:%M:%S %z"))
        time.sleep(1.0)
    sys.exit(0)


def mode_stop(a):
    import ctypes
    import ctypes.wintypes as w
    import glob
    import re
    repo = a.repo
    logdir = os.path.join(repo, "studies", "debris-p", "logs")
    rehearsal = a.tsv is not None
    if rehearsal:       # below-normal, as the lead ordered for the rehearsal (its p_compile child inherits the class)
        kk = ctypes.WinDLL("kernel32", use_last_error=True)
        kk.GetCurrentProcess.restype = ctypes.c_void_p
        kk.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        kk.SetPriorityClass(kk.GetCurrentProcess(), BELOW_NORMAL)
        launches = [a.launch_log]
        log = i_lib.Log(a.logdir, "zstop_rehearsal", SCRIPT, [STOP_CRIT], keep_dir=None, modules=MODULES)
    else:
        launches = sorted(glob.glob(os.path.join(logdir, "zlaunch.[0-9][0-9][0-9].log")))
        if not launches:
            raise SystemExit("no zlaunch log")
        log = i_lib.Log(logdir, "zstop", SCRIPT, [STOP_CRIT], keep_dir=os.path.join(repo, "studies", "debris-p",
                                                                                     "scripts"), modules=MODULES)
    lt = open(launches[-1], encoding="ascii", errors="replace").read()
    started = {}
    for m in re.finditer(r"started (\S+): pid (\d+) at (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d [+-]\d{4})", lt):
        started[int(m.group(2))] = (m.group(1), m.group(3))
    ended = set(int(m.group(1)) for m in re.finditer(r"ended \S+: pid (\d+), exit", lt))
    running = sorted(pid for pid in started if pid not in ended)
    log.w("%s: started %s; ended %s; still running by the log: %s; reason: %s%s" % (
        os.path.basename(launches[-1]), ["%s pid %d" % (started[p][0], p) for p in sorted(started)], sorted(ended),
        running, a.reason, "; A REHEARSAL: the launch log %s, rows to %s" % (a.launch_log, a.tsv) if rehearsal else ""))
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
    k.OpenProcess.restype = w.HANDLE
    k.QueryProcessCycleTime.argtypes = [w.HANDLE, ctypes.POINTER(ctypes.c_ulonglong)]
    k.GetExitCodeProcess.argtypes = [w.HANDLE, ctypes.POINTER(w.DWORD)]
    k.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]
    k.GetProcessTimes.argtypes = [w.HANDLE] + [ctypes.POINTER(w.FILETIME)] * 4
    k.TerminateProcess.argtypes = [w.HANDLE, w.UINT]
    k.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
    k.WaitForSingleObject.restype = w.DWORD
    k.CloseHandle.argtypes = [w.HANDLE]

    def cycles(h):
        c = ctypes.c_ulonglong(0)
        k.QueryProcessCycleTime(h, ctypes.byref(c))
        return c.value / a.cycles_hz

    def code(h):
        c = w.DWORD(0)
        k.GetExitCodeProcess(h, ctypes.byref(c))
        return c.value
    held = []
    for pid in running:
        stem, st = started[pid]
        h = k.OpenProcess(0x0001 | 0x1000 | 0x00100000, False, pid)   # TERMINATE, QUERY_LIMITED_INFORMATION, SYNCHRONIZE
        if not h:
            log.check(False, "%s pid %d: OpenProcess failed (error %d): not touched" % (stem, pid, ctypes.get_last_error()))
            continue
        buf = ctypes.create_unicode_buffer(1024)
        n = w.DWORD(1024)
        k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n))
        ft = [w.FILETIME() for _ in range(4)]
        k.GetProcessTimes(h, *[ctypes.byref(x) for x in ft])
        created = ((ft[0].dwHighDateTime << 32) + ft[0].dwLowDateTime - 116444736000000000) / 1e7
        t_log = time.mktime(time.strptime(st[:19], "%Y-%m-%d %H:%M:%S"))
        img_ok = os.path.normcase(os.path.abspath(buf.value)) == os.path.normcase(os.path.abspath(a.py))
        alive = code(h) == 259
        if not alive and img_ok and abs(created - t_log) <= 10.0:
            log.w("%s pid %d: ended by itself (exit code %d) before the stop, its end not yet in the launch log: not "
                  "touched; its own row is p_compile.py's" % (stem, pid, code(h)))
            k.CloseHandle(h)
            continue
        ok = alive and img_ok and abs(created - t_log) <= 10.0
        log.check(ok, "%s pid %d: alive %s; image the --py Python %s; created %s, the log's start %s (%.1f s apart)" % (
            stem, pid, alive, img_ok, time.strftime("%Y-%m-%d %H:%M:%S %z", time.localtime(created)), st,
            created - t_log))
        if ok:
            held.append((pid, stem, st, h))
        else:
            k.CloseHandle(h)
    stops = []
    for pid, stem, st, h in held:
        c0 = cycles(h)
        k.TerminateProcess(h, 9)
        t_stop = time.time()
        stops.append((pid, stem, st, h, c0, t_stop))
    for pid, stem, st, h, c0, t_stop in stops:
        r = k.WaitForSingleObject(h, 15000)
        c1 = cycles(h)
        ec = code(h)
        wall = t_stop - time.mktime(time.strptime(st[:19], "%Y-%m-%d %H:%M:%S"))
        ts = time.strftime("%Y-%m-%d %H:%M:%S %z", time.localtime(t_stop))
        log.check(r == 0 and ec == 9, "%s pid %d stopped at %s: %.1f CPU-s by cycles before the stop, %.1f after it "
                  "ended (recorded); exit code %d; started %s, %.0f s of wall time" % (stem, pid, ts, c0, c1, ec, st,
                                                                                      wall))
        k.CloseHandle(h)
        base = stem[len("rehearsal-"):] if stem.startswith("rehearsal-") else stem
        fmt = base.split("-")[3] if base.startswith("z-d20-LF-") else "fp256"
        src = "program-d20-LF.cftl" if base.startswith("z-d20-LF-") else "part-grav-d20.cftl"
        cmd = [a.py, "-I", "-B", os.path.join(HERE, "p_compile.py"), "--record-stopped", "--fp256",
               os.path.join(a.scratch, "fp256", "python"), "--repo", repo, "--src",
               os.path.join(repo, "studies", "debris-p", "systems", src), "--fmt", fmt, "--target", TARGET, "--stem",
               stem, "--img", os.path.join(a.scratch, "images"), "--cap", "%.0f" % a.cap, "--probe",
               "P-Z" if src.startswith("program") else "P-Z grav (b)", "--steps", "40", "--reason", a.reason, "--cpu",
               "%.1f" % c1, "--pid", str(pid), "--started", st, "--ended", ts, "--wall", "%.0f" % wall,
               "--cycles-hz", repr(a.cycles_hz), "--machine", a.machine]
        if rehearsal:
            cmd += ["--tsv", a.tsv]
        p = subprocess.run(cmd, capture_output=True, text=True)
        log.check(p.returncode == 0, "%s: row written to compiles.tsv by p_compile.py --record-stopped: exit %d, %s" % (
            stem, p.returncode, (p.stdout + p.stderr).strip()[-300:]))
    sys.exit(1 if log.close() else 0)


# ------------------------------------------------------------------ 2026-12-09: the gravity part's compile on aibox
ARCHIVE_SHA = "7814576d5d4d23fa4c1797553a32cd19b4e1d4c8f2d67fb7faecc9cfecb1c4bb"     # cft-fp256 at 9e8ff270
GRAV_STEM = "z-grav-d20-fp256-sw4096"
STAGE_FILES = ["LICENSE", "tests/p_z.py", "tests/p_compile.py", "tests/i_lib.py", "tests/o_gen.py",
               "studies/debris-p/systems/part-grav-d20.cftl", "studies/debris-p/systems/part-grav-d20.cftl.json",
               "studies/debris-o/systems/part-grav-d8.cftl"]
CHECK_STEM = "part-grav-d8-fp256"           # DEBRIS-O's row in studies/debris-o/compiles.tsv: the host check
PATH_RE = r"([A-Za-z]:[\\/])|([\\/]Users[\\/])|(/home/)|(/root/)|(\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b)"


class Me:
    """This process's and this thread's cycles and times (Windows): QueryProcessCycleTime, QueryThreadCycleTime,
    GetProcessTimes, GetThreadTimes, GetPriorityClass."""

    def __init__(self):
        import ctypes
        import ctypes.wintypes as w
        self.ct, self.w = ctypes, w
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.GetCurrentProcess.restype = w.HANDLE
        k.GetCurrentThread.restype = w.HANDLE
        k.QueryProcessCycleTime.argtypes = [w.HANDLE, ctypes.POINTER(ctypes.c_ulonglong)]
        k.QueryThreadCycleTime.argtypes = [w.HANDLE, ctypes.POINTER(ctypes.c_ulonglong)]
        k.GetProcessTimes.argtypes = [w.HANDLE] + [ctypes.POINTER(w.FILETIME)] * 4
        k.GetThreadTimes.argtypes = [w.HANDLE] + [ctypes.POINTER(w.FILETIME)] * 4
        k.GetPriorityClass.argtypes = [w.HANDLE]
        k.GetPriorityClass.restype = w.DWORD
        self.k, self.hp, self.ht = k, k.GetCurrentProcess(), k.GetCurrentThread()

    def cycles(self):
        cp, ct = self.ct.c_ulonglong(0), self.ct.c_ulonglong(0)
        self.k.QueryProcessCycleTime(self.hp, self.ct.byref(cp))
        self.k.QueryThreadCycleTime(self.ht, self.ct.byref(ct))
        return cp.value, ct.value

    def times(self):
        out = []
        for fn, h in ((self.k.GetProcessTimes, self.hp), (self.k.GetThreadTimes, self.ht)):
            ft = [self.w.FILETIME() for _ in range(4)]
            fn(h, *[self.ct.byref(x) for x in ft])
            out.append(sum(((f.dwHighDateTime << 32) | f.dwLowDateTime) / 1e7 for f in ft[2:]))
        return out

    def priority(self):
        return self.k.GetPriorityClass(self.hp)


CALIB_CRIT = """cycles-calib (the lead's order, 2026-12-09): the rate that turns QueryProcessCycleTime's cycles into CPU-s on
this machine, for p_compile.py's cap and record (--cycles-hz); fixed before the data.
 - One thread busy (a Python loop reading time.perf_counter) for --secs of wall time, at the priority class the
   process was started with (normal on aibox, as the lead starts it; below-normal in the desktop's test, by the
   desktop's rule), read by the process itself and logged.
 - Figures, each MEASURED over the loop: the thread's cycles (QueryThreadCycleTime) and the process's
   (QueryProcessCycleTime); wall seconds (perf_counter); GetThreadTimes' and GetProcessTimes' seconds (user +
   kernel). Reported: cycles per wall second, thread and process (the proposed --cycles-hz: it is the rate only if
   the machine was otherwise idle, so that the thread ran the whole loop), and cycles per GetProcessTimes second.
 - K1 the loop ran at least --secs of wall time;
 - K2 the thread's cycles per wall second lie between 0.5e9 and 10e9 (a sanity band, not a figure);
 - C-K1 (control) the same thread asleep for 1 s (time.sleep) counts under 5 % of the busy loop's cycles per wall
   second: the counter counts the thread's own cycles, not wall time."""


def mode_cycles_calib(a):
    logdir = a.logdir or os.path.join(a.repo, "studies", "debris-p", "logs")
    log = i_lib.Log(logdir, "cycles_calib", SCRIPT, [CALIB_CRIT], modules=[])
    me = Me()
    pc = me.priority()
    log.w("priority class 0x%x (%s); --secs %.1f" % (pc, {0x20: "NORMAL", 0x4000: "BELOW_NORMAL"}.get(pc, "other"),
                                                       a.secs))
    cp0, ct0 = me.cycles()
    tp0, tt0 = me.times()
    w0 = time.perf_counter()
    x = 0
    while time.perf_counter() - w0 < a.secs:
        x += 1
    w1 = time.perf_counter()
    cp1, ct1 = me.cycles()
    tp1, tt1 = me.times()
    wall = w1 - w0
    s0 = me.cycles()[1]
    z0 = time.perf_counter()
    time.sleep(1.0)
    z1 = time.perf_counter()
    s1 = me.cycles()[1]
    thz, phz = (ct1 - ct0) / wall, (cp1 - cp0) / wall
    gpt = tp1 - tp0
    log.w("FIG the busy loop (MEASURED): %.3f s of wall time, %d turns; thread %d cycles, process %d cycles; "
          "GetThreadTimes %.3f s, GetProcessTimes %.3f s" % (wall, x, ct1 - ct0, cp1 - cp0, tt1 - tt0, gpt))
    log.w("FIG cycles per wall second: thread %.6g, process %.6g; cycles per GetProcessTimes second %.6g; "
          "GetProcessTimes over wall %.4f" % (thz, phz, (cp1 - cp0) / gpt if gpt > 0 else float("nan"), gpt / wall))
    log.check(wall >= a.secs, "K1 the loop ran %.3f s of wall time, at least --secs %.1f" % (wall, a.secs))
    log.check(0.5e9 <= thz <= 10e9, "K2 the thread's cycles per wall second, %.6g, lie between 0.5e9 and 10e9" % thz)
    sl = (s1 - s0) / (z1 - z0)
    log.check(sl < 0.05 * thz, "C-K1 (control) asleep %.3f s: %.6g cycles per wall second, under 5 %% of the busy "
              "loop's %.6g (%.4f %%)" % (z1 - z0, sl, thz, 100.0 * sl / thz))
    log.w("PROPOSED --cycles-hz %.4g (the thread's cycles per wall second; valid only on an otherwise idle machine)" % thz)
    sys.exit(1 if log.close() else 0)


def _expected_check(ind):
    """in/EXPECTED.sha256 held: (files listed, differing or missing, unlisted)."""
    lst = {}
    for ln in open(os.path.join(ind, "EXPECTED.sha256"), encoding="ascii").read().splitlines():
        h, f = ln.split("  ", 1)
        lst[f] = h
    bad = [f for f, h in lst.items() if not os.path.isfile(os.path.join(ind, f)) or
           i_lib.sha256_file(os.path.join(ind, f)) != h]
    have = []
    for dp, _dn, fn in os.walk(ind):
        for x in fn:
            have.append(os.path.relpath(os.path.join(dp, x), ind).replace("\\", "/"))
    unl = [f for f in have if f not in lst and f != "EXPECTED.sha256"]
    return len(lst), bad, unl


STAGE_CRIT = """stage-aibox (desktop, 2026-12-09): the aibox stage, <root>/in, a new folder; fixed before the data.
 - in/ holds the repository's files that p_z.py launch --formats grav256 and its prep need, at the same relative
   paths: tests/p_z.py, p_compile.py, i_lib.py, o_gen.py (p_z.py imports it), LICENSE, the gravity part's source
   studies/debris-p/systems/part-grav-d20.cftl with its .json (written by p_z.py gen on 2026-12-08: new, held to
   nothing but its generator), and DEBRIS-O's gravity part at degree 8 (studies/debris-o/systems/part-grav-d8.cftl)
   for prep's host check; and check.json: DEBRIS-O's row for part-grav-d8-fp256 (its target, steps and the image's,
   bank's and manifest's SHA-256, compiled on the desktop by the same archive), the gravity part's SHA-256 and the
   archive's. The archive is not staged: the lead copies it beside the run folder.
 - S1 each staged file equals the repository's byte for byte; S2 in/EXPECTED.sha256 lists every file of in/ but itself
   and each line holds; S3 no staged file holds a CR byte."""


def mode_stage_aibox(a):
    import csv
    import json
    import shutil
    root = os.path.abspath(a.root)
    ind = os.path.join(root, "in")
    if os.path.exists(root):
        raise SystemExit("%s exists: a stage goes to a new folder" % root)
    log = i_lib.Log(a.logdir or os.path.join(a.repo, "studies", "debris-p", "logs"), "stage_aibox", SCRIPT,
                    [STAGE_CRIT], keep_dir=None if a.logdir else os.path.join(a.repo, "studies", "debris-p", "scripts"),
                    modules=MODULES)
    os.makedirs(ind)
    for f in STAGE_FILES:
        d = os.path.join(ind, *f.split("/"))
        os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.copyfile(os.path.join(a.repo, *f.split("/")), d)
        same = i_lib.sha256_file(d) == i_lib.sha256_file(os.path.join(a.repo, *f.split("/")))
        log.check(same and b"\r" not in open(d, "rb").read(), "S1/S3 %s staged: SHA-256 %s, the repository's; no CR" % (
            f, i_lib.sha256_file(d)))
    rows = [r for r in csv.DictReader(open(os.path.join(a.repo, "studies", "debris-o", "compiles.tsv"), newline="",
                                           encoding="ascii"), delimiter="\t")
            if r["stem"] == CHECK_STEM and r["result"] == "compiled"]
    r = rows[-1]
    chk = {"check_stem": CHECK_STEM, "check_source": "studies/debris-o/systems/part-grav-d8.cftl",
           "check_source_sha256": r["source_sha256"], "check_format": r["format"], "check_target": r["target"],
           "check_steps": int(r["steps"]), "check_cftp_sha256": r["cftp_sha256"], "check_bank_sha256": r["bank_sha256"],
           "check_manifest_sha256": r["manifest_sha256"], "check_cpu_cycles_s_desktop": r["cpu_cycles_s"],
           "grav_stem": GRAV_STEM, "grav_source": "studies/debris-p/systems/part-grav-d20.cftl",
           "grav_source_sha256": i_lib.sha256_file(os.path.join(ind, "studies", "debris-p", "systems",
                                                                "part-grav-d20.cftl")),
           "archive": "cft-fp256-9e8ff270.tar", "archive_sha256": ARCHIVE_SHA}
    with open(os.path.join(ind, "check.json"), "x", encoding="ascii", newline="\n") as f:
        json.dump(chk, f, indent=1, sort_keys=True)
        f.write("\n")
    log.w("check.json: %s" % json.dumps(chk, sort_keys=True))
    files = sorted(STAGE_FILES + ["check.json"])
    with open(os.path.join(ind, "EXPECTED.sha256"), "x", encoding="ascii", newline="\n") as f:
        for x in files:
            f.write("%s  %s\n" % (i_lib.sha256_file(os.path.join(ind, *x.split("/"))), x))
    n, bad, unl = _expected_check(ind)
    log.check(n == len(files) and not bad and not unl, "S2 in/EXPECTED.sha256: %d files listed, %d differ or are "
              "missing, %d unlisted" % (n, len(bad), len(unl)))
    log.w("staged %d files and EXPECTED.sha256 (SHA-256 %s) in <root>/in" % (
        len(files), i_lib.sha256_file(os.path.join(ind, "EXPECTED.sha256"))))
    sys.exit(1 if log.close() else 0)


PREP_CRIT = """prep (aibox, the lead's run, 2026-12-09): the run folder <root> holds in/ (the aibox stage, copied whole);
fixed before the data.
 - P1 every file of in/EXPECTED.sha256 carries its SHA-256, and in/ holds no file the list leaves out;
 - P2 the archive given (--tar, logged as <tar>) carries cft-fp256 9e8ff270's SHA-256, 7814576d...c1c4bb;
 - P3 it is extracted (Python's tarfile, the 'data' filter) into <root>/scratch/fp256, a new folder, and
   python/cftc/__main__.py is there;
 - READ, not a check: whether this host's Python imports mpmath (cftc builds some routines through it; the gravity
   parts' routines are div and sqrt, DEBRIS-O's rows);
 - P4 the host check: DEBRIS-O's gravity part at degree 8 compiled here by tests/p_compile.py (one process, cap 600
   CPU-s at --cycles-hz, its row in <root>/out/check.tsv, its image in <root>/scratch/check-images) at DEBRIS-O's
   format, target and steps (in/check.json): its image's, bank's and manifest's SHA-256 equal DEBRIS-O's row's, so
   this host's Python and the archive's cftc write the desktop's bytes;
 - C-P4 (control) the same comparison against DEBRIS-O's image SHA-256 with its last hex digit changed must fail."""


def mode_prep(a):
    import importlib.util
    import json
    import tarfile
    root = os.path.abspath(a.root)
    ind = os.path.join(root, "in")
    log = i_lib.Log(os.path.join(root, "logs"), "prep_aibox", SCRIPT, [PREP_CRIT], modules=[])
    n, bad, unl = _expected_check(ind)
    if not log.check(n > 0 and not bad and not unl, "P1 in/EXPECTED.sha256: %d files listed, %d differ or are missing "
                     "(%s), %d unlisted (%s)" % (n, len(bad), bad[:3], len(unl), unl[:3])):
        sys.exit(log.close() or 1)
    chk = json.load(open(os.path.join(ind, "check.json"), "rb"))
    th = i_lib.sha256_file(a.tar)
    if not log.check(th == ARCHIVE_SHA == chk["archive_sha256"], "P2 the archive <tar>: SHA-256 %s" % th):
        sys.exit(log.close() or 1)
    fpd = os.path.join(root, "scratch", "fp256")
    if os.path.exists(fpd):
        raise SystemExit("<root>/scratch/fp256 exists: prep extracts into a new folder")
    os.makedirs(fpd)
    with tarfile.open(a.tar) as t:
        t.extractall(fpd, filter="data")
    log.check(os.path.isfile(os.path.join(fpd, "python", "cftc", "__main__.py")), "P3 extracted into "
              "<root>/scratch/fp256: python/cftc/__main__.py present")
    log.w("READ: this host's Python %s imports mpmath: %s" % (sys.version.split()[0],
                                                             importlib.util.find_spec("mpmath") is not None))
    out = os.path.join(root, "out")
    os.makedirs(out, exist_ok=True)
    img = os.path.join(root, "scratch", "check-images")
    os.makedirs(img, exist_ok=True)
    cmd = [sys.executable, "-I", "-B", os.path.join(ind, "tests", "p_compile.py"), "--fp256", os.path.join(fpd, "python"),
           "--repo", ind, "--src", os.path.join(ind, *chk["check_source"].split("/")), "--fmt", chk["check_format"],
           "--target", chk["check_target"], "--stem", chk["check_stem"], "--img", img, "--cap", "600", "--probe",
           "host check (aibox prep)", "--steps", str(chk["check_steps"]), "--tsv", os.path.join(out, "check.tsv"),
           "--cycles-hz", repr(a.cycles_hz), "--machine", a.machine]
    p = subprocess.run(cmd, capture_output=True, text=True)
    got = {k: i_lib.sha256_file(os.path.join(img, chk["check_stem"] + ext)) if os.path.isfile(
        os.path.join(img, chk["check_stem"] + ext)) else None for k, ext in (("cftp", ".cftp"), ("bank", ".bank"),
                                                                             ("manifest", ".manifest.json"))}
    want = {k: chk["check_%s_sha256" % k] for k in ("cftp", "bank", "manifest")}
    log.w("host check compile: exit %d; %s" % (p.returncode, (p.stdout.strip().splitlines() or ["-"])[-1][:200]
                                                .replace(ind, "<root>/in").replace(root, "<root>")))
    log.check(p.returncode == 0 and got == want, "P4 %s here: image %s, bank %s, manifest %s; DEBRIS-O's %s, %s, %s" % (
        chk["check_stem"], got["cftp"], got["bank"], got["manifest"], want["cftp"], want["bank"], want["manifest"]))
    w2 = dict(want, cftp=want["cftp"][:-1] + ("0" if want["cftp"][-1] != "0" else "1"))
    log.check(got != w2, "C-P4 (control) against DEBRIS-O's image SHA-256 with its last hex digit changed: unequal, "
              "as it must be")
    sys.exit(1 if log.close() else 0)


SEAL_CRIT = """seal (aibox, the lead's run, after the launch has ended): <root>/SEALED.sha256, a new file, lists the SHA-256 of
every file under <root>/logs, <root>/out, <root>/scratch/images, <root>/scratch/check-images (and a rehearsal's
<root>/scratch/work/rehearsal-images), so that the copy
the lead brings to the desktop can be held to the run folder's own bytes. The archive's extraction (scratch/fp256) is
not listed and is not to be copied back."""


def mode_seal(a):
    root = os.path.abspath(a.root)
    sp = os.path.join(root, "SEALED.sha256")
    if os.path.exists(sp):
        raise SystemExit("SEALED.sha256 exists: refused")
    files = []
    for sub in ("logs", "out", os.path.join("scratch", "images"), os.path.join("scratch", "check-images"),
                os.path.join("scratch", "work", "rehearsal-images")):
        for dp, _dn, fn in os.walk(os.path.join(root, sub)):
            for x in fn:
                files.append(os.path.relpath(os.path.join(dp, x), root).replace("\\", "/"))
    with open(sp, "x", encoding="ascii", newline="\n") as f:
        for x in sorted(files):
            f.write("%s  %s\n" % (i_lib.sha256_file(os.path.join(root, *x.split("/"))), x))
    print("seal: %d files listed in <root>/SEALED.sha256, SHA-256 %s" % (len(files), i_lib.sha256_file(sp)))


MERGE_CRIT = """merge-aibox (desktop, the lead's run, 2026-12-09): the gravity part's compile on aibox brought to the record,
from the lead's copy of aibox's run folder (--copy, logged as <copy>); fixed before the data.
 - M1 every file of <copy>/SEALED.sha256 carries its SHA-256 (the copy holds aibox's bytes), and <copy>/in's
   EXPECTED.sha256 holds (the stage arrived unchanged);
 - M2 <copy>/out/compiles.tsv's header is this repository's tests/p_compile.py's; it holds exactly one row; its stem
   is z-grav-d20-fp256-sw4096 ("rehearsal-" before it in a rehearsal); its machine is "aibox"; its cycles_hz is a
   number; its source_sha256 is studies/debris-p/systems/part-grav-d20.cftl's (a rehearsal's: in/check.json's
   check source's); its script_sha256 is this repository's tests/p_compile.py's;
 - M3 the row and every log filed hold no drive path, no user or home folder and no IPv4 address (the forms PATH_RE
   names; aibox is a nickname; no other host's name is known to this check, so the lead's eye stays on it);
 - M4 the row is appended to the record (--tsv, default studies/debris-p/compiles.tsv), whose header must be the
   same 42 columns; the record's earlier bytes are held byte for byte (their SHA-256 before and after);
 - M5 aibox's logs (zlaunch, cycles_calib, prep_aibox) are filed in the logs folder (--logdir, default
   studies/debris-p/logs) under the next free number of each name, byte for byte, never over a file;
 - M6 if the row says compiled, its image's, bank's and manifest's SHA-256 equal the copied files', which are copied
   to the images folder (--img-into, default <scratch>/images), new files only;
 - C-M1 (control) M1's comparison on the row file's bytes with one byte changed must fail.
 The outcome (compiled, refused or not determined) is recorded, not checked."""


def mode_merge_aibox(a):
    import csv
    import io
    import re
    import shutil
    sys.path.insert(0, HERE)
    import p_compile
    cp = os.path.abspath(a.copy)
    tsv = a.tsv or os.path.join(a.repo, "studies", "debris-p", "compiles.tsv")
    logdir = a.logdir or os.path.join(a.repo, "studies", "debris-p", "logs")
    imgd = a.img_into or os.path.join(a.scratch, "images")
    log = i_lib.Log(logdir, "merge_aibox", SCRIPT, [MERGE_CRIT],
                    keep_dir=None if a.logdir else os.path.join(a.repo, "studies", "debris-p", "scripts"),
                    modules=MODULES)
    seal = {}
    for ln in open(os.path.join(cp, "SEALED.sha256"), encoding="ascii").read().splitlines():
        h, f = ln.split("  ", 1)
        seal[f] = h
    bad = [f for f, h in seal.items() if not os.path.isfile(os.path.join(cp, *f.split("/"))) or
           i_lib.sha256_file(os.path.join(cp, *f.split("/"))) != h]
    n, bad2, unl2 = _expected_check(os.path.join(cp, "in"))
    if not log.check(seal and not bad and n > 0 and not bad2 and not unl2,
                     "M1 <copy>/SEALED.sha256: %d files, %d differ or are missing (%s); <copy>/in/EXPECTED.sha256: %d "
                     "files, %d differ, %d unlisted" % (len(seal), len(bad), bad[:3], n, len(bad2), len(unl2))):
        sys.exit(log.close() or 1)
    rb = open(os.path.join(cp, "out", "compiles.tsv"), "rb").read()
    tamp = bytearray(rb)
    tamp[len(tamp) // 2] ^= 0x01
    log.check(hashlib_sha(bytes(tamp)) != seal.get("out/compiles.tsv"), "C-M1 (control) the row file with one byte "
              "changed: its SHA-256 differs from the seal's, as it must")
    rows = list(csv.DictReader(io.StringIO(rb.decode("ascii"), newline=""), delimiter="\t"))
    head = rb.decode("ascii").split("\n", 1)[0].split("\t")
    import json
    chk = json.load(open(os.path.join(cp, "in", "check.json"), "rb"))
    stem = ("rehearsal-" if a.rehearsal else "") + GRAV_STEM
    want_src = chk["check_source_sha256"] if a.rehearsal else i_lib.sha256_file(
        os.path.join(a.repo, "studies", "debris-p", "systems", "part-grav-d20.cftl"))
    r = rows[0] if len(rows) == 1 else {}
    try:
        hz_ok = float(r.get("cycles_hz", "x")) > 0
    except ValueError:
        hz_ok = False
    pc_sha = i_lib.sha256_file(os.path.join(HERE, "p_compile.py"))
    ok2 = (head == p_compile.COLS and len(rows) == 1 and r.get("stem") == stem and r.get("machine") == "aibox" and hz_ok
           and r.get("source_sha256") == want_src and r.get("script_sha256") == pc_sha)
    log.check(ok2, "M2 the row: header %d columns (this p_compile's: %s); %d rows; stem %s; machine %s; cycles_hz %s; "
              "source %s (want %s); script %s (this p_compile's %s); result: %s" % (
                  len(head), head == p_compile.COLS, len(rows), r.get("stem"), r.get("machine"), r.get("cycles_hz"),
                  r.get("source_sha256", "")[:16], want_src[:16], r.get("script_sha256", "")[:16], pc_sha[:16],
                  r.get("result", "")[:200]))
    if not ok2:
        sys.exit(log.close() or 1)
    names = ("zlaunch", "cycles_calib", "prep_aibox")
    logs = sorted(f for f in os.listdir(os.path.join(cp, "logs")) if f.endswith(".log") and f.split(".")[0] in names)
    pat = re.compile(PATH_RE)
    hits = []
    for f in ["out/compiles.tsv"] + ["logs/" + x for x in logs]:
        for k, ln in enumerate(open(os.path.join(cp, *f.split("/")), encoding="ascii", errors="replace")):
            if pat.search(ln):
                hits.append("%s:%d" % (f, k + 1))
    if not log.check(not hits, "M3 no drive path, user or home folder or IPv4 address in the row or the %d logs %s "
                     "(%d lines found: %s)" % (len(logs), logs, len(hits), hits[:5])):
        sys.exit(log.close() or 1)
    if not os.path.exists(tsv) or p_compile.header_of(tsv) != p_compile.COLS:
        log.check(False, "M4 the record %s has this p_compile's 42-column header (--extend-header first)" % (
            "exists and" if os.path.exists(tsv) else "does not exist; it must exist and"))
        sys.exit(log.close() or 1)
    before = open(tsv, "rb").read()
    line = rb.decode("ascii").split("\n", 1)[1]
    if not line.endswith("\n"):
        line += "\n"
    with open(tsv, "ab") as f:
        f.write(line.encode("ascii"))
    after = open(tsv, "rb").read()
    log.check(after[:len(before)] == before and after[len(before):] == line.encode("ascii"),
              "M4 the row appended to the record (%d bytes before, SHA-256 %s; held byte for byte); the record now "
              "SHA-256 %s" % (len(before), hashlib_sha(before), hashlib_sha(after)))
    for x in logs:
        nm = x.split(".")[0]
        k = 1
        while os.path.exists(os.path.join(logdir, "%s.%03d.log" % (nm, k))):
            k += 1
        dst = os.path.join(logdir, "%s.%03d.log" % (nm, k))
        with open(os.path.join(cp, "logs", x), "rb") as fi, open(dst, "xb") as fo:
            fo.write(fi.read())
        log.check(i_lib.sha256_file(dst) == i_lib.sha256_file(os.path.join(cp, "logs", x)),
                  "M5 aibox's %s filed as %s, byte for byte (SHA-256 %s)" % (x, os.path.basename(dst),
                                                                          i_lib.sha256_file(dst)))
    if r["result"] == "compiled":
        src_img = os.path.join(cp, "scratch", *(("work", "rehearsal-images") if a.rehearsal else ("images",)))
        got = {k: i_lib.sha256_file(os.path.join(src_img, r["stem"] + e)) for k, e in
               (("cftp_sha256", ".cftp"), ("bank_sha256", ".bank"), ("manifest_sha256", ".manifest.json"))}
        ok6 = all(got[k] == r[k] for k in got)
        os.makedirs(imgd, exist_ok=True)
        copied = []
        if ok6:
            for f in sorted(os.listdir(src_img)):
                if f.startswith(r["stem"] + "."):
                    with open(os.path.join(src_img, f), "rb") as fi, open(os.path.join(imgd, f), "xb") as fo:
                        fo.write(fi.read())
                    copied.append(f)
        log.check(ok6, "M6 the image's, bank's and manifest's SHA-256 equal the row's (%s); %d files copied to the "
                  "images folder: %s" % (", ".join(v[:16] for v in got.values()), len(copied), copied))
    log.w("merged: %s, %s on aibox, %s CPU-s at %s cycles a CPU-s, %s to %s" % (
        r["stem"], r["result"][:120], r["cpu_cycles_s"], r["cycles_hz"], r["time_start"], r["time_end"]))
    sys.exit(1 if log.close() else 0)


def hashlib_sha(b):
    import hashlib
    return hashlib.sha256(b).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("gen", "launch", "stop", "dummy", "cycles-calib", "stage-aibox", "prep", "seal",
                                     "merge-aibox"))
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
    ap.add_argument("--reason", default="")
    ap.add_argument("--launch-log")
    ap.add_argument("--out")
    ap.add_argument("--max", type=float, default=900.0)
    ap.add_argument("--cycles-hz", type=float, default=2.5e9,
                    help="cycles a CPU-second (QueryProcessCycleTime): 2.5e9 the desktop's, BELIEVED")
    ap.add_argument("--machine", default="desktop")
    ap.add_argument("--rehearsal", action="store_true")
    ap.add_argument("--secs", type=float, default=20.0)
    ap.add_argument("--root")
    ap.add_argument("--tar")
    ap.add_argument("--copy")
    ap.add_argument("--img-into")
    a = ap.parse_args()
    a.repo = os.path.abspath(a.repo)
    for k in ("scratch", "tsv", "logdir", "src_override", "root", "tar", "copy", "img_into", "launch_log", "out"):
        if getattr(a, k):           # absolute (2026-12-09): p_compile.py runs cftc from --repo
            setattr(a, k, os.path.abspath(getattr(a, k)))
    if a.mode == "gen":
        mode_gen(a)
    elif a.mode == "dummy":
        if not a.out:
            raise SystemExit("dummy needs --out")
        mode_dummy(a)
    elif a.mode == "cycles-calib":
        mode_cycles_calib(a)
    elif a.mode == "stage-aibox":
        if not a.root:
            raise SystemExit("stage-aibox needs --root")
        mode_stage_aibox(a)
    elif a.mode == "prep":
        if not (a.root and a.tar):
            raise SystemExit("prep needs --root and --tar")
        mode_prep(a)
    elif a.mode == "seal":
        if not a.root:
            raise SystemExit("seal needs --root")
        mode_seal(a)
    elif a.mode == "merge-aibox":
        if not (a.copy and (a.scratch or a.img_into)):
            raise SystemExit("merge-aibox needs --copy and --scratch (or --img-into)")
        mode_merge_aibox(a)
    elif a.mode == "stop":
        if not (a.scratch and a.py and a.reason):
            raise SystemExit("stop needs --scratch, --py and --reason")
        if len({a.tsv is None, a.logdir is None, a.launch_log is None}) != 1:
            raise SystemExit("a rehearsal of stop names --launch-log, --tsv and --logdir, all three")
        mode_stop(a)
    else:
        if (a.tsv is None) != (a.logdir is None):
            raise SystemExit("--tsv and --logdir go together")
        mode_launch(a)


if __name__ == "__main__":
    main()
