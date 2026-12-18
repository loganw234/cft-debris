"""q_svc.py - cft-debris DEBRIS-Q: the v1.0 service. It carries Z (M1's full force model as one cft program, DEBRIS-P)
as two card tracks, Q64 (binary64) and Q256 (binary256), over one fixed population, piece by piece, paced to the wall
clock, with checkpoints, a status file, and start, stop, pause, resume and status commands. Standard library only: it
runs in WSL's cft-gpu (the RTX 5060 Ti, the lead's runs) and, for tests, on the desktop's software executor.

cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-Q, 2026-12-14, as a COPY of DEBRIS-M's
tests/m_gsvc.py (cft-debris's own, MIT), which stays unchanged; its clock map is DEBRIS-H's (tests/h_lib.py) and its
files DEBRIS-M's (tests/m_lib.py), both imported unchanged. What differs from m_gsvc.py (DEBRIS-Q's plan, "The design"
sections 1 to 4):
  - the driver is DEBRIS-N's n_run (tests/n_run.c), case H: --chunk <the track's kmax>, the chunk setting
    (CFT_HIP_PROG_CHUNK) in the track's own environment, --depth 4096, --abort-ms 5000, Z's s = 1 images;
  - a piece's runs file is made at the piece from its hour's runs file (staged, held to its SHA-256): the hour's bank
    and shared values, 40 one-step segments, t at the piece's start (m_lib.piece_runs); its SHA-256 and the INIT's are
    written into the manifest, so a replay can rebuild both;
  - the clock: real (DEBRIS-H's map of T_s, speed 1), launch:+S (T_s due S s after init; speed 1, or another speed only
    with --test), or unpaced (every piece due at once: Q2's rate);
  - section 3's fixes: PAUSE is read before a restart's rerun; each stop file is unique (STOP.<pid>.<ns>); a stop file
    written while no service ran is reported at the next start (not acted on); every stop file a running service sees
    is logged, two in one second included; a lock held by another session pauses the track (no failure is counted)
    and, past an hour, says so in the status file as an alert; a restart also holds every recorded piece's record and
    marks to the manifest's SHA-256, and a mismatch stops that track, as a different rerun does;
  - section 4: SIGTERM and SIGINT set a flag (the handler does nothing else) that the loops read at least once a second;
    the running piece finishes, or is stopped by its PID 120 s after the stop (it is then run again at the next start),
    and the service writes its status and exits 0. (verifier-M's defect: stop_requested() returned True before
    stop_seen was set; here the stop's time is set where the stop is first seen, whatever its kind.)
  - the status file adds each track's lag, the lock's state and alerts, and folds in the Windows companion's status
    (tests/q_win.py: the fetches, checks, replays and events) when service.json names its file.

usage (from <root>, which holds in/ (tests/q_stage.py's stage), build/n_run and the run folder):
  python3 -I -B in/tests/q_svc.py init   <root> <run> --track Q64:fp64:1008 --track Q256:fp256:584 [options]
  python3 -I -B in/tests/q_svc.py start  <root> <run>
  python3 -I -B in/tests/q_svc.py stop   <root> <run>          (writes <run>/STOP.<pid>.<ns>)
  python3 -I -B in/tests/q_svc.py pause  <root> <run>          (writes <run>/PAUSE)
  python3 -I -B in/tests/q_svc.py resume <root> <run>          (renames <run>/PAUSE to PAUSE.resumed.<ns>)
  python3 -I -B in/tests/q_svc.py status <root> <run>          (status.json in a few lines)
  python3 -I -B in/tests/q_svc.py rate   <root> <run>          (Q2's rate from the manifest; no pass condition)
In an option's value a '+' stands for a space (--expect-device NVIDIA+GeForce+RTX+5060+Ti), so that no quoting has to
survive wsl.exe.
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
import h_lib as H  # noqa: E402  (DEBRIS-H's, unchanged)
import m_lib as L  # noqa: E402  (DEBRIS-M's, unchanged)

SCRIPT = os.path.abspath(__file__)
WIN = sys.platform == "win32"
STEP = 15
SEG = 40
PIECE_S = STEP * SEG
PIECES_AN_HOUR = 6
DEPTH = 4096

CRITERIA = """
The service's rules (DEBRIS-Q's plan, "The design" sections 1 to 4; this script's docstring), fixed before any run:
one piece one n_run (Z's s = 1 image, --seg-steps 1 --keep-every 40 --warmup-lanes 8 --chunk kmax --abort-ms), its
INIT the base with the previous record's state, its runs file its hour's with t at the piece's start; the clock map
DEBRIS-H's (real), launch:+S, or unpaced; a piece started at its first step's due time less `early` (60 s); BEHIND =
started after its first step was due (its lag the difference); LATE = ended after its last step was due; behind, the
pieces run back to back, the track whose next piece is due first; the card's lock polled once a second up to
`lock_wait`, a lock not won counted as no failure (the track waits; past `lock_alert` s an alert); a failed attempt
retried after `retry` s; a track stopped at a failed attempt with >= fail_min in a row and >= fail_window s since the
first; every record hashed into the manifest with its INIT's and runs file's SHA-256; a restart reads PAUSE first,
holds every recorded piece to the manifest and reruns each track's latest piece, comparing record and marks bit for
bit, a difference stopping that track; a stop (STOP.* file, SIGTERM or SIGINT) ends the service after the running
piece, or after stopping it by its PID `stop_grace` s (120) after the stop; exit 0; nothing deleted, no log
overwritten.
"""


def now():
    return time.time()


def plus(s):
    return s.replace("+", " ") if isinstance(s, str) else s


def rel(p):
    return p.replace("\\", "/")


def ts_label(t):
    """The host's local time to the millisecond, with its UTC offset."""
    lt = time.localtime(t)
    return time.strftime("%Y-%m-%d %H:%M:%S", lt) + ".%03d" % int((t % 1) * 1000) + time.strftime("%z", lt)


def write_json_atomic(path, obj):
    tmp = path + ".%d.tmp" % os.getpid()
    with open(tmp, "w", encoding="ascii", newline="\n") as f:
        json.dump(obj, f, indent=1)
    os.replace(tmp, path)


class Log:
    """A numbered log in <run>/logs (never overwritten), headed by the SHA-256 of this script and of the modules it
    imports, and by the criteria (m_gsvc.py's Log)."""

    def __init__(self, logdir, name, criteria):
        os.makedirs(logdir, exist_ok=True)
        self.n, self.path = H.next_numbered(logdir, name, ".log")
        self.f = open(self.path, "x", encoding="utf-8", newline="\n")
        self.w("# %s.%03d.log, written by q_svc.py (SHA-256 %s)" % (name, self.n, H.sha256(SCRIPT)))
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


# ------------------------------------------------------------------ the card's readings (m_gsvc.py's, nvidia only)

def smi_read(kind, index, timeout=60):
    d = {"line": None, "used_mib": None, "total_mib": None, "free_mib": None, "name": None, "rc": None}
    if kind == "none":
        d["line"] = "none"
        return d
    try:
        q = "index,name,memory.used,memory.total,utilization.gpu,temperature.gpu,clocks.sm,pstate"
        r = subprocess.run(["nvidia-smi", "--query-gpu=" + q, "--format=csv,noheader,nounits", "-i", str(index)],
                           capture_output=True, text=True, timeout=timeout)
        d["rc"] = r.returncode
        d["line"] = r.stdout.strip()
        w = [x.strip() for x in d["line"].split(",")]
        d["name"] = w[1]
        d["used_mib"], d["total_mib"] = float(w[2]), float(w[3])
        d["free_mib"] = d["total_mib"] - d["used_mib"]
    except (OSError, subprocess.SubprocessError, ValueError, IndexError) as e:
        d["line"] = "error: %s" % e
    return d


# ------------------------------------------------------------------ children (m_gsvc.py's): a killed service leaves no n_run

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


# ------------------------------------------------------------------ the lock files (flock on Linux; msvcrt in tests)

def try_lock(f):
    """A non-blocking exclusive lock on an open file: True if won."""
    try:
        if WIN:
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


def unlock(f):
    try:
        if WIN:
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_UN)
    except OSError:
        pass


# ------------------------------------------------------------------ init

def cmd_init(a):
    run = rel(a.run)
    cfgp = os.path.join(run, "service.json")
    if os.path.exists(cfgp):
        raise SystemExit("refused: %s exists" % cfgp)
    st = rel(a.stage)
    plan = json.load(open(os.path.join(st, "plan.json"), encoding="ascii"))
    n, bad, unl = L.expected_check(st)
    if bad or unl or n == 0:
        raise SystemExit("the stage does not match its EXPECTED.sha256: %d listed, bad %s, unlisted %s" % (n, bad, unl))
    if plan.get("round") != "DEBRIS-Q" or plan.get("program") != "Z":
        raise SystemExit("the stage is not a DEBRIS-Q stage of Z (plan.json round %r program %r)" % (
            plan.get("round"), plan.get("program")))
    if a.speed != 1.0 and not a.test:
        raise SystemExit("a speed other than 1 is a test's: --test is required")
    if a.test_lanes and not a.test:
        raise SystemExit("--test-lanes is a test's: --test is required")
    t_s = plan["T_s"]
    tracks = []
    for tdesc in a.track:
        name, fmt, chunk = tdesc.split(":")
        F = plan["formats"][fmt]
        img, base = "%s/%s" % (st, F["image"]), "%s/%s" % (st, F["base"])
        esz, nscr, lanes = L.ESZ[fmt], plan["nscr"], plan["objects"]
        if L.sha256_file(base) != F["base_sha256"] or L.sha256_file(img) != F["image_sha256"]:
            raise SystemExit("track %s: the base or the image does not carry the stage's SHA-256" % name)
        base_sha = F["base_sha256"]
        if os.path.getsize(base) != lanes * nscr * esz:
            raise SystemExit("the base INIT is not objects x n_scratch x esz bytes")
        if a.test_lanes:
            cut = L.read(base)[:a.test_lanes * nscr * esz]
            os.makedirs(run, exist_ok=True)
            base = "%s/test-base-%s.init.bin" % (run, name)
            H.write_new(base, cut)
            base_sha, lanes = L.sha256_bytes(cut), a.test_lanes
            print("TEST: track %s cut to its base's first %d lanes (%s)" % (name, lanes, base))
        hours = [{"path": "%s/%s" % (st, h["path"]), "sha256": h["sha256"]} for h in F["runs"]]
        npieces = PIECES_AN_HOUR * len(hours)
        if a.pieces is not None:
            if a.pieces > npieces:
                raise SystemExit("--pieces %d: the stage holds %d hours, %d pieces" % (a.pieces, len(hours), npieces))
            npieces = a.pieces
        env = {}
        if a.chunk_env:
            env[a.chunk_env] = str(int(chunk))
        tracks.append({"name": name, "fmt": fmt, "image": img, "image_sha256": F["image_sha256"], "base": base,
                       "base_sha256": base_sha, "lanes": lanes, "nscr": nscr, "esz": esz, "chunk": int(chunk),
                       "hours": hours, "pieces": npieces, "env": env,
                       "abort_ms": float(a.test_abort.get(name, a.abort_ms))})
    if len({t["name"] for t in tracks}) != len(tracks):
        raise SystemExit("track names must differ")
    env = dict(x.split("=", 1) for x in a.env)
    cfg = {"round": "DEBRIS-Q", "stage": st, "stage_expected_sha256": L.sha256_file(os.path.join(st, "EXPECTED.sha256")),
           "plan_sha256": L.sha256_file(os.path.join(st, "plan.json")), "t_s": t_s, "tracks": tracks,
           "nrun": rel(a.nrun), "artifact": a.artifact if a.artifact != "none" else None,
           "expect_device": plus(a.expect_device), "env": env, "lock": None if a.lock == "none" else rel(a.lock),
           "smi": a.smi, "smi_index": a.smi_index, "depth": DEPTH, "keep_every": SEG, "warmup_lanes": a.warmup,
           "early_s": a.early, "retry_s": a.retry, "fail_min": a.fail_min, "fail_window_s": a.fail_window,
           "lock_wait_s": a.lock_wait, "lock_alert_s": a.lock_alert, "stop_grace_s": a.stop_grace, "clock": a.clock,
           "speed": a.speed, "leaps": rel(a.leaps) if a.leaps else None, "companion_status": a.companion_status,
           "test": bool(a.test), "test_lanes": a.test_lanes or None, "test_sigterm": a.test_sigterm,
           "created": now(), "created_by": "q_svc.py sha256 %s" % H.sha256(SCRIPT)}
    if cfg["artifact"] and not cfg["expect_device"]:
        raise SystemExit("a GPU artifact needs --expect-device")
    os.makedirs(run, exist_ok=True)
    if a.clock == "real":
        if a.speed != 1.0:
            raise SystemExit("the real clock runs at speed 1")
        if not a.leaps:
            raise SystemExit("the real clock needs --leaps (tai-utc.dat)")
        H.load_leaps(a.leaps)
        u, tr = H.clock_map(float(t_s))
        cm = {"unix_ref": u, "t_ref": tr, "speed": 1.0, "rule": "real: the UTC of T_s (tai-utc.dat and eq. 2.6), "
              "DEBRIS-H's h_lib.clock_map", "tdb_minus_utc_at_ts": H.tdb_minus_utc(float(t_s)), "made": now()}
    elif a.clock.startswith("launch:"):
        sh = float(a.clock.split(":")[1])
        cm = {"unix_ref": now() + sh, "t_ref": float(t_s), "speed": a.speed,
              "rule": "launch%+g s: T_s due %g s after init, at speed %g%s" % (sh, sh, a.speed,
                                                                         " (a test)" if a.speed != 1.0 else ""),
              "made": now()}
    elif a.clock == "unpaced":
        cm = {"unix_ref": None, "t_ref": float(t_s), "speed": None,
              "rule": "unpaced: every piece due at once, the pieces back to back (Q2's rate)", "made": now()}
    else:
        raise SystemExit("--clock real | launch:+S | unpaced")
    H.write_new(os.path.join(run, "clock_map.json"), json.dumps(cm, indent=1).encode("ascii"))
    H.write_new(cfgp, json.dumps(cfg, indent=1).encode("ascii"))
    print("init %s: stage %s (T_s %s, %d objects), tracks %s; clock %s" % (
        run, st, t_s, plan["objects"], ", ".join("%s %s chunk %d %d lanes %d pieces" % (
            t["name"], t["fmt"], t["chunk"], t["lanes"], t["pieces"]) for t in tracks), cm["rule"]))
    if cm["unix_ref"] is not None:
        sp = cm["speed"]
        end = cm["unix_ref"] + (t_s + PIECE_S * max(t["pieces"] for t in tracks) - cm["t_ref"]) / sp
        print("T_s due %s; the last piece's last step due %s" % (
            ts_label(cm["unix_ref"] + (t_s - cm["t_ref"]) / sp), ts_label(end)))
    print("service.json sha256 %s" % H.sha256(cfgp))
    return 0


# ------------------------------------------------------------------ the service

class Track:
    def __init__(self, d):
        self.d = d
        self.name, self.fmt = d["name"], d["fmt"]
        self.state = "new"
        self.next = 0
        self.fails = []
        self.retry_at = 0.0
        self.why = None
        self.done_pieces = {}
        self.behind = 0
        self.late = 0
        self.marks = 0
        self.attempts = 0
        self.last = None
        self.lag_max = 0.0
        self.lock_since = None
        self.lock_alerted = False


class Service:
    def __init__(self, run):
        self.run = run
        self.cfg = json.load(open(os.path.join(run, "service.json"), encoding="ascii"))
        self.cm = json.load(open(os.path.join(run, "clock_map.json"), encoding="ascii"))
        self.t_start = now()
        self.term = None             # the signal's number once SIGTERM or SIGINT arrives (set by the handler only)
        self.tracks = [Track(t) for t in self.cfg["tracks"]]
        self.kids = Children()
        self.device_ref = None
        self.pause_on = None
        self.last_status = 0.0
        self.stop_seen = None        # the time the first stop of any kind was seen
        self.stop_kind = None
        self.alerts = []
        self.stop_files_seen = set()
        self.unpaced = self.cm.get("unix_ref") is None
        self.test = bool(self.cfg.get("test"))
        self.test_sig_done = False

    # -------------------------------------------------- clocks
    def due(self, k):
        if self.unpaced:
            return None
        c = self.cm
        return c["unix_ref"] + (self.cfg["t_s"] + STEP * k - c["t_ref"]) / c["speed"]

    def first_due(self, p):
        return self.due(SEG * p + 1)

    def last_due(self, p):
        return self.due(SEG * p + SEG)

    def start_at(self, p):
        fd = self.first_due(p)
        return float("-inf") if fd is None else fd - self.cfg["early_s"]

    # -------------------------------------------------- files
    def w(self, s):
        self.log.w("%s %s" % (ts_label(now()), s))

    def alert(self, s):
        self.alerts.append({"time": now(), "what": s})
        self.w("ALERT %s" % s)

    def lock_run(self):
        p = os.path.join(self.run, "service.lock")
        self.lockf = open(p, "a+b")
        if not try_lock(self.lockf):
            raise SystemExit("refused: another service holds %s (one service a run folder)" % p)

    def stop_names(self):
        return sorted(f for f in os.listdir(self.run) if f == "STOP" or f.startswith("STOP."))

    def stop_requested(self):
        """True once a stop of any kind has come; the stop's time is set where it is first seen (verifier-M's defect
        fixed). Every new stop file is logged once, however many arrive."""
        if self.term is not None and self.stop_seen is None:
            self.stop_seen, self.stop_kind = now(), "signal %d" % self.term
            self.w("STOP signal %d (%s) seen: the running piece finishes or is stopped by its PID after %g s" % (
                self.term, "SIGTERM" if self.term == signal.SIGTERM else "SIGINT", self.cfg["stop_grace_s"]))
        for f in self.stop_names():
            if f in self.stop_files_seen:
                continue
            self.stop_files_seen.add(f)
            H.append_line(os.path.join(self.run, "stops.tsv"), "%.6f\t%d\t%s\tseen by the running service" % (
                now(), os.getpid(), f))
            self.w("STOP file %s seen" % f)
            if self.stop_seen is None:
                self.stop_seen, self.stop_kind = now(), "file %s" % f
        return self.stop_seen is not None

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
                             "\tmarked\tlaunch_unix\tend_unix\tkind\tinit_sha256\truns_sha256\tfirst_due_unix\tlag_s")
            return rows
        for ln in open(p, encoding="ascii"):
            if ln.startswith("#") or not ln.strip():
                continue
            q = ln.rstrip("\n").split("\t")
            if len(q) != 18:
                self.w("MANIFEST a line of %d fields is skipped (a write cut short?): %r" % (len(q), ln[:120]))
                continue
            rows.append({"track": q[1], "piece": int(q[2]), "attempt": int(q[3]), "record": q[4], "sha": q[5],
                         "bytes": int(q[6]), "marks": q[7], "marks_sha": q[8], "marks_bytes": int(q[9]),
                         "marked": int(q[10]), "kind": q[13], "init_sha": q[14], "runs_sha": q[15]})
        return rows

    # -------------------------------------------------- the stage
    def verify_inputs(self):
        st = self.cfg["stage"]
        n, bad, unl = L.expected_check(st)
        es = L.sha256_file(os.path.join(st, "EXPECTED.sha256"))
        self.w("STAGE %s: %d files listed, %d differ or are missing%s; %d unlisted%s; EXPECTED.sha256 %s (init's %s)" % (
            st, n, len(bad), (" " + ", ".join(bad[:5])) if bad else "", len(unl),
            (" " + ", ".join(unl[:5])) if unl else "", es, self.cfg["stage_expected_sha256"]))
        ok = n > 0 and not bad and not unl and es == self.cfg["stage_expected_sha256"]
        for t in self.tracks:
            d = t.d
            okb = L.sha256_file(d["base"]) == d["base_sha256"]
            oki = L.sha256_file(d["image"]) == d["image_sha256"]
            # the hours are the runs files staged (each 6 pieces), the pieces those to run (each 600 s): DEBRIS-Q
            # phase 2's text fix (Q3's line read "25 hours, 144 pieces" for 25 hours staged and 24 h to run)
            self.w("TRACK %s %s: base %s %s, image %s %s, runs staged for %d hours (%d pieces), %d pieces to run "
                   "(%.2f h), %d lanes, chunk %d, env %s" % (
                       t.name, t.fmt, d["base"], "matches" if okb else "DOES NOT MATCH", d["image"],
                       "matches" if oki else "DOES NOT MATCH", len(d["hours"]), PIECES_AN_HOUR * len(d["hours"]),
                       d["pieces"], d["pieces"] * PIECE_S / 3600.0, d["lanes"], d["chunk"],
                       " ".join("%s=%s" % kv for kv in sorted(d["env"].items())) or "-"))
            ok &= okb and oki
        return ok

    # -------------------------------------------------- the card's lock
    def card_lock(self):
        """(file or None, waited s, why-not or None): the lock polled once a second without blocking, the stop files
        and PAUSE read between polls."""
        lk = self.cfg["lock"]
        if not lk:
            return None, 0.0, None
        if not os.path.isfile(lk):
            return None, 0.0, "the lock file %s does not exist (this service never creates it)" % lk
        f = open(lk, "rb" if not WIN else "r+b")
        t0 = now()
        while True:
            if try_lock(f):
                return f, now() - t0, None
            if now() - t0 > self.cfg["lock_wait_s"]:
                f.close()
                return None, now() - t0, "lock: not won in %g s" % self.cfg["lock_wait_s"]
            if self.stop_requested():
                f.close()
                return None, now() - t0, "stop requested while waiting for the lock"
            self.paused()
            time.sleep(1.0)

    def card_unlock(self, f):
        if f is None:
            return
        unlock(f)
        f.close()

    # -------------------------------------------------- one attempt
    def attempt_prefix(self, t, p):
        d = os.path.join(self.run, "out", t.name)
        os.makedirs(d, exist_ok=True)
        k = 1
        while any(os.path.exists(os.path.join(d, "p%04d.a%02d%s" % (p, k, x))) for x in
                  (".stdout.txt", ".seg.bin", ".prov.txt", ".open.txt", ".marks.bin")):
            k += 1
        return os.path.join(d, "p%04d.a%02d" % (p, k)), k

    def piece_runs(self, t, p):
        """The piece's runs file's bytes: its hour's runs file (held to its staged SHA-256) with 40 one-step segments
        and t at the piece's start."""
        h = p // PIECES_AN_HOUR
        hr = t.d["hours"][h]
        hb = L.read(hr["path"])
        if L.sha256_bytes(hb) != hr["sha256"]:
            raise RuntimeError("hour %d's runs file %s does not carry its staged SHA-256" % (h, hr["path"]))
        tenc = L.to_bytes(L.enc_int(int(self.cfg["t_s"]) + PIECE_S * p, t.fmt), t.fmt)
        q = L.runs_parse(hb)
        if q["nruns"] != 1 or q["runs"][0]["tenc"] != L.to_bytes(L.enc_int(int(self.cfg["t_s"]) + 3600 * h, t.fmt),
                                                                  t.fmt):
            raise RuntimeError("hour %d's runs file is not one run starting at T_s + %d s" % (h, 3600 * h))
        return L.piece_runs(hb, 0, SEG, tenc)

    def build_inputs(self, t, p):
        """The piece's INIT (the base for p = 0, else the base with piece p - 1's record's state, its file held to the
        manifest's SHA-256 first) and runs file, written to work/ (one of each a track, rewritten each piece)."""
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
        runs = self.piece_runs(t, p)
        wd = os.path.join(self.run, "work")
        os.makedirs(wd, exist_ok=True)
        out = []
        for ext, b in ((".init.bin", data), (".runs.bin", runs)):
            path = os.path.join(wd, t.name + ext)
            with open(path + ".tmp", "wb") as f:
                f.write(b)
            os.replace(path + ".tmp", path)
            out += [path, L.sha256_bytes(b)]
        return out

    def test_hook(self, proc):
        """--test only: a file TEST_SIGTERM in the run folder makes the service raise SIGTERM in its own process
        (signal.raise_signal), once, while a piece runs (Q1 (c); on Windows a SIGTERM from outside a process ends it
        without its handler)."""
        if not self.test or self.test_sig_done:
            return
        p = os.path.join(self.run, "TEST_SIGTERM")
        if os.path.exists(p):
            self.test_sig_done = True
            os.replace(p, p + ".done.%d" % time.time_ns())
            self.w("TEST: SIGTERM raised by signal.raise_signal in the service's own process (pid %d) while n_run (pid "
                   "%d) runs; the handler installed: %s" % (os.getpid(), proc.pid, self.cfg.get("test_sigterm")))
            signal.raise_signal(signal.SIGTERM)

    def run_piece(self, t, p, kind):
        c = self.cfg
        t.attempts += 1
        res = {"ok": False, "why": None, "piece": p, "kind": kind}
        try:
            ip, ish, rp, rsh = self.build_inputs(t, p)
        except (RuntimeError, OSError, ValueError, KeyError) as e:
            res["why"] = "the inputs: %s" % e
            return self.finish(t, res, None)
        res["init_sha256"], res["runs_sha256"] = ish, rsh
        f, waited, why = self.card_lock()
        res["lock_wait_s"] = waited
        if why:
            res["why"] = why
            res["interrupted"] = why.startswith("stop")
            res["lock_refused"] = why.startswith("lock:")
            return self.finish(t, res, None)
        killed = None
        pre = None
        try:
            b = smi_read(c["smi"], c["smi_index"])
            res["smi_before"] = b
            pre, att = self.attempt_prefix(t, p)
            res["attempt"], res["prefix"] = att, pre
            argv = [c["nrun"], "run", "--image", t.d["image"], "--runs", rp, "--init", ip, "--lanes", t.d["lanes"],
                    "--depth", c["depth"], "--out", pre, "--seg-steps", 1, "--keep-every", c["keep_every"],
                    "--warmup-lanes", c["warmup_lanes"], "--abort-ms", "%g" % t.d["abort_ms"], "--chunk",
                    t.d["chunk"]]
            if c["artifact"]:
                argv += ["--artifact", c["artifact"], "--expect-device", c["expect_device"]]
            env = dict(os.environ)
            env.update(c["env"])
            env.update(t.d["env"])
            with open(pre + ".stdout.txt", "xb") as fo, open(pre + ".stderr.txt", "xb") as fe:
                kw = {"stdout": fo, "stderr": fe, "env": env}
                if f is not None and not WIN:
                    kw["pass_fds"] = (f.fileno(),)          # the lock passes to n_run
                res["launch"] = now()
                try:
                    proc = self.kids.popen(argv, **kw)
                except OSError as e:
                    res["why"] = "n_run could not start: %s" % e
                    return self.finish(t, res, pre)
                res["pid"] = proc.pid
                self.w("LAUNCH %s p%04d a%02d %s: n_run pid %d" % (t.name, p, att, kind, proc.pid))
                while proc.poll() is None:
                    time.sleep(0.2)
                    self.test_hook(proc)
                    if self.stop_requested() and now() - self.stop_seen > c["stop_grace_s"]:
                        killed = "stop (%s) %.0f s before; n_run (pid %d) stopped by its PID" % (
                            self.stop_kind, now() - self.stop_seen, proc.pid)
                        proc.kill()
                        proc.wait()
                        break
                res["end"] = now()
                res["rc"] = proc.returncode
            res["smi_after"] = smi_read(c["smi"], c["smi_index"])
        finally:
            self.card_unlock(f)
        if killed:
            res["why"] = killed
            res["interrupted"] = True
            return self.finish(t, res, pre)
        return self.judge(t, res, pre)

    def judge(self, t, res, pre):
        """The attempt's outputs against the rules: exit 0, one record of every lane with t at the piece's end, the
        provenance DONE, 40 segments; then the device line, the calls, the marks."""
        p = res["piece"]
        lines = L.read(pre + ".stdout.txt").decode("utf-8", "replace").splitlines()
        rep, dev = {}, None
        for ln in lines:
            if ln.startswith("REPORT "):
                k, _, v = ln[7:].partition(" ")
                rep[k] = v
            elif ln.startswith("device "):
                dev = ln[7:]
        res["device"] = dev
        res["call_max_ms"] = int(rep["call_max_ns"]) / 1e6 if rep.get("call_max_ns") else None
        res["warmup_ms"] = int(rep["warmup_ns"]) / 1e6 if rep.get("warmup_ns") else None
        res["calls"] = rep.get("calls")
        if res["rc"] != 0:
            errs = L.read(pre + ".stderr.txt").decode("utf-8", "replace").strip().splitlines()
            res["why"] = "n_run exit %s%s" % (res["rc"], (": " + errs[-1][:200]) if errs else "")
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
        tset = L.record_t(rec, t.d["lanes"], t.d["esz"], t.fmt) if rr else set()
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
        retry and stop rules (a lock not won is no failure: the track waits)."""
        p = res["piece"]
        fd_, ld_ = self.first_due(p), self.last_due(p)
        launch, end = res.get("launch"), res.get("end")
        behind = launch is not None and fd_ is not None and launch > fd_
        late = end is not None and ld_ is not None and end > ld_
        lag = (launch - fd_) if behind else 0.0
        dev = res.get("device")
        if res["ok"] and dev is not None:
            if self.device_ref is None:
                self.device_ref = dev
                self.w("DEVICE reference line (the first good attempt's): %s" % dev)
            devtxt = "same as the reference" if dev == self.device_ref else "DIFFERS from the reference: %s" % dev
        else:
            devtxt = dev if dev else "-"
        sb, sa = res.get("smi_before") or {}, res.get("smi_after") or {}
        if self.unpaced:
            pace = "unpaced"
        else:
            pace = ("BEHIND lag %.1f s" % lag if behind else "on time") + ("; LATE by %.1f s" % (end - ld_) if late else "")
        self.w("PIECE %s p%04d a%s %s: %s; launch %s end %s; first step due %s, last due %s; %s; wall %s s; call max %s "
               "ms; warm-up %s ms; calls %s; lock wait %.1f s; marks %s; device %s; card before [%s] after [%s]; init %s "
               "runs %s%s" % (
                   t.name, p, "%02d" % res["attempt"] if res.get("attempt") else "--", res["kind"],
                   "OK" if res["ok"] else "FAILED (%s)" % res["why"],
                   ts_label(launch) if launch else "-", ts_label(end) if end else "-",
                   ts_label(fd_) if fd_ is not None else "-", ts_label(ld_) if ld_ is not None else "-", pace,
                   "%.1f" % (end - launch) if launch and end else "-",
                   "%.1f" % res["call_max_ms"] if res.get("call_max_ms") is not None else "-",
                   "%.1f" % res["warmup_ms"] if res.get("warmup_ms") is not None else "-", res.get("calls", "-"),
                   res.get("lock_wait_s", 0.0), res.get("marked", "-"), devtxt, sb.get("line", "-"), sa.get("line", "-"),
                   (res.get("init_sha256") or "-")[:16], (res.get("runs_sha256") or "-")[:16],
                   "; record %s" % res["sha"] if res["ok"] else ""))
        if res.get("interrupted"):
            return res
        if res.get("lock_refused"):
            if t.lock_since is None:
                t.lock_since = now() - res.get("lock_wait_s", 0.0)
            held = now() - t.lock_since
            t.retry_at = now()
            self.w("LOCK %s p%04d: the card's lock not won for %.0f s; no failure is counted, the track waits" % (
                t.name, p, held))
            if held > self.cfg["lock_alert_s"] and not t.lock_alerted:
                t.lock_alerted = True
                self.alert("track %s paused: the card's lock held by another session for over %g s (since %s)" % (
                    t.name, self.cfg["lock_alert_s"], ts_label(t.lock_since)))
            return res
        if t.lock_since is not None:
            self.w("LOCK %s: won after %.0f s of waiting" % (t.name, now() - t.lock_since))
            t.lock_since, t.lock_alerted = None, False
        if res["ok"]:
            t.fails = []
            if res["kind"] == "rerun":
                m = t.done_pieces[p]
                rec_now, mk_now = L.read(m["record"]), L.read(m["marks"])
                same_rec = rec_now == L.read(res["record"])
                same_mk = mk_now == L.read(res["marks"])
                hash_ok = L.sha256_bytes(rec_now) == m["sha"] and L.sha256_bytes(mk_now) == m["marks_sha"]
                in_ok = res["init_sha256"] == m.get("init_sha") and res["runs_sha256"] == m.get("runs_sha")
                self.w("REWRITE %s p%04d: the rerun's record and marks against the recorded files (%s, manifest %s): "
                       "record %s, marks %s; the recorded files against the manifest's SHA-256: %s; the rerun's INIT and "
                       "runs file against the manifest's: %s" % (
                           t.name, p, m["record"], m["sha"], "EQUAL" if same_rec else "DIFFERENT",
                           "EQUAL" if same_mk else "DIFFERENT", "equal" if hash_ok else "DIFFERENT",
                           "equal" if in_ok else "DIFFERENT"))
                H.append_line(os.path.join(self.run, "rewrites.tsv"), "%.3f\t%s\t%d\t%s\t%s\t%s\t%s\t%s\t%s" % (
                    now(), t.name, p, m["record"], rel(res["record"]), "equal" if same_rec else "different",
                    "equal" if same_mk else "different", "equal" if hash_ok else "different",
                    "equal" if in_ok else "different"))
                if not (same_rec and same_mk and hash_ok and in_ok):
                    self.stop_track(t, "a restart's rerun of piece %d differs from its record (record %s, marks %s, "
                                       "manifest hash %s, inputs %s)" % (p, same_rec, same_mk, hash_ok, in_ok))
                    return res
                t.next = p + 1
                t.state = "running" if t.next < t.d["pieces"] else "done"
                return res
            H.append_line(self.manifest_path(),
                          "%.3f\t%s\t%d\t%d\t%s\t%s\t%d\t%s\t%s\t%d\t%d\t%.3f\t%.3f\t%s\t%s\t%s\t%s\t%.3f" % (
                              now(), t.name, p, res["attempt"], rel(res["record"]), res["sha"], res["bytes"],
                              rel(res["marks"]), res["marks_sha"], res["marks_bytes"], res["marked"], launch, end,
                              res["kind"], res["init_sha256"], res["runs_sha256"],
                              "%.3f" % fd_ if fd_ is not None else "-", lag))
            t.done_pieces[p] = {"record": rel(res["record"]), "sha": res["sha"], "marks": rel(res["marks"]),
                                "marks_sha": res["marks_sha"], "marked": res["marked"],
                                "init_sha": res["init_sha256"], "runs_sha": res["runs_sha256"]}
            t.next = p + 1
            t.behind += behind
            t.late += late
            t.lag_max = max(t.lag_max, lag)
            t.marks += res["marked"]
            if res["marked"]:
                self.w("MARKS %s p%04d: %d marked lane-segments (kept in %s; the companion replays every one)" % (
                    t.name, p, res["marked"], rel(res["marks"])))
            t.last = {"piece": p, "launch": launch, "end": end, "lag_s": lag,
                      "late_s": (end - ld_) if late else 0.0, "wall_s": end - launch,
                      "call_max_ms": res.get("call_max_ms")}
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
        self.alert("track %s stopped: %s" % (t.name, why))

    # -------------------------------------------------- status
    def companion(self):
        p = self.cfg.get("companion_status")
        if not p:
            return None
        try:
            return json.load(open(p, encoding="utf-8"))
        except (OSError, ValueError) as e:
            return {"unreadable": "%s" % e}

    def status(self, final=False):
        tn = now()
        st = {"time": tn, "time_label": ts_label(tn), "pid": os.getpid(), "started": self.t_start, "final": final,
              "clock": self.cm["rule"], "pause": bool(self.pause_on), "stop_seen": self.stop_seen,
              "stop_kind": self.stop_kind, "tracks": {}, "alerts": self.alerts}
        for t in self.tracks:
            nd = self.first_due(t.next) if t.next < t.d["pieces"] else None
            st["tracks"][t.name] = {
                "fmt": t.fmt, "state": t.state, "why": t.why, "next_piece": t.next, "pieces": t.d["pieces"],
                "last": t.last, "behind": t.behind, "late": t.late, "lag_max_s": t.lag_max,
                "lag_now_s": max(0.0, tn - nd) if (nd is not None and t.state == "running") else 0.0,
                "next_due_unix": nd, "marks": t.marks, "fails_in_a_row": len(t.fails), "attempts": t.attempts,
                "lock_waiting_since": t.lock_since, "lock_paused_alert": t.lock_alerted}
        st["companion"] = self.companion()
        write_json_atomic(os.path.join(self.run, "status.json"), st)
        self.last_status = tn

    # -------------------------------------------------- the restart point
    def resume_points(self):
        """Each track's recorded pieces (the first good record of each piece is its record), every one held to the
        manifest's SHA-256: a mismatch stops the track (section 3: a difference stops the track and is reported)."""
        rows = self.load_manifest()
        for t in self.tracks:
            mine = {}
            for r in rows:
                if r["track"] == t.name and r["kind"] == "run":
                    mine.setdefault(r["piece"], r)
            k = -1
            while k + 1 in mine:
                k += 1
            if len(mine) != k + 1:
                self.w("RESUME %s: the manifest's pieces are not 0 .. %d in a row: %s" % (t.name, k, sorted(mine)[:10]))
            bad = []
            for q in range(k + 1):
                r = mine[q]
                okr = os.path.isfile(r["record"]) and L.sha256_file(r["record"]) == r["sha"]
                okm = os.path.isfile(r["marks"]) and L.sha256_file(r["marks"]) == r["marks_sha"]
                if not (okr and okm) and q != k:
                    bad.append(q)
                t.done_pieces[q] = {"record": r["record"], "sha": r["sha"], "marks": r["marks"],
                                    "marks_sha": r["marks_sha"], "marked": r["marked"], "init_sha": r["init_sha"],
                                    "runs_sha": r["runs_sha"]}
                t.marks += r["marked"]
            t.next = k + 1
            self.w("RESUME %s: %d pieces recorded; earlier pieces whose record or marks do not match the manifest: %s; "
                   "next piece %d of %d" % (t.name, k + 1, bad or "none", t.next, t.d["pieces"]))
            if bad:
                self.stop_track(t, "pieces %s: the record or marks file does not match its manifest SHA-256" % bad)

    # -------------------------------------------------- the loop
    def on_signal(self, signum, _frame):
        self.term = signum          # nothing else here: the loops read it

    def report_old_stops(self):
        """Stop files present at the start: each one not seen by an earlier service was written while none ran. It is
        reported here and not acted on (section 3)."""
        seen = set()
        p = os.path.join(self.run, "stops.tsv")
        if os.path.exists(p):
            for ln in open(p, encoding="utf-8"):
                q = ln.rstrip("\n").split("\t")
                if len(q) >= 3:
                    seen.add(q[2])
        for f in self.stop_names():
            self.stop_files_seen.add(f)
            if f in seen:
                continue
            mt = os.path.getmtime(os.path.join(self.run, f))
            H.append_line(p, "%.6f\t%d\t%s\treported at a start: written at %s while no service ran; not acted on" % (
                now(), os.getpid(), f, ts_label(mt)))
            self.alert("stop file %s was written at %s while no service ran: reported at this start, not acted on" % (
                f, ts_label(mt)))

    def main(self):
        self.lock_run()
        self.log = Log(os.path.join(self.run, "logs"), "qsvc", CRITERIA)
        # the run's root written as <root> (no machine's path in a record that may be placed in the repository):
        # DEBRIS-Q phase 2's fix (Q2's and Q3's starts.tsv carried the root as given)
        root = os.path.dirname(os.path.normpath(os.path.abspath(self.run)))
        H.append_line(os.path.join(self.run, "logs", "starts.tsv"), "%.3f\t%d\t%s\tlog %03d" % (
            self.t_start, os.getpid(), " ".join(x.replace(root, "<root>") if root not in ("", "/") else x
                                                for x in (os.path.normpath(y) if os.sep in y or "/" in y else y
                                                          for y in sys.argv[1:])), self.log.n))
        mode = self.cfg.get("test_sigterm") if self.test else None
        if mode == "ignore":
            signal.signal(signal.SIGTERM, signal.SIG_IGN)       # control C-SIG only: no handler
        else:
            signal.signal(signal.SIGTERM, self.on_signal)
        signal.signal(signal.SIGINT, self.on_signal)
        c = self.cfg
        self.w("# run %s; service.json sha256 %s; pid %d; clock %s: unix_ref %r t_ref %r speed %r%s" % (
            self.run, H.sha256(os.path.join(self.run, "service.json")), os.getpid(), self.cm["rule"],
            self.cm["unix_ref"], self.cm["t_ref"], self.cm["speed"], "; TEST (--test)" if self.test else ""))
        nr = c["nrun"] + (".exe" if WIN and not c["nrun"].endswith(".exe") else "")
        self.w("# n_run %s sha256 %s; artifact %s; expect-device %s; env %s; lock %s; smi %s index %s; SIGTERM %s" % (
            c["nrun"], L.sha256_file(nr) if os.path.isfile(nr) else "MISSING", c["artifact"], c["expect_device"],
            " ".join("%s=%s" % kv for kv in sorted(c["env"].items())), c["lock"], c["smi"], c["smi_index"],
            "ignored (control)" if mode == "ignore" else "the flag handler"))
        self.report_old_stops()
        if not self.verify_inputs():
            self.w("REFUSED: the stage, a base INIT or an image does not match its recorded SHA-256")
            self.status(final=True)
            self.log.close()
            return 1
        self.resume_points()
        for t in self.tracks:
            if t.state != "stopped":
                t.state = "running" if t.next < t.d["pieces"] else "done"
        self.status()
        # PAUSE is read before the restart's rerun (section 3)
        while self.paused() and not self.stop_requested():
            if now() - self.last_status >= 60.0:
                self.status()
            time.sleep(1.0)
        for t in self.tracks:
            if t.next >= 1 and t.state != "stopped" and not self.stop_requested():
                k = t.next - 1
                self.w("RERUN %s p%04d: a restart's check of the latest recorded piece" % (t.name, k))
                t.state = "rerun"
                while t.state == "rerun" and not self.stop_requested():
                    r = self.run_piece(t, k, "rerun")
                    if r.get("interrupted") or r["ok"]:
                        break
                    while t.state == "rerun" and now() < t.retry_at and not self.stop_requested():
                        time.sleep(1.0)
                if t.state == "rerun":
                    t.state = "running"
                    t.next = k          # an interrupted rerun: the next start reruns it again
        self.status()
        while True:
            if self.stop_requested():
                self.w("STOP requested (%s): the service ends" % self.stop_kind)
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
            ready = [(self.first_due(t.next) if not self.unpaced else t.next, i, t) for i, t in enumerate(live)
                     if tnow >= max(self.start_at(t.next), t.retry_at)]
            if ready:
                ready.sort(key=lambda x: (x[0], x[1]))
                t = ready[0][2]
                self.run_piece(t, t.next, "run")
                self.status()
                continue
            nxt = min(max(self.start_at(t.next), t.retry_at) for t in live)
            time.sleep(max(0.05, min(1.0, nxt - now())))
        self.status(final=True)
        for t in self.tracks:
            self.w("SUMMARY %s %s: state %s%s; pieces recorded %d of %d; behind %d, late %d, largest lag %.1f s; marks %d;"
                   " attempts %d" % (t.name, t.fmt, t.state, (" (%s)" % t.why) if t.why else "", len(t.done_pieces),
                                     t.d["pieces"], t.behind, t.late, t.lag_max, t.marks, t.attempts))
        self.w("EXIT 0")
        self.log.close()
        return 0


# ------------------------------------------------------------------ the control commands

def cmd_stop(a):
    p = os.path.join(a.run, "STOP.%d.%d" % (os.getpid(), time.time_ns()))
    H.write_new(p, ("stop requested at %.6f by pid %d\n" % (now(), os.getpid())).encode("ascii"))
    print("wrote %s" % p)
    return 0


def cmd_pause(a):
    p = os.path.join(a.run, "PAUSE")
    if os.path.exists(p):
        print("PAUSE exists already: %s" % p)
        return 0
    H.write_new(p, ("pause requested at %.6f\n" % now()).encode("ascii"))
    print("wrote %s: no piece starts until resume" % p)
    return 0


def cmd_resume(a):
    p = os.path.join(a.run, "PAUSE")
    if not os.path.exists(p):
        print("no PAUSE file: nothing to resume")
        return 0
    q = p + ".resumed.%d" % time.time_ns()
    os.replace(p, q)
    print("renamed PAUSE to %s: pieces may start" % os.path.basename(q))
    return 0


def cmd_status(a):
    p = os.path.join(a.run, "status.json")
    if not os.path.exists(p):
        print("no status.json in %s" % a.run)
        return 1
    st = json.load(open(p, encoding="ascii"))
    age = now() - st["time"]
    print("status %s (%.0f s ago), pid %s, %s; clock: %s" % (st.get("time_label"), age, st["pid"],
                                                              "final" if st.get("final") else "running",
                                                              st.get("clock")))
    print("pause %s; stop %s" % (st["pause"], st.get("stop_kind") or "none"))
    for n, t in st["tracks"].items():
        last = t.get("last") or {}
        print("track %s %s: %s%s; piece %d of %d; lag now %.0f s (largest %.0f s); behind %d, late %d; marks %d; "
              "fails in a row %d; last piece %s wall %s s" % (
                  n, t["fmt"], t["state"], (" (%s)" % t["why"]) if t.get("why") else "", t["next_piece"], t["pieces"],
                  t["lag_now_s"], t["lag_max_s"], t["behind"], t["late"], t["marks"], t["fails_in_a_row"],
                  last.get("piece", "-"), ("%.1f" % last["wall_s"]) if last.get("wall_s") else "-"))
    comp = st.get("companion")
    if comp:
        if "unreadable" in comp:
            print("companion: unreadable (%s)" % comp["unreadable"])
        else:
            print("companion (%s, %.0f s old): fetch %s; checks %s; replays %s; events %s" % (
                comp.get("time_label"), now() - comp.get("time", now()), comp.get("fetch_summary"),
                comp.get("checks_summary"), comp.get("replays_summary"), comp.get("events_summary")))
            for al in comp.get("alerts", []):
                print("ALERT (companion) %s" % al.get("what"))
    for al in st.get("alerts", []):
        print("ALERT %s %s" % (ts_label(al["time"]), al["what"]))
    return 0


RATE_STATS = """Q2's rate (DEBRIS-Q's plan, Q-Q2; a measurement with no pass condition, its statistics fixed before the
data): from the manifest's rows of kind run, each piece's wall time (end - launch, the wall clock); per track the count,
median, smallest and largest piece and R_track = 600 s x pieces / the sum of its pieces' wall times; for both tracks
together R_both = 600 s x (pieces of the track with fewer) / (the last end - the first launch), the gaps between
pieces included (pieces alternate between the tracks under one lock)."""


def cmd_rate(a):
    rows = []
    for ln in open(os.path.join(a.run, "manifest.tsv"), encoding="ascii"):
        if ln.startswith("#") or not ln.strip():
            continue
        q = ln.rstrip("\n").split("\t")
        if len(q) == 18 and q[13] == "run":
            rows.append((q[1], int(q[2]), float(q[11]), float(q[12])))
    print(RATE_STATS)
    if not rows:
        print("no pieces")
        return 1
    by = {}
    for tr, p, l0, e0 in rows:
        by.setdefault(tr, []).append((p, l0, e0))
    for tr, v in sorted(by.items()):
        w = sorted(e - l for _p, l, e in v)
        print("RATE track %s: %d pieces; piece wall median %.2f s, smallest %.2f s, largest %.2f s; R_track %.4f" % (
            tr, len(w), H.median(w), w[0], w[-1], PIECE_S * len(w) / sum(w)))
    first, last = min(r[2] for r in rows), max(r[3] for r in rows)
    k = min(len(v) for v in by.values())
    print("RATE both: %d tracks, %d pieces each (the fewer), from %s to %s, %.2f s: R_both %.4f" % (
        len(by), k, ts_label(first), ts_label(last), last - first, PIECE_S * k / (last - first)))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["init", "start", "stop", "pause", "resume", "status", "rate"])
    ap.add_argument("root")
    ap.add_argument("run")
    ap.add_argument("--stage", default="in")
    ap.add_argument("--track", action="append", default=[], help="NAME:FMT:CHUNK, e.g. Q64:fp64:1008")
    ap.add_argument("--chunk-env", default=None, help="the pin's chunk setting's name, set to each track's chunk "
                    "(CFT_HIP_PROG_CHUNK)")
    ap.add_argument("--pieces", type=int, default=None)
    ap.add_argument("--nrun", default="build/n_run")
    ap.add_argument("--artifact", default="none")
    ap.add_argument("--expect-device", default=None)
    ap.add_argument("--env", action="append", default=[], help="KEY=VALUE for n_run's environment (every track)")
    ap.add_argument("--lock", default="none")
    ap.add_argument("--smi", default="none", choices=["none", "nvidia"])
    ap.add_argument("--smi-index", type=int, default=0)
    ap.add_argument("--abort-ms", type=float, default=5000.0)
    ap.add_argument("--warmup", type=int, default=8)
    ap.add_argument("--early", type=float, default=60.0)
    ap.add_argument("--retry", type=float, default=60.0)
    ap.add_argument("--fail-min", type=int, default=6)
    ap.add_argument("--fail-window", type=float, default=3600.0)
    ap.add_argument("--lock-wait", type=float, default=480.0)
    ap.add_argument("--lock-alert", type=float, default=3600.0)
    ap.add_argument("--stop-grace", type=float, default=120.0)
    ap.add_argument("--clock", default="real", help="real | launch:+S | unpaced")
    ap.add_argument("--speed", type=float, default=1.0, help="model seconds a wall second (other than 1: --test only)")
    ap.add_argument("--leaps", default=None, help="tai-utc.dat (the real clock)")
    ap.add_argument("--companion-status", default=None, help="the Windows companion's status file, as this host sees it")
    ap.add_argument("--test", action="store_true", help="a desktop functional test: allows --speed, --test-lanes and "
                    "the TEST_SIGTERM hook")
    ap.add_argument("--test-lanes", type=int, default=0)
    ap.add_argument("--test-abort", action="append", default=[], help="tests: TRACK=MS")
    ap.add_argument("--test-sigterm", default="handler", choices=["handler", "ignore"],
                    help="tests: 'ignore' installs SIG_IGN for SIGTERM in place of the handler (control C-SIG)")
    a = ap.parse_args()
    H.assert_safe([sys.executable] + sys.argv)
    os.chdir(a.root)
    a.run = rel(a.run)
    a.test_abort = dict((x.split("=")[0], float(x.split("=")[1])) for x in a.test_abort)
    a.expect_device = plus(a.expect_device)
    if a.cmd == "init":
        if not a.track:
            raise SystemExit("init needs --track NAME:FMT:CHUNK")
        return cmd_init(a)
    if a.cmd == "stop":
        return cmd_stop(a)
    if a.cmd == "pause":
        return cmd_pause(a)
    if a.cmd == "resume":
        return cmd_resume(a)
    if a.cmd == "status":
        return cmd_status(a)
    if a.cmd == "rate":
        return cmd_rate(a)
    return Service(a.run).main()


if __name__ == "__main__":
    sys.exit(main())
