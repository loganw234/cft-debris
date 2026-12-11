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


STOP_CRIT = """stop: Z's compiles still running at the time agreed (the lead's order of 2026-12-08, about 19:45: at 03:30 by
`date`, as agreed with cft-fp256 through the Overseer desk), each stopped at once by its PID; fixed before any stop.
 - The compiles are the ones the latest studies/debris-p/logs/zlaunch.NNN.log started and has not logged as ended.
 - Before a process is touched, its PID is held to that start: it is alive (exit code STILL_ACTIVE), its image is
   the Python named by --py, and its creation time is within 10 s of the start the log gives. A PID failing any of
   these is not touched, and is logged FAIL; one that has ended by itself (its image and creation time held, its
   end not yet in the launch log) is logged as such and not touched.
 - Each held process: its CPU by cycles is read (QueryProcessCycleTime / 2.5e9), then it is stopped by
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
        return c.value / 2.5e9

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
               "%.1f" % c1, "--pid", str(pid), "--started", st, "--ended", ts, "--wall", "%.0f" % wall]
        if rehearsal:
            cmd += ["--tsv", a.tsv]
        p = subprocess.run(cmd, capture_output=True, text=True)
        log.check(p.returncode == 0, "%s: row written to compiles.tsv by p_compile.py --record-stopped: exit %d, %s" % (
            stem, p.returncode, (p.stdout + p.stderr).strip()[-300:]))
    sys.exit(1 if log.close() else 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("gen", "launch", "stop", "dummy"))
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
    a = ap.parse_args()
    a.repo = os.path.abspath(a.repo)
    if a.mode == "gen":
        mode_gen(a)
    elif a.mode == "dummy":
        if not a.out:
            raise SystemExit("dummy needs --out")
        mode_dummy(a)
    elif a.mode == "stop":
        if not (a.scratch and a.py and a.reason):
            raise SystemExit("stop needs --scratch, --py and --reason")
        if len({a.tsv is None, a.logdir is None, a.launch_log is None}) != 1:
            raise SystemExit("a rehearsal of stop names --launch-log, --tsv and --logdir, all three")
        mode_stop(a)
    else:
        if (a.tsv is None) != (a.logdir is None):
            raise SystemExit("a rehearsal names both --tsv and --logdir")
        mode_launch(a)


if __name__ == "__main__":
    main()
