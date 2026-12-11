"""p_compile.py - cft-debris DEBRIS-P: one cftc compile, in this process, under a CPU cap, recorded in
studies/debris-p/compiles.tsv whatever its outcome (Z's compiles, its gravity part's, and P0's image check).

cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-P, 2026-12-08, as a copy of
tests/o_compile.py (DEBRIS-O's, 2026-12-07, cft-debris's own, MIT), which stays unchanged. DEBRIS-P's changes:
  - the record is studies/debris-p/compiles.tsv, and each version of this script that writes a row is kept in
    studies/debris-p/scripts/;
  - the archive's label in the row's command is --archive (9e8ff270 for Z; the card's pin for P0);
  - two columns at the row's end: the process's pid and its priority class, read by the process itself
    (GetPriorityClass) as it starts. The launcher (tests/p_z.py launch) sets the class through subprocess's
    creationflags and reads it again from outside;
  - time_start and time_end are the wall clock to the second, local, with the zone (as o_compile.py's were);
  - (2026-12-09, for the gravity part's compile on aibox, the lead's order) --cycles-hz, the rate that turns
    QueryProcessCycleTime's cycles into CPU-s (default 2.5e9, the desktop's, BELIEVED; another machine's from
    tests/p_z.py cycles-calib), and --machine (default "desktop"): both logged in the start line and recorded in two
    columns at the row's end, cycles_hz and machine. A row written before these columns existed (every row of
    2026-12-08) carries neither: its rate was 2.5e9 and its machine the desktop. --extend-header adds the two
    columns' names to an existing record's header line and changes no row (the rest of the file is held byte for
    byte); a record whose header is neither the old nor the new one is refused.
o_compile.py's header follows, as it was.

Its row follows
tests/i_harness.py's compile_sys (DEBRIS-I's, cft-debris's own, MIT); the CPU accounting is tests/i_lib.py's way
(QueryProcessCycleTime / 2.5e9 cycles a second, BELIEVED, with GetProcessTimes beside it), taken here of this one
process, so that a compile is one process on the desktop.

A compile has three outcomes (the plan's READY, "New in this round"):
  compiled         cftc wrote its files; the row carries the manifest's counts;
  refused <name>   cftc refused, by its own name (exit 3);
  not determined   the cap of CPU-s (by cycles) was reached first: a watchdog thread writes the row and ends the
                   process (os._exit 9). Never reported as refused.
cftc runs in this process through its own command line (cftc.__main__.main, from the archive's python/ folder), so the
compile is exactly `python -I -B <archive>/python/cftc SOURCE --steps S --target T --format F --out DIR --stem STEM`.

usage:
  python -I -B p_compile.py --fp256 <archive>/python --repo <repo> --src FILE --fmt F --target T --stem STEM
                            --img DIR --cap CPU_S --probe LABEL [--steps 40] [--archive LABEL] [--tsv FILE]
                            [--cycles-hz 2.5e9] [--machine desktop]
  python -I -B p_compile.py --extend-header --tsv FILE   (the two new columns' names added to an old header)
  python -I -B p_compile.py --record-stopped ... --reason TEXT --cpu CPU_S --pid PID --started TIME
                            [--ended TIME --wall S]
                            (a row for a compile stopped from outside: not determined, with the reason; tests/p_z.py
                            stop writes it with the stop's own time)
"""
import argparse
import contextlib
import hashlib
import io
import json
import os
import sys
import threading
import time

SCRIPT = os.path.abspath(__file__)
COLS = ["time_start", "time_end", "probe", "stem", "format", "target", "steps", "source", "source_sha256", "result",
        "cftp_sha256", "bank_sha256", "manifest_sha256", "instructions", "per_step", "alu", "loads", "stores",
        "routine_calls", "routine_words", "bank_slots", "bank_params", "bank_consts", "bank_words", "scratch_slots",
        "scratch_state", "scratch_lane", "spill_slots", "scratch_declared", "depth", "features", "order", "wall_s",
        "cpu_cycles_s", "cpu_times_s", "cap_cpu_s", "command", "script_sha256", "pid", "priority_class",
        "cycles_hz", "machine"]
OLD_COLS = COLS[:-2]       # the header of every record written before 2026-12-09
PRIORITY = {0x20: "NORMAL", 0x40: "IDLE", 0x80: "HIGH", 0x100: "REALTIME", 0x4000: "BELOW_NORMAL",
            0x8000: "ABOVE_NORMAL"}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


class SelfCpu:
    """This process's CPU: cycles (QueryProcessCycleTime) / hz (2.5e9 on the desktop, BELIEVED), and GetProcessTimes'
    user + kernel."""

    def __init__(self, hz=2.5e9):
        self.hz = float(hz)
        import ctypes
        import ctypes.wintypes as w
        self.ct = ctypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.GetCurrentProcess.restype = w.HANDLE
        k.QueryProcessCycleTime.argtypes = [w.HANDLE, ctypes.POINTER(ctypes.c_ulonglong)]
        k.GetProcessTimes.argtypes = [w.HANDLE] + [ctypes.POINTER(w.FILETIME)] * 4
        k.GetPriorityClass.argtypes = [w.HANDLE]
        k.GetPriorityClass.restype = w.DWORD
        self.k, self.w, self.h = k, w, k.GetCurrentProcess()

    def cycles_s(self):
        c = self.ct.c_ulonglong(0)
        self.k.QueryProcessCycleTime(self.h, self.ct.byref(c))
        return c.value / self.hz

    def times_s(self):
        ft = [self.w.FILETIME() for _ in range(4)]
        self.k.GetProcessTimes(self.h, *[self.ct.byref(x) for x in ft])

        def v(f):
            return ((f.dwHighDateTime << 32) | f.dwLowDateTime) / 1e7
        return v(ft[2]) + v(ft[3])

    def priority(self):
        c = self.k.GetPriorityClass(self.h)
        return "%s (0x%x)" % (PRIORITY.get(c, "?"), c)


def header_of(tsv):
    with open(tsv, "rb") as f:
        return f.readline().decode("ascii").rstrip("\n").split("\t")


def extend_header(tsv):
    """The two new columns' names added to an old record's header line; every other byte is held."""
    data = open(tsv, "rb").read()
    head, sep, body = data.partition(b"\n")
    if head.decode("ascii").split("\t") == COLS:
        return "the header already names %d columns: unchanged" % len(COLS)
    if head.decode("ascii").split("\t") != OLD_COLS:
        raise SystemExit("%s: its header is neither the old (%d columns) nor the new one: refused" % (tsv, len(OLD_COLS)))
    h0 = hashlib.sha256(body).hexdigest()
    tmp = tsv + ".extend-header.tmp"
    with open(tmp, "xb") as f:
        f.write(("\t".join(COLS)).encode("ascii") + sep + body)
    d2 = open(tmp, "rb").read()
    h1 = hashlib.sha256(d2.partition(b"\n")[2]).hexdigest()
    if h1 != h0 or d2.partition(b"\n")[0].decode("ascii").split("\t") != COLS:
        os.remove(tmp)
        raise SystemExit("the rewritten record's rows differ: nothing changed")
    os.replace(tmp, tsv)
    return "header extended from %d to %d columns (cycles_hz, machine); the rows after it, %d bytes, SHA-256 %s before " \
           "and after" % (len(OLD_COLS), len(COLS), len(body), h0)


def write_row(tsv, row):
    new = not os.path.exists(tsv)
    if not new and header_of(tsv) != COLS:
        raise SystemExit("%s: its header is not this script's %d columns (an old record: --extend-header first): "
                         "no row written" % (tsv, len(COLS)))
    line = "\t".join(str(row.get(c, "")).replace("\t", " ").replace("\n", " | ") for c in COLS) + "\n"
    with open(tsv, "a", encoding="ascii", newline="\n") as f:
        if new:
            f.write("\t".join(COLS) + "\n")
        f.write(line)
        f.flush()


def manifest_row(man, img, stem):
    kinds = {}
    for b in man["bank"]:
        kinds[b["kind"]] = kinds.get(b["kind"], 0) + 1
    lay = man["scratch"]["layout"]
    rt = man.get("routines", {})
    return {"result": "compiled",
            "cftp_sha256": sha256_file(os.path.join(img, stem + ".cftp")),
            "bank_sha256": sha256_file(os.path.join(img, stem + ".bank")),
            "manifest_sha256": sha256_file(os.path.join(img, stem + ".manifest.json")),
            "instructions": man["uses"]["instructions"], "per_step": man["per_step"]["instructions"],
            "alu": man["per_step"]["alu"], "loads": man["per_step"]["loads"], "stores": man["per_step"]["stores"],
            "routine_calls": json.dumps(rt.get("calls", {}), sort_keys=True).replace(" ", ""),
            "routine_words": rt.get("words", 0),
            "bank_slots": man["uses"]["bank_slots"], "bank_params": kinds.get("param", 0),
            "bank_consts": kinds.get("const", 0) + kinds.get("flip", 0), "bank_words": kinds.get("word", 0),
            "scratch_slots": man["uses"]["scratch_slots"],
            "scratch_state": sum(1 for e in lay if e["kind"] == "state"),
            "scratch_lane": sum(1 for e in lay if e["kind"] != "state"),
            "spill_slots": man["scratch"]["spill_slots"], "scratch_declared": man["uses"]["scratch_declared"],
            "depth": man["target"]["scratch_depth"], "features": ",".join(man["uses"]["features"]),
            "order": man["lowering"]["order"]}


def main():
    if "--extend-header" in sys.argv:
        ex = argparse.ArgumentParser()
        ex.add_argument("--extend-header", action="store_true")
        ex.add_argument("--tsv", required=True)
        print(extend_header(ex.parse_args().tsv))
        return 0
    ap = argparse.ArgumentParser()
    ap.add_argument("--fp256", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--src", required=True)
    ap.add_argument("--fmt", required=True)
    ap.add_argument("--target", required=True)
    ap.add_argument("--stem", required=True)
    ap.add_argument("--img", required=True)
    ap.add_argument("--cap", type=float, required=True)
    ap.add_argument("--probe", required=True)
    ap.add_argument("--steps", type=int, default=40)
    ap.add_argument("--archive", default="9e8ff270")
    ap.add_argument("--tsv")
    ap.add_argument("--record-stopped", action="store_true")
    ap.add_argument("--reason", default="")
    ap.add_argument("--cpu", default="")
    ap.add_argument("--pid", default="")
    ap.add_argument("--started", default="")
    ap.add_argument("--ended", default="", help="--record-stopped: the stop's time (default: now)")
    ap.add_argument("--wall", default="", help="--record-stopped: the wall seconds from start to stop")
    ap.add_argument("--cycles-hz", type=float, default=2.5e9,
                    help="cycles a CPU-second (QueryProcessCycleTime); 2.5e9 the desktop's, BELIEVED")
    ap.add_argument("--machine", default="desktop")
    a = ap.parse_args()
    for k in ("fp256", "repo", "src", "img", "tsv"):     # absolute before cftc's chdir (2026-12-09: a relative --tsv
        if getattr(a, k):                                # or --img from a run folder would land inside --repo)
            setattr(a, k, os.path.abspath(getattr(a, k)))
    tsv = a.tsv or os.path.join(a.repo, "studies", "debris-p", "compiles.tsv")
    if not a.tsv:      # keep this version of the script, as i_lib.Log keeps a log's writer
        kd = os.path.join(a.repo, "studies", "debris-p", "scripts")
        os.makedirs(kd, exist_ok=True)
        kept = os.path.join(kd, "p_compile.%s.py" % sha256_file(SCRIPT)[:12])
        if not os.path.exists(kept):
            import shutil
            shutil.copyfile(SCRIPT, kept)
            os.chmod(kept, 0o444)
    rel = os.path.relpath(a.src, a.repo).replace("\\", "/")
    src_sha = sha256_file(a.src)
    row = {"time_start": a.started or time.strftime("%Y-%m-%d %H:%M:%S %z"), "probe": a.probe, "stem": a.stem,
           "format": a.fmt, "target": a.target, "steps": a.steps, "source": rel, "source_sha256": src_sha,
           "cap_cpu_s": "%.0f" % a.cap,
           "command": "python -I -B <archive %s>/python/cftc %s --steps %d --target %s --format %s --out <dir> "
                      "--stem %s" % (a.archive, rel, a.steps, a.target, a.fmt, a.stem),
           "script_sha256": sha256_file(SCRIPT), "cycles_hz": "%.6g" % a.cycles_hz, "machine": a.machine}
    if a.record_stopped:
        row.update({"time_end": a.ended or time.strftime("%Y-%m-%d %H:%M:%S %z"), "pid": a.pid,
                    "result": "not determined: stopped from outside (%s)" % a.reason, "cpu_cycles_s": a.cpu,
                    "wall_s": a.wall})
        write_row(tsv, row)
        print("recorded: %s" % row["result"])
        return 0
    cpu = SelfCpu(a.cycles_hz)
    row["pid"] = os.getpid()
    row["priority_class"] = cpu.priority()
    print("compile %s (%s): source %s sha256 %s, %s at %s, cap %.0f CPU-s by cycles at %.6g cycles a CPU-s; machine %s; "
          "pid %d, priority %s; started %s" % (a.stem, a.probe, rel, src_sha, a.fmt, a.target, a.cap, a.cycles_hz,
                                              a.machine, os.getpid(), row["priority_class"], row["time_start"]),
          flush=True)
    t0 = time.time()
    done = threading.Event()

    def watchdog():
        while not done.wait(1.0):
            c = cpu.cycles_s()
            if c >= a.cap:
                row.update({"time_end": time.strftime("%Y-%m-%d %H:%M:%S %z"),
                            "result": "not determined at its cap of %.0f CPU-s (by cycles)" % a.cap,
                            "wall_s": "%.1f" % (time.time() - t0), "cpu_cycles_s": "%.1f" % c,
                            "cpu_times_s": "%.1f" % cpu.times_s()})
                write_row(tsv, row)
                sys.__stdout__.write("NOT DETERMINED: %s at %.1f CPU-s by cycles, %.1f s wall; ended %s\n" % (
                    a.stem, c, time.time() - t0, row["time_end"]))
                sys.__stdout__.flush()
                os._exit(9)
    th = threading.Thread(target=watchdog, daemon=True)
    th.start()
    sys.path.insert(0, a.fp256)
    import importlib
    cmain = importlib.import_module("cftc.__main__")
    err = io.StringIO()
    out = io.StringIO()
    os.chdir(a.repo)    # the source by its path in the repository, so that cftc's sentences name no home path
    with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
        try:
            rc = cmain.main([rel, "--steps", str(a.steps), "--target", a.target, "--format", a.fmt, "--out", a.img,
                             "--stem", a.stem])
        except SystemExit as e:
            rc = e.code
    done.set()
    c = cpu.cycles_s()
    row.update({"time_end": time.strftime("%Y-%m-%d %H:%M:%S %z"), "wall_s": "%.1f" % (time.time() - t0),
                "cpu_cycles_s": "%.1f" % c, "cpu_times_s": "%.1f" % cpu.times_s()})
    e = err.getvalue().strip()
    if rc == 0:
        man = json.load(open(os.path.join(a.img, a.stem + ".manifest.json"), "rb"))
        if man["source"]["sha256"] != src_sha:
            raise SystemExit("the manifest names another source")
        row.update(manifest_row(man, a.img, a.stem))
    elif rc == 3 and "refused " in e:
        name = e.split("refused ", 1)[1].split(":", 1)[0]
        row["result"] = "refused %s: %s" % (name, e[:600])
    else:
        row["result"] = "exit %s (neither compiled nor refused): %s" % (rc, e[:600])
    write_row(tsv, row)
    print("%s: %s; image %s; bank %s; %s instructions, bank %s (%s params + %s consts + %s words), scratch %s "
          "(%s state + %s lane + %s spills), depth %s; %.1f CPU-s by cycles, %s s wall; ended %s" % (
              a.stem, row["result"][:300], row.get("cftp_sha256", "-"), row.get("bank_sha256", "-"),
              row.get("instructions", "-"), row.get("bank_slots", "-"), row.get("bank_params", "-"),
              row.get("bank_consts", "-"), row.get("bank_words", "-"), row.get("scratch_slots", "-"),
              row.get("scratch_state", "-"), row.get("scratch_lane", "-"), row.get("spill_slots", "-"),
              row.get("depth", "-"), c, row["wall_s"], row["time_end"]), flush=True)
    return 0 if rc == 0 else 3


if __name__ == "__main__":
    sys.exit(main())
