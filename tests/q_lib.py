"""q_lib.py - cft-debris DEBRIS-Q: what the desktop's DEBRIS-Q scripts share. It holds the configuration, the log with the
desktop's roots written as tokens, the replays' draw, the time labels and the priority. Standard library only.

cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-Q, 2026-12-14. The Redacted log is a
COPY of DEBRIS-M's tests/m_check.py Redacted (cft-debris's own, MIT); draw_lanes is DEBRIS-P's tests/p_harness.py
draw_lanes_p rule with the piece's own seed.

The configuration (a JSON file; no path is written in any script):
  repo, scratch, ledger, downloads, java (the desktop's Java 8), boxin (DEBRIS-H's staged in/: jars/, orekit/ and
  tests/f5_sgp4.js), fp256 (the extracted cft-fp256 9e8ff270 tree: its python/ holds cft_golden), bin (the folder of
  the desktop's n_run.exe), m1bin (the folder of o_m1i.exe), frame_table (frame_h0.bin), py (python.exe).
"""
import hashlib
import json
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h_lib as H  # noqa: E402  (DEBRIS-H's, unchanged)

REPLAY_SEED = 20261214           # the replays' draw (DEBRIS-Q's plan section 7; fixed here, before any data)
DRAW_N = 16
ROOT_KEYS = ("ledger", "repo", "scratch", "downloads", "boxin", "fp256", "bin", "m1bin")


def cfg_load(path):
    c = json.load(open(path, "rb"))
    for k in ("repo", "scratch", "ledger", "downloads", "java", "boxin", "fp256", "bin", "m1bin", "frame_table", "py"):
        if k not in c:
            raise SystemExit("cfg: %s missing" % k)
    c["logs"] = c.get("logs") or os.path.join(c["repo"], "studies", "debris-q", "logs")
    c["kept"] = c.get("kept") or os.path.join(c["repo"], "studies", "debris-q", "scripts")
    c["dq"] = c.get("dq") or os.path.join(c["ledger"], "debris-q")
    c["work"] = c.get("work") or os.path.join(c["scratch"], "work")
    for k in ("logs", "kept", "work"):
        os.makedirs(c[k], exist_ok=True)
    return c


class Redacted:
    """A log whose lines have the desktop's roots written as tokens (<ledger>, <repo>, <scratch>, ...)."""

    def __init__(self, log, cfg, extra=()):
        self.log = log
        self.fails = log.fails
        self.path, self.n = log.path, log.n
        self.pairs = []
        roots = [(cfg[k], "<%s>" % k) for k in ROOT_KEYS if cfg.get(k)] + list(extra)
        for v, tok in sorted(roots, key=lambda x: -len(x[0])):
            for form in (v, v.replace("\\", "/"), v.replace("/", "\\")):
                self.pairs.append((form, tok))
        home = os.path.expanduser("~")
        for form in (home, home.replace("\\", "/")):
            self.pairs.append((form, "<home>"))

    def red(self, s):
        for a, b in self.pairs:
            s = s.replace(a, b)
        return s

    def w(self, s=""):
        return self.log.w(self.red(s))

    def check(self, ok, s):
        return self.log.check(ok, self.red(s))

    def close(self, extra=""):
        return self.log.close(self.red(extra))


def open_log(cfg, name, script, criteria, extra=(), quiet=False):
    """A numbered log in studies/debris-q/logs, headed by the script's SHA-256 (the script kept under its hash prefix)
    and the criteria, its roots written as tokens."""
    mods = [os.path.join(HERE, m) for m in ("q_lib.py",)] + list(extra)
    return Redacted(H.Log(name, cfg["logs"], script, criteria, extra=mods, keep_dir=cfg["kept"], quiet=quiet), cfg)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def label(t):
    lt = time.localtime(t)
    return time.strftime("%Y-%m-%d %H:%M:%S", lt) + time.strftime(" %z", lt)


def draw_lanes(n, kmax, seed_str):
    """The replay's lanes of a piece: 16 drawn by random.Random(seed_str) from the lanes not fixed, plus 0, kmax - 1,
    kmax and n - 1 (those of them that exist), ascending (DEBRIS-P's draw_lanes_p, the seed the piece's own)."""
    fixed = sorted({x for x in (0, kmax - 1, kmax, n - 1) if 0 <= x < n})
    rest = [x for x in range(n) if x not in fixed]
    k = min(DRAW_N, len(rest))
    return sorted(set(fixed) | set(random.Random(seed_str).sample(rest, k)))


def replay_seed_str(track, hour):
    """The string seeding hour h's draw for a track: the piece drawn and its lanes (section 7)."""
    return "%d/%s/%d" % (REPLAY_SEED, track, hour)


def draw_piece(track, hour, pieces_an_hour=6):
    """The hour's piece drawn for a track: hour h's pieces are 6h .. 6h + 5."""
    return pieces_an_hour * hour + random.Random(replay_seed_str(track, hour) + "/piece").randrange(pieces_an_hour)


def below_normal():
    """This process (and the children it starts later) to below-normal priority."""
    if sys.platform == "win32":
        import ctypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.GetCurrentProcess.restype = ctypes.c_void_p
        k.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        return bool(k.SetPriorityClass(k.GetCurrentProcess(), 0x00004000))
    os.nice(10)
    return True


def write_text_new(path, text):
    H.write_new(path, text.encode("ascii"))


def append(path, line):
    H.append_line(path, line)
