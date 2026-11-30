"""m_gsvc.py - cft-debris DEBRIS-M: the GPU service. It carries the G tracks (the program at binary64 and binary256) on a
GPU through cft-fp256's hip:N, piece by piece, paced to the wall clock. Standard library only: it runs in WSL's
cft-gpu (the RTX 5060 Ti), on nvidia-box (the RX 7600) and, for tests, on the desktop's software executor.

cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-M, 2026-11-24. Its modes, run folder,
pause and stop files, numbered logs, manifest and restart rule follow DEBRIS-H's tests/h_service.py; its clock map is
DEBRIS-H's (tests/h_lib.py, imported); the driver is DEBRIS-J's tests/j_run.c, unchanged; the lock, nvidia-smi and the
process's environment follow DEBRIS-J's tests/j_harness.py. All cft-debris's own, MIT.

usage (from <root>, which holds in/ (tests/m_stage.py's card folder), build/j_run, and the run folder):
  python3 -I -B in/tests/m_gsvc.py init  <root> <run> --set weekend|m2|m1 --track NAME:FMT ... [options]
  python3 -I -B in/tests/m_gsvc.py start <root> <run>
  python3 -I -B in/tests/m_gsvc.py stop  <root> <run>
  python3 -I -B in/tests/m_gsvc.py memprobe <root> --smi amd|nvidia --smi-index N   (prints the card's memory)
In an option's value a '+' stands for a space (--expect-device NVIDIA+GeForce+RTX+5060+Ti), so that no quoting has to
survive wsl.exe or ssh.

THE DESIGN (DEBRIS-M's plan, "The GPU service"):
- A track is one format over one set of pieces. Piece p is one j_run process: the base INIT with each lane's state
  replaced by piece p - 1's end record (the base itself for p = 0), and piece p's one-run runs file (40 one-step
  segments of its hour's block, t at the piece's start), with --keep-every 40, --warmup-lanes 8, --abort-ms 1000. Its
  end record is its one record. The working INIT is one file a track, rewritten each piece, and not kept.
- The clock: step k of the set is due at unix_ref + (T_s + 15 k - t_ref) / speed (DEBRIS-H's clock map; speed 1 in
  the run). Piece p's first step is k = 40 p + 1 and its last k = 40 p + 40. A piece starts when its first step is due
  less `early` (60 s), or at once if that has passed; one piece runs at a time, the track whose next piece is due first.
  A piece is BEHIND if it starts after its first step is due (its lag the difference), and LATE if it ends after its
  last step is due. After a delay the pieces run back to back until the tracks are on time.
- Around each attempt: the lock (flock, polled once a second without blocking for up to `lock_wait`, with the stop and
  pause files read between polls; the lock passes to j_run, so a j_run outliving the service still holds it); the
  card read before and after (nvidia-smi or amd-smi; with amd, a free-memory check first: refused below need +
  margin); j_run with the set's environment; its record, marks, provenance and stdout kept under a new attempt name.
- An attempt FAILS on: a lock not won in `lock_wait`; the memory check; any non-zero exit (5: a refused device; 6:
  the abort); a record that is not one record of every lane with t at the piece's end; a provenance not DONE. A failed
  piece is tried again `retry` s later; a track STOPS at a failed attempt at which at least `fail_min` attempts in a row
  have failed and at least `fail_window` s have passed since the first of them, whichever comes later. The other track
  goes on.
- Every good piece's record is hashed into manifest.tsv with its marks' size and count. Marks are counted and logged;
  the run goes on (phase 2 replays them).
- RESTART: `start` again resumes each track after its latest piece whose record, and every earlier piece's, matches
  the manifest. First it runs that latest piece again from the record before it (a new attempt name: nothing is
  overwritten) and compares the two records and marks files bit for bit; a difference stops the track.
- PAUSE (the file <run>/PAUSE): no piece starts while it exists. STOP: `stop` writes <run>/STOP.<time>; the service
  ends within `stop_grace` s plus a piece (a j_run still running `stop_grace` s after the request is stopped by its
  PID; that piece is not recorded). SIGTERM is a stop.
- status.json every minute and after each piece; the log names every attempt with its times, lag, largest call, lock
  wait, device line, card readings and marks. Nothing is deleted; no log is overwritten.
"""
import argparse
import json
import os
import signal
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h_lib as H  # noqa: E402
import m_lib as L  # noqa: E402

SCRIPT = os.path.abspath(__file__)
WIN = sys.platform == "win32"
STEP = 15
SEG = 40
PIECE_S = STEP * SEG

CRITERIA = """
The service's rules (DEBRIS-M's plan, "The GPU service"; this script's docstring), fixed before any run: one piece a
j_run, its INIT the base with the previous record's state; the clock map DEBRIS-H's; a piece started at its first
step's due time less `early`; BEHIND = started after its first step was due; LATE = ended after its last step was due;
the lock polled once a second up to `lock_wait`; a failed attempt retried after `retry` s; a track stopped at a failed
attempt with >= fail_min in a row and >= fail_window s since the first; every record hashed into the manifest; a
restart reruns the latest piece and compares bit for bit, a difference stopping the track; PAUSE holds the next piece;
STOP ends the service; nothing deleted, no log overwritten.
"""


def now():
    return time.time()


def plus(s):
    return s.replace("+", " ") if isinstance(s, str) else s


def rel(p):
    return p.replace("\\", "/")


def ts_label(t):
    """The host's local time to the millisecond, with its UTC offset (cft-gpu's zone may not be the desktop's)."""
    lt = time.localtime(t)
    return time.strftime("%Y-%m-%d %H:%M:%S", lt) + ".%03d" % int((t % 1) * 1000) + time.strftime("%z", lt)


class Log:
    """A numbered log in <run>/logs (never overwritten), headed by the SHA-256 of this script and of the modules it
    imports, and by the criteria."""

    def __init__(self, logdir, name, criteria):
        os.makedirs(logdir, exist_ok=True)
        self.n, self.path = H.next_numbered(logdir, name, ".log")
        self.f = open(self.path, "x", encoding="utf-8", newline="\n")
        self.w("# %s.%03d.log, written by m_gsvc.py (SHA-256 %s)" % (name, self.n, H.sha256(SCRIPT)))
        for m in ("m_lib.py", "h_lib.py"):
            self.w("# with %s (SHA-256 %s)" % (m, H.sha256(os.path.join(HERE, m))))
        self.w("# started %s (%s UTC); python %s on %s" % (time.strftime("%Y-%m-%d %H:%M:%S %z"),
                                                         time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()),
                                                         sys.version.split()[0], sys.platform))
        self.w("# CRITERIA:")
        for ln in criteria.strip("\n").splitlines():
            self.w("#   " + ln)

    def w(self, s):
        self.f.write(s + "\n")
        self.f.flush()

    def close(self):
        self.f.close()


# ------------------------------------------------------------------ the card's readings

def smi_read(kind, index, amd_args=None, timeout=60):
    """One reading: {'line', 'used_mib', 'total_mib', 'free_mib', 'name', 'rc'}; None values where not read."""
    d = {"line": None, "used_mib": None, "total_mib": None, "free_mib": None, "name": None, "rc": None}
    if kind == "none":
        d["line"] = "none"
        return d
    try:
        if kind == "nvidia":
            q = "index,name,memory.used,memory.total,utilization.gpu,temperature.gpu,clocks.sm,pstate"
            r = subprocess.run(["nvidia-smi", "--query-gpu=" + q, "--format=csv,noheader,nounits", "-i", str(index)],
                               capture_output=True, text=True, timeout=timeout)
            d["rc"] = r.returncode
            d["line"] = r.stdout.strip()
            w = [x.strip() for x in d["line"].split(",")]
            d["name"] = w[1]
            d["used_mib"], d["total_mib"] = float(w[2]), float(w[3])
            d["free_mib"] = d["total_mib"] - d["used_mib"]
        elif kind == "amd":
            argv = ["amd-smi"] + (amd_args or ["metric", "-g", str(index), "-m", "--json"])
            r = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
            d["rc"] = r.returncode
            d["line"] = " ".join(r.stdout.split())[:400]
            d.update(amd_mem_parse(r.stdout))
    except (OSError, subprocess.SubprocessError, ValueError, IndexError) as e:
        d["line"] = "error: %s" % e
    return d


def _mib(v):
    """A value from amd-smi: a number (MB), {'value': x, 'unit': u}, or a string '123 MB'."""
    unit = "MB"
    if isinstance(v, dict):
        unit = str(v.get("unit", "MB"))
        v = v.get("value")
    if isinstance(v, str):
        p = v.split()
        if len(p) == 2:
            unit = p[1]
        v = p[0]
    x = float(v)
    u = unit.strip().upper()
    f = {"B": 1.0 / 1048576, "KB": 1.0 / 1024, "KIB": 1.0 / 1024, "MB": 1.0, "MIB": 1.0, "GB": 1024.0,
         "GIB": 1024.0}.get(u)
    if f is None:
        raise ValueError("unit %r" % unit)
    return x * f


def amd_mem_parse(text):
    """amd-smi's JSON or text: free, used and total VRAM in MiB (free from total - used where not given)."""
    out = {"used_mib": None, "total_mib": None, "free_mib": None}
    found = {}
    try:
        obj = json.loads(text)

        def walk(o):
            if isinstance(o, dict):
                for k, v in o.items():
                    kl = str(k).lower()
                    if kl in ("free_vram", "used_vram", "total_vram") and kl not in found:
                        found[kl] = v
                    else:
                        walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)
        walk(obj)
    except ValueError:
        for ln in text.splitlines():
            p = ln.strip().split(":", 1)
            if len(p) == 2 and p[0].strip().lower() in ("free_vram", "used_vram", "total_vram"):
                found.setdefault(p[0].strip().lower(), p[1].strip())
    for k, o in (("free_vram", "free_mib"), ("used_vram", "used_mib"), ("total_vram", "total_mib")):
        if k in found:
            out[o] = _mib(found[k])
    if out["free_mib"] is None and out["total_mib"] is not None and out["used_mib"] is not None:
        out["free_mib"] = out["total_mib"] - out["used_mib"]
    return out


class Sampler(threading.Thread):
    """The card's memory read every `every` s while a j_run runs: the largest used and smallest free (MiB)."""

    def __init__(self, kind, index, every, amd_args):
        super().__init__(daemon=True)
        self.kind, self.index, self.every, self.amd_args = kind, index, every, amd_args
        self.stop_ev = threading.Event()
        self.max_used = None
        self.min_free = None
        self.n = 0

    def run(self):
        while not self.stop_ev.wait(self.every):
            d = smi_read(self.kind, self.index, self.amd_args, timeout=30)
            self.n += 1
            if d["used_mib"] is not None:
                self.max_used = d["used_mib"] if self.max_used is None else max(self.max_used, d["used_mib"])
            if d["free_mib"] is not None:
                self.min_free = d["free_mib"] if self.min_free is None else min(self.min_free, d["free_mib"])


# ------------------------------------------------------------------ children: a killed service leaves no j_run running

class Children:
    """Linux: each child gets PR_SET_PDEATHSIG (SIGTERM). Windows (tests): every child joins a job object that kills
    its processes when the service's handle closes (the service killed or ended)."""

    def __init__(self):
        self.job = None
        if WIN:
            import ctypes
            from ctypes import wintypes as w
            k = ctypes.WinDLL("kernel32", use_last_error=True)
            k.CreateJobObjectW.restype = w.HANDLE
            k.CreateJobObjectW.argtypes = [ctypes.c_void_p, w.LPCWSTR]
            k.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
            k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
            k.OpenProcess.restype = w.HANDLE
            k.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]

            class BASIC(ctypes.Structure):
                _fields_ = [("a", ctypes.c_longlong), ("b", ctypes.c_longlong), ("LimitFlags", w.DWORD),
                            ("c", ctypes.c_size_t), ("d", ctypes.c_size_t), ("e", w.DWORD), ("f", ctypes.c_size_t),
                            ("g", w.DWORD), ("h", w.DWORD)]

            class IOC(ctypes.Structure):
                _fields_ = [("x", ctypes.c_ulonglong * 6)]

            class EXT(ctypes.Structure):
                _fields_ = [("Basic", BASIC), ("Io", IOC), ("p", ctypes.c_size_t), ("q", ctypes.c_size_t),
                            ("r", ctypes.c_size_t), ("s", ctypes.c_size_t)]
            self.k = k
            self.job = k.CreateJobObjectW(None, None)
            info = EXT()
            info.Basic.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            if not self.job or not k.SetInformationJobObject(self.job, 9, ctypes.byref(info), ctypes.sizeof(info)):
                raise SystemExit("the children's job object could not be made")

    def popen(self, argv, **kw):
        H.assert_safe(argv)
        if not WIN:
            def pre():
                try:
                    import ctypes
                    ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, signal.SIGTERM)  # PR_SET_PDEATHSIG
                except Exception:
                    pass
            kw["preexec_fn"] = pre
        p = subprocess.Popen([str(x) for x in argv], **kw)
        if WIN and self.job:
            h = self.k.OpenProcess(0x0101, False, p.pid)  # PROCESS_SET_QUOTA | PROCESS_TERMINATE
            if h:
                self.k.AssignProcessToJobObject(self.job, h)
        return p


# ------------------------------------------------------------------ init

def resolve_set(plan, which, fmt, a):
    """A track's pieces and base from the stage's plan.json: (image, runs pattern, piece SHA-256s, T_s, base, base
    SHA-256 or None, nscr, esz)."""
    if which == "weekend":
        F = plan["formats"][fmt]
        if not a.base_dir:
            raise SystemExit("--set weekend needs --base-dir (tests/m_stage.py base's folder, copied into the root)")
        info = json.load(open(os.path.join(a.base_dir, "lanes.json"), encoding="ascii"))
        n, bad, unl = L.expected_check(a.base_dir)
        if bad or unl or n == 0:
            raise SystemExit("the base folder does not match its EXPECTED.sha256: %s %s" % (bad, unl))
        if info["T_s"] != plan["T_s"]:
            raise SystemExit("the base's T_s %r is not the stage's %r" % (info["T_s"], plan["T_s"]))
        base = os.path.join(a.base_dir, info["formats"][fmt]["init"])
        return (F["image"], F["runs"], F["piece_sha256"], plan["T_s"], rel(base), info["formats"][fmt]["sha256"],
                F["nscr"], F["esz"], info["lanes"])
    if which == "m2":
        M = plan["m2"]["formats"][fmt]
        F = plan["formats"][fmt]
        return (F["image"], M["runs"], M["piece_sha256"], plan["m2"]["T_s"], "in/" + M["init"], M["init_sha256"],
                F["nscr"], F["esz"], M["lanes"])
    if which == "m1":
        F = plan["formats"][fmt]
        return (F["image"], F["runs"], F["piece_sha256"], plan["T_s"], "in/" + F["base"], F["base_sha256"],
                F["nscr"], F["esz"], plan["lanes"])
    raise SystemExit("unknown set %s" % which)


def cmd_init(a):
    run = rel(a.run)
    cfgp = os.path.join(run, "service.json")
    if os.path.exists(cfgp):
        raise SystemExit("refused: %s exists" % cfgp)
    plan = json.load(open(os.path.join(a.stage, "plan.json"), encoding="ascii"))
    n, bad, unl = L.expected_check(a.stage)
    if bad or unl or n == 0:
        raise SystemExit("the stage does not match its EXPECTED.sha256: %d listed, bad %s, unlisted %s" % (n, bad, unl))
    tracks = []
    for t in a.track:
        name, fmt = t.split(":")
        img, runs, shas, t_s, base, base_sha, nscr, esz, lanes = resolve_set(plan, a.set, fmt, a)
        img = "%s/%s" % (rel(a.stage), img)
        runs = "%s/%s" % (rel(a.stage), runs)
        if base.startswith("in/"):
            base = "%s/%s" % (rel(a.stage), base[3:])
        if L.sha256_file(base) != base_sha:
            raise SystemExit("the base INIT %s does not carry its recorded SHA-256" % base)
        if os.path.getsize(base) != lanes * nscr * esz:
            raise SystemExit("the base INIT is not lanes x n_scratch x esz bytes")
        if a.test_lanes:
            # tests only (a desktop functional test of a set staged for the card): the first N lanes of the base
            cut = L.read(base)[:a.test_lanes * nscr * esz]
            os.makedirs(run, exist_ok=True)
            base = "%s/test-base-%s.init.bin" % (run, name)
            H.write_new(base, cut)
            base_sha, lanes = L.sha256_bytes(cut), a.test_lanes
            print("TEST: track %s cut to its base's first %d lanes (%s)" % (name, lanes, base))
        npieces = len(shas) if a.pieces is None else min(a.pieces, len(shas))
        tracks.append({"name": name, "fmt": fmt, "image": img, "image_sha256": L.sha256_file(img), "runs": runs,
                       "piece_sha256": shas[:npieces], "pieces": npieces, "t_s": t_s, "base": base,
                       "base_sha256": base_sha, "lanes": lanes, "nscr": nscr, "esz": esz,
                       "abort_ms": float(a.test_abort.get(name, a.abort_ms))})
    if len({t["t_s"] for t in tracks}) != 1:
        raise SystemExit("the tracks must share T_s")
    t_s = tracks[0]["t_s"]
    env = dict(x.split("=", 1) for x in a.env)
    cfg = {"set": a.set, "stage": rel(a.stage), "stage_expected_sha256": L.sha256_file(os.path.join(a.stage, "EXPECTED.sha256")),
           "t_s": t_s, "tracks": tracks, "jrun": rel(a.jrun), "artifact": a.artifact if a.artifact != "none" else None,
           "expect_device": plus(a.expect_device), "env": env, "lock": None if a.lock == "none" else a.lock,
           "smi": a.smi, "smi_index": a.smi_index, "amd_smi_args": a.amd_smi_args.split(",") if a.amd_smi_args else None,
           "mem_need_mib": a.mem_need_mib, "mem_margin_mib": a.mem_margin_mib, "smi_sample_s": a.smi_sample,
           "depth": 512, "keep_every": SEG, "warmup_lanes": a.warmup, "early_s": a.early, "retry_s": a.retry,
           "fail_min": a.fail_min, "fail_window_s": a.fail_window, "lock_wait_s": a.lock_wait,
           "stop_grace_s": a.stop_grace, "clock": a.clock, "speed": a.speed, "leaps": rel(a.leaps),
           "test_lanes": a.test_lanes or None, "created": now(), "created_by": "m_gsvc.py sha256 %s" % H.sha256(SCRIPT)}
    if cfg["artifact"] and not cfg["expect_device"]:
        raise SystemExit("a GPU artifact needs --expect-device")
    if a.smi == "amd" and (a.mem_need_mib is None or a.mem_margin_mib is None):
        raise SystemExit("--smi amd needs --mem-need-mib and --mem-margin-mib")
    os.makedirs(run, exist_ok=True)
    if a.clock == "real":
        if a.speed != 1.0:
            raise SystemExit("the real clock runs at speed 1")
        H.load_leaps(a.leaps)
        u, tr = H.clock_map(float(t_s))
        cm = {"unix_ref": u, "t_ref": tr, "speed": 1.0, "rule": "real: the UTC of T_s (tai-utc.dat and eq. 2.6), "
              "DEBRIS-H's h_lib.clock_map", "tdb_minus_utc_at_ts": H.tdb_minus_utc(float(t_s)), "made": now()}
    elif a.clock.startswith("launch:"):
        sh = float(a.clock.split(":")[1])
        cm = {"unix_ref": now() + sh, "t_ref": float(t_s), "speed": a.speed,
              "rule": "launch%+g s: T_s due %g s after init, at speed %g (a test)" % (sh, sh, a.speed), "made": now()}
    else:
        raise SystemExit("--clock real | launch:+S")
    H.write_new(os.path.join(run, "clock_map.json"), json.dumps(cm, indent=1).encode("ascii"))
    H.write_new(cfgp, json.dumps(cfg, indent=1).encode("ascii"))
    end = cm["unix_ref"] + (t_s + PIECE_S * max(t["pieces"] for t in tracks) - cm["t_ref"]) / cm["speed"]
    print("init %s: set %s, T_s %s, tracks %s; clock %s: T_s due %s, the last piece's last step due %s" % (
        run, a.set, t_s, ", ".join("%s %s %d lanes %d pieces" % (t["name"], t["fmt"], t["lanes"], t["pieces"])
                                   for t in tracks), cm["rule"], ts_label(cm["unix_ref"] + (t_s - cm["t_ref"]) / cm["speed"]),
        ts_label(end)))
    print("clock_map unix_ref %r t_ref %r" % (cm["unix_ref"], cm["t_ref"]))
    return 0


# ------------------------------------------------------------------ the service

class Track:
    def __init__(self, d):
        self.d = d
        self.name, self.fmt = d["name"], d["fmt"]
        self.state = "new"
        self.next = 0
        self.fails = []          # times of the failed attempts in a row
        self.retry_at = 0.0
        self.why = None
        self.done_pieces = {}    # piece -> manifest row
        self.behind = 0
        self.late = 0
        self.marks = 0
        self.attempts = 0
        self.last = None


class Service:
    def __init__(self, run):
        self.run = run
        self.cfg = json.load(open(os.path.join(run, "service.json"), encoding="ascii"))
        self.cm = json.load(open(os.path.join(run, "clock_map.json"), encoding="ascii"))
        self.t_start = now()
        self.term = False
        self.tracks = [Track(t) for t in self.cfg["tracks"]]
        self.kids = Children()
        self.device_ref = None
        self.pause_on = None
        self.last_status = 0.0
        self.stop_seen = None
        # stop files present when the service starts belong to earlier stops: only a new name stops this start
        self.stops_before = {f for f in os.listdir(run) if f == "STOP" or f.startswith("STOP.")}

    # -------------------------------------------------- clocks
    def due(self, k):
        c = self.cm
        return c["unix_ref"] + (self.cfg["t_s"] + STEP * k - c["t_ref"]) / c["speed"]

    def first_due(self, p):
        return self.due(SEG * p + 1)

    def last_due(self, p):
        return self.due(SEG * p + SEG)

    def start_at(self, p):
        return self.first_due(p) - self.cfg["early_s"]

    # -------------------------------------------------- files
    def w(self, s):
        self.log.w("%s %s" % (ts_label(now()), s))

    def lock_run(self):
        p = os.path.join(self.run, "service.lock")
        self.lockf = open(p, "a+b")
        try:
            if WIN:
                import msvcrt
                self.lockf.seek(0)
                msvcrt.locking(self.lockf.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.lockf.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise SystemExit("refused: another service holds %s" % p)

    def stop_requested(self):
        if self.term:
            return True
        for f in os.listdir(self.run):
            if (f == "STOP" or f.startswith("STOP.")) and f not in self.stops_before:
                if self.stop_seen is None:
                    self.stop_seen = now()
                    self.w("STOP file %s seen" % f)
                return True
        return False

    def paused(self):
        on = os.path.exists(os.path.join(self.run, "PAUSE"))
        if on != self.pause_on:
            if self.pause_on is not None or on:
                self.w("PAUSEFILE PAUSE %s" % ("present: no piece starts" if on else "absent"))
            self.pause_on = on
        return on

    def manifest_path(self):
        return os.path.join(self.run, "manifest.tsv")

    def load_manifest(self):
        p = self.manifest_path()
        rows = []
        if not os.path.exists(p):
            H.append_line(p, "# seen_unix\ttrack\tpiece\tattempt\trecord\tsha256\tbytes\tmarks\tmarks_sha256\tmarks_bytes"
                             "\tmarked\tlaunch_unix\tend_unix\tkind")
            return rows
        for ln in open(p, encoding="ascii"):
            if ln.startswith("#") or not ln.strip():
                continue
            q = ln.rstrip("\n").split("\t")
            rows.append({"track": q[1], "piece": int(q[2]), "attempt": int(q[3]), "record": q[4], "sha": q[5],
                         "bytes": int(q[6]), "marks": q[7], "marks_sha": q[8], "marks_bytes": int(q[9]),
                         "marked": int(q[10]), "kind": q[13]})
        return rows

    # -------------------------------------------------- the stage and the base
    def verify_inputs(self):
        st = self.cfg["stage"]
        n, bad, unl = L.expected_check(st)
        self.w("STAGE %s: %d files listed, %d differ or are missing%s; %d unlisted%s; EXPECTED.sha256 %s (init's %s)" % (
            st, n, len(bad), (" " + ", ".join(bad[:5])) if bad else "", len(unl), (" " + ", ".join(unl[:5])) if unl else "",
            L.sha256_file(os.path.join(st, "EXPECTED.sha256")), self.cfg["stage_expected_sha256"]))
        ok = n > 0 and not bad and not unl and L.sha256_file(os.path.join(st, "EXPECTED.sha256")) == self.cfg[
            "stage_expected_sha256"]
        for t in self.tracks:
            d = t.d
            okb = L.sha256_file(d["base"]) == d["base_sha256"]
            oki = L.sha256_file(d["image"]) == d["image_sha256"]
            self.w("TRACK %s %s: base %s %s, image %s %s, %d pieces, %d lanes" % (
                t.name, t.fmt, d["base"], "matches" if okb else "DOES NOT MATCH", d["image"],
                "matches" if oki else "DOES NOT MATCH", d["pieces"], d["lanes"]))
            ok &= okb and oki
        return ok

    def runs_path(self, t, p):
        return t.d["runs"] % p

    # -------------------------------------------------- the lock on the card
    def card_lock(self, label):
        """(fd or None, waited s, why-not or None): flock polled once a second without blocking."""
        lk = self.cfg["lock"]
        if not lk:
            return None, 0.0, None
        import fcntl
        if not os.path.isfile(lk):
            return None, 0.0, "the lock file %s does not exist (this service never creates it)" % lk
        fd = os.open(lk, os.O_RDONLY)
        t0 = now()
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return fd, now() - t0, None
            except OSError:
                pass
            if now() - t0 > self.cfg["lock_wait_s"]:
                os.close(fd)
                return None, now() - t0, "the lock was not won in %g s" % self.cfg["lock_wait_s"]
            if self.stop_requested():
                os.close(fd)
                return None, now() - t0, "stop requested while waiting for the lock"
            self.paused()
            time.sleep(1.0)

    def card_unlock(self, fd):
        if fd is None:
            return
        import fcntl
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)

    # -------------------------------------------------- one attempt
    def attempt_prefix(self, t, p):
        d = os.path.join(self.run, "out", t.name)
        os.makedirs(d, exist_ok=True)
        k = 1
        while any(os.path.exists(os.path.join(d, "p%04d.a%02d%s" % (p, k, x))) for x in
                  (".stdout.txt", ".seg.bin", ".prov.txt", ".open.txt", ".marks.bin")):
            k += 1
        return os.path.join(d, "p%04d.a%02d" % (p, k)), k

    def build_init(self, t, p):
        """The piece's INIT: the base for p = 0, else the base with piece p - 1's record's state (its file held to the
        manifest's SHA-256 first). Returns (path, sha256) or raises."""
        base = L.read(t.d["base"])
        if L.sha256_bytes(base) != t.d["base_sha256"]:
            raise RuntimeError("the base INIT no longer matches its SHA-256")
        if p == 0:
            data = base
        else:
            m = t.done_pieces[p - 1]
            rec = L.read(m["record"])
            if L.sha256_bytes(rec) != m["sha"]:
                raise RuntimeError("piece %d's record no longer matches the manifest" % (p - 1))
            data = L.chain_init(base, rec, t.d["lanes"], t.d["nscr"], t.d["esz"])
        wd = os.path.join(self.run, "work")
        os.makedirs(wd, exist_ok=True)
        ip = os.path.join(wd, "%s.init.bin" % t.name)
        tmp = ip + ".tmp"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, ip)       # the working INIT, one file a track, rewritten each piece (the plan)
        return ip, L.sha256_bytes(data)

    def run_piece(self, t, p, kind):
        """One attempt at piece p of track t. kind: 'run' or 'rerun' (a restart's check). Returns a result dict."""
        c = self.cfg
        t.attempts += 1
        res = {"ok": False, "why": None, "piece": p, "kind": kind}
        t_req = now()
        rp = self.runs_path(t, p)
        if L.sha256_file(rp) != t.d["piece_sha256"][p]:
            res["why"] = "the runs file %s does not carry its staged SHA-256" % rp
            return self.finish(t, res, None)
        try:
            ip, ish = self.build_init(t, p)
        except (RuntimeError, OSError, ValueError) as e:
            res["why"] = "the INIT: %s" % e
            return self.finish(t, res, None)
        fd, waited, why = self.card_lock("%s p%d" % (t.name, p))
        res["lock_wait_s"] = waited
        if why:
            res["why"] = why
            res["interrupted"] = why.startswith("stop")
            return self.finish(t, res, None)
        try:
            b = smi_read(c["smi"], c["smi_index"], c["amd_smi_args"])
            res["smi_before"] = b
            if c["smi"] == "amd":
                need = c["mem_need_mib"] + c["mem_margin_mib"]
                if b["free_mib"] is None or b["free_mib"] < need:
                    res["why"] = "the card's free memory %s MiB is below the need %g + margin %g MiB" % (
                        b["free_mib"], c["mem_need_mib"], c["mem_margin_mib"])
                    return self.finish(t, res, None)
            pre, att = self.attempt_prefix(t, p)
            res["attempt"] = att
            res["prefix"] = pre
            argv = [c["jrun"], "run", "--image", t.d["image"], "--runs", rp, "--init", ip, "--lanes", t.d["lanes"],
                    "--depth", c["depth"], "--out", pre, "--seg-steps", 1, "--keep-every", c["keep_every"],
                    "--warmup-lanes", c["warmup_lanes"], "--abort-ms", "%g" % t.d["abort_ms"]]
            if c["artifact"]:
                argv += ["--artifact", c["artifact"], "--expect-device", c["expect_device"]]
            env = dict(os.environ)
            env.update(c["env"])
            samp = None
            if c["smi"] != "none" and c["smi_sample_s"]:
                samp = Sampler(c["smi"], c["smi_index"], c["smi_sample_s"], c["amd_smi_args"])
            with open(pre + ".stdout.txt", "xb") as fo, open(pre + ".stderr.txt", "xb") as fe:
                kw = {"stdout": fo, "stderr": fe, "env": env}
                if fd is not None:
                    kw["pass_fds"] = (fd,)          # the lock passes to j_run
                res["launch"] = now()
                try:
                    proc = self.kids.popen(argv, **kw)
                except OSError as e:
                    res["why"] = "j_run could not start: %s" % e
                    return self.finish(t, res, pre)     # the lock is released by the finally below
                res["pid"] = proc.pid
                if samp:
                    samp.start()
                killed = None
                while proc.poll() is None:
                    time.sleep(0.2)
                    if self.stop_requested() and now() - self.stop_seen > c["stop_grace_s"]:
                        killed = "stop requested %.0f s before; j_run (pid %d) stopped by its PID" % (
                            now() - self.stop_seen, proc.pid)
                        proc.kill()
                        proc.wait()
                        break
                res["end"] = now()
                res["rc"] = proc.returncode
                if samp:
                    samp.stop_ev.set()
                    samp.join(60)
                    res["mem_max_used_mib"], res["mem_min_free_mib"], res["mem_samples"] = samp.max_used, samp.min_free, samp.n
            res["smi_after"] = smi_read(c["smi"], c["smi_index"], c["amd_smi_args"])
        finally:
            self.card_unlock(fd)
        res["init_sha256"] = ish
        if killed:
            res["why"] = killed
            res["interrupted"] = True
            return self.finish(t, res, pre)
        return self.judge(t, res, pre)

    def judge(self, t, res, pre):
        """The attempt's outputs against the rules: exit 0, one record of every lane with t at the piece's end, the
        provenance DONE; then the device line, the calls, the marks."""
        p = res["piece"]
        lines = L.read(pre + ".stdout.txt").decode("utf-8", "replace").splitlines()
        rep = {}
        dev = None
        for ln in lines:
            if ln.startswith("REPORT "):
                k, _, v = ln[7:].partition(" ")
                rep[k] = v
            elif ln.startswith("device "):
                dev = ln[7:]
        res["device"] = dev
        res["call_max_ms"] = int(rep.get("call_max_ns", "0")) / 1e6 if rep.get("call_max_ns") else None
        res["warmup_ms"] = int(rep.get("warmup_ns", "-1")) / 1e6 if rep.get("warmup_ns") else None
        res["timed_calls"] = rep.get("timed_calls")
        if res["rc"] != 0:
            errs = L.read(pre + ".stderr.txt").decode("utf-8", "replace").strip().splitlines()
            res["why"] = "j_run exit %s%s" % (res["rc"], (": " + errs[-1][:200]) if errs else "")
            return self.finish(t, res, pre)
        try:
            rec = L.read(pre + ".seg.bin")
            rr = L.records(rec, t.d["lanes"], t.d["esz"])
            prov = L.read(pre + ".prov.txt").decode("utf-8", "replace")
            mk = L.read(pre + ".marks.bin")
            nm = L.marks_count(mk, t.d["nscr"], t.d["esz"])
        except (OSError, ValueError) as e:
            res["why"] = "the outputs: %s" % e
            return self.finish(t, res, pre)
        want_t = L.to_bytes(L.enc_int(int(self.cfg["t_s"]) + PIECE_S * (p + 1), t.fmt), t.fmt)
        tset = L.record_t(rec, t.d["lanes"], t.d["esz"], t.fmt)
        if len(rr) != 1 or rr[0][:2] != (0, SEG) or tset != {want_t} or "status DONE" not in prov or \
                rep.get("segments") != str(SEG):
            res["why"] = "the record: %d records, header %s, t at the piece's end in every lane: %s, provenance DONE: %s, " \
                         "segments %s" % (len(rr), rr[0][:2] if rr else None, tset == {want_t}, "status DONE" in prov,
                                          rep.get("segments"))
            return self.finish(t, res, pre)
        res["ok"] = True
        res["record"], res["sha"], res["bytes"] = pre + ".seg.bin", L.sha256_bytes(rec), len(rec)
        res["marks"], res["marks_sha"], res["marks_bytes"], res["marked"] = pre + ".marks.bin", L.sha256_bytes(mk), len(mk), nm
        return self.finish(t, res, pre)

    def finish(self, t, res, pre):
        """Log the attempt; on success record it in the manifest (or, for a rerun, compare); on failure apply the
        retry and stop rules."""
        p = res["piece"]
        fd_, ld_ = self.first_due(p), self.last_due(p)
        launch, end = res.get("launch"), res.get("end")
        behind = launch is not None and launch > fd_
        late = end is not None and end > ld_
        dev = res.get("device")
        if res["ok"] and dev is not None:
            if self.device_ref is None:
                self.device_ref = dev
                self.w("DEVICE reference line (the first good attempt's): %s" % dev)
            devtxt = "same as the reference" if dev == self.device_ref else "DIFFERS from the reference: %s" % dev
        else:
            devtxt = dev if dev else "-"
        sb, sa = res.get("smi_before") or {}, res.get("smi_after") or {}
        self.w("PIECE %s p%04d a%s %s: %s; launch %s end %s; first step due %s, last due %s; %s%s; wall %s s; call max %s ms;"
               " warm-up %s ms; lock wait %.1f s; marks %s; device %s; card before [%s] after [%s]%s%s" % (
                   t.name, p, "%02d" % res["attempt"] if res.get("attempt") else "--", res["kind"],
                   "OK" if res["ok"] else "FAILED (%s)" % res["why"],
                   ts_label(launch) if launch else "-", ts_label(end) if end else "-", ts_label(fd_), ts_label(ld_),
                   "BEHIND lag %.1f s" % (launch - fd_) if behind else "on time",
                   "; LATE by %.1f s" % (end - ld_) if late else "",
                   "%.1f" % (end - launch) if launch and end else "-",
                   "%.1f" % res["call_max_ms"] if res.get("call_max_ms") is not None else "-",
                   "%.1f" % res["warmup_ms"] if res.get("warmup_ms") is not None else "-", res.get("lock_wait_s", 0.0),
                   res.get("marked", "-"), devtxt, sb.get("line", "-"), sa.get("line", "-"),
                   "; memory max used %s MiB, min free %s MiB over %s samples" % (
                       res.get("mem_max_used_mib"), res.get("mem_min_free_mib"), res.get("mem_samples"))
                   if res.get("mem_samples") else "",
                   "; record %s" % res["sha"] if res["ok"] else ""))
        if res.get("interrupted"):
            return res
        if res["ok"]:
            t.fails = []
            if res["kind"] == "rerun":
                m = t.done_pieces[p]
                same_rec = L.read(m["record"]) == L.read(res["record"])
                same_mk = L.read(m["marks"]) == L.read(res["marks"])
                self.w("REWRITE %s p%04d: the rerun's record and marks against the manifest's (%s, %s): record %s, marks %s" % (
                    t.name, p, m["record"], m["sha"], "EQUAL" if same_rec else "DIFFERENT",
                    "EQUAL" if same_mk else "DIFFERENT"))
                H.append_line(os.path.join(self.run, "rewrites.tsv"), "%.3f\t%s\t%d\t%s\t%s\t%s\t%s" % (
                    now(), t.name, p, m["record"], res["record"], "equal" if same_rec else "different",
                    "equal" if same_mk else "different"))
                if not (same_rec and same_mk):
                    self.stop_track(t, "a restart's rerun of piece %d differs from its record" % p)
                    return res
                t.next = p + 1
                t.state = "running" if t.next < t.d["pieces"] else "done"
                return res
            H.append_line(self.manifest_path(), "%.3f\t%s\t%d\t%d\t%s\t%s\t%d\t%s\t%s\t%d\t%d\t%.3f\t%.3f\t%s" % (
                now(), t.name, p, res["attempt"], rel(res["record"]), res["sha"], res["bytes"], rel(res["marks"]),
                res["marks_sha"], res["marks_bytes"], res["marked"], launch, end, res["kind"]))
            t.done_pieces[p] = {"record": rel(res["record"]), "sha": res["sha"], "marks": rel(res["marks"]),
                                "marks_sha": res["marks_sha"], "marked": res["marked"]}
            t.next = p + 1
            t.behind += behind
            t.late += late
            t.marks += res["marked"]
            if res["marked"]:
                self.w("MARKS %s p%04d: %d marked lane-segments (kept in %s; phase 2 replays them)" % (
                    t.name, p, res["marked"], rel(res["marks"])))
            t.last = {"piece": p, "launch": launch, "end": end, "lag_s": (launch - fd_) if behind else 0.0,
                      "late_s": (end - ld_) if late else 0.0, "call_max_ms": res.get("call_max_ms")}
            if t.next >= t.d["pieces"]:
                t.state = "done"
                self.w("TRACK %s done: %d pieces" % (t.name, t.d["pieces"]))
            return res
        t.fails.append(now())
        t.retry_at = now() + self.cfg["retry_s"]
        span = t.fails[-1] - t.fails[0]
        if len(t.fails) >= self.cfg["fail_min"] and span >= self.cfg["fail_window_s"]:
            self.stop_track(t, "%d attempts in a row failed over %.0f s (the rule: at least %d and at least %g s)" % (
                len(t.fails), span, self.cfg["fail_min"], self.cfg["fail_window_s"]))
        else:
            self.w("RETRY %s p%04d: failed attempt %d in a row (%.0f s since the first); next try at %s" % (
                t.name, p, len(t.fails), span, ts_label(t.retry_at)))
        return res

    def stop_track(self, t, why):
        t.state = "stopped"
        t.why = why
        self.w("STOP TRACK %s: %s" % (t.name, why))

    # -------------------------------------------------- status
    def status(self):
        st = {"time": now(), "pid": os.getpid(), "started": self.t_start, "pause": bool(self.pause_on),
              "stop_seen": self.stop_seen, "tracks": {}}
        for t in self.tracks:
            st["tracks"][t.name] = {"state": t.state, "why": t.why, "next_piece": t.next, "pieces": t.d["pieces"],
                                    "last": t.last, "behind": t.behind, "late": t.late, "marks": t.marks,
                                    "fails_in_a_row": len(t.fails), "attempts": t.attempts,
                                    "next_due_unix": self.first_due(t.next) if t.next < t.d["pieces"] else None}
        p = os.path.join(self.run, "status.json")
        tmp = p + ".%d.tmp" % os.getpid()
        with open(tmp, "w", encoding="ascii", newline="\n") as f:
            json.dump(st, f, indent=1)
        os.replace(tmp, p)
        self.last_status = now()

    # -------------------------------------------------- the restart point
    def resume_points(self):
        rows = self.load_manifest()
        for t in self.tracks:
            mine = {}
            for r in rows:
                if r["track"] == t.name and r["kind"] == "run":
                    mine.setdefault(r["piece"], r)        # the first good record of a piece is the record
            k = -1
            while k + 1 in mine:
                r = mine[k + 1]
                if L.sha256_file(r["record"]) != r["sha"] or L.sha256_file(r["marks"]) != r["marks_sha"]:
                    self.w("REFUSED %s p%04d: %s does not match its manifest hash; the chain is resumed before it" % (
                        t.name, k + 1, r["record"]))
                    break
                k += 1
            for q in range(k + 1):
                r = mine[q]
                t.done_pieces[q] = {"record": r["record"], "sha": r["sha"], "marks": r["marks"],
                                    "marks_sha": r["marks_sha"], "marked": r["marked"]}
            t.next = k + 1
            self.w("RESUME %s: %d pieces recorded and matching the manifest; next piece %d of %d" % (
                t.name, k + 1, t.next, t.d["pieces"]))

    # -------------------------------------------------- the loop
    def on_term(self, *_):
        self.term = True

    def main(self):
        self.lock_run()
        self.log = Log(os.path.join(self.run, "logs"), "gsvc", CRITERIA)
        H.append_line(os.path.join(self.run, "logs", "starts.tsv"), "%.3f\t%d\t%s\tlog %03d" % (
            self.t_start, os.getpid(), " ".join(sys.argv[1:]), self.log.n))
        if not WIN:
            signal.signal(signal.SIGTERM, self.on_term)
        c = self.cfg
        self.w("# run %s; service.json sha256 %s; pid %d; clock %s: unix_ref %r t_ref %r speed %g" % (
            self.run, H.sha256(os.path.join(self.run, "service.json")), os.getpid(), self.cm["rule"],
            self.cm["unix_ref"], self.cm["t_ref"], self.cm["speed"]))
        self.w("# j_run %s sha256 %s; artifact %s; expect-device %s; env %s; lock %s; smi %s index %s" % (
            c["jrun"], L.sha256_file(c["jrun"] + (".exe" if WIN and not c["jrun"].endswith(".exe") else "")),
            c["artifact"], c["expect_device"], " ".join("%s=%s" % kv for kv in sorted(c["env"].items())), c["lock"],
            c["smi"], c["smi_index"]))
        if not self.verify_inputs():
            self.w("REFUSED: the stage, a base INIT or an image does not match its recorded SHA-256")
            self.status()
            self.log.close()
            return 1
        self.resume_points()
        for t in self.tracks:
            t.state = "running" if t.next < t.d["pieces"] else "done"
        # the restart's check: each track's latest recorded piece again, compared bit for bit (finish() sets the
        # track running or done after an equal rerun, and stops it after a different one)
        for t in self.tracks:
            if t.next >= 1:
                k = t.next - 1
                self.w("RERUN %s p%04d: a restart's check of the latest recorded piece" % (t.name, k))
                t.state = "rerun"
                while t.state == "rerun" and not self.stop_requested():
                    r = self.run_piece(t, k, "rerun")
                    if r.get("interrupted") or r["ok"]:
                        break
                    while t.state == "rerun" and now() < t.retry_at and not self.stop_requested():
                        time.sleep(1.0)
        self.status()
        while True:
            if self.stop_requested():
                self.w("STOP requested: the service ends")
                break
            if now() - self.last_status >= 60.0:
                self.status()
            live = [t for t in self.tracks if t.state == "running"]
            if not live:
                self.w("END: tracks %s" % {t.name: t.state for t in self.tracks})
                break
            if self.paused():
                time.sleep(1.0)
                continue
            tnow = now()
            ready = [(self.first_due(t.next), i, t) for i, t in enumerate(live)
                     if tnow >= max(self.start_at(t.next), t.retry_at)]
            if ready:
                ready.sort(key=lambda x: (x[0], x[1]))
                t = ready[0][2]
                self.run_piece(t, t.next, "run")
                self.status()
                continue
            nxt = min(max(self.start_at(t.next), t.retry_at) for t in live)
            time.sleep(max(0.05, min(1.0, nxt - now())))
        self.status()
        for t in self.tracks:
            self.w("SUMMARY %s %s: state %s%s; pieces recorded %d of %d; behind %d, late %d; marks %d; attempts %d" % (
                t.name, t.fmt, t.state, (" (%s)" % t.why) if t.why else "", len(t.done_pieces), t.d["pieces"], t.behind,
                t.late, t.marks, t.attempts))
        self.log.close()
        return 0


def cmd_stop(a):
    p = os.path.join(a.run, "STOP.%d" % int(now()))
    H.write_new(p, ("stop requested at %.3f\n" % now()).encode("ascii"))
    print("wrote %s" % p)
    return 0


def cmd_memprobe(a):
    d = smi_read(a.smi, a.smi_index, a.amd_smi_args.split(",") if a.amd_smi_args else None)
    print("memprobe %s index %s: rc %s; free %s MiB, used %s MiB, total %s MiB; raw: %s" % (
        a.smi, a.smi_index, d["rc"], d["free_mib"], d["used_mib"], d["total_mib"], d["line"]))
    return 0 if d["free_mib"] is not None else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["init", "start", "stop", "memprobe"])
    ap.add_argument("root")
    ap.add_argument("run", nargs="?")
    ap.add_argument("--stage", default="in")
    ap.add_argument("--set", choices=["weekend", "m2", "m1"])
    ap.add_argument("--track", action="append", default=[], help="NAME:FMT, e.g. G64:fp64")
    ap.add_argument("--base-dir", help="set weekend: the base folder (tests/m_stage.py base's), relative to the root")
    ap.add_argument("--pieces", type=int, default=None, help="tests: only the first N pieces of the set")
    ap.add_argument("--jrun", default="build/j_run")
    ap.add_argument("--artifact", default="none")
    ap.add_argument("--expect-device", default=None)
    ap.add_argument("--env", action="append", default=[], help="KEY=VALUE for j_run's environment")
    ap.add_argument("--lock", default="none")
    ap.add_argument("--smi", default="none", choices=["none", "nvidia", "amd"])
    ap.add_argument("--smi-index", type=int, default=0)
    ap.add_argument("--amd-smi-args", default=None, help="amd-smi's arguments, comma-separated (default metric,-g,N,-m,--json)")
    ap.add_argument("--mem-need-mib", type=float, default=None)
    ap.add_argument("--mem-margin-mib", type=float, default=None)
    ap.add_argument("--smi-sample", type=float, default=0.0, help="s between memory readings during a piece (0: none)")
    ap.add_argument("--abort-ms", type=float, default=1000.0)
    ap.add_argument("--warmup", type=int, default=8)
    ap.add_argument("--early", type=float, default=60.0)
    ap.add_argument("--retry", type=float, default=60.0)
    ap.add_argument("--fail-min", type=int, default=6)
    ap.add_argument("--fail-window", type=float, default=3600.0)
    ap.add_argument("--lock-wait", type=float, default=480.0)
    ap.add_argument("--stop-grace", type=float, default=30.0)
    ap.add_argument("--clock", default="real", help="real | launch:+S (tests)")
    ap.add_argument("--speed", type=float, default=1.0, help="tests: model seconds a wall second")
    ap.add_argument("--leaps", default="in/tai-utc.dat")
    ap.add_argument("--test-abort", action="append", default=[], help="tests (M1(d)): TRACK=MS, that track's --abort-ms")
    ap.add_argument("--test-lanes", type=int, default=0, help="tests: each track on its base's first N lanes only")
    a = ap.parse_args()
    H.assert_safe([sys.executable] + sys.argv)
    os.chdir(a.root)
    if a.cmd == "memprobe":
        return cmd_memprobe(a)
    if not a.run:
        raise SystemExit("a run folder is needed")
    a.run = rel(a.run)
    a.test_abort = dict((x.split("=")[0], float(x.split("=")[1])) for x in a.test_abort)
    a.expect_device = plus(a.expect_device)
    if a.cmd == "init":
        if not a.track or not a.set:
            raise SystemExit("init needs --set and --track NAME:FMT")
        return cmd_init(a)
    if a.cmd == "stop":
        return cmd_stop(a)
    return Service(a.run).main()


if __name__ == "__main__":
    sys.exit(main())
