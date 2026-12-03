"""n_harness.py - cft-debris DEBRIS-N: the harness of the capacity round. It stages the card's run folder, holds n_run to
j_run and to itself on the desktop (gate N0's desktop half and the controls), runs the lead's card modes in cft-gpu (N0's
card half, the sweep N1, the bracket N2 and the hour N3), and compares and analyses the card's records (phase 2).

cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-N, 2026-11-30. It follows DEBRIS-J's
tests/j_harness.py (its file readers, its run folder, its Gpu context, its J0 checks and J2's validity rules; copied in
part, each copied piece saying so) and DEBRIS-M's tests/m_stage.py (its probe rule for a planted lane), and imports
DEBRIS-I's tests/i_lib.py unchanged; all cft-debris's own, MIT.

Standard library only, everywhere: the gpu-* modes run in cft-gpu under Python 3's standard library. The desktop's
replay starts the archive's interpreter (python/cft_golden, which needs mpmath) in this process.

usage (desktop): python -I -B tests/n_harness.py <mode> --cfg CFG.json [options]
  CFG.json names every path: repo, scratch, ledger, py, fp256 (the extracted archive 9e8ff270), build (n_run and j_run,
  tests/build_n.sh desktop), img1 (the program's s = 1 images and manifests, compiled here). No path is in this script.
  modes: stage, n0a, n0bc, cn1probe, controls, cn1b, guard, buildgate (phase 1); compare, replay, analyze, gpucopy
  (phase 2)
usage (cft-gpu, the lead's): python3 -I -B <root>/in/tests/n_harness.py gpu-<n0|n1|n2|n3> --root <run dir> --lock
  <lock file> --expect-device <name, '+' for a space> --smi-index I --cuda-visible V [options]   (tests/n_gpu.sh wraps it)
No other session's path is written in this script: the lock, the toolchain and the run folder are parameters.
"""
import argparse
import hashlib
import json
import math
import os
import random
import struct
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i_lib  # noqa: E402  (DEBRIS-I's logs, hashes and CPU accounting, unchanged)

SCRIPT = os.path.abspath(__file__)
MODULES = [os.path.join(HERE, "i_lib.py")]
FMTS = ("fp64", "fp256")
ESZ = {"fp64": 8, "fp256": 32}
PREC_FMT = {0: "fp32", 1: "fp64", 2: "fp128", 3: "fp256"}
NOBJ, NCOPY, NSCR, NST = 2687, 98, 210, 7
CHUNK, NMAX = 2048, 262144
DEPTH = 512
H_STEP = 15                        # seconds a step
S1 = 1                             # steps a segment: the s = 1 images
KEEP = 40                          # --keep-every: a record every 10 minutes of flight
WARMUP = 8
MEDIAN_REF = {"fp64": 138.67, "fp256": 239.68}   # J0c's 2,048-lane call (ms; studies/DEBRIS-J-build.md section 5)
MEDIAN_FACTOR = 1.3                # n_run's guard: the median of the first 16 timed calls at most 1.3 x the reference
ABORT_MS = 1000.0
REOPEN_SLOW = 1.6                  # decision 5 (a)
STORM = 0.01                       # more than one reopen in 100 calls flags a reopen storm
X_J2 = {"fp64": 233407.4, "fp256": 134394.9}   # J2's X at s = 1 (READ, studies/DEBRIS-J-build.md section 7)
N1_SIZES = (8192, 16384, 32768, 65536, 131072, 262144)
HOUR, TEN = 240, 40                # one-step segments in an hour and in ten minutes
PROJ_HOUR_MAX_S = 1200.0           # N1 flies the hour unless its projection passes 20 minutes
R_REAL, R_FAST, R_SKIP = 1.0, 1.1, 0.8
LADDER_FRAC, LADDER_STEPS = 0.96, 2
N3_WALL_S, PIECE_S, N3_PIECES_MAX = 3600.0, 600.0, 36
DRAW_SEED, DRAW_N = 20261202, 16
MEM_BEYOND_MIB = 64
T_S = 3718800
IMG_SHA = {"fp64": "b7be3a3dba3068a363bbfbff42370294ddab5cfed38c5d32175732069ce63d23",
           "fp256": "e0ea920af60138105d10d225a574d5eec4e3e153ba250df613e0f06849413f5d"}
BASE_SHA = {"fp64": "95f6b5499a22bb4beff0fd2b2666394c9d443ffda5df66914e6a0f8bcd0dd63c",
            "fp256": "97214e8b193eccdd3fe69e04f8252f6f26a5b29b0057e065ea578e4ffaa9d006"}
P0000_SHA = {"fp64": "709463b5dbdfabec6312436b0b976b918d1ae114e6c7dbabde734f8b773b18d8",
             "fp256": "a604c895f00d123ca8b9d47b7ced561aec4505afd073955c662220e70546e498"}
ANCHOR_SHA = {"fp64": "f2fb0b4284faf6ce61b4aecdea9468e8d018516cde50493f9bcf68c431685fae",
              "fp256": "da0f37a5acb0d2a2ca3b61a15874448b7bae822ddba0a8a56b7920774c3721a3"}
ANCHOR_SRC = {"fp64": "G64", "fp256": "G256"}
ARCHIVE_SHA = "7814576d5d4d23fa4c1797553a32cd19b4e1d4c8f2d67fb7faecc9cfecb1c4bb"
CN5_LANE, CN5_WORD = 5000, 1       # C-N5: lane 5,000 (copy 1 of object 2,313), its x, one unit in the last place up
CN1_FROM, CN1_WORD = NOBJ, 1       # C-N1: the first copy lane from 2,687 up whose plant survives (the probe rule), x
STAGE_TESTS = ("n_harness.py", "i_lib.py", "n_run.c", "build_n.sh", "n_gpu.sh")


# ------------------------------------------------------------------ paths (desktop)

def cfg_load(path):
    c = json.load(open(path, "rb"))
    for k in ("repo", "scratch", "ledger", "py"):
        if k not in c:
            raise SystemExit("cfg: %s missing" % k)
    c["study"] = os.path.join(c["repo"], "studies", "debris-n")
    c["logs"] = c.get("logs") or os.path.join(c["study"], "logs")
    c["kept"] = c.get("kept") or os.path.join(c["study"], "scripts")
    c["dn"] = c.get("dn") or os.path.join(c["ledger"], "debris-n")
    c["desk"] = os.path.join(c["dn"], "desktop")
    c["mstage"] = os.path.join(c["ledger"], "debris-m", "gpu-stage", "r3", "in")
    c["mbase"] = os.path.join(c["ledger"], "debris-m", "gpu-base", "wk1")
    c["mgpu"] = os.path.join(c["ledger"], "debris-m", "gpu", "wk", "wk", "out")
    c["istage"] = os.path.join(c["ledger"], "debris-i", "box-stage", "r1", "in")
    c["tools"] = os.path.join(c["ledger"], "tools")
    c["systems"] = os.path.join(c["repo"], "studies", "debris-i", "systems")
    for k in ("logs", "kept", "desk"):
        os.makedirs(c[k], exist_ok=True)
    return c


def redact(cfg, s):
    """A path or text with the desktop's roots written as tokens (no home path in a log): j_harness's."""
    s = str(s)
    keys = [k for k in ("ledger", "repo", "scratch") if cfg and k in cfg]
    for k in sorted(keys, key=lambda x: -len(cfg[x])):
        tok = "<%s>" % k
        for form in (cfg[k], cfg[k].replace("\\", "/"), cfg[k].replace("/", "\\")):
            s = s.replace(form, tok)
    return s


def exe(path):
    return path + ".exe" if sys.platform == "win32" else path


def read(path):
    with open(path, "rb") as f:
        return f.read()


def write_new(path, data):
    """Bytes to a new file (never over an existing one)."""
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    with open(path, "xb") as f:
        f.write(data)


def sha(b):
    return hashlib.sha256(b).hexdigest()


# ------------------------------------------------------------------ images, runs files and records (j_harness's readers)

def image_parse(b):
    """j_harness.image_parse: a CFTP image's header words and its REPEATs (instruction, count, offset of the count)."""
    if len(b) < 32:
        raise ValueError("not an image: %d bytes" % len(b))
    magic, ver, ni, nc, md, prec, flags, sio = struct.unpack_from("<4s7I", b, 0)
    if magic != b"CFTP":
        raise ValueError("not an image: magic %r" % magic)
    fmt = PREC_FMT.get(prec)
    cb = 0 if flags & 1 else nc * {"fp32": 4, "fp64": 8, "fp128": 16, "fp256": 32}[fmt]
    off = 32 + cb
    if len(b) != off + 8 * ni:
        raise ValueError("an image of %d bytes, its header says %d" % (len(b), off + 8 * ni))
    reps = []
    for k in range(ni):
        w = struct.unpack_from("<Q", b, off + 8 * k)[0]
        if (w >> 31) & 1 and (w & 0xFF) == 1:
            reps.append((k, w >> 32, off + 8 * k + 4))
    return {"version": ver, "n_insns": ni, "n_consts": nc, "max_deposits": md, "format": fmt, "flags": flags,
            "repeats": reps}


def runs_parse(b):
    """j_harness.runs_parse, with each run's offset."""
    if len(b) < 32 or b[:4] != b"DBIR" or struct.unpack_from("<I", b, 4)[0] != 1:
        raise ValueError("not a DBIR version 1 runs file")
    esz, ncon, nscr, nst, nruns, nsh = struct.unpack_from("<6I", b, 8)
    off0 = 32 + 4 * nsh
    rec = 8 + esz + ncon * esz + nsh * esz
    if len(b) != off0 + nruns * rec:
        raise ValueError("a runs file whose length is not its header's")
    runs = [struct.unpack_from("<2I", b, off0 + r * rec) for r in range(nruns)]
    return {"esz": esz, "ncon": ncon, "nscr": nscr, "nst": nst, "nruns": nruns, "nsh": nsh, "off0": off0, "rec": rec,
            "nseg": [x[0] for x in runs], "tslot": [x[1] for x in runs], "head": b[:off0]}


def runs_join(parts, nsegs):
    """A runs file of len(parts) runs: run j is parts[j]'s one run (its t, bank and shared values, byte for byte) with
    nseg nsegs[j]; the header is the first part's with nruns set. Every part must share the header's other words."""
    ps = [runs_parse(b) for b in parts]
    if any(p["nruns"] != 1 for p in ps):
        raise ValueError("runs_join takes one-run files")
    if any(p["head"][:24] != ps[0]["head"][:24] or p["head"][28:] != ps[0]["head"][28:] for p in ps):
        raise ValueError("the parts' headers differ")
    head = bytearray(ps[0]["head"])
    struct.pack_into("<I", head, 24, len(parts))
    out = bytes(head)
    for b, p, n in zip(parts, ps, nsegs):
        rec = bytearray(b[p["off0"]:p["off0"] + p["rec"]])
        struct.pack_into("<I", rec, 0, n)
        out += bytes(rec)
    return out


def rec_size(n, esz):
    return 8 + n * NST * esz + n


def seg_records(b, n, esz):
    """The records of a .seg.bin of n lanes: [(run, seg, offset of the states, offset of the lane bytes)]."""
    rs = rec_size(n, esz)
    if len(b) % rs:
        raise ValueError("not whole segment records (%d bytes, records of %d)" % (len(b), rs))
    out = []
    for o in range(0, len(b), rs):
        r, s = struct.unpack_from("<2I", b, o)
        out.append((r, s, o + 8, o + 8 + n * NST * esz))
    return out


def by_step(b, n, esz, nsegs):
    """A .seg.bin's records keyed by their absolute step from the flight's start: {step: (states offset, bytes
    offset)}, the step of record (r, s) being the segments of runs 0 .. r - 1 plus s (s = 1: a segment is a step)."""
    first = [sum(nsegs[:r]) for r in range(len(nsegs))]
    return {first[r] + s: (so, lo) for (r, s, so, lo) in seg_records(b, n, esz)}


def marks_list(b, nscr, esz):
    m = 12 + nscr * esz + NST * esz
    if len(b) % m:
        raise ValueError("not whole mark records")
    out = []
    for o in range(0, len(b), m):
        r, s, l = struct.unpack_from("<3I", b, o)
        out.append((r, s, l, b[o + 12:o + 12 + nscr * esz], b[o + 12 + nscr * esz:o + m]))
    return out


def prov_read(path):
    d = {"lines": read(path).decode("utf-8", "replace").splitlines()}
    for ln in d["lines"]:
        k, _, v = ln.partition(" ")
        if k == "out":
            d.setdefault("out", []).append(v.split())
        else:
            d.setdefault(k, v)
    return d


def calls_rows(path):
    """PREFIX.calls.tsv's rows as dicts (n_run.c's calls file 1)."""
    rows, cols = [], None
    for ln in read(path).decode("ascii").splitlines():
        if not ln or ln.startswith("#"):
            continue
        w = ln.split("\t")
        if cols is None:
            cols = w
            continue
        rows.append(dict(zip(cols, w)))
    return rows


# ------------------------------------------------------------------ the comparisons (N-anchor, N-nest, N-draw)

def lanes_differing(a, sa, la, b, sb, lb, lanes_a, lanes_b, esz):
    """The lanes (by their index in lanes_a) whose state or lane byte differ between record a (states at sa, bytes at
    la) and record b, lane lanes_a[k] of a against lanes_b[k] of b: [(k, 'state' | 'byte')]."""
    w = NST * esz
    out = []
    for k, (x, y) in enumerate(zip(lanes_a, lanes_b)):
        if a[sa + x * w:sa + (x + 1) * w] != b[sb + y * w:sb + (y + 1) * w]:
            out.append((k, "state"))
        if a[la + x] != b[lb + y]:
            out.append((k, "byte"))
    return out


def nest_compare(sa, na, nseg_a, sb, nb, nseg_b, esz):
    """N-nest: two .seg.bin files of one format, na <= nb lanes: at every step both kept, lanes 0 .. na - 1 of each,
    states and lane bytes, byte for byte. Returns ([(step, lane, kind)], the steps compared). The states of the first
    na lanes are one contiguous block in each record, and so are their bytes: compared whole first, lane by lane only
    where they differ."""
    if na > nb:
        raise ValueError("nest_compare takes the smaller run first")
    A, B = by_step(sa, na, esz, nseg_a), by_step(sb, nb, esz, nseg_b)
    common = sorted(set(A) & set(B))
    w = NST * esz
    diffs = []
    for st in common:
        (so_a, lo_a), (so_b, lo_b) = A[st], B[st]
        if sa[so_a:so_a + na * w] == sb[so_b:so_b + na * w] and sa[lo_a:lo_a + na] == sb[lo_b:lo_b + na]:
            continue
        for k, kind in lanes_differing(sa, so_a, lo_a, sb, so_b, lo_b, range(na), range(na), esz):
            diffs.append((st, k, kind))
    return diffs, common


def anchor_compare(seg, n, nsegs, anchor, esz):
    """N-anchor: lanes 0 .. 2,686 at the 40-step boundary of a run of n >= 2,687 lanes against DEBRIS-M's piece 0
    (2,687 lanes, one record, run 0 segment 40): states and lane bytes, byte for byte. Returns (diffs, compared)."""
    A = by_step(seg, n, esz, nsegs)
    rec = seg_records(anchor, NOBJ, esz)
    if len(rec) != 1 or rec[0][:2] != (0, 40) or 40 not in A:
        return [(-1, -1, "no 40-step record on one side")], False
    (so, lo), (_r, _s, aso, alo) = A[40], rec[0]
    return [(40, k, kind) for k, kind in lanes_differing(seg, so, lo, anchor, aso, alo, range(NOBJ), range(NOBJ),
                                                          esz)], True


def draw_lanes(n):
    """N-draw's lanes of a run of n lanes, fixed before the run: lanes 0, 2,047, 2,048 and n - 1 (those below n), and 16
    drawn by random.Random(20261202).sample from the others, in lane order."""
    fixed = sorted({x for x in (0, 2047, 2048, n - 1) if 0 <= x < n})
    cand = [x for x in range(n) if x not in set(fixed)]
    drawn = sorted(random.Random(DRAW_SEED).sample(cand, min(DRAW_N, len(cand))))
    return sorted(fixed + drawn), drawn


def draw_compare(card, n, nseg_card, lanes, rep, nseg_rep, esz):
    """N-draw: the card's lanes `lanes` (a run of n lanes) against a replay of exactly those lanes, in that order, at
    every step both kept. Returns ([(step, lane, kind)], the steps compared, the steps the card kept)."""
    C, P = by_step(card, n, esz, nseg_card), by_step(rep, len(lanes), esz, nseg_rep)
    common = sorted(set(C) & set(P))
    diffs = []
    for st in common:
        (so, lo), (rso, rlo) = C[st], P[st]
        for k, kind in lanes_differing(card, so, lo, rep, rso, rlo, lanes, range(len(lanes)), esz):
            diffs.append((st, lanes[k], kind))
    return diffs, common, sorted(C)


# ------------------------------------------------------------------ the population: rows and INIT files

def widen(bits, fmt):
    """DEBRIS-J's init_row's widening (tests/j_harness.py's widen), on binary64 bits: the encoding at fmt, as bytes."""
    if fmt == "fp64":
        return bits.to_bytes(8, "little")
    ew, mw = 19, 236
    sign, e, m = bits >> 63, (bits >> 52) & 0x7FF, bits & ((1 << 52) - 1)
    if e == 0x7FF:
        raise ValueError("not finite")
    if e == 0:
        if m == 0:
            return (sign << (ew + mw)).to_bytes(32, "little")
        k = m.bit_length() - 1
        e2 = 1 - 1023 - 52 + k
        m2 = (m - (1 << k)) << (mw - k)
    else:
        e2 = e - 1023
        m2 = m << (mw - 52)
    return ((sign << (ew + mw)) | ((e2 + (1 << (ew - 1)) - 1) << mw) | m2).to_bytes(32, "little")


def plant_up(word_bytes):
    """One unit in the last place up (toward +infinity): +1 if the sign is clear, -1 if set (j_harness's)."""
    v = int.from_bytes(word_bytes, "little")
    top = 1 << (8 * len(word_bytes) - 1)
    v = v + 1 if not v & top else v - 1
    return v.to_bytes(len(word_bytes), "little")


class Pop:
    """The population (DEBRIS-N's plan; tests/n_copies.py defines it): lane L is object L mod 2,687, copy L div 2,687;
    copy 0 is the base row, copy c >= 1 the base row with words 1 to 6 its staged binary64 state at the format."""

    def __init__(self, base_paths, copies_path):
        self.base = {f: read(base_paths[f]) for f in FMTS}
        for f in FMTS:
            if len(self.base[f]) != NOBJ * NSCR * ESZ[f]:
                raise SystemExit("the base at %s is not %d lanes" % (f, NOBJ))
        self.cp = read(copies_path)
        if len(self.cp) != (NCOPY - 1) * NOBJ * 48:
            raise SystemExit("the copies file is not 97 x 2,687 x 48 bytes")
        self._w = {}

    def row(self, fmt, L):
        if not 0 <= L < NOBJ * NCOPY:
            raise ValueError("lane %d is not in the population" % L)
        i, c = L % NOBJ, L // NOBJ
        e = ESZ[fmt]
        lb = NSCR * e
        b = self.base[fmt][i * lb:(i + 1) * lb]
        if c == 0:
            return b
        o = (L - NOBJ) * 48
        if fmt == "fp64":
            st = self.cp[o:o + 48]
        else:
            st = b"".join(widen(int.from_bytes(self.cp[o + 8 * j:o + 8 * j + 8], "little"), fmt) for j in range(6))
        return b[:e] + st + b[7 * e:]

    def rows(self, fmt, lanes, plant=None):
        """The INIT rows of the given lanes, in that order; plant (lane, word): that word one unit in the last place
        up."""
        out = []
        for L in lanes:
            r = self.row(fmt, L)
            if plant and L == plant[0]:
                e = ESZ[fmt]
                rb = bytearray(r)
                rb[plant[1] * e:(plant[1] + 1) * e] = plant_up(r[plant[1] * e:(plant[1] + 1) * e])
                r = bytes(rb)
            out.append(r)
        return b"".join(out)

    def build(self, fmt, n, dst, want, plant=None):
        """The INIT of n lanes at fmt, its SHA-256 checked against `want` (the desktop's, from n_copies.py) BEFORE it is
        kept: built into a new file beside dst and renamed to dst only if equal (a refused build's file is left as it is;
        this harness deletes nothing); an existing dst is reused only if its SHA-256 is want. Lanes 0 .. min(n, 2,687) - 1
        are asserted equal to the base's rows, byte for byte. Returns (sha256, built?, the base check)."""
        if os.path.exists(dst):
            h = i_lib.sha256_file(dst)
            return h, False, None if h != want else True
        k = 1
        while os.path.exists("%s.part%d" % (dst, k)):
            k += 1
        part = "%s.part%d" % (dst, k)
        hh = hashlib.sha256()
        e = ESZ[fmt]
        lb = NSCR * e
        nb = min(n, NOBJ)
        base_ok = True
        with open(part, "xb") as f:
            for L0 in range(0, n, CHUNK):
                blk = self.rows(fmt, range(L0, min(n, L0 + CHUNK)), plant)
                if L0 < nb:
                    k = min(nb, L0 + CHUNK) - L0
                    base_ok &= blk[:k * lb] == self.base[fmt][L0 * lb:(L0 + k) * lb]
                hh.update(blk)
                f.write(blk)
        h = hh.hexdigest()
        if h != want:
            return h, False, base_ok          # refused: the .part file stays, never renamed into place
        os.rename(part, dst)
        return h, True, base_ok


# ------------------------------------------------------------------ running the driver

class Proc:
    """One driver process: its stdout written to a file as it comes and kept as lines, READY and TIMED_DONE as events,
    its stderr kept; started by this harness and killed only by its PID. (j_harness's run_proc and i_harness's Worker,
    joined.)"""

    def __init__(self, argv, out_txt, cwd=None, env=None):
        self.argv = [str(x) for x in argv]
        self.lines, self.errs = [], []
        self.ev = {k: threading.Event() for k in ("READY", "TIMED_DONE", "EOF")}
        self.last = time.time()
        self.t0 = time.time()
        self.f = open(out_txt, "xb")
        self.p = subprocess.Popen(self.argv, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, bufsize=0)
        self.pid = self.p.pid
        self.killed = None
        self.t1 = threading.Thread(target=self._rd, daemon=True)
        self.t2 = threading.Thread(target=self._rde, daemon=True)
        self.t1.start()
        self.t2.start()

    def _rd(self):
        for raw in iter(self.p.stdout.readline, b""):
            self.f.write(raw)
            self.f.flush()
            ln = raw.decode("utf-8", "replace").rstrip("\r\n")
            self.lines.append(ln)
            self.last = time.time()
            if ln in self.ev:
                self.ev[ln].set()
        for e in self.ev.values():
            e.set()

    def _rde(self):
        for raw in iter(self.p.stderr.readline, b""):
            self.errs.append(raw.decode("utf-8", "replace").rstrip("\r\n"))

    def wait(self, name, timeout):
        """True when the event came (False on a timeout or the process ending first)."""
        self.ev[name].wait(timeout)
        return name in self.lines

    def send(self, b):
        try:
            self.p.stdin.write(b)
            self.p.stdin.flush()
        except OSError:
            pass

    def kill(self, why):
        if self.p.poll() is None:
            self.killed = why
            self.p.kill()              # by its PID: this harness started it

    def finish(self, timeout):
        try:
            self.p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            self.kill("past %.0f s at its end" % timeout)
            self.p.wait()
        self.t1.join(10)
        self.t2.join(10)
        try:
            self.p.stdin.close()
        except OSError:
            pass
        self.f.close()
        self.rc, self.wall = self.p.returncode, time.time() - self.t0
        return self.parse()

    def parse(self):
        self.rep, self.segs, self.device, self.caps, self.image, self.warmup, self.abort = {}, [], None, None, None, None, None
        self.loads, self.reopen_lines, self.partial = [], [], []
        for ln in self.lines:
            if ln.startswith("REPORT "):
                k, _, v = ln[7:].partition(" ")
                self.rep[k] = v
            elif ln.startswith("seg "):
                w = ln.split()
                kv = {w[i]: w[i + 1] for i in range(3, len(w) - 1) if w[i] in ("flags", "bus", "call_ns", "calls",
                                                                                "call_max_ns", "marked")}
                self.segs.append({"run": int(w[1]), "seg": int(w[2]), "flags": int(kv.get("flags", "0"), 16),
                                  "bus": int(kv.get("bus", "0"), 16), "call_ns": int(kv.get("call_ns", "-1")),
                                  "calls": int(kv.get("calls", "1")), "marked": int(kv.get("marked", "0")),
                                  "lanes": [int(x) for x in w[w.index("lanes") + 1:]] if "lanes" in w else []})
            elif ln.startswith("partial "):
                self.partial.append(ln)
            elif ln.startswith("device "):
                self.device = ln[7:]
            elif ln.startswith("caps "):
                self.caps = ln[5:]
            elif ln.startswith("image "):
                self.image = ln[6:]
            elif ln.startswith("warmup "):
                self.warmup = ln
            elif ln.startswith("ABORT "):
                self.abort = ln[6:]
            elif ln.startswith("load "):
                self.loads.append(ln[5:])
            elif ln.startswith("reopen "):
                self.reopen_lines.append(ln)
        return self


def rep_int(P, k, default=None):
    try:
        return int(P.rep[k])
    except (KeyError, ValueError, AttributeError):
        return default


def seg_line_key(s):
    """A seg line's content less its times: j_run's and n_run's lines are held equal on this."""
    return (s["run"], s["seg"], s["flags"], s["bus"], s["marked"], tuple(s["lanes"]))


# ------------------------------------------------------------------ the card's run folder (j_harness's, for N)

def gp_paths(root):
    p = {"root": root, "in": os.path.join(root, "in"), "build": os.path.join(root, "build"),
         "logs": os.path.join(root, "logs"), "out": os.path.join(root, "out"), "work": os.path.join(root, "work")}
    for k in ("logs", "out", "work"):
        os.makedirs(p[k], exist_ok=True)
    return p


def attempt_dir(out, name):
    """A mode's own output folder, out/<name>.<NNN>, the next free number (j_harness's)."""
    k = 1
    while os.path.exists(os.path.join(out, "%s.%03d" % (name, k))):
        k += 1
    d = os.path.join(out, "%s.%03d" % (name, k))
    os.makedirs(d)
    return d, os.path.basename(d)


def latest_json(out, name, fn):
    ks = sorted(int(x.rsplit(".", 1)[1]) for x in os.listdir(out) if x.startswith(name + ".") and
                x.rsplit(".", 1)[1].isdigit() and os.path.isfile(os.path.join(out, x, fn)))
    if not ks:
        raise SystemExit("no out/%s.NNN holds %s: run that mode first" % (name, fn))
    d = os.path.join(out, "%s.%03d" % (name, ks[-1]))
    j = json.load(open(os.path.join(d, fn), "rb"))
    j["_dir"] = os.path.basename(d)
    return j


def expected_check(folder, exp_name="EXPECTED.sha256"):
    """Every listed file carries its SHA-256, and no file under the folder is unlisted (m_lib's): (listed, bad,
    unlisted)."""
    exp = {}
    for ln in read(os.path.join(folder, exp_name)).decode("ascii").splitlines():
        if ln.strip():
            h, rel = ln.split(None, 1)
            exp[rel.strip().lstrip("*")] = h
    bad = [rel for rel, h in sorted(exp.items()) if not os.path.isfile(os.path.join(folder, rel)) or
           i_lib.sha256_file(os.path.join(folder, rel)) != h]
    have = set()
    for dp, _dn, fns in os.walk(folder):
        for fn in fns:
            rel = os.path.relpath(os.path.join(dp, fn), folder).replace("\\", "/")
            if rel != exp_name:
                have.add(rel)
    return len(exp), bad, sorted(have - set(exp))


def device_fields(line):
    """The device line's fields (j_harness's device_fields; backend_hip.cpp's format at 9e8ff270)."""
    d = {"name": None}
    if not line or not line.startswith("cft hip: "):
        return d
    head, _, rest = line.partition(" = ")
    d["artifact"] = head[len("cft hip: "):]
    d["name"] = rest.split(" (", 1)[0]
    d["arch"] = rest.split(" (", 1)[1].split(",", 1)[0] if " (" in rest else None
    d["platform"] = rest.split("HIP platform ", 1)[1].split(",", 1)[0] if "HIP platform " in rest else None
    d["visible"] = rest.split("; of ", 1)[1].split(" visible", 1)[0] if "; of " in rest else None
    d["cvd"] = rest.split("CUDA_VISIBLE_DEVICES=", 1)[1].split(";", 1)[0].split(",", 1)[0] if "CUDA_VISIBLE_DEVICES=" in \
        rest else None
    d["hip_arch"] = rest.split("HIP_ARCH ", 1)[1].split(",", 1)[0] if "HIP_ARCH " in rest else None
    return d


class Gpu:
    """The card's context for one mode: the lock, nvidia-smi (before and after each run, and every 10 s during it), the
    process list and n_run's runs, all inside cft-gpu (j_harness's Gpu, extended). With --desktop-test the same code runs
    on the desktop's software executor: no lock, no nvidia-smi, no ps, no artifact and no expected device, and every
    size, flight and threshold the test options set (a functional test of the harness, never a measurement)."""

    def __init__(self, a, p, log, plan):
        self.a, self.p, self.log, self.plan = a, p, log, plan
        self.test = bool(a.desktop_test)
        self.nrun = a.nrun if a.nrun else os.path.join(p["build"], "n_run")
        self.env = dict(os.environ)
        if not self.test:
            for k, v in (("CUDA_DEVICE_ORDER", "PCI_BUS_ID"), ("CUDA_VISIBLE_DEVICES", a.cuda_visible),
                         ("CFT_HIP_INFO", "1")):
                if not v:
                    raise SystemExit("--cuda-visible is required")
                self.env[k] = v
        self.held = None
        self.abort = float(a.test_abort_ms) if a.test_abort_ms else ABORT_MS
        self.rscale = float(a.test_r_scale) if a.test_r_scale else 1.0
        self.chunk = int(a.test_chunk) if a.test_chunk else CHUNK
        self.median_ref = {f: float(a.test_median_ref_ms) for f in FMTS} if a.test_median_ref_ms else dict(MEDIAN_REF)
        self.reopen_slow = float(a.test_reopen_slow) if a.test_reopen_slow else REOPEN_SLOW
        if self.test:
            log.w("DESKTOP TEST: the card's mode on the desktop's software executor (no lock, no nvidia-smi, no artifact); "
                  "every time and rate below is a functional test's, never a measurement (abort %g ms, R thresholds x %g, "
                  "chunk %d, reopen-slow %g)" % (self.abort, self.rscale, self.chunk, self.reopen_slow))

    def rel(self, path):
        return os.path.relpath(path, self.p["root"]).replace("\\", "/")

    def lock_take(self, label):
        if self.test:
            self.log.w("lock (%s): skipped, desktop test" % label)
            return
        import fcntl
        if not os.path.isfile(self.a.lock):
            raise SystemExit("the lock file %s does not exist: refused (this harness never creates it)" % self.a.lock)
        fd = os.open(self.a.lock, os.O_RDONLY)
        t0 = time.time()
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.time() - t0 > float(self.a.lock_wait):
                    os.close(fd)
                    raise SystemExit("the lock is held by another process after %s s: refused" % self.a.lock_wait)
                time.sleep(1.0)
        self.held = fd
        self.log.w("lock taken (%s) at %s, after %.1f s" % (label, time.strftime("%H:%M:%S"), time.time() - t0))

    def lock_drop(self, label):
        if self.test or self.held is None:
            return
        import fcntl
        fcntl.flock(self.held, fcntl.LOCK_UN)
        os.close(self.held)
        self.held = None
        self.log.w("lock released (%s) at %s" % (label, time.strftime("%H:%M:%S")))

    SMI_Q = "index,name,memory.used,memory.total,utilization.gpu,temperature.gpu,clocks.sm,clocks.mem,power.draw,pstate"

    def smi_raw(self):
        """One nvidia-smi --query-gpu reading of the given index, with this process's monotonic clock before and after
        (ns, the driver's clock on Linux: CLOCK_MONOTONIC)."""
        tb = time.monotonic_ns()
        if self.test:
            return {"tb": tb, "ta": time.monotonic_ns(), "line": "desktop-test", "rc": 0, "mem": 0, "util": 0,
                    "name": "desktop-test", "temp": "-", "sm_mhz": "-", "mem_mhz": "-", "power": "-", "pstate": "-"}
        try:
            r = subprocess.run(["nvidia-smi", "--query-gpu=" + self.SMI_Q, "--format=csv,noheader,nounits", "-i",
                                str(self.a.smi_index)], capture_output=True, text=True, timeout=60)
            line, rc = r.stdout.strip(), r.returncode
        except (OSError, subprocess.TimeoutExpired) as e:
            line, rc = "error: %s" % e, -1
        d = {"tb": tb, "ta": time.monotonic_ns(), "line": line, "rc": rc}
        w = [x.strip() for x in line.split(",")]
        try:
            d.update({"index": int(w[0]), "name": w[1], "mem": int(w[2]), "mem_total": int(w[3]), "util": int(w[4]),
                      "temp": w[5], "sm_mhz": w[6], "mem_mhz": w[7], "power": w[8], "pstate": w[9]})
        except (IndexError, ValueError):
            d.update({"name": None, "mem": None, "util": None})
        return d

    def smi(self, tag, settle=0.0):
        if settle and not self.test:
            time.sleep(settle)
        d = self.smi_raw()
        self.log.w("nvidia-smi %s: %s" % (tag, d["line"]))
        return d

    def smi_ok(self, d):
        """J2's thresholds (the lead's idle readings): memory used at most --mem-max-mib, utilisation at most
        --util-max; a desktop test has none."""
        if self.test or self.a.mem_max_mib is None:
            return True
        return d.get("mem") is not None and d["mem"] <= float(self.a.mem_max_mib) and d.get("util") is not None and \
            d["util"] <= float(self.a.util_max)

    def ps(self):
        """Every other process whose command looks like GPU work, this harness and its parent excluded (j_harness's)."""
        if self.test:
            return []
        r = subprocess.run(["ps", "-eo", "pid,ppid,etimes,pcpu,comm", "--no-headers"], capture_output=True, text=True,
                           timeout=60)
        mine = {os.getpid(), os.getppid()}
        hits = []
        for ln in r.stdout.splitlines():
            w = ln.split(None, 4)
            if len(w) < 5 or int(w[0]) in mine:
                continue
            comm = w[4].strip()
            if any(k in comm for k in ("n_run", "j_run", "i_run", "device-test", "hip-test", "hip_test", "hip-corpus",
                                       "cft-", "seqrun", "nvcc", "cicc", "ptxas", "hipcc", "cudafe", "m1h")):
                hits.append("%s %s cpu %s%% up %s s" % (w[0], comm, w[3], w[2]))
        self.log.w("processes like GPU work, other than this harness: %s" % (hits if hits else "none"))
        return hits

    def argv(self, mode, prefix_rel, extra):
        a = [self.nrun, mode, "--depth", str(DEPTH), "--out", prefix_rel]
        if not self.test:
            a += ["--artifact", "hip:0", "--expect-device", self.a.expect_device]
        return a + list(extra)


class Sampler(threading.Thread):
    """nvidia-smi every `period` seconds into a TSV (the card's memory, utilisation, temperature, clocks, power, state),
    with this process's monotonic clock before and after each reading (DEBRIS-N's plan: the card's memory every 10 s;
    N3's temperature and clocks every 60 s are its every sixth row)."""

    def __init__(self, G, path, period=10.0):
        super().__init__(daemon=True)
        self.G, self.path, self.period = G, path, period
        self.stop_ev = threading.Event()
        self.rows = []

    def run(self):
        with open(self.path, "x", encoding="ascii", newline="\n") as f:
            f.write("tb_ns\tta_ns\tlocal\tmem_mib\tutil\ttemp\tsm_mhz\tmem_mhz\tpower_w\tpstate\trc\n")
            nxt = time.monotonic()
            while not self.stop_ev.is_set():
                d = self.G.smi_raw()
                self.rows.append(d)
                f.write("%d\t%d\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n" % (
                    d["tb"], d["ta"], time.strftime("%Y-%m-%d %H:%M:%S"), d.get("mem"), d.get("util"), d.get("temp"),
                    d.get("sm_mhz"), d.get("mem_mhz"), d.get("power"), d.get("pstate"), d.get("rc")))
                f.flush()
                nxt += self.period
                self.stop_ev.wait(max(0.0, nxt - time.monotonic()))

    def stop(self):
        self.stop_ev.set()
        self.join(120)


def handles_of(rows, full_lanes):
    """From a calls file (the driver's clock): each handle's first full call's end, from which its scratch pool is at its
    working size, and each reopen's start (reopen j starts handle j)."""
    full_end, reopen_t0 = {}, {}
    for r in rows:
        if r["kind"] == "call" and int(r["lanes"]) == full_lanes and int(r["handle"]) not in full_end:
            full_end[int(r["handle"])] = int(r["t0_ns"]) + int(r["ns"])
        elif r["kind"] == "reopen":
            reopen_t0[int(r["k"])] = int(r["t0_ns"])
    return full_end, reopen_t0


UNJUDGED_S = 30.0          # a handle that lives this long with no readable sample cannot be judged: the run is void


def memory_beyond(samples, rows, t_done, full_lanes):
    """The validity rule on the card's memory (the plan's, with the lead's ruling of 2026-11-30 on the run's own: the
    scratch pool grows on demand to the largest launch, backend_hip.cpp at 9e8ff270 lines 1927-1938, so an 8-lane
    warm-up leaves it small). Each handle's own memory is the first 10-s sample whose reading starts after that handle's
    first full call ends (the calls file's times); from that baseline to the handle's end (the next reopen's start, or
    TIMED_DONE) every later sample's memory used beyond it is at most 64 MiB. Samples before a handle's baseline, or inside
    a reopen, are not judged. Returns (the largest beyond, the samples judged, the failures, the baselines, the handles
    that lived over 30 s with no readable sample)."""
    full_end, reopen_t0 = handles_of(rows, full_lanes)
    base, judged, fails, worst, nobase = {}, 0, [], None, []
    for h in sorted(full_end):
        end = reopen_t0.get(h + 1, t_done)
        life = [x for x in samples if x["tb"] >= full_end[h] and x["ta"] <= end]
        readable = [x for x in life if x.get("mem") is not None]
        if not readable:
            if (end - full_end[h]) / 1e9 > UNJUDGED_S:
                nobase.append(h)
            continue
        base[h] = readable[0]["mem"]
        for x in readable[1:]:
            judged += 1
            b = x["mem"] - base[h]
            worst = b if worst is None else max(worst, b)
            if b > MEM_BEYOND_MIB:
                fails.append((x["tb"], x["mem"], base[h], h))
    return worst, judged, fails, base, nobase


def run_rate(G, tag, od, image, runs, init, n, extra, timeout_s):
    """One n_run in mode rate inside the lock: nvidia-smi before, the sampler, READY, the run's own memory at READY,
    'G', TIMED_DONE, 'Q', nvidia-smi after. Returns a dict of everything the validity rules and the rates need."""
    pre = os.path.join(od, tag)
    argv = G.argv("rate", G.rel(pre), ["--image", G.rel(image), "--runs", G.rel(runs), "--init", G.rel(init), "--lanes",
                                       str(n), "--seg-steps", str(S1)] + list(extra))
    res = {"tag": tag, "argv": " ".join(str(x) for x in argv[1:])}
    G.lock_take(tag)
    try:
        sb = G.smi("before " + tag)
        G.ps()
        P = Proc(argv, pre + ".stdout.txt", cwd=G.p["root"], env=G.env)
        ok_ready = P.wait("READY", 1800)
        samp = Sampler(G, pre + ".smi.tsv")
        ready = G.smi_raw()
        t_go = time.monotonic_ns()
        if ok_ready:
            samp.start()
            P.send(b"G")
            if not P.wait("TIMED_DONE", timeout_s):
                P.kill("no TIMED_DONE within %.0f s" % timeout_s)
            t_done = time.monotonic_ns()
            samp.stop()
            P.send(b"Q")
        else:
            t_done = time.monotonic_ns()
            P.kill("no READY within 1800 s") if P.p.poll() is None else None
        P.finish(900)
        sa = G.smi("after " + tag, settle=2.0)
    finally:
        G.lock_drop(tag)
    res.update({"P": P, "pre": pre, "smi_before": sb, "smi_after": sa, "ready": ready, "t_go": t_go, "t_done": t_done,
                "samples": samp.rows, "ready_ok": ok_ready})
    return res


def run_mode(G, tag, od, image, runs, init, n, extra, watchdog_s=180):
    """One n_run in mode run (its lines as they come), inside the lock with nvidia-smi before and after."""
    pre = os.path.join(od, tag)
    argv = G.argv("run", G.rel(pre), ["--image", G.rel(image), "--runs", G.rel(runs), "--init", G.rel(init), "--lanes",
                                      str(n), "--seg-steps", str(S1)] + list(extra))
    G.lock_take(tag)
    try:
        sb = G.smi("before " + tag)
        G.ps()
        P = Proc(argv, pre + ".stdout.txt", cwd=G.p["root"], env=G.env)
        while P.p.poll() is None:
            time.sleep(0.2)
            if time.time() - P.last > watchdog_s:
                P.kill("no output for %.0f s" % watchdog_s)
        P.finish(120)
        sa = G.smi("after " + tag, settle=2.0)
    finally:
        G.lock_drop(tag)
    P.pre, P.smi_before, P.smi_after = pre, sb, sa
    G.log.w("run %s: exit %s%s, wall %.1f s; device %s; segments %s, calls %s, timed %s, marks %s; call max %.1f ms%s" % (
        tag, P.rc, (" KILLED " + P.killed) if P.killed else "", P.wall, "line" if P.device and P.device != "none" else
        P.device, P.rep.get("segments"), P.rep.get("calls"), P.rep.get("timed_calls"), P.rep.get("marks"),
        rep_int(P, "call_max_ns", 0) / 1e6, (" ABORT " + P.abort) if P.abort else ""))
    if P.rc not in (0, 6):
        G.log.w("  stderr: %s" % " | ".join(P.errs[-4:]))
    return P


def evaluate(G, res, n, nsegs, init_ok, n0_line, fmt):
    """A rate run's figures and validity (DEBRIS-N's plan, "The statistic" and "Validity"): R = the timed region's steps x
    15 s / its wall time, X = N R; valid when the device line is N0's (and every reopen's the first's), the INIT's SHA-256
    the desktop's, nvidia-smi within the thresholds before and after, the memory beyond the run's own at most 64 MiB in
    every sample, and exit 0."""
    P = res["P"]
    tseg = rep_int(P, "timed_segments", 0)
    wall = (rep_int(P, "timed_end_ns", 0) - rep_int(P, "timed_start_ns", 0)) / 1e9
    R = tseg * S1 * H_STEP / wall if wall > 0 and tseg else None
    rows = calls_rows(res["pre"] + ".calls.tsv") if os.path.isfile(res["pre"] + ".calls.tsv") else []
    calls = [r for r in rows if r["kind"] == "call"]
    tcalls = rep_int(P, "timed_calls", 0)
    reopens = rep_int(P, "reopens", 0)
    worst, judged, mfails, base, nobase = (None, 0, [], {}, [])
    if res["ready_ok"] and not G.test:
        worst, judged, mfails, base, nobase = memory_beyond(res["samples"], rows, res["t_done"], G.chunk)
    fails = []
    if not G.test and P.device != n0_line:
        fails.append("device")
    if rep_int(P, "reopen_line_mismatches", 0) or rep_int(P, "reopen_caps_mismatches", 0):
        fails.append("reopen_device")
    if not init_ok:
        fails.append("init")
    if not G.smi_ok(res["smi_before"]):
        fails.append("smi_before")
    if not G.smi_ok(res["smi_after"]):
        fails.append("smi_after")
    if mfails:
        fails.append("memory_beyond")
    if nobase:
        fails.append("memory_unjudged (handles %s)" % nobase)
    if rep_int(P, "median_stop", 0):
        fails.append("median_stop")
    if P.rc != 0:
        fails.append("exit %s%s" % (P.rc, (" " + P.killed) if P.killed else ""))
    if rep_int(P, "segments", -1) != sum(nsegs):
        fails.append("segments %s of %d" % (P.rep.get("segments"), sum(nsegs)))
    marks = []
    mp = res["pre"] + ".marks.bin"
    if os.path.isfile(mp) and os.path.getsize(mp):
        ml = marks_list(read(mp), NSCR, ESZ[fmt])
        marks = [(r, s, l) for (r, s, l, _a, _b) in ml]
    out = {"tag": res["tag"], "lanes": n, "rc": P.rc, "killed": P.killed, "abort": P.abort, "R": R,
           "X": n * R if R else None, "wall_s": wall, "timed_segments": tseg, "steps": tseg * S1,
           "flight_steps": sum(nsegs), "timed_calls": tcalls, "calls": rep_int(P, "calls"),
           "call_max_ms": rep_int(P, "call_max_ns", 0) / 1e6, "call_min_ms": rep_int(P, "call_min_ns", 0) / 1e6,
           "median16_ms": rep_int(P, "median16_ns", -1) / 1e6, "warmup_ms": rep_int(P, "warmup_ns", 0) / 1e6,
           "reopens": reopens, "reopens_slow": rep_int(P, "reopens_slow", 0),
           "reopen_s_total": rep_int(P, "reopen_ns_total", 0) / 1e9,
           "reopen_storm": bool(tcalls and reopens > STORM * tcalls), "marks": marks,
           "median_stop": rep_int(P, "median_stop", 0), "median_limit_ms": P.rep.get("median_limit_ms"),
           "mem_beyond_max_mib": worst, "mem_samples_judged": judged, "mem_baselines": base,
           "smi_before": res["smi_before"].get("line"), "smi_after": res["smi_after"].get("line"),
           "device": P.device, "failed": fails, "valid": not fails, "seg_sha256": P.rep.get("seg_sha256"),
           "calls_sha256": P.rep.get("calls_sha256"), "argv": res["argv"], "partial_R": None,
           "utc_start": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(time.time() - P.wall)),
           "utc_end": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime())}
    if P.rc == 6 and calls:
        # the part it flew: whole segments to the end of the last whole segment's last call
        done = rep_int(P, "segments", 0)
        if done:
            segk = {}
            for r in calls:
                segk.setdefault((int(r["run"]), int(r["seg"])), []).append(int(r["t0_ns"]) + int(r["ns"]))
            ends = sorted(max(v) for v in segk.values())
            t_last = ends[done - 1] if len(ends) >= done else ends[-1]
            w2 = (t_last - rep_int(P, "timed_start_ns", 0)) / 1e9
            out["partial_R"] = done * S1 * H_STEP / w2 if w2 > 0 else None
    G.log.w("RUN %s: %d lanes, R %s, X %s obj-s/s; %s steps in %.2f s; %d calls (largest %.1f ms, median of the first 16 "
            "%.1f ms%s), %d reopens (%.2f s)%s; marks %d; memory beyond the run's own at most %s MiB over %d samples; %s" % (
                res["tag"], n, "%.4f" % R if R else "-", "%.1f" % (n * R) if R else "-", out["steps"], wall, tcalls,
                out["call_max_ms"], out["median16_ms"], ("; MEDIAN STOP: over %s ms" % out["median_limit_ms"])
                if out["median_stop"] else "", reopens, out["reopen_s_total"],
                " REOPEN STORM" if out["reopen_storm"] else "", len(marks), worst, judged,
                "VALID" if out["valid"] else "VOID: " + ", ".join(fails)))
    return out


# ------------------------------------------------------------------ the card's modes (cft-gpu; standard library only)

def gp_open(a, name, crit):
    p = gp_paths(os.path.abspath(a.root))
    log = i_lib.Log(p["logs"], name, SCRIPT, [crit], keep_dir=None, modules=MODULES)
    n, bad, unl = expected_check(p["in"])
    if not log.check(n > 0 and not bad and not unl, "B0 the %d staged files carry the SHA-256 of in/EXPECTED.sha256 (%d "
                     "differ or are missing%s; %d unlisted)" % (n, len(bad), (": " + ", ".join(bad[:5])) if bad else "",
                                                               len(unl))):
        sys.exit(log.close() or 1)
    plan = json.load(open(os.path.join(p["in"], "plan.json"), "rb"))
    return p, log, plan


def pop_of(p, plan):
    return Pop({f: os.path.join(p["in"], plan["base"][f]["path"]) for f in FMTS},
               os.path.join(p["in"], plan["copies"]["path"]))


def init_for(G, pop, fmt, n, plant=None, tag=None):
    """The INIT of n lanes at fmt in work/, built here and checked against the desktop's SHA-256 before any use."""
    want = G.plan["init_sha256"][fmt].get(str(n))
    if want is None:
        raise SystemExit("no SHA-256 from the desktop for %d lanes at %s: refused" % (n, fmt))
    dst = os.path.join(G.p["work"], tag or "init-%s-%d.bin" % (fmt, n))
    t0 = time.time()
    h, built, base_ok = pop.build(fmt, n, dst, want, plant)
    ok = h == want and base_ok is not False
    G.log.check(ok, "N0(e) the INIT of %d lanes at %s (%s): SHA-256 %s, the desktop's %s%s; lanes 0 to %d the base's: %s; "
                "%.1f s" % (n, fmt, "built" if built else ("reused" if h == want else "REFUSED"), h, want,
                            "" if h == want else " (DIFFERENT: the driver is not started)", min(n, NOBJ) - 1,
                            "checked" if base_ok else ("unchanged, checked at its build" if base_ok is None else "NO"),
                            time.time() - t0))
    return dst, ok


def n0_info(p):
    d = latest_json(p["out"], "n0", "n0.json")
    if not d.get("pass"):
        raise SystemExit("N0's card half did not pass: nothing more runs on the card")
    return d


def nrun_is_n0s(G, n0):
    """Every later mode runs the n_run N0's card half built and checked: its SHA-256 is n0.json's, or the mode stops."""
    h = i_lib.sha256_file(G.nrun if os.path.isfile(G.nrun) else G.nrun + ".exe")
    if not G.log.check(h == n0["n_run_sha256"], "n_run %s is N0's build (%s, out/%s)" % (h, n0["n_run_sha256"], n0["_dir"])):
        sys.exit(G.log.close() or 1)
    return h


GPU_N0_CRIT = """gpu-n0: N0's card half (cft-gpu, the lead's run; DEBRIS-N's plan, gate N0), every criterion fixed before the data:
 B0 every staged file carries its SHA-256 (in/EXPECTED.sha256), and no file is unlisted;
 B1 python3, flock, nvidia-smi, make, tar and sha256sum present; every n_run starts with CUDA_DEVICE_ORDER=PCI_BUS_ID,
    CUDA_VISIBLE_DEVICES=<given> and CFT_HIP_INFO=1;
 N0(f) the build: tests/build_n.sh gpu with HIP=1 HIP_PLATFORM=nvidia and HIP_ROOT, HIP_ARCH and HIP_CUDA as given,
    libcft.a from the staged archive (9e8ff270) in <root>/build (hip-symcheck passing), n_run linked with the
    Makefile's NVIDIA libraries: "BUILD PASS (gpu)", every compiled source's SHA-256 printed, the n_run.c compiled the
    staged one;
 then inside the lock for each run, nvidia-smi read before and after and the processes listed, the controls first:
 C-N4 (control) n_run run --expect-device <another card's name> on hip:0: exit 5, a device line, no image line (stopped
    before any image loads);
 C-N5 (control) the INIT of 8,192 lanes at binary64 built with lane 5,000's x one unit in the last place up: its SHA-256
    differs from the desktop's, so it is refused and no driver starts;
 C-N3 (control) n_run rate at 8,192 lanes (binary64, --chunk 2048, --warmup-lanes 8, --abort-ms 1): exit 6 after its
    first timed call (REPORT calls 2, timed_calls 1), its provenance's status ABORTED;
 N0(f) n_run load on hip:0 at depth 512 with --expect-device <the given name>: both images CFT_OK, each the staged
    SHA-256; the device line's name exactly the given one, "of 1 visible", CUDA_VISIBLE_DEVICES the given value, HIP
    platform nvidia, HIP_ARCH the given value; cft_get_caps: backend hip, seq_features 0x7ff1f, max_scratch 512;
    nvidia-smi's index names the given device before and after;
 N0(e) each INIT built here (8,192 lanes at binary64 and binary256) has the desktop's SHA-256, and its lanes 0 to 2,686
    equal DEBRIS-M's base byte for byte;
 N0(b) at each format, 8,192 lanes of the population for the first 40 steps from T_s (s = 1, depth 512, --keep-every 40,
    --warmup-lanes 8, --abort-ms 1000, mode run): --chunk 1024 gives the --chunk 2048 run's .seg.bin and .marks.bin byte
    for byte, and the same flags, bus and marks on every segment line;
 N0(c) at each format, the same with --chunk 2048 --reopen-every 16 in mode rate: its .seg.bin and .marks.bin equal the
    --chunk 2048 run's byte for byte; its reopens are 9 (after segment calls 16, 32, ..., 144 of 160), every one's device
    line and caps the first open's;
 an early N-anchor, stated here: lanes 0 to 2,686 of the --chunk 2048 run's 40-step record equal DEBRIS-M's piece 0
    (G64 or G256 p0000.a01.seg.bin, staged as ref/anchor-<fmt>.seg.bin) byte for byte, states and lane bytes;
 validity of every run: its device line is the load's (N0(f)), nvidia-smi within --mem-max-mib and --util-max before and
    after when given, and no call past 1,000 ms after the warm-up (an exit 6 other than C-N3's fails N0).
 N0's card half passes when every check passes; out/n0.NNN/n0.json then holds the device line and n_run's SHA-256."""


def gpu_n0(a):
    p, log, plan = gp_open(a, "gpu_n0", GPU_N0_CRIT)
    G = Gpu(a, p, log, plan)
    od, sub = attempt_dir(p["out"], "n0")
    log.w("this attempt's outputs: out/%s" % sub)
    import shutil
    tools = {t: shutil.which(t) for t in ("python3", "flock", "nvidia-smi", "make", "tar", "sha256sum")}
    log.check(G.test or all(tools.values()), "B1 tools: %s" % ", ".join("%s %s" % kv for kv in sorted(tools.items())))
    log.w("B1 python %s; environment for n_run: %s" % (sys.version.split()[0], "desktop test" if G.test else
          "CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=%s CFT_HIP_INFO=1" % a.cuda_visible))
    if not G.test:
        env = dict(os.environ)
        env.update({"HIP": "1", "HIP_PLATFORM": "nvidia", "HIP_ROOT": a.hip_root, "HIP_ARCH": a.hip_arch,
                    "HIP_CUDA": a.hip_cuda})
        P = Proc(["bash", os.path.join(p["in"], "tests", "build_n.sh"), "gpu", p["build"],
                  os.path.join(p["in"], "cft-fp256-9e8ff270.tar"), os.path.join(p["in"], "tests")],
                 os.path.join(od, "build.txt"), env=env)
        P.finish(7200)
        for ln in P.lines + P.errs:
            log.w("  " + ln.replace(p["root"], "<root>"))
        ok = log.check(P.rc == 0 and "BUILD PASS (gpu)" in P.lines and any(
            ln.startswith("B3: tests/n_run.c ") and ln.split()[2] == i_lib.sha256_file(os.path.join(p["in"], "tests",
                                                                                                    "n_run.c"))
            for ln in P.lines), "N0(f) build_n.sh gpu: exit %s, BUILD PASS, n_run.c the staged one" % P.rc)
        if not ok:
            sys.exit(log.close() or 1)
    nsha = i_lib.sha256_file(G.nrun if os.path.isfile(G.nrun) else G.nrun + ".exe")
    log.w("n_run: %s" % nsha)
    pop = pop_of(p, plan)
    nl = int(a.test_n0_lanes) if a.test_n0_lanes else 8192
    c1, c2 = (int(x) for x in (a.test_n0_chunks.split(",") if a.test_n0_chunks else ("1024", "2048")))
    every = int(a.test_n0_every) if a.test_n0_every else 16
    imgs = {f: os.path.join(p["in"], plan["images"][f]["path"]) for f in FMTS}
    f40 = {f: os.path.join(p["in"], plan["runs"][f]["f40"]["path"]) for f in FMTS}
    res = {"desktop_test": G.test, "n_run_sha256": nsha, "lanes": nl}
    # C-N4
    i8 = {}
    for f in FMTS:
        i8[f], ok = init_for(G, pop, f, nl)
        if not ok:
            sys.exit(log.close() or 1)
    if G.test:
        argv = [G.nrun, "run", "--depth", str(DEPTH), "--expect-device", a.other_device, "--out",
                G.rel(os.path.join(od, "cn4"))]
    else:
        argv = [G.nrun, "run", "--artifact", "hip:0", "--depth", str(DEPTH), "--expect-device", a.other_device, "--out",
                G.rel(os.path.join(od, "cn4"))]
    argv += ["--image", G.rel(imgs["fp64"]), "--runs", G.rel(f40["fp64"]), "--init", G.rel(i8["fp64"]), "--lanes", str(nl)]
    G.lock_take("cn4")
    try:
        P = Proc(argv, os.path.join(od, "cn4.stdout.txt"), cwd=p["root"], env=G.env)
        P.finish(300)
    finally:
        G.lock_drop("cn4")
    log.check(P.rc == 5 and P.device is not None and P.image is None, "C-N4 (control) --expect-device \"%s\": exit %s, "
              "device line %s, image line %s: stopped before any image loads, as it must" % (
                  a.other_device, P.rc, "present" if P.device else "absent", P.image is not None))
    # C-N5 (a desktop test's size holds no lane 5,000: its last lane stands in)
    want = plan["init_sha256"]["fp64"][str(nl)]
    dst = os.path.join(p["work"], "cn5-init-fp64-%d.bin" % nl)
    pl = (plan["cn5"]["lane"] if plan["cn5"]["lane"] < nl else nl - 1, plan["cn5"]["word"])
    h, built, _b = pop.build("fp64", nl, dst, want, plant=pl)
    log.check(h != want and not built and not os.path.exists(dst), "C-N5 (control) the INIT with lane %d's word %d one "
              "unit in the last place up: SHA-256 %s against the desktop's %s: refused before any driver starts, as it "
              "must" % (pl[0], pl[1], h[:16], want[:16]))
    # C-N3
    od3 = os.path.join(od, "cn3")
    os.makedirs(od3)
    r3 = run_rate(G, "cn3", od3, imgs["fp64"], f40["fp64"], i8["fp64"], nl,
                  ["--keep-every", str(KEEP), "--warmup-lanes", str(WARMUP), "--abort-ms", "1", "--chunk", str(c2)], 900)
    P3 = r3["P"]
    pv = prov_read(r3["pre"] + ".prov.txt") if os.path.isfile(r3["pre"] + ".prov.txt") else {}
    log.check(P3.rc == 6 and rep_int(P3, "calls") == 2 and rep_int(P3, "timed_calls") == 1 and
              pv.get("status", "").startswith("ABORTED"), "C-N3 (control) --abort-ms 1: exit %s, calls %s, timed calls %s, "
              "provenance %r: stopped after its first timed call, as it must" % (
                  P3.rc, P3.rep.get("calls"), P3.rep.get("timed_calls"), pv.get("status", "")[:80]))
    # N0(f): the loads, the device line, the caps
    argv = G.argv("load", G.rel(os.path.join(od, "load")), [])
    for f in FMTS:
        argv += ["--image", G.rel(imgs[f])]
    G.lock_take("load")
    try:
        sb = G.smi("before load")
        G.ps()
        P = Proc(argv, os.path.join(od, "load.stdout.txt"), cwd=p["root"], env=G.env)
        P.finish(300)
        sa = G.smi("after load", settle=2.0)
    finally:
        G.lock_drop("load")
    good = [x for x in P.loads if " status CFT_OK " in x and x.split()[2] in (IMG_SHA["fp64"], IMG_SHA["fp256"])]
    log.check(P.rc == 0 and len(good) == 2, "N0(f) both images load at depth 512: %d of 2 CFT_OK with the staged SHA-256, "
              "exit %s" % (len(good), P.rc))
    df = device_fields(P.device)
    if G.test:
        log.w("N0(f) device line: %s (desktop test: the software executor prints none)" % P.device)
    else:
        log.check(df["name"] == a.expect_device and df.get("visible") == "1" and df.get("cvd") == a.cuda_visible and
                  df.get("platform") == "nvidia" and df.get("hip_arch") == a.hip_arch,
                  "N0(f) device line: name %r, arch %s, %s visible, CUDA_VISIBLE_DEVICES %s, platform %s, HIP_ARCH %s" % (
                      df["name"], df.get("arch"), df.get("visible"), df.get("cvd"), df.get("platform"), df.get("hip_arch")))
        log.check(sb.get("name") == a.expect_device and sa.get("name") == a.expect_device,
                  "N0(f) nvidia-smi index %s names %r before and %r after" % (a.smi_index, sb.get("name"), sa.get("name")))
    cw = (P.caps or "").split()
    log.check(len(cw) >= 6 and cw[1] == ("software" if G.test else "hip") and cw[3] == "0x7ff1f" and cw[5] == str(DEPTH),
              "N0(f) caps: %s" % P.caps)
    line0 = P.device
    res["device"] = line0
    # N0(b) and N0(c), at each format
    anchor = {f: read(os.path.join(p["in"], plan["anchor"][f]["path"])) for f in FMTS}
    for f in FMTS:
        e = ESZ[f]
        base = ["--keep-every", str(KEEP), "--warmup-lanes", str(WARMUP), "--abort-ms", "%g" % G.abort]
        Pb = run_mode(G, "n0b-%s-c%d" % (f, c2), od, imgs[f], f40[f], i8[f], nl, base + ["--chunk", str(c2)])
        Pa = run_mode(G, "n0b-%s-c%d" % (f, c1), od, imgs[f], f40[f], i8[f], nl, base + ["--chunk", str(c1)])
        sb_, sa_ = read(Pb.pre + ".seg.bin"), read(Pa.pre + ".seg.bin")
        same = Pb.rc == 0 and Pa.rc == 0 and sb_ == sa_ and read(Pb.pre + ".marks.bin") == read(Pa.pre + ".marks.bin") \
            and [seg_line_key(x) for x in Pb.segs] == [seg_line_key(x) for x in Pa.segs] and len(Pb.segs) == 40
        dev_ok = G.test or (Pb.device == line0 and Pa.device == line0)
        smi_ok = all(G.smi_ok(d) for d in (Pb.smi_before, Pb.smi_after, Pa.smi_before, Pa.smi_after))
        log.check(same and dev_ok and smi_ok, "N0(b) %s, %d lanes, 40 steps: --chunk %d and --chunk %d give the same records "
                  "(%s), marks and segment lines: %s; calls a segment %s and %s; device lines N0(f)'s: %s; nvidia-smi within "
                  "the thresholds: %s" % (f, nl, c1, c2, i_lib.sha256_bytes(sb_)[:16], same,
                                          Pa.segs[0]["calls"] if Pa.segs else "-", Pb.segs[0]["calls"] if Pb.segs else "-",
                                          dev_ok, smi_ok))
        rc = run_rate(G, "n0c-%s-c%d-e%d" % (f, c2, every), od, imgs[f], f40[f], i8[f], nl,
                      base + ["--chunk", str(c2), "--reopen-every", str(every)], 1800)
        Pc = rc["P"]
        sc = read(rc["pre"] + ".seg.bin") if os.path.isfile(rc["pre"] + ".seg.bin") else b""
        ncall = 40 * ((nl + c2 - 1) // c2)
        want_r = (ncall - 1) // every
        same_c = Pc.rc == 0 and sc == sb_ and read(rc["pre"] + ".marks.bin") == read(Pb.pre + ".marks.bin")
        log.check(same_c and rep_int(Pc, "reopens") == want_r and not rep_int(Pc, "reopen_line_mismatches", 1) and
                  not rep_int(Pc, "reopen_caps_mismatches", 1) and (G.test or Pc.device == line0),
                  "N0(c) %s, %d lanes: --reopen-every %d (mode rate) gives the --chunk %d run's records and marks: %s; "
                  "reopens %s (wanted %d), their device lines and caps the first's: %s; reopens' time %.2f s" % (
                      f, nl, every, c2, same_c, Pc.rep.get("reopens"), want_r,
                      not rep_int(Pc, "reopen_line_mismatches", 1) and not rep_int(Pc, "reopen_caps_mismatches", 1),
                      rep_int(Pc, "reopen_ns_total", 0) / 1e9))
        if nl >= NOBJ:
            d, cmpd = anchor_compare(sb_, nl, [TEN], anchor[f], e)
            mk = set(x for s_ in Pb.segs for x in s_["lanes"])
            hard = [x for x in d if x[1] not in mk]
            log.check(cmpd and not hard, "early N-anchor %s: lanes 0 to 2,686 of the --chunk %d run's 40-step record "
                      "against DEBRIS-M's piece 0 (%s, %s): %d lane differences (%d in marked lanes, pending the replay)%s"
                      % (f, c2, ANCHOR_SRC[f], i_lib.sha256_bytes(anchor[f])[:16], len(d), len(d) - len(hard),
                         (": " + str(hard[:6])) if hard else ""))
        else:
            log.w("early N-anchor %s: not run (%d lanes, a desktop test's size)" % (f, nl))
        res[f] = {"seg_sha256": i_lib.sha256_bytes(sb_), "chunk_runs": [Pb.pre, Pa.pre], "reopen_run": rc["pre"]}
    passed = log.fails == 0
    with open(os.path.join(od, "n0.json"), "x", encoding="ascii", newline="\n") as f_:
        json.dump(dict(res, **{"pass": passed, "time": time.strftime("%Y-%m-%d %H:%M:%S %z")}), f_, indent=1, sort_keys=True)
    log.w("N0's card half %s; out/%s/n0.json written" % ("PASS" if passed else "FAIL", sub))
    sys.exit(1 if log.close() else 0)


def flight_of(G, fmt, n):
    """N1's flight (the plan): the hour from T_s (240 one-step segments, 6 records) unless N x 3,600 s / J2's X passes 20
    minutes; then 10 minutes (40 segments, 1 record). A desktop test may force 10 minutes."""
    proj_h = n * 3600.0 / X_J2[fmt]
    if G.a.test_flight == "ten" or proj_h > PROJ_HOUR_MAX_S:
        return "f40", TEN, n * 600.0 / X_J2[fmt], proj_h
    return "f240", HOUR, proj_h, proj_h


def marked_lanes(*rows):
    """The lanes with a mark in any of the runs (a lane with a mark is judged only after the desktop's replay)."""
    return set(m[2] for r in rows for m in (r.get("marks") or []))


def nest_against(G, fmt, row, earlier, e):
    """N-nest on the card: this run's records against every earlier valid run of this format; a difference in a lane
    marked in either run is pending the desktop's replay, not a failure."""
    out = []
    for q in earlier:
        if q["fmt"] != fmt or not q["valid"] or q["tag"] == row["tag"]:
            continue
        a_, b_ = (q, row) if q["lanes"] <= row["lanes"] else (row, q)
        sa_, sb_ = read(a_["pre"] + ".seg.bin"), read(b_["pre"] + ".seg.bin")
        d, common = nest_compare(sa_, a_["lanes"], a_["nsegs"], sb_, b_["lanes"], b_["nsegs"], e)
        mk = marked_lanes(a_, b_)
        hard = [x for x in d if x[1] not in mk]
        G.log.check(not hard and common, "N-nest %s: %s (%d lanes) against %s (%d lanes) at steps %s: %d differences (%d in "
                    "marked lanes, pending the replay)%s" % (fmt, a_["tag"], a_["lanes"], b_["tag"], b_["lanes"], common,
                                                             len(d), len(d) - len(hard), (": " + str(hard[:6])) if hard else ""))
        out.append({"a": a_["tag"], "b": b_["tag"], "steps": common, "diffs": len(d), "pending": len(d) - len(hard)})
    return out


def one_rate_run(G, pop, fmt, n, runs_key, nsegs, tag, od, n0, timeout_s, extra=()):
    """A measured run of N1, N2 or N3: its INIT checked, its draw logged before it starts, the run, its figures. A repeat
    (a tag ending -a2) starts 60 s after the void run ended (on the card), so that a passing holder may leave."""
    if tag.endswith("-a2") and not G.test:
        G.log.w("%s: the repeat waits 60 s" % tag)
        time.sleep(60.0)
    e = ESZ[fmt]
    init, ok = init_for(G, pop, fmt, n)
    lanes, drawn = draw_lanes(n)
    G.log.w("N-draw %s: lanes %s (drawn %s; fixed before the run)" % (tag, lanes, drawn))
    if not ok:
        return {"tag": tag, "fmt": fmt, "lanes": n, "valid": False, "failed": ["init"], "R": None, "X": None, "rc": None,
                "draw": lanes, "nsegs": nsegs, "pre": None, "marks": [], "median_stop": 0, "partial_R": None}
    runs = os.path.join(G.p["in"], G.plan["runs"][fmt][runs_key]["path"])
    img = os.path.join(G.p["in"], G.plan["images"][fmt]["path"])
    opts = ["--keep-every", str(KEEP), "--warmup-lanes", str(WARMUP), "--abort-ms", "%g" % G.abort, "--chunk",
            str(G.chunk), "--reopen-slow", "%g" % G.reopen_slow, "--median-ref-ms", "%g" % G.median_ref[fmt]]
    opts += list(extra)
    res = run_rate(G, tag, od, img, runs, init, n, opts, timeout_s)
    row = evaluate(G, res, n, nsegs, ok, n0["device"], fmt)
    row.update({"fmt": fmt, "draw": lanes, "nsegs": nsegs, "pre": res["pre"], "runs": runs_key,
                "runs_sha256": G.plan["runs"][fmt][runs_key]["sha256"], "init_sha256": G.plan["init_sha256"][fmt][str(n)],
                "image_sha256": IMG_SHA[fmt]})
    return row


GPU_N1_CRIT = """gpu-n1: N1, the sweep (a measurement with no pass condition; its statistics, configurations and sample fixed before
the data in DEBRIS-N's plan, "The measurement", and asserted here):
 sizes 8,192, 16,384, 32,768, 65,536, 131,072 and 262,144 lanes of the population (the first N lanes), at binary64 and then
    binary256 (each format's sizes in that order); one run a configuration;
 the flight: one hour from T_s (240 one-step segments, 6 records: in/runs/<fmt>/f240) unless N x 3,600 s / J2's X (233,407.4
    at binary64, 134,394.9 at binary256) passes 20 minutes, then 10 minutes (40 segments, 1 record: f40, DEBRIS-M's
    piece-0 runs file byte for byte);
 every run: n_run rate, s = 1, depth 512, --chunk 2048, --keep-every 40, --warmup-lanes 8, --abort-ms 1000, --reopen-slow
    1.6 with its guard --median-ref-ms (J0c's 2,048-lane call: 138.67 ms at binary64, 239.68 at binary256; n_run stops,
    exit 7, if the median of the first 16 timed calls exceeds 1.3 times it: 180.3 and 311.6 ms; the lead's ruling of
    2026-11-30, before any card data), on hip:0 with --expect-device; its INIT built here and checked against the
    desktop's SHA-256 before it starts; nvidia-smi before and after, and every 10 s during it; N-draw's 20 lanes logged
    before it starts;
 the statistic: R = the timed region's steps x 15 s / its wall time (the region from the first call after the warm-up to
    the last call's end; REPORT timed_segments, timed_start_ns, timed_end_ns), X = N R; real time is R >= 1.0;
 validity: the device line N0's, every reopen's line and caps the first's, the INIT's SHA-256 the desktop's, nvidia-smi
    within --mem-max-mib and --util-max before and after; the card's memory beyond the run's own at most 64 MiB in every
    judged 10-s sample (the lead's ruling of 2026-11-30: the scratch pool grows on demand, so each handle's own memory is
    the first sample whose reading starts after that handle's first full 2,048-lane call ends, by the calls file's
    times; the samples after it, to the handle's end, are judged; samples before it, or inside a reopen, are not; a
    handle that lives over 30 s with no readable sample cannot be judged, and the run is void); exit 0 and every segment
    flown; a run stopped by the 1,000-ms rule (exit 6) or by the guard (exit 7) is void; a void run repeats once, 60 s
    after it ended, and a size void twice is reported as void and counts as not carried, which ends its format's sweep;
 the build: n_run's SHA-256 is the one N0's card half built and checked (out/n0.NNN/n0.json), or the mode stops;
 the stop rules: a format's sweep stops after its first size with R below 1.0; a size is not started if the R just
    measured times the size just measured over that size is below 0.8 (the plan's words, "times that size over this
    one", read as its worked example reads them: 1.025 x 131,072 / 262,144 = 0.51);
 N-anchor: in each format's first run, lanes 0 to 2,686 at the 40-step boundary equal DEBRIS-M's G64 or G256
    p0000.a01.seg.bin (ref/anchor-<fmt>.seg.bin) byte for byte, states and lane bytes;
 N-nest: every lane present in two valid runs of one format equals itself at every boundary both kept, byte for byte;
 marks: counted by run, segment and lane; a lane with a mark is judged only after the desktop's replay (phase 2);
 reported for each run: R, X, the calls, the reopens (a reopen storm above 1 in 100 calls flagged, not voided), the
    largest call, the memory beyond the run's own, and nvidia-smi's readings."""


def gpu_n1(a):
    p, log, plan = gp_open(a, "gpu_n1", GPU_N1_CRIT)
    n0 = n0_info(p)
    G = Gpu(a, p, log, plan)
    nrun_is_n0s(G, n0)
    if not G.test and (a.mem_max_mib is None or a.util_max is None):
        raise SystemExit("--mem-max-mib and --util-max (the idle thresholds) are required")
    od, sub = attempt_dir(p["out"], "n1")
    log.w("this attempt's outputs: out/%s; N0's: %s; the device line: %s" % (sub, n0["_dir"], n0["device"]))
    pop = pop_of(p, plan)
    sizes = [int(x) for x in a.test_sizes.split(",")] if a.test_sizes else list(N1_SIZES)
    fmts = a.formats.split(",") if a.formats else list(FMTS)
    anchor = {f: read(os.path.join(p["in"], plan["anchor"][f]["path"])) for f in FMTS}
    rows, nests = [], []
    for fmt in fmts:
        e = ESZ[fmt]
        prev = None
        first = True
        for n in sizes:
            if prev is not None:
                proj = prev["R"] * prev["lanes"] / float(n)
                if proj < R_SKIP * G.rscale:
                    log.w("STOP %s: %d lanes not started: R %.4f measured at %d lanes x %d / %d = %.4f, below %.2f" % (
                        fmt, n, prev["R"], prev["lanes"], prev["lanes"], n, proj, R_SKIP * G.rscale))
                    break
            key, nseg, proj_s, proj_h = flight_of(G, fmt, n)
            log.w("%s %d lanes: the hour projects to %.1f s; the flight is %s (%d segments), projected %.1f s" % (
                fmt, n, proj_h, key, nseg, proj_s))
            row = None
            for attempt in (1, 2):
                tag = "n1-%s-N%d-a%d" % (fmt, n, attempt)
                row = one_rate_run(G, pop, fmt, n, key, [nseg], tag, od, n0, max(1800.0, 1.5 * proj_s + 600.0))
                row["attempt"] = attempt
                rows.append(row)
                if row["valid"]:
                    break
                log.w("%s is void (%s)%s" % (tag, ", ".join(row["failed"]), "; it repeats once" if attempt == 1 else
                                             "; void twice: the size counts as not carried"))
            if row["valid"] and first and n >= NOBJ:
                d, cmpd = anchor_compare(read(row["pre"] + ".seg.bin"), n, [nseg], anchor[fmt], e)
                mk = set(m[2] for m in row["marks"] if m[0] == 0 and m[1] <= 40)
                hard = [x for x in d if x[1] not in mk]
                log.check(cmpd and not hard, "N-anchor %s: %s's lanes 0 to 2,686 at the 40-step boundary against DEBRIS-M's "
                          "piece 0 (%s, %s): %d differences (%d in lanes marked by then, pending the replay)%s" % (
                              fmt, row["tag"], ANCHOR_SRC[fmt], ANCHOR_SHA[fmt][:16], len(d), len(d) - len(hard),
                              (": " + str(hard[:6])) if hard else ""))
                row["anchor_diffs"] = len(d)
                first = False
            if row["valid"]:
                nests += nest_against(G, fmt, row, rows, e)
            if not row["valid"]:
                log.w("STOP %s: %d lanes void twice; the sweep stops" % (fmt, n))
                break
            prev = row
            if row["R"] < R_REAL * G.rscale:
                log.w("STOP %s: R %.4f at %d lanes, below %.2f; the sweep stops after this size" % (
                    fmt, row["R"], n, R_REAL * G.rscale))
                break
    jp = os.path.join(od, "n1.json")
    with open(jp, "x", encoding="ascii", newline="\n") as f_:
        json.dump({"rows": rows, "nests": nests, "desktop_test": G.test, "r_scale": G.rscale, "sizes": sizes,
                   "formats": fmts}, f_, indent=1, sort_keys=True)
    log.w("per-run records: out/%s/n1.json SHA-256 %s" % (sub, i_lib.sha256_file(jp)))
    for r in rows:
        log.w("FIG N1 %s N=%d try %d: R %s, X %s obj-s/s, %s" % (r["fmt"], r["lanes"], r.get("attempt", 1),
                                                                 "%.4f" % r["R"] if r["R"] else "-",
                                                                 "%.1f" % r["X"] if r["X"] else "-",
                                                                 "valid" if r["valid"] else "void: " + ",".join(r["failed"])))
    sys.exit(1 if log.close() else 0)


def project(points, n):
    """R at n from N1's valid sizes: 1/R linear in N between the two measured sizes around n; beyond the largest (or
    below the smallest), along the last (or first) two (the plan's worked example reaches 133,120 at binary256 so)."""
    pts = sorted((x, 1.0 / r) for x, r in points)
    if len(pts) < 2:
        return None
    for (n0, i0), (n1, i1) in zip(pts, pts[1:]):
        if n0 <= n <= n1:
            return 1.0 / (i0 + (n - n0) * (i1 - i0) / (n1 - n0))
    (n0, i0), (n1, i1) = (pts[-2], pts[-1]) if n > pts[-1][0] else (pts[0], pts[1])
    inv = i0 + (n - n0) * (i1 - i0) / (n1 - n0)
    return 1.0 / inv if inv > 0 else None


def largest_projected(points, target, step=CHUNK, nmax=NMAX):
    """The largest multiple of 2,048 (at most 262,144) whose projected R is at least target (a desktop test: of its
    chunk, at most 1,024)."""
    best = None
    for k in range(1, nmax // step + 1):
        r = project(points, k * step)
        if r is not None and r >= target:
            best = k * step
    return best


GPU_N2_CRIT = """gpu-n2: N2, the bracket (a measurement; its rules fixed before the data in DEBRIS-N's plan, "N2, the bracket"):
 the projection: R at N from N1's valid runs (the latest out/n1.NNN/n1.json), 1/R taken as linear in N between the two
    measured sizes around N (along the last two beyond the largest); it only chooses the sizes;
 every run flies 10 minutes from T_s (40 one-step segments, 1 record: f40), with N1's settings, validity and repeat rule;
 the 1.1 ladder, at each format: first the largest multiple of 2,048 whose projected R is at least 1.1; if its measured R
    is below 1.1 (or it is void twice), the next size is the largest multiple of 2,048 at most 96% of the size before it,
    for at most two steps; the ladder stops at the first size measured at R >= 1.1;
 the 1.0 run: then one run at the largest multiple of 2,048 whose projected R is at least 1.0; if it measures below 1.0,
    the 1.0 capacity is the largest size measured at R >= 1.0 in N1 or N2;
 if all three ladder sizes measure below 1.1, N3 runs at the largest size measured at R >= 1.1 in N1 or N2 (gpu-n3);
 N-nest against every valid N1 and N2 run of the format; marks counted; N-draw's lanes logged before each run."""


def gpu_n2(a):
    p, log, plan = gp_open(a, "gpu_n2", GPU_N2_CRIT)
    n0 = n0_info(p)
    n1 = latest_json(p["out"], "n1", "n1.json")
    G = Gpu(a, p, log, plan)
    nrun_is_n0s(G, n0)
    if not G.test and (a.mem_max_mib is None or a.util_max is None):
        raise SystemExit("--mem-max-mib and --util-max (the idle thresholds) are required")
    if bool(n1.get("desktop_test")) != G.test:
        raise SystemExit("N1's records are %sa desktop test's: refused" % ("" if n1.get("desktop_test") else "not "))
    od, sub = attempt_dir(p["out"], "n2")
    log.w("this attempt's outputs: out/%s; N0's: %s; N1's: %s" % (sub, n0["_dir"], n1["_dir"]))
    pop = pop_of(p, plan)
    fmts = a.formats.split(",") if a.formats else list(FMTS)
    rows, nests = [], []
    earlier = [r for r in n1["rows"] if r["valid"]]
    for fmt in fmts:
        pts = [(r["lanes"], r["R"] / G.rscale) for r in earlier if r["fmt"] == fmt]
        if len(pts) < 2:
            log.check(False, "%s: N1 has %d valid sizes; the projection needs two" % (fmt, len(pts)))
            continue
        log.w("%s: N1's valid sizes and R (scaled by 1/%g): %s" % (fmt, G.rscale, [(x, round(r, 4)) for x, r in sorted(pts)]))
        step, nmax = (G.chunk, 1024) if G.test else (CHUNK, NMAX)
        ladder = []
        n = largest_projected(pts, R_FAST, step, nmax)
        steps = 0
        while n:
            log.w("%s ladder step %d: %d lanes, projected R %.4f" % (fmt, steps, n, project(pts, n)))
            row = None
            for attempt in (1, 2):
                tag = "n2-%s-N%d-a%d" % (fmt, n, attempt)
                row = one_rate_run(G, pop, fmt, n, "f40", [TEN], tag, od, n0,
                                   max(1800.0, 1.5 * n * 600.0 / X_J2[fmt] + 600.0))
                row.update({"attempt": attempt, "role": "1.1 ladder %d" % steps})
                rows.append(row)
                if row["valid"]:
                    break
                log.w("%s is void (%s)%s" % (tag, ", ".join(row["failed"]), "; it repeats once" if attempt == 1 else
                                             "; void twice: the size counts as not carried"))
            if row["valid"]:
                nests += nest_against(G, fmt, row, earlier + rows, ESZ[fmt])
            ladder.append(row)
            if row["valid"] and row["R"] >= R_FAST * G.rscale:
                log.w("%s: %d lanes measured at R %.4f >= 1.1: the ladder stops" % (fmt, n, row["R"] / G.rscale))
                break
            steps += 1
            if steps > LADDER_STEPS:
                log.w("%s: all three ladder sizes measured below 1.1 (or void): N3 takes the largest size measured at R >= "
                      "1.1 in N1 or N2" % fmt)
                break
            n = int(LADDER_FRAC * n) // step * step
        n10 = largest_projected(pts, R_REAL, step, nmax)
        if n10:
            log.w("%s the 1.0 run: %d lanes, projected R %.4f" % (fmt, n10, project(pts, n10)))
            row = None
            for attempt in (1, 2):
                tag = "n2-%s-N%d-r10-a%d" % (fmt, n10, attempt)
                row = one_rate_run(G, pop, fmt, n10, "f40", [TEN], tag, od, n0,
                                   max(1800.0, 1.5 * n10 * 600.0 / X_J2[fmt] + 600.0))
                row.update({"attempt": attempt, "role": "1.0 run"})
                rows.append(row)
                if row["valid"]:
                    break
                log.w("%s is void (%s)%s" % (tag, ", ".join(row["failed"]), "; it repeats once" if attempt == 1 else
                                             "; void twice: the size counts as not carried"))
            if row["valid"]:
                nests += nest_against(G, fmt, row, earlier + rows, ESZ[fmt])
    jp = os.path.join(od, "n2.json")
    with open(jp, "x", encoding="ascii", newline="\n") as f_:
        json.dump({"rows": rows, "nests": nests, "desktop_test": G.test, "r_scale": G.rscale, "n1": n1["_dir"]}, f_,
                  indent=1, sort_keys=True)
    log.w("per-run records: out/%s/n2.json SHA-256 %s" % (sub, i_lib.sha256_file(jp)))
    for r in rows:
        log.w("FIG N2 %s N=%d %s try %d: R %s, X %s obj-s/s, %s" % (
            r["fmt"], r["lanes"], r["role"], r["attempt"], "%.4f" % r["R"] if r["R"] else "-",
            "%.1f" % r["X"] if r["X"] else "-", "valid" if r["valid"] else "void: " + ",".join(r["failed"])))
    sys.exit(1 if log.close() else 0)


def capacity(rows, fmt, target, rscale):
    """The largest size measured at R >= target in valid runs of the format: (lanes, that size's latest valid run)."""
    ok = [r for r in rows if r["fmt"] == fmt and r["valid"] and r["R"] and r["R"] >= target * rscale]
    if not ok:
        return None, None
    n = max(r["lanes"] for r in ok)
    return n, [r for r in ok if r["lanes"] == n][-1]


def ten_minute_rates(rows, timed_start, s=S1):
    """R in each 10 minutes of wall time from the timed region's start (the calls file: a segment counts in the window
    where its last call ends; the last window is as long as the region's remainder)."""
    segk = {}
    for r in rows:
        if r["kind"] == "call":
            segk.setdefault((int(r["run"]), int(r["seg"])), []).append(int(r["t0_ns"]) + int(r["ns"]))
    ends = sorted(max(v) for v in segk.values())
    if not ends:
        return []
    out = []
    t_end = ends[-1]
    k = 0
    while timed_start + k * 600 * 10 ** 9 < t_end:
        w0, w1 = timed_start + k * 600 * 10 ** 9, min(t_end, timed_start + (k + 1) * 600 * 10 ** 9)
        nseg = sum(1 for x in ends if w0 < x <= w1)
        out.append({"window": k, "seconds": (w1 - w0) / 1e9, "segments": nseg,
                    "R": nseg * s * H_STEP / ((w1 - w0) / 1e9) if w1 > w0 else None})
        k += 1
    return out


GPU_N3_CRIT = """gpu-n3: N3, the hour (a measurement; DEBRIS-N's plan, "N3, the hour", decision 4 (a)):
 the size, at each format given (default binary256 then binary64, so that the cut order's first cut, N3 at binary64,
    falls on the later run): the largest size measured at R >= 1.1 in a valid run of N1 or N2 (the latest n1.json and
    n2.json), with that size's latest valid run's R;
 its length: the fewest whole 10-minute pieces (40 one-step segments) that fill 60 minutes of wall time at that R:
    P = ceil(6 R); its runs file in/runs/<fmt>/n3-p<P>: the first hour's bank for 240 segments, then each next hour's
    bank and shared values (DEBRIS-M's staged pieces 6, 12, ...) for the rest (two runs for P <= 12); P at most 36;
 the run: N1's settings and validity; the lock held across this command's runs (cft-fp256's word, relayed 2026-11-30);
    its projected end printed before it starts; nvidia-smi every 10 s (the card's temperature and clocks every 60 s are
    every sixth sample);
 reported: R over the run, R in each 10 minutes of wall time from the calls file, its least, and its trend (the last
    whole window's R over the first's); the reopens; a run stopped by the 1,000-ms rule reports its R over the whole
    segments it flew, labelled partial, and is not repeated here (the plan repeats it once in Thursday's reserve window,
    a later run of this mode);
 N-nest against every valid N1 and N2 run of the format; marks counted; N-draw's lanes logged before it starts."""


def gpu_n3(a):
    p, log, plan = gp_open(a, "gpu_n3", GPU_N3_CRIT)
    n0 = n0_info(p)
    n1 = latest_json(p["out"], "n1", "n1.json")
    n2 = latest_json(p["out"], "n2", "n2.json")
    G = Gpu(a, p, log, plan)
    nrun_is_n0s(G, n0)
    if not G.test and (a.mem_max_mib is None or a.util_max is None):
        raise SystemExit("--mem-max-mib and --util-max (the idle thresholds) are required")
    od, sub = attempt_dir(p["out"], "n3")
    log.w("this attempt's outputs: out/%s; N0's %s, N1's %s, N2's %s" % (sub, n0["_dir"], n1["_dir"], n2["_dir"]))
    pop = pop_of(p, plan)
    fmts = a.formats.split(",") if a.formats else ["fp256", "fp64"]
    allrows = [r for r in n1["rows"] + n2["rows"]]
    jobs = []
    for fmt in fmts:
        n, r = capacity(allrows, fmt, R_FAST, G.rscale)
        if not n:
            log.check(False, "%s: no size measured at R >= 1.1 in N1 or N2: no N3 run" % fmt)
            continue
        Rm = r["R"] / G.rscale
        P = int(math.ceil(6.0 * Rm - 1e-12))
        if a.test_n3_pieces:
            P = int(a.test_n3_pieces)
        if P > N3_PIECES_MAX or "n3-p%02d" % P not in plan["runs"][fmt]:
            log.check(False, "%s: N3 needs %d pieces at R %.4f; the stage carries %d to %d" % (fmt, P, Rm, 7, N3_PIECES_MAX))
            continue
        proj = P * PIECE_S / r["R"]                 # the measured R (a desktop test's R is not scaled here)
        jobs.append((fmt, n, r, Rm, P, proj))
        log.w("%s: N3 at %d lanes (from %s, R %.4f): %d pieces of 10 minutes (%d segments), projected %.1f s of wall time" % (
            fmt, n, r["tag"], Rm, P, 40 * P, proj))
    t_end = time.time() + sum(j[5] + 180.0 for j in jobs)
    log.w("PROJECTED END of this command: %s local (the runs' projected wall times plus 3 minutes each for the INIT, the "
          "readings and the records; ESTIMATE)" % time.strftime("%Y-%m-%d %H:%M:%S %z", time.localtime(t_end)))
    rows, nests = [], []
    G.lock_take("n3 (held across this command's runs)")
    held = G.held
    lt, ld = G.lock_take, G.lock_drop
    G.lock_take = lambda label: G.log.w("lock (%s): held by this command" % label)
    G.lock_drop = lambda label: None
    try:
        for fmt, n, r, Rm, P, proj in jobs:
            key = "n3-p%02d" % P
            nsegs = G.plan["runs"][fmt][key]["nseg"]
            tag = "n3-%s-N%d-p%02d" % (fmt, n, P)
            log.w("%s starts at %s; projected end %s" % (tag, time.strftime("%H:%M:%S"),
                                                         time.strftime("%H:%M:%S", time.localtime(time.time() + proj + 120))))
            row = one_rate_run(G, pop, fmt, n, key, nsegs, tag, od, n0, 1.5 * proj + 900.0)
            row["pieces"] = P
            row["R_basis"] = {"tag": r["tag"], "R": Rm}
            if row.get("pre") and os.path.isfile(row["pre"] + ".calls.tsv"):
                tm = ten_minute_rates(calls_rows(row["pre"] + ".calls.tsv"), rep_int(row_proc_rep(row), "timed_start_ns", 0))
                row["ten_minute"] = tm
                whole = [w for w in tm if w["seconds"] >= 599.0 and w["R"]]
                if whole:
                    row["ten_minute_least"] = min(w["R"] for w in whole)
                    row["ten_minute_trend"] = whole[-1]["R"] / whole[0]["R"]
                log.w("N3 %s: R in each 10 minutes %s; least %s; trend (last whole window over the first) %s" % (
                    tag, ["%.4f" % (w["R"] / G.rscale) for w in tm if w["R"]], row.get("ten_minute_least"),
                    row.get("ten_minute_trend")))
            if row.get("rc") == 6:
                log.w("N3 %s STOPPED by the 1,000-ms rule: R over the part it flew %s (PARTIAL); the plan repeats it once "
                      "in Thursday's reserve window" % (tag, row.get("partial_R")))
            elif row.get("rc") == 7:
                log.w("N3 %s STOPPED by the guard (the median of the first 16 timed calls %.1f ms, over %s ms): void; the "
                      "plan's repeat is the reserve window's" % (tag, row.get("median16_ms", -1), row.get("median_limit_ms")))
            rows.append(row)
            if row["valid"]:
                nests += nest_against(G, fmt, row, [x for x in allrows if x["valid"]] + rows, ESZ[fmt])
    finally:
        G.lock_take, G.lock_drop = lt, ld
        G.held = held
        G.lock_drop("n3")
    jp = os.path.join(od, "n3.json")
    with open(jp, "x", encoding="ascii", newline="\n") as f_:
        json.dump({"rows": rows, "nests": nests, "desktop_test": G.test, "r_scale": G.rscale}, f_, indent=1, sort_keys=True)
    log.w("per-run records: out/%s/n3.json SHA-256 %s" % (sub, i_lib.sha256_file(jp)))
    sys.exit(1 if log.close() else 0)


def row_proc_rep(row):
    """A run's REPORT lines, read back from its stdout file."""
    class R_:
        pass
    x = R_()
    x.rep = {}
    for ln in read(row["pre"] + ".stdout.txt").decode("utf-8", "replace").splitlines():
        if ln.startswith("REPORT "):
            k, _, v = ln[7:].partition(" ")
            x.rep[k] = v
    return x


# ------------------------------------------------------------------ the desktop: the stage

STAGE_CRIT = """stage: the card's run folder <ledger>/debris-n/gpu-stage/<run>/in (written once: refused if it exists), every file
listed in in/EXPECTED.sha256:
 tests/ n_harness.py, i_lib.py, n_run.c, build_n.sh, n_gpu.sh (no CR byte in any); the archive cft-fp256-9e8ff270.tar
    (7814576d...);
 img/ the two s = 1 images DEBRIS-M's pieces ran (program-d7-fp64.cftp b7be3a3d..., program-d7-fp256.cftp e0ea920a...,
    each image's one REPEAT count 1, from DEBRIS-M's stage r3);
 base/ DEBRIS-M's base (gpu-base/wk1, its EXPECTED.sha256's SHA-256); copies/ the copies file (n_copies.py's, its
    copies.json's SHA-256);
 runs/<fmt>/ f40 (DEBRIS-M's piece-0 runs file byte for byte, 709463b5... and a604c895...: one run of 40 segments from
    T_s), f240 (the same with 240 segments: the first hour), and n3-p07 .. n3-p36 (N3's flights: hour h's run from
    DEBRIS-M's piece 6h with nseg 240, the last with the rest; asserted: every hour's run carries its piece's t, bank and
    shared values byte for byte, and t at hour h is T_s + 3,600 h); every flight of N1 to N3 starts at T_s;
 ref/ DEBRIS-M's piece-0 records (G64 and G256 p0000.a01.seg.bin: f2fb0b42..., da0f37a5...), N-anchor's reference;
 plan.json: the constants, J2's X, the sizes, the flights (each runs file's SHA-256 and segments), the INIT SHA-256 of
    every multiple of 2,048 lanes to 262,144 at both formats (copies.json's), N-draw's seed, C-N5's plant."""


def mode_stage(cfg, a):
    import shutil
    root = os.path.join(cfg["dn"], "gpu-stage", a.run)
    ind = os.path.join(root, "in")
    if os.path.exists(root):
        raise SystemExit("%s exists: stage writes a new folder only" % redact(cfg, root))
    log = i_lib.Log(cfg["logs"], "stage", SCRIPT, [STAGE_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    cpu = i_lib.Cpu("stage", os.path.join(cfg["scratch"], "cpu.tsv"))
    cdir = os.path.join(cfg["dn"], "copies", a.copies)
    cmeta = json.load(open(os.path.join(cdir, "copies.json"), "rb"))
    for n in STAGE_TESTS:
        b = read(os.path.join(HERE, n))
        if b"\r" in b:
            raise SystemExit("tests/%s holds a CR byte" % n)
        write_new(os.path.join(ind, "tests", n), b)
    log.check(True, "tests: %s (no CR byte in any)" % ", ".join("%s %s" % (n, i_lib.sha256_file(os.path.join(ind, "tests", n))[:16])
                                                                for n in STAGE_TESTS))
    tp = os.path.join(cfg["tools"], "cft-fp256-9e8ff270.tar")
    log.check(i_lib.sha256_file(tp) == ARCHIVE_SHA, "the archive is 9e8ff270's (%s)" % ARCHIVE_SHA[:16])
    shutil.copyfile(tp, os.path.join(ind, "cft-fp256-9e8ff270.tar"))
    plan = {"round": "DEBRIS-N", "run": a.run, "T_s": T_S, "s": S1, "depth": DEPTH, "keep_every": KEEP,
            "warmup_lanes": WARMUP, "median_ref_ms": MEDIAN_REF, "median_factor": MEDIAN_FACTOR, "abort_ms": ABORT_MS,
            "chunk": CHUNK,
            "reopen_slow": REOPEN_SLOW, "x_j2": X_J2,
            "n1_sizes": list(N1_SIZES), "draw_seed": DRAW_SEED, "images": {}, "base": {}, "runs": {}, "anchor": {},
            "cn5": {"lane": CN5_LANE, "word": CN5_WORD}, "copies": {}, "init_sha256": cmeta["init_sha256"]}
    for f in FMTS:
        b = read(os.path.join(cfg["mstage"], "img", "s1", "program-d7-%s.cftp" % f))
        pi = image_parse(b)
        ok = sha(b) == IMG_SHA[f] and len(pi["repeats"]) == 1 and pi["repeats"][0][1] == 1 and pi["format"] == f
        log.check(ok, "img %s: SHA-256 %s (DEBRIS-M's pieces'), one REPEAT of count %s" % (
            f, sha(b), [r[1] for r in pi["repeats"]]))
        write_new(os.path.join(ind, "img", "program-d7-%s.cftp" % f), b)
        plan["images"][f] = {"path": "img/program-d7-%s.cftp" % f, "sha256": IMG_SHA[f]}
        bb = read(os.path.join(cfg["mbase"], "base-%s.init.bin" % f))
        log.check(sha(bb) == BASE_SHA[f], "base %s: %s (DEBRIS-M's gpu-base/wk1)" % (f, sha(bb)))
        write_new(os.path.join(ind, "base", "base-%s.init.bin" % f), bb)
        plan["base"][f] = {"path": "base/base-%s.init.bin" % f, "sha256": BASE_SHA[f]}
        an = read(os.path.join(cfg["mgpu"], ANCHOR_SRC[f], "p0000.a01.seg.bin"))
        log.check(sha(an) == ANCHOR_SHA[f] and len(an) == rec_size(NOBJ, ESZ[f]), "ref anchor %s: DEBRIS-M's %s "
                  "p0000.a01.seg.bin %s, %d bytes" % (f, ANCHOR_SRC[f], sha(an), len(an)))
        write_new(os.path.join(ind, "ref", "anchor-%s.seg.bin" % f), an)
        plan["anchor"][f] = {"path": "ref/anchor-%s.seg.bin" % f, "sha256": ANCHOR_SHA[f], "source": ANCHOR_SRC[f]}
        # the runs files
        pieces = [read(os.path.join(cfg["mstage"], "runs", f, "p%04d.runs.bin" % (6 * h))) for h in range(6)]
        log.check(sha(pieces[0]) == P0000_SHA[f], "runs %s: DEBRIS-M's p0000.runs.bin %s (the plan's)" % (f, sha(pieces[0])))
        bad = 0
        for h, b in enumerate(pieces):
            q = runs_parse(b)
            t = b[q["off0"] + 8:q["off0"] + 8 + q["esz"]]
            want = widen(struct.unpack("<Q", struct.pack("<d", float(T_S + 3600 * h)))[0], f)
            bad += not (q["nruns"] == 1 and q["nseg"] == [40] and t == want)
        log.check(bad == 0, "runs %s: DEBRIS-M's pieces 0, 6, 12, 18, 24, 30 are one run of 40 segments each, with t at T_s + "
                  "3,600 h exactly (%d not)" % (f, bad))
        R = {}
        R["f40"] = (pieces[0], [40])
        R["f240"] = (runs_join([pieces[0]], [HOUR]), [HOUR])
        for P in range(7, N3_PIECES_MAX + 1):
            segs = 40 * P
            nsegs = [HOUR] * (segs // HOUR) + ([segs % HOUR] if segs % HOUR else [])
            R["n3-p%02d" % P] = (runs_join(pieces[:len(nsegs)], nsegs), nsegs)
        plan["runs"][f] = {}
        for k, (b, nsegs) in R.items():
            q = runs_parse(b)
            same = all(b[q["off0"] + r * q["rec"] + 8:q["off0"] + (r + 1) * q["rec"]] ==
                       pieces[r][q["off0"] + 8:q["off0"] + q["rec"]] for r in range(q["nruns"]))
            if not same or q["nseg"] != nsegs:
                raise SystemExit("runs %s %s: a run's t, bank or shared values are not its piece's" % (f, k))
            rel = "runs/%s/%s.runs.bin" % (f, k)
            write_new(os.path.join(ind, rel), b)
            plan["runs"][f][k] = {"path": rel, "sha256": sha(b), "nseg": nsegs}
        log.check(True, "runs %s: f40, f240 and n3-p07 to n3-p%02d written; f240 %s; n3-p07 %s (runs %s)" % (
            f, N3_PIECES_MAX, plan["runs"][f]["f240"]["sha256"][:16], plan["runs"][f]["n3-p07"]["sha256"][:16],
            plan["runs"][f]["n3-p07"]["nseg"]))
    cb = read(os.path.join(cdir, "copies-f64.bin"))
    log.check(sha(cb) == cmeta["copies_sha256"] and len(cb) == 12510672, "copies: %s, %d bytes (copies.json's; n_copies.py "
              "%s)" % (sha(cb), len(cb), cmeta["script_sha256"][:16]))
    write_new(os.path.join(ind, "copies", "copies-f64.bin"), cb)
    plan["copies"] = {"path": "copies/copies-f64.bin", "sha256": cmeta["copies_sha256"], "tag": a.copies,
                      "n_copies_sha256": cmeta["script_sha256"]}
    # the INIT tables cross-checked by this harness's own route (the standard library's builder) at small sizes
    pop = Pop({f: os.path.join(ind, "base", "base-%s.init.bin" % f) for f in FMTS}, os.path.join(ind, "copies",
                                                                                                    "copies-f64.bin"))
    for f in FMTS:
        for n in (2048, 4096, 8192):
            h = hashlib.sha256()
            for L0 in range(0, n, CHUNK):
                h.update(pop.rows(f, range(L0, min(n, L0 + CHUNK))))
            log.check(h.hexdigest() == cmeta["init_sha256"][f][str(n)], "INIT %s %d lanes: this harness's route %s equals "
                      "n_copies.py's %s" % (f, n, h.hexdigest()[:16], cmeta["init_sha256"][f][str(n)][:16]))
    with open(os.path.join(ind, "plan.json"), "x", encoding="ascii", newline="\n") as f_:
        json.dump(plan, f_, indent=1, sort_keys=True)
    lines = []
    for dp, _dn, fns in os.walk(ind):
        for fn in fns:
            pth = os.path.join(dp, fn)
            lines.append((os.path.relpath(pth, ind).replace("\\", "/"), i_lib.sha256_file(pth)))
    lines.sort()
    data = "".join("%s  %s\n" % (h, rel) for rel, h in lines).encode("ascii")
    write_new(os.path.join(ind, "EXPECTED.sha256"), data)
    tot = sum(os.path.getsize(os.path.join(dp, fn)) for dp, _dn, fns in os.walk(ind) for fn in fns)
    log.w("staged %d files and EXPECTED.sha256 (%s), %d bytes, in %s; plan.json %s" % (
        len(lines), sha(data), tot, redact(cfg, ind), i_lib.sha256_file(os.path.join(ind, "plan.json"))))
    cpu.close()
    sys.exit(1 if log.close() else 0)


# ------------------------------------------------------------------ the desktop: N0's desktop half and the controls

def drv(cfg, name, mode, prefix, image, runs, init, n, extra=(), stdin_feed=True, timeout=7200):
    """A driver on the desktop's software executor (no artifact): n_run or j_run, mode run or rate."""
    argv = [exe(os.path.join(cfg["build"], name)), mode, "--image", image, "--runs", runs, "--init", init, "--lanes", str(n),
            "--depth", str(DEPTH), "--out", prefix] + list(extra)
    P = Proc(argv, prefix + ".stdout.txt")
    if mode == "rate":
        if P.wait("READY", timeout):
            P.send(b"G")
            if not P.wait("TIMED_DONE", timeout):
                P.kill("no TIMED_DONE in %d s" % timeout)
            P.send(b"Q")
    P.finish(timeout)
    P.pre = prefix
    return P


def stage_in(cfg, a):
    return os.path.join(cfg["dn"], "gpu-stage", a.run, "in")


def dpaths(cfg, a):
    """The staged inputs, read on the desktop."""
    ind = stage_in(cfg, a)
    plan = json.load(open(os.path.join(ind, "plan.json"), "rb"))
    return ind, plan


def desk_init(cfg, pop, plan, fmt, lanes, path, plant=None):
    """An INIT of the given lanes on the desktop (this harness's route); its SHA-256 returned."""
    b = pop.rows(fmt, lanes, plant)
    write_new(path, b)
    return sha(b)


N0A_CRIT = """N0(a), no change without the options (desktop, libcft's software executor, n_run and DEBRIS-J's j_run built from one
libcft.a by tests/build_n.sh desktop, depth 512, no artifact): with neither --chunk nor --reopen-slow, n_run writes j_run's
.seg.bin and .marks.bin byte for byte, prints segment lines equal to j_run's but for their call times, and gives the same
REPORT values (segments, marks, flags, final_states_sha256, records, calls, timed_calls, seg_sha256, marks_sha256):
 (a1) on I1's 32 cases at s = 40 (DEBRIS-I's staged images, runs and INIT files, ledger debris-i/box-stage/r1/in), --keep-
      every 1; and n_run's .seg.bin has R1's SHA-256 (i1/EXPECTED-segs.sha256);
 (a2) on 64 lanes of DEBRIS-M's base (the population's lanes 0 to 63) for 40 steps at s = 1 (the staged f40 runs file,
      the s = 1 images), at binary64 and binary256, once with --keep-every 1 and once with --keep-every 40
      --warmup-lanes 8 --abort-ms 60000, in mode run, and once in mode rate with --keep-every 40 --warmup-lanes 8.
The 64-lane runs' outputs are kept for N-nest's desktop check and C-N6 (ledger debris-n/desktop/n0a/)."""


def mode_n0a(cfg, a):
    log = i_lib.Log(cfg["logs"], "n0a", SCRIPT, [N0A_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    cpu = i_lib.Cpu("n0a", os.path.join(cfg["scratch"], "cpu.tsv"))
    od = os.path.join(cfg["desk"], "n0a" + ("-" + a.tag if a.tag else ""))
    if os.path.exists(od):
        raise SystemExit("%s exists: N0(a) writes a new folder" % redact(cfg, od))
    os.makedirs(od)
    log.w("n_run %s; j_run %s (build_n.sh desktop)" % (i_lib.sha256_file(exe(os.path.join(cfg["build"], "n_run"))),
                                                         i_lib.sha256_file(exe(os.path.join(cfg["build"], "j_run")))))

    def same(Pj, Pn, label, r1=None):
        keys = ("segments", "marks", "flags", "final_states_sha256", "records", "calls", "timed_calls", "seg_sha256",
                "marks_sha256")
        sj, sn = read(Pj.pre + ".seg.bin"), read(Pn.pre + ".seg.bin")
        mj, mn = read(Pj.pre + ".marks.bin"), read(Pn.pre + ".marks.bin")
        ok = Pj.rc == 0 and Pn.rc == 0 and sj == sn and mj == mn and \
            [seg_line_key(x) for x in Pj.segs] == [seg_line_key(x) for x in Pn.segs] and \
            all(Pj.rep.get(k) == Pn.rep.get(k) for k in keys) and len(sj) > 0
        h = sha(sn)
        if r1 is not None:
            ok = ok and h == r1
        return log.check(ok, "%s: n_run's .seg.bin and .marks.bin equal j_run's (%s, %d marks bytes), its %d segment lines "
                         "and REPORT values j_run's: %s%s" % (label, h[:16], len(mn), len(Pn.segs), ok,
                                                              ("; R1's SHA-256 %s" % r1[:16]) if r1 else ""))

    exp = {}
    for ln in read(os.path.join(cfg["istage"], "i1", "EXPECTED-segs.sha256")).decode("ascii").splitlines():
        h, case = ln.split()
        exp[case] = h
    log.w("== N0(a1): I1's %d cases at s = 40 ==" % len(exp))
    for case in sorted(exp):
        meta = json.load(open(os.path.join(cfg["istage"], "i1", case + ".json"), "rb"))
        img = os.path.join(cfg["istage"], "img", meta["image"])
        rp = os.path.join(cfg["istage"], "i1", case + ".runs.bin")
        ip = os.path.join(cfg["istage"], "i1", case + ".init.bin")
        Pj = drv(cfg, "j_run", "run", os.path.join(od, case + ".j"), img, rp, ip, meta["lanes"], ["--seg-steps", "40"])
        Pn = drv(cfg, "n_run", "run", os.path.join(od, case + ".n"), img, rp, ip, meta["lanes"], ["--seg-steps", "40"])
        same(Pj, Pn, "N0(a1) %s" % case, exp[case])
    log.w("== N0(a2): 64 lanes of DEBRIS-M's base, 40 steps at s = 1 ==")
    ind, plan = dpaths(cfg, a)
    pop = Pop({f: os.path.join(ind, plan["base"][f]["path"]) for f in FMTS}, os.path.join(ind, plan["copies"]["path"]))
    for f in FMTS:
        img = os.path.join(ind, plan["images"][f]["path"])
        rp = os.path.join(ind, plan["runs"][f]["f40"]["path"])
        ip = os.path.join(od, "base64-%s.init.bin" % f)
        h = desk_init(cfg, pop, plan, f, range(64), ip)
        log.check(read(ip) == read(os.path.join(ind, plan["base"][f]["path"]))[:64 * NSCR * ESZ[f]],
                  "%s: the 64 lanes' INIT (%s) is the base's first 64 rows" % (f, h[:16]))
        for tag, opts in (("k1", ["--keep-every", "1"]),
                          ("k40w", ["--keep-every", "40", "--warmup-lanes", "8", "--abort-ms", "60000"])):
            Pj = drv(cfg, "j_run", "run", os.path.join(od, "b64-%s-%s.j" % (f, tag)), img, rp, ip, 64, ["--seg-steps", "1"] + opts)
            Pn = drv(cfg, "n_run", "run", os.path.join(od, "b64-%s-%s.n" % (f, tag)), img, rp, ip, 64, ["--seg-steps", "1"] + opts)
            same(Pj, Pn, "N0(a2) %s %s" % (f, " ".join(opts)))
        opts = ["--seg-steps", "1", "--keep-every", "40", "--warmup-lanes", "8"]
        Pj = drv(cfg, "j_run", "rate", os.path.join(od, "b64-%s-rate.j" % f), img, rp, ip, 64, opts)
        Pn = drv(cfg, "n_run", "rate", os.path.join(od, "b64-%s-rate.n" % f), img, rp, ip, 64, opts)
        same(Pj, Pn, "N0(a2) %s mode rate --keep-every 40 --warmup-lanes 8" % f)
    cpu.close()
    sys.exit(1 if log.close() else 0)


N0BC_CRIT = """N0(b) and N0(c), the desktop's half (libcft's software executor, n_run, depth 512, no artifact), on the population's
first L lanes (L = 4,096 unless the lead rules otherwise; --lanes) for the first S steps from T_s at s = 1 (S = 40 unless the
lead rules otherwise; --steps: the staged f40 runs file with its one run's nseg set to S), --keep-every S, mode run, at
binary64 and binary256:
 (b) --chunk 2048, --chunk 1000 and --chunk 7 each give the unsplit run's .seg.bin and .marks.bin byte for byte, and its
     segment lines' flags, bus and marks;
 (c) --reopen-every 3 (no --chunk) gives the same, with its reopens (S / 3 rounded so that none follows the last call)
     counted;
 and two checks stated here, not gates: N-anchor on the desktop (lanes 0 to 2,686 of the unsplit run's 40-step record
 against DEBRIS-M's piece 0, G64 or G256, when S = 40); and N-nest on the desktop (N0(a)'s 64-lane run against the unsplit
 run, at their common boundaries)."""


def mode_n0bc(cfg, a):
    log = i_lib.Log(cfg["logs"], "n0bc", SCRIPT, [N0BC_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    cpu = i_lib.Cpu("n0bc", os.path.join(cfg["scratch"], "cpu.tsv"))
    L = int(a.lanes) if a.lanes else 4096
    S = int(a.steps) if a.steps else 40
    od = os.path.join(cfg["desk"], "n0bc-L%d-S%d" % (L, S))
    if os.path.exists(od):
        raise SystemExit("%s exists" % redact(cfg, od))
    os.makedirs(od)
    ind, plan = dpaths(cfg, a)
    pop = Pop({f: os.path.join(ind, plan["base"][f]["path"]) for f in FMTS}, os.path.join(ind, plan["copies"]["path"]))
    width = int(a.width) if a.width else 2
    fmts = a.formats.split(",") if a.formats else list(FMTS)
    log.w("this run: L = %d lanes, S = %d steps, %d drivers at once%s" % (
        L, S, width, "" if (L, S) == (4096, 40) else " (narrower than the plan's 4,096 lanes for 40 steps: the lead's "
        "ruling of 2026-11-30, option 2, pending Logan's word on phase 1's CPU budget)"))
    jobs = []
    for f in fmts:
        img = os.path.join(ind, plan["images"][f]["path"])
        rb = read(os.path.join(ind, plan["runs"][f]["f40"]["path"]))
        rp = os.path.join(od, "runs-%s-S%d.runs.bin" % (f, S))
        write_new(rp, runs_join([rb], [S]))
        ip = os.path.join(od, "init-%s-%d.bin" % (f, L))
        h = desk_init(cfg, pop, plan, f, range(L), ip)
        want = plan["init_sha256"][f].get(str(L))
        log.check(want is None or h == want, "%s: the %d-lane INIT %s%s" % (f, L, h[:16], (", the desktop table's" if want
                                                                                          else "")))
        for tag, opts in (("u", []), ("c2048", ["--chunk", "2048"]), ("c1000", ["--chunk", "1000"]), ("c7", ["--chunk", "7"]),
                          ("e3", ["--reopen-every", "3"])):
            jobs.append((f, tag, img, rp, ip, ["--seg-steps", "1", "--keep-every", str(S)] + opts))
    res = {}
    running = []
    todo = list(jobs)
    while todo or running:
        while todo and len(running) < width:
            f, tag, img, rp, ip, opts = todo.pop(0)
            pre = os.path.join(od, "%s-%s" % (f, tag))
            argv = [exe(os.path.join(cfg["build"], "n_run")), "run", "--image", img, "--runs", rp, "--init", ip, "--lanes",
                    str(L), "--depth", str(DEPTH), "--out", pre] + opts
            running.append((f, tag, Proc(argv, pre + ".stdout.txt"), pre))
        for item in list(running):
            f, tag, P, pre = item
            if P.p.poll() is None:
                continue
            running.remove(item)
            P.finish(60)
            P.pre = pre
            res[(f, tag)] = P
            log.w("ran %s %s: exit %s, %s segments, %s calls, %s reopens, wall %.1f s" % (
                f, tag, P.rc, P.rep.get("segments"), P.rep.get("calls"), P.rep.get("reopens"), P.wall))
        time.sleep(0.5)
    for f in fmts:
        U = res[(f, "u")]
        su, mu = read(U.pre + ".seg.bin"), read(U.pre + ".marks.bin")
        for tag in ("c2048", "c1000", "c7"):
            C = res[(f, tag)]
            ok = U.rc == 0 and C.rc == 0 and read(C.pre + ".seg.bin") == su and read(C.pre + ".marks.bin") == mu and \
                [seg_line_key(x) for x in C.segs] == [seg_line_key(x) for x in U.segs] and len(su) > 0
            log.check(ok, "N0(b) %s %d lanes, %d steps: --chunk %s (%s calls a segment) gives the unsplit run's records "
                      "(%s) and marks: %s" % (f, L, S, tag[1:], C.segs[0]["calls"] if C.segs else "-", sha(su)[:16], ok))
        E = res[(f, "e3")]
        want_r = (S - 1) // 3
        ok = E.rc == 0 and read(E.pre + ".seg.bin") == su and read(E.pre + ".marks.bin") == mu and \
            rep_int(E, "reopens") == want_r and len(E.reopen_lines) == want_r
        log.check(ok, "N0(c) %s %d lanes, %d steps: --reopen-every 3 gives the unsplit run's records and marks: %s; reopens "
                  "%s (wanted %d)" % (f, L, S, ok, E.rep.get("reopens"), want_r))
        if S == 40 and L >= NOBJ:
            an = read(os.path.join(ind, plan["anchor"][f]["path"]))
            d, cmpd = anchor_compare(su, L, [S], an, ESZ[f])
            log.check(cmpd and not d, "N-anchor on the desktop %s (stated, not a gate): lanes 0 to 2,686 of the unsplit run "
                      "against DEBRIS-M's piece 0 (%s): %d differences%s" % (f, ANCHOR_SRC[f], len(d),
                                                                             (": " + str(d[:6])) if d else ""))
        n0a = os.path.join(cfg["desk"], "n0a", "b64-%s-k1.n.seg.bin" % f)
        if os.path.isfile(n0a):
            d, common = nest_compare(read(n0a), 64, [40], su, L, [S], ESZ[f])
            log.check(not d and common, "N-nest on the desktop %s (stated, not a gate): N0(a)'s 64-lane run against the "
                      "%d-lane unsplit run at steps %s: %d differences" % (f, L, common, len(d)))
    cpu.close()
    sys.exit(1 if log.close() else 0)


CN1PROBE_CRIT = """C-N1's lane, by the rule fixed before the data (DEBRIS-N's plan, C-N1; DEBRIS-M's tests/m_stage.py cm3_lane): the
first copy lane from lane 2,687 up whose x one unit in the last place up survives the first 40 steps at binary256 on the
desktop's executor: one-lane n_run runs (no artifact, depth 512, the staged f40 runs file, the s = 1 image, --keep-every 40)
planted and not, whose 40-step states must differ in at least one word."""


def mode_cn1probe(cfg, a):
    log = i_lib.Log(cfg["logs"], "cn1probe", SCRIPT, [CN1PROBE_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    cpu = i_lib.Cpu("cn1probe", os.path.join(cfg["scratch"], "cpu.tsv"))
    od = os.path.join(cfg["desk"], "cn1probe")
    if os.path.exists(od):
        raise SystemExit("%s exists" % redact(cfg, od))
    os.makedirs(od)
    ind, plan = dpaths(cfg, a)
    pop = Pop({f: os.path.join(ind, plan["base"][f]["path"]) for f in FMTS}, os.path.join(ind, plan["copies"]["path"]))
    f = "fp256"
    img = os.path.join(ind, plan["images"][f]["path"])
    rp = os.path.join(ind, plan["runs"][f]["f40"]["path"])
    found = None
    for ln in range(CN1_FROM, CN1_FROM + 64):
        st = {}
        for planted in (0, 1):
            ip = os.path.join(od, "l%d-p%d.init.bin" % (ln, planted))
            desk_init(cfg, pop, plan, f, [ln], ip, plant=(ln, CN1_WORD) if planted else None)
            P = drv(cfg, "n_run", "run", os.path.join(od, "l%d-p%d" % (ln, planted)), img, rp, ip, 1,
                    ["--seg-steps", "1", "--keep-every", "40"])
            if P.rc:
                raise SystemExit("C-N1's probe: n_run exit %s" % P.rc)
            st[planted] = read(P.pre + ".seg.bin")[8:8 + NST * 32]
        differs = [i for i in range(NST) if st[0][32 * i:32 * i + 32] != st[1][32 * i:32 * i + 32]]
        log.w("C-N1's probe: lane %d (object %d, copy %d), x one ulp up: the state words differing after 40 steps: %s" % (
            ln, ln % NOBJ, ln // NOBJ, differs or "none (the plant is rounded away)"))
        if differs:
            found = ln
            break
    log.check(found is not None, "C-N1's lane by the probe rule: %s" % found)
    with open(os.path.join(od, "cn1.json"), "x", encoding="ascii", newline="\n") as f_:
        json.dump({"lane": found, "word": CN1_WORD, "fmt": f}, f_)
    cpu.close()
    sys.exit(1 if log.close() else 0)


CONTROLS_CRIT = """The controls C-N1, C-N2 and C-N6 shown to fail on the desktop first (DEBRIS-N's plan, "Controls, each of which must
fail"); each control's pass is its comparison FAILING exactly as stated, and a control that does not fail as specified is
reported as failed. On the desktop there is no card record: the card's side is a desktop run of the needed lanes, set at
their lane numbers in a record of the card run's size (the other lanes zero; the comparison reads only the lanes it names).
 C-N1: the first binary256 N1 run's configuration (8,192 lanes, the hour from T_s, 6 records): its N-draw lanes (fixed by
   random.Random(20261202)) and C-N1's lane (cn1probe's), run unplanted as the card's side; the replay of the same lanes
   with C-N1's lane's x one unit in the last place up: N-draw's comparison must report exactly C-N1's lane, from the first
   boundary on (all 6 boundaries, its state), and no other lane;
 C-N2: the first binary64 N1 run's configuration (8,192 lanes, the hour): its N-draw lanes as the card's side, with lanes
   2,047 and 2,048 swapped (states and lane bytes) in a copy of its first record: N-draw's comparison must report exactly
   lanes 2,047 and 2,048 at that boundary (step 40), and nothing else; and with no swap, nothing;
 C-N6: N0(a)'s 64-lane binary64 run (k1, every segment kept) against a 128-lane run of the population's first 128 lanes
   for the same 40 steps (keep every segment): N-nest must find nothing; with one state byte flipped in lane 17's x at
   step 20 in a copy of the 128-lane record, it must report exactly (step 20, lane 17), and nothing else."""


def synth_record_file(rep, lanes, nseg, n, esz):
    """A .seg.bin of n lanes made from a replay of `lanes` (in that order): each record's named lanes set from the
    replay, every other lane zero."""
    out = bytearray()
    for (r, s, so, lo) in seg_records(rep, len(lanes), esz):
        w = NST * esz
        rec = bytearray(rec_size(n, esz))
        struct.pack_into("<2I", rec, 0, r, s)
        for k, L in enumerate(lanes):
            rec[8 + L * w:8 + (L + 1) * w] = rep[so + k * w:so + (k + 1) * w]
            rec[8 + n * w + L] = rep[lo + k]
        out += rec
    return bytes(out)


def mode_controls(cfg, a):
    log = i_lib.Log(cfg["logs"], "controls", SCRIPT, [CONTROLS_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    cpu = i_lib.Cpu("controls", os.path.join(cfg["scratch"], "cpu.tsv"))
    od = os.path.join(cfg["desk"], "controls")
    if os.path.exists(od):
        raise SystemExit("%s exists" % redact(cfg, od))
    os.makedirs(od)
    ind, plan = dpaths(cfg, a)
    pop = Pop({f: os.path.join(ind, plan["base"][f]["path"]) for f in FMTS}, os.path.join(ind, plan["copies"]["path"]))
    cn1 = json.load(open(os.path.join(cfg["desk"], "cn1probe", "cn1.json"), "rb"))
    n = 8192
    # C-N1
    f = "fp256"
    lanes, _d = draw_lanes(n)
    lanes1 = sorted(set(lanes) | {cn1["lane"]})
    img = os.path.join(ind, plan["images"][f]["path"])
    rp = os.path.join(ind, plan["runs"][f]["f240"]["path"])
    nsegs = plan["runs"][f]["f240"]["nseg"]
    ip0, ip1 = os.path.join(od, "cn1-card.init.bin"), os.path.join(od, "cn1-replay.init.bin")
    desk_init(cfg, pop, plan, f, lanes1, ip0)
    desk_init(cfg, pop, plan, f, lanes1, ip1, plant=(cn1["lane"], cn1["word"]))
    opts = ["--seg-steps", "1", "--keep-every", "40"]
    Pc = drv(cfg, "n_run", "run", os.path.join(od, "cn1-card"), img, rp, ip0, len(lanes1), opts)
    Pr = drv(cfg, "n_run", "run", os.path.join(od, "cn1-replay"), img, rp, ip1, len(lanes1), opts)
    card = synth_record_file(read(Pc.pre + ".seg.bin"), lanes1, nsegs, n, 32)
    d, common, _k = draw_compare(card, n, nsegs, lanes1, read(Pr.pre + ".seg.bin"), nsegs, 32)
    got = sorted(set((x[1], x[2]) for x in d))
    steps = sorted(set(x[0] for x in d if x[1] == cn1["lane"]))
    log.check(Pc.rc == 0 and Pr.rc == 0 and got == [(cn1["lane"], "state")] and steps == common and len(common) == 6,
              "C-N1 (control) lane %d's x one ulp up at binary256, in the replay of %d lanes of an 8,192-lane run's draw: "
              "N-draw reports %s at steps %s of %s: exactly that lane from the first boundary on, as it must" % (
                  cn1["lane"], len(lanes1), got, steps, common))
    # C-N2
    f = "fp64"
    img = os.path.join(ind, plan["images"][f]["path"])
    rp = os.path.join(ind, plan["runs"][f]["f240"]["path"])
    nsegs = plan["runs"][f]["f240"]["nseg"]
    ip = os.path.join(od, "cn2.init.bin")
    desk_init(cfg, pop, plan, f, lanes, ip)
    P = drv(cfg, "n_run", "run", os.path.join(od, "cn2"), img, rp, ip, len(lanes), opts)
    rep = read(P.pre + ".seg.bin")
    card = synth_record_file(rep, lanes, nsegs, n, 8)
    d0, common, _k = draw_compare(card, n, nsegs, lanes, rep, nsegs, 8)
    sw = bytearray(card)
    so, lo = 8, 8 + n * NST * 8
    w = NST * 8
    a_, b_ = sw[so + 2047 * w:so + 2048 * w], sw[so + 2048 * w:so + 2049 * w]
    sw[so + 2047 * w:so + 2048 * w], sw[so + 2048 * w:so + 2049 * w] = b_, a_
    sw[lo + 2047], sw[lo + 2048] = sw[lo + 2048], sw[lo + 2047]
    d1, common1, _k = draw_compare(bytes(sw), n, nsegs, lanes, rep, nsegs, 8)
    got = sorted(set((x[0], x[1]) for x in d1))
    log.check(P.rc == 0 and not d0 and got == [(40, 2047), (40, 2048)], "C-N2 (control) lanes 2,047 and 2,048 swapped in a "
              "copy of the first record (step 40) of an 8,192-lane binary64 run's draw: N-draw reports %s (and %d differences "
              "without the swap): exactly both lanes at that boundary, as it must" % (got, len(d0)))
    # C-N6
    n64 = os.path.join(cfg["desk"], "n0a", "b64-fp64-k1.n.seg.bin")
    ip = os.path.join(od, "cn6-128.init.bin")
    desk_init(cfg, pop, plan, f, range(128), ip)
    rp = os.path.join(ind, plan["runs"][f]["f40"]["path"])
    P = drv(cfg, "n_run", "run", os.path.join(od, "cn6-128"), img, rp, ip, 128, ["--seg-steps", "1", "--keep-every", "1"])
    big = read(P.pre + ".seg.bin")
    small = read(n64)
    d0, common = nest_compare(small, 64, [40], big, 128, [40], 8)
    fl = bytearray(big)
    so_, lo_ = by_step(big, 128, 8, [40])[20]
    fl[so_ + 17 * NST * 8 + 8 + 3] ^= 0x01
    d1, _c = nest_compare(small, 64, [40], bytes(fl), 128, [40], 8)
    log.check(P.rc == 0 and not d0 and len(common) == 40 and [(x[0], x[1]) for x in d1] == [(20, 17)],
              "C-N6 (control) one state byte flipped (lane 17's x, step 20) in a copy of the 128-lane record: N-nest reports "
              "%s (and %d differences over %d steps without the flip): exactly that lane, as it must" % (
                  [(x[0], x[1], x[2]) for x in d1], len(d0), len(common)))
    cpu.close()
    sys.exit(1 if log.close() else 0)


CN1B_CRIT = """C-N1b, the proposed replacement of C-N1, fixed on 2026-11-30 before any card data, after C-N1 failed as specified on
the desktop (controls.001.log: the plant on lane 2,687, chosen by the plan's 40-step probe, was rounded away between steps
80 and 120 of the hour, so N-draw reported it at 2 of the 6 boundaries); C-N1 stays reported as failed. C-N1b's lane is the
plan's probe rule run over the control's whole flight: the first copy lane from 2,687 up (at most 200 probed) whose x one
unit in the last place up at binary256 survives every one of the hour's 6 boundaries on the desktop's executor (one-lane
n_run runs, planted and not, the staged f240 runs file, the s = 1 image, --keep-every 40: at each of the 6 records some
state word differs). Then the control as C-N1's: the first binary256 N1 run's configuration (8,192 lanes, the hour from
T_s), its N-draw lanes and C-N1b's lane run unplanted as the card's side (set at their lane numbers in an 8,192-lane
record), and the replay of the same lanes with the plant: N-draw must report exactly C-N1b's lane, its state, at all 6
boundaries, and no other lane."""


def mode_cn1b(cfg, a):
    log = i_lib.Log(cfg["logs"], "cn1b", SCRIPT, [CN1B_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    cpu = i_lib.Cpu("cn1b", os.path.join(cfg["scratch"], "cpu.tsv"))
    od = os.path.join(cfg["desk"], "cn1b")
    if os.path.exists(od):
        raise SystemExit("%s exists" % redact(cfg, od))
    os.makedirs(od)
    ind, plan = dpaths(cfg, a)
    pop = Pop({f: os.path.join(ind, plan["base"][f]["path"]) for f in FMTS}, os.path.join(ind, plan["copies"]["path"]))
    f = "fp256"
    img = os.path.join(ind, plan["images"][f]["path"])
    rp = os.path.join(ind, plan["runs"][f]["f240"]["path"])
    nsegs = plan["runs"][f]["f240"]["nseg"]
    opts = ["--seg-steps", "1", "--keep-every", "40"]
    w = NST * 32
    found = None
    for ln in range(CN1_FROM, CN1_FROM + 200):
        st = {}
        for planted in (0, 1):
            ip = os.path.join(od, "probe-l%d-p%d.init.bin" % (ln, planted))
            desk_init(cfg, pop, plan, f, [ln], ip, plant=(ln, CN1_WORD) if planted else None)
            P = drv(cfg, "n_run", "run", os.path.join(od, "probe-l%d-p%d" % (ln, planted)), img, rp, ip, 1, opts)
            if P.rc:
                raise SystemExit("C-N1b's probe: n_run exit %s" % P.rc)
            st[planted] = read(P.pre + ".seg.bin")
        r0, r1 = seg_records(st[0], 1, 32), seg_records(st[1], 1, 32)
        alive = [st[0][a_[2]:a_[2] + w] != st[1][b_[2]:b_[2] + w] for a_, b_ in zip(r0, r1)]
        log.w("C-N1b's probe: lane %d (object %d, copy %d), x one ulp up: the plant seen at the hour's boundaries %s" % (
            ln, ln % NOBJ, ln // NOBJ, ["%d:%s" % (40 * (k + 1), "yes" if v else "no") for k, v in enumerate(alive)]))
        if len(alive) == 6 and all(alive):
            found = ln
            break
    log.check(found is not None, "C-N1b's lane by the probe rule over the hour: %s" % found)
    if found is None:
        sys.exit(log.close() or 1)
    with open(os.path.join(od, "cn1b.json"), "x", encoding="ascii", newline="\n") as f_:
        json.dump({"lane": found, "word": CN1_WORD, "fmt": f, "flight": "f240"}, f_)
    n = 8192
    lanes, _d = draw_lanes(n)
    lanes1 = sorted(set(lanes) | {found})
    ip0, ip1 = os.path.join(od, "card.init.bin"), os.path.join(od, "replay.init.bin")
    desk_init(cfg, pop, plan, f, lanes1, ip0)
    desk_init(cfg, pop, plan, f, lanes1, ip1, plant=(found, CN1_WORD))
    Pc = drv(cfg, "n_run", "run", os.path.join(od, "card"), img, rp, ip0, len(lanes1), opts)
    Pr = drv(cfg, "n_run", "run", os.path.join(od, "replay"), img, rp, ip1, len(lanes1), opts)
    card = synth_record_file(read(Pc.pre + ".seg.bin"), lanes1, nsegs, n, 32)
    d, common, _k = draw_compare(card, n, nsegs, lanes1, read(Pr.pre + ".seg.bin"), nsegs, 32)
    got = sorted(set((x[1], x[2]) for x in d))
    steps = sorted(set(x[0] for x in d if x[1] == found))
    log.check(Pc.rc == 0 and Pr.rc == 0 and got == [(found, "state")] and steps == common and len(common) == 6,
              "C-N1b (control) lane %d's x one ulp up at binary256, in the replay of %d lanes of an 8,192-lane run's draw: "
              "N-draw reports %s at steps %s of %s: exactly that lane at every boundary, as it must" % (
                  found, len(lanes1), got, steps, common))
    cpu.close()
    sys.exit(1 if log.close() else 0)


GUARD_CRIT = """The guard of --reopen-slow (the lead's ruling of 2026-11-30, before any card data: n_run --median-ref-ms R stops the run,
exit 7, when the median of its first 16 timed calls exceeds 1.3 R), shown on the desktop (libcft's software executor,
n_run rate, 64 lanes of the population, the staged f40 runs file, --chunk 16 so that the 16th timed call ends segment 4,
--keep-every 40, --warmup-lanes 8, --reopen-slow 1.6), at binary64 and binary256:
 (g1) with R = 0.001 ms, which bites (a 16-lane call takes milliseconds): exit 7 after the 16th timed call (REPORT
      timed_calls 16, segments 4, median_stop 1), the provenance ABORTED with the median and the limit, and an empty
      .seg.bin (no record is kept before step 40) beside its calls file;
 (g2) with R = 100,000 ms, which must not bite: exit 0, all 40 segments, median_stop 0."""


def mode_guard(cfg, a):
    log = i_lib.Log(cfg["logs"], "guard", SCRIPT, [GUARD_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    cpu = i_lib.Cpu("guard", os.path.join(cfg["scratch"], "cpu.tsv"))
    od = os.path.join(cfg["desk"], "guard")
    if os.path.exists(od):
        raise SystemExit("%s exists" % redact(cfg, od))
    os.makedirs(od)
    ind, plan = dpaths(cfg, a)
    pop = Pop({f: os.path.join(ind, plan["base"][f]["path"]) for f in FMTS}, os.path.join(ind, plan["copies"]["path"]))
    for f in FMTS:
        img = os.path.join(ind, plan["images"][f]["path"])
        rp = os.path.join(ind, plan["runs"][f]["f40"]["path"])
        ip = os.path.join(od, "init-%s-64.bin" % f)
        h = desk_init(cfg, pop, plan, f, range(64), ip)
        base = ["--seg-steps", "1", "--keep-every", "40", "--warmup-lanes", "8", "--chunk", "16", "--reopen-slow", "1.6"]
        P1 = drv(cfg, "n_run", "rate", os.path.join(od, "%s-bite" % f), img, rp, ip, 64, base + ["--median-ref-ms", "0.001"])
        pv = prov_read(P1.pre + ".prov.txt")
        log.check(P1.rc == 7 and rep_int(P1, "timed_calls") == 16 and rep_int(P1, "segments") == 4 and
                  rep_int(P1, "median_stop") == 1 and pv.get("status", "").startswith("ABORTED the median") and
                  os.path.getsize(P1.pre + ".seg.bin") == 0 and os.path.isfile(P1.pre + ".calls.tsv"),
                  "(g1) %s, the reference 0.001 ms: exit %s, timed calls %s, segments %s, median_stop %s, the median %.3f ms "
                  "over the limit %s ms; provenance %r (INIT %s)" % (
                      f, P1.rc, P1.rep.get("timed_calls"), P1.rep.get("segments"), P1.rep.get("median_stop"),
                      rep_int(P1, "median16_ns", -1) / 1e6, P1.rep.get("median_limit_ms"), pv.get("status", "")[:90], h[:16]))
        P2 = drv(cfg, "n_run", "rate", os.path.join(od, "%s-nobite" % f), img, rp, ip, 64,
                 base + ["--median-ref-ms", "100000"])
        log.check(P2.rc == 0 and rep_int(P2, "segments") == 40 and rep_int(P2, "median_stop") == 0,
                  "(g2) %s, the reference 100,000 ms: exit %s, segments %s, median_stop %s, the median %.3f ms" % (
                      f, P2.rc, P2.rep.get("segments"), P2.rep.get("median_stop"), rep_int(P2, "median16_ns", -1) / 1e6))
    cpu.close()
    sys.exit(1 if log.close() else 0)


BUILDGATE_CRIT = """build_n.sh's refusals, on the desktop (its gpu mode cannot build here; this shows it will not start without its
settings; DEBRIS-J's buildgate, tests/j_harness.py): bash tests/build_n.sh gpu <work> <archive> <tests> must exit non-zero
with "CRITERION G0 FAILED" and build nothing (no work folder made) (1) with none of HIP, HIP_PLATFORM, HIP_ROOT, HIP_ARCH,
HIP_CUDA given; (2) with all but HIP_CUDA; (3) with HIP_PLATFORM=amd; (4) with all five given and a HIP_ROOT holding no
bin/hipcc; and each of (1) to (3) prints every setting it was given."""


def mode_buildgate(cfg, a):
    log = i_lib.Log(cfg["logs"], "buildgate", SCRIPT, [BUILDGATE_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    bash = "C:/msys64/usr/bin/bash.exe"
    sh = os.path.join(HERE, "build_n.sh").replace("\\", "/")
    work = os.path.join(cfg["scratch"], "buildgate-never-made").replace("\\", "/")
    tar = os.path.join(cfg["tools"], "cft-fp256-9e8ff270.tar").replace("\\", "/")
    full = {"HIP": "1", "HIP_PLATFORM": "nvidia", "HIP_ROOT": "/nonexistent/hip-root", "HIP_ARCH": "120",
            "HIP_CUDA": "/nonexistent/cuda"}       # placeholders: no other session's path is written here
    cases = [("none given", {}), ("HIP_CUDA missing", {k: v for k, v in full.items() if k != "HIP_CUDA"}),
             ("HIP_PLATFORM amd", dict(full, HIP_PLATFORM="amd")),
             ("no hipcc under HIP_ROOT", dict(full, HIP_ROOT=os.path.join(cfg["scratch"], "no-such-rocm").replace("\\", "/")))]
    for name, env_add in cases:
        env = {k: v for k, v in os.environ.items() if k not in full}
        env.update(env_add)
        r = subprocess.run([bash, sh, "gpu", work, tar, HERE.replace("\\", "/")], capture_output=True, text=True, env=env,
                           timeout=120)
        out = redact(cfg, r.stdout + r.stderr)
        printed = all(("G0: %s=%s" % (k, v)) in out for k, v in env_add.items()) if name != "no hipcc under HIP_ROOT" else True
        log.check(r.returncode != 0 and "CRITERION G0 FAILED" in out and not os.path.exists(work) and printed,
                  "(%s) build_n.sh gpu: exit %d, %s; settings printed: %s; work folder made: %s" % (
                      name, r.returncode, [ln for ln in out.splitlines() if "G0" in ln][-1:], printed, os.path.exists(work)))
    sys.exit(1 if log.close() else 0)


# ------------------------------------------------------------------ phase 2 on the desktop (compare, replay, analyze)

def gpu_dir(cfg, a):
    g = a.gpu or os.path.join(cfg["dn"], "gpu", a.run)
    for d in ("out", "logs"):
        if not os.path.isdir(os.path.join(g, d)):
            raise SystemExit("the card's records are not at %s (need out/ and logs/)" % redact(cfg, g))
    return g


def card_rows(g):
    """Every measured run of the latest n1, n2 and n3 attempts, with its record paths in the ledger's copy."""
    rows = []
    for name in ("n1", "n2", "n3"):
        try:
            j = latest_json(os.path.join(g, "out"), name, name + ".json")
        except SystemExit:
            continue
        for r in j["rows"]:
            if r.get("pre"):
                r["pre_l"] = os.path.join(g, "out", j["_dir"], os.path.basename(r["pre"]))
            r["mode"] = name
            rows.append(r)
    return rows


COMPARE_CRIT = """compare (phase 2, desktop): from the card's records as the lead copied them (ledger debris-n/gpu/<run>/), with the
criteria of gpu-n0 to gpu-n3 unchanged, each comparison naming both sides (the image's SHA-256, s, the depth, C, F, the
device's line or the software executor, the runs, INIT and copies files' SHA-256, the boundaries compared):
 N0's card half: the --chunk 1024, --chunk 2048 and reopen runs' records equal, byte for byte, at each format; and their
   lanes 0 to 63 equal N0(a2)'s 64-lane desktop run (n0a.002's k1, the software executor, no split, every segment kept) at
   the 40-step boundary (a check stated 2026-12-03, before this mode read the card's records: the desktop's 4,096-lane
   run flew 8 steps, the lead's ruling, so it holds no 40-step record);
 N-anchor: each format's first N1 run's lanes 0 to 2,686 at step 40 equal DEBRIS-M's piece 0, byte for byte;
 N-nest: every lane present in two valid runs of a format equals itself at every boundary both kept;
 N-draw: in every run of N1 to N3, the 20 lanes (logged before the run, recomputed here by the same rule) equal, at every
   kept boundary, the desktop's replay of those lanes (n_run, no artifact, no split, the same image, runs file and INIT
   rows), bit for bit; a lane with a mark on the card is judged only after the marks' replay (mode replay);
 C-N1b on the card's records (the lead's ruling of 2026-11-30, replacing C-N1, which failed as specified on the desktop):
   the first valid binary256 N1 run's N-draw lanes and C-N1b's lane (cn1b.json: 2,689) replayed on the desktop with that
   lane's x one unit in the last place up: N-draw must report exactly that lane, its state, at every one of the run's
   kept boundaries (6 for the hour), and no other lane;
 C-N2: the first valid binary64 N1 run's record with lanes 2,047 and 2,048 swapped (states and lane bytes) in a copy of
   its first kept record: N-draw against that run's replay must report exactly both lanes at that boundary, and nothing
   else;
 C-N6: the two smallest valid binary64 N1 runs (nested): one state byte flipped (lane 17's x) in a copy of the larger
   run's first kept record: N-nest must report exactly that lane at that boundary, and nothing else.
 Each comparison's line names the run's C and F from its own command line and its device from its own device line."""


def mode_compare(cfg, a):
    g = gpu_dir(cfg, a)
    log = i_lib.Log(cfg["logs"], "compare", SCRIPT, [COMPARE_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    cpu = i_lib.Cpu("compare", os.path.join(cfg["scratch"], "cpu.tsv"))
    ind, plan = dpaths(cfg, a)
    pop = Pop({f: os.path.join(ind, plan["base"][f]["path"]) for f in FMTS}, os.path.join(ind, plan["copies"]["path"]))
    od = os.path.join(cfg["desk"], "compare-%s" % a.run)
    os.makedirs(od, exist_ok=True)
    rows = card_rows(g)
    # N0's card half
    n0 = latest_json(os.path.join(g, "out"), "n0", "n0.json")
    for f in FMTS:
        x = n0.get(f, {})
        pres = [os.path.join(g, "out", n0["_dir"], os.path.basename(q)) for q in x.get("chunk_runs", [])]
        pres.append(os.path.join(g, "out", n0["_dir"], os.path.basename(x.get("reopen_run", ""))))
        segs = [read(q + ".seg.bin") for q in pres if os.path.isfile(q + ".seg.bin")]
        log.check(len(segs) == 3 and segs[0] == segs[1] == segs[2], "N0(b) and (c) %s on the card: --chunk 2048, --chunk "
                  "1024 and the reopen run give one record (%s)" % (f, sha(segs[0])[:16] if segs else "-"))
        dsk = os.path.join(cfg["desk"], "n0a-n17f28af8", "b64-%s-k1.n.seg.bin" % f)
        if segs:
            ok = os.path.isfile(dsk)
            d, common = nest_compare(read(dsk), 64, [40], segs[0], n0["lanes"], [40], ESZ[f]) if ok else ([], [])
            log.check(ok and not d and common == [40], "N0 %s: the card's lanes 0 to 63 at step 40 (hip:0, %d lanes, --chunk "
                      "2048, image %s, runs %s) against N0(a2)'s 64-lane desktop run (the software executor, no split; "
                      "n0a.002's k1, %s): %d differences" % (f, n0["lanes"], IMG_SHA[f][:16], P0000_SHA[f][:16],
                                                            sha(read(dsk))[:16] if ok else "missing", len(d)))
    # N-anchor, N-nest
    for f in FMTS:
        mine = [r for r in rows if r["fmt"] == f and r["valid"]]
        n1f = [r for r in mine if r["mode"] == "n1" and r["lanes"] >= NOBJ]
        if n1f:
            r = n1f[0]
            an = read(os.path.join(ind, plan["anchor"][f]["path"]))
            d, cmpd = anchor_compare(read(r["pre_l"] + ".seg.bin"), r["lanes"], r["nsegs"], an, ESZ[f])
            log.check(cmpd and not d, "N-anchor %s: %s (%d lanes, image %s, runs %s, INIT %s, C %d, F %g, hip:0) lanes 0 to "
                      "2,686 at step 40 against DEBRIS-M's piece 0 (%s, %s): %d differences" % (
                          f, r["tag"], r["lanes"], IMG_SHA[f][:16], r["runs_sha256"][:16], r["init_sha256"][:16], CHUNK,
                          REOPEN_SLOW, ANCHOR_SRC[f], ANCHOR_SHA[f][:16], len(d)))
        for i in range(len(mine)):
            for j in range(i + 1, len(mine)):
                A, B = sorted((mine[i], mine[j]), key=lambda r: r["lanes"])
                d, common = nest_compare(read(A["pre_l"] + ".seg.bin"), A["lanes"], A["nsegs"],
                                         read(B["pre_l"] + ".seg.bin"), B["lanes"], B["nsegs"], ESZ[f])
                log.check(not d and common, "N-nest %s: %s (%d) against %s (%d) at steps %s: %d differences" % (
                    f, A["tag"], A["lanes"], B["tag"], B["lanes"], common, len(d)))
    # N-draw
    def opt_of(r, name):
        w = r.get("argv", "").split()
        return w[w.index(name) + 1] if name in w else "-"

    def side(r):
        dv = device_fields(r.get("device"))
        return "%s, %d lanes, image %s, s 1, depth %d, runs %s, INIT %s, copies %s, C %s, F %s, %s" % (
            r["fmt"], r["lanes"], IMG_SHA[r["fmt"]][:16], DEPTH, r["runs_sha256"][:16], r["init_sha256"][:16],
            plan["copies"]["sha256"][:16], opt_of(r, "--chunk"), opt_of(r, "--reopen-slow"),
            ("device %s" % dv["name"]) if dv.get("name") else "the software executor (a desktop test)")

    def replay_of(r, lanes, tag, plant=None):
        f = r["fmt"]
        img = os.path.join(ind, plan["images"][f]["path"])
        rp = os.path.join(ind, plan["runs"][f][r["runs"]]["path"])
        ip = os.path.join(od, "%s.%s.init.bin" % (r["tag"], tag))
        if not os.path.exists(ip):
            desk_init(cfg, pop, plan, f, lanes, ip, plant=plant)
        pre = os.path.join(od, "%s.%s" % (r["tag"], tag))
        if not os.path.exists(pre + ".seg.bin"):
            P = drv(cfg, "n_run", "run", pre, img, rp, ip, len(lanes), ["--seg-steps", "1", "--keep-every", "40"])
            if P.rc:
                raise SystemExit("the replay %s: n_run exit %s" % (pre, P.rc))
        return read(pre + ".seg.bin")

    for r in rows:
        if not r.get("pre_l") or not os.path.isfile(r["pre_l"] + ".seg.bin"):
            continue
        f = r["fmt"]
        lanes, _d = draw_lanes(r["lanes"])
        if lanes != r["draw"]:
            log.check(False, "N-draw %s: the lanes logged before the run are not the rule's" % r["tag"])
            continue
        rep = replay_of(r, lanes, "draw")
        marked = set(m[2] for m in r.get("marks", []))
        d, common, kept = draw_compare(read(r["pre_l"] + ".seg.bin"), r["lanes"], r["nsegs"], lanes, rep, r["nsegs"], ESZ[f])
        hard = [x for x in d if x[1] not in marked]
        log.check(not hard and common == kept and kept, "N-draw %s (%s) against the desktop's replay (the software "
                  "executor, no split, no reopen) of lanes %s at steps %s: %d differences (%d in marked lanes, pending the "
                  "replay)" % (r["tag"], side(r), lanes, common, len(d), len(d) - len(hard)))
    # the controls on the card's records
    v256 = [r for r in rows if r["mode"] == "n1" and r["fmt"] == "fp256" and r["valid"] and r.get("pre_l")]
    v64 = sorted([r for r in rows if r["mode"] == "n1" and r["fmt"] == "fp64" and r["valid"] and r.get("pre_l")],
                 key=lambda r: r["lanes"])
    cpath = os.path.join(cfg["desk"], "cn1b", "cn1b.json")
    c1 = json.load(open(cpath, "rb")) if os.path.isfile(cpath) else None
    if v256 and c1 and v256[0]["lanes"] > c1["lane"]:
        r = v256[0]
        lanes, _d = draw_lanes(r["lanes"])
        lanes1 = sorted(set(lanes) | {c1["lane"]})
        rep = replay_of(r, lanes1, "cn1b", plant=(c1["lane"], c1["word"]))
        d, common, kept = draw_compare(read(r["pre_l"] + ".seg.bin"), r["lanes"], r["nsegs"], lanes1, rep, r["nsegs"], 32)
        got = sorted(set((x[1], x[2]) for x in d))
        steps = sorted(set(x[0] for x in d if x[1] == c1["lane"]))
        log.check(got == [(c1["lane"], "state")] and steps == kept and kept, "C-N1b (control) %s (%s): the replay of lanes "
                  "%s with lane %d's x one ulp up: N-draw reports %s at steps %s of %s: exactly that lane at every boundary, "
                  "as it must" % (r["tag"], side(r), lanes1, c1["lane"], got, steps, kept))
    if v64 and v64[0]["lanes"] > 2048:
        r = v64[0]
        lanes, _d = draw_lanes(r["lanes"])
        rep = replay_of(r, lanes, "draw")
        card = bytearray(read(r["pre_l"] + ".seg.bin"))
        n, w = r["lanes"], NST * 8
        _r, _s, so, lo = seg_records(bytes(card), n, 8)[0]
        st0 = sorted(by_step(bytes(card), n, 8, r["nsegs"]))[0]
        a_, b_ = card[so + 2047 * w:so + 2048 * w], card[so + 2048 * w:so + 2049 * w]
        card[so + 2047 * w:so + 2048 * w], card[so + 2048 * w:so + 2049 * w] = b_, a_
        card[lo + 2047], card[lo + 2048] = card[lo + 2048], card[lo + 2047]
        d, _c, _k = draw_compare(bytes(card), n, r["nsegs"], lanes, rep, r["nsegs"], 8)
        got = sorted(set((x[0], x[1]) for x in d))
        log.check(got == [(st0, 2047), (st0, 2048)], "C-N2 (control) %s (%s): lanes 2,047 and 2,048 swapped in a copy of its "
                  "first record (step %d): N-draw reports %s: exactly both lanes at that boundary, as it must" % (
                      r["tag"], side(r), st0, got))
    if len(v64) >= 2:
        A, B = v64[0], v64[1]
        big = bytearray(read(B["pre_l"] + ".seg.bin"))
        stB = sorted(by_step(bytes(big), B["lanes"], 8, B["nsegs"]))[0]
        so, _lo = by_step(bytes(big), B["lanes"], 8, B["nsegs"])[stB]
        big[so + 17 * NST * 8 + 8 + 3] ^= 0x01
        d, _c = nest_compare(read(A["pre_l"] + ".seg.bin"), A["lanes"], A["nsegs"], bytes(big), B["lanes"], B["nsegs"], 8)
        log.check([(x[0], x[1]) for x in d] == [(stB, 17)], "C-N6 (control) %s against %s with one state byte flipped (lane "
                  "17's x, step %d) in a copy of the larger run's record: N-nest reports %s: exactly that lane, as it must" % (
                      A["tag"], B["tag"], stB, [(x[0], x[1], x[2]) for x in d]))
    cpu.close()
    sys.exit(1 if log.close() else 0)


REPLAY_CRIT = """replay (phase 2, desktop): every mark on the card (each run's .marks.bin: run, segment, lane, the lane's scratch
before and its state after) replayed by the archive's interpreter (cft_golden.lang, the program's source at its format,
the run's bank and shared values from the staged runs file) for one segment from the mark's boundary state, its state
compared with the card's after the segment (equal bits, or both NaN): equal, the lane's records stand; not equal, that
lane's later states are void (DEBRIS-J's replay, tests/j_harness.py). Its selftest: unmarked lane-segments of the desktop's
own N0(a) outputs replayed the same way equal the executor's state."""


def golden_mods(cfg):
    sys.path.insert(0, os.path.join(cfg["fp256"], "python"))
    from cft_golden import formats, softfloat
    from cft_golden import lang
    return lang, softfloat, {"fp64": formats.FP64, "fp256": formats.FP256}


REPLAY_GRAPHS = {}


def replay_one(cfg, fmt, runs_b, r, pre_words, post_words, golden):
    """j_harness.replay_one, for the s = 1 program: the interpreter's state after one segment from pre_words."""
    lang, sf, F = golden
    stem = "program-d7-%s" % fmt
    src = os.path.join(cfg["systems"], stem + ".cftl")
    if fmt not in REPLAY_GRAPHS:
        REPLAY_GRAPHS[fmt] = lang.compile_text(read(src), os.path.basename(src), fmt).graph
    gph = REPLAY_GRAPHS[fmt]
    man = json.load(open(os.path.join(cfg["img1"], stem + ".manifest.json"), "rb"))
    nst = sum(1 for e in man["scratch"]["layout"] if e["kind"] == "state")
    lane_names = [e["name"] for e in man["scratch"]["layout"] if e["kind"] != "state"]
    if [x[0] for x in gph.lane] != lane_names:
        raise SystemExit("the graph's lane params are not the manifest's order")
    p = runs_parse(runs_b)
    esz = p["esz"]
    rec = runs_b[p["off0"] + r * p["rec"]:p["off0"] + (r + 1) * p["rec"]]
    bank = rec[8 + esz:8 + esz + p["ncon"] * esz]
    bankv = {}
    for bnk in man["bank"]:
        if bnk["kind"] == "param":
            bankv[bnk["name"]] = int.from_bytes(bank[bnk["slot"] * esz:(bnk["slot"] + 1) * esz], "little")
    rr = lang.run(gph, [pre_words[:nst]], S1, lane_params=[pre_words[nst:]], param_bits=bankv)
    got = rr.states[0]
    fm = F[fmt]
    same = all(x == y or (sf.is_nan(fm, x) and sf.is_nan(fm, y)) for x, y in zip(got, post_words))
    return same, got, int(rr.flags)


def words(b, esz):
    return [int.from_bytes(b[i:i + esz], "little") for i in range(0, len(b), esz)]


def mode_replay(cfg, a):
    log = i_lib.Log(cfg["logs"], "replay", SCRIPT, [REPLAY_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    cpu = i_lib.Cpu("replay", os.path.join(cfg["scratch"], "cpu.tsv"))
    golden = golden_mods(cfg)
    ind, plan = dpaths(cfg, a)
    # selftest: N0(a2)'s 64-lane k1 runs, segment 1, lanes 0 and 1, at each format
    for f in FMTS:
        e = ESZ[f]
        rb = read(os.path.join(ind, plan["runs"][f]["f40"]["path"]))
        p = runs_parse(rb)
        init = read(os.path.join(cfg["desk"], "n0a", "base64-%s.init.bin" % f))
        seg = read(os.path.join(cfg["desk"], "n0a", "b64-%s-k1.n.seg.bin" % f))
        recs = seg_records(seg, 64, e)
        lane_b = NSCR * e
        shv = rb[p["off0"] + 8 + e + p["ncon"] * e:p["off0"] + p["rec"]]
        shslots = struct.unpack_from("<%dI" % p["nsh"], rb, 32)
        for lane in (0, 1):
            pre = bytearray(init[lane * lane_b:(lane + 1) * lane_b])
            for i, sl in enumerate(shslots):
                pre[sl * e:(sl + 1) * e] = shv[i * e:(i + 1) * e]
            _r, _s, so, lo = recs[0]
            post = words(seg[so + lane * NST * e:so + (lane + 1) * NST * e], e)
            same, _got, fl = replay_one(cfg, f, rb, 0, words(bytes(pre), e), post, golden)
            log.check(same, "selftest %s: N0(a2)'s run, segment 1, lane %d: the interpreter's state equals the executor's "
                      "(flags 0x%02x, lane byte 0x%02x)" % (f, lane, fl, seg[lo + lane]))
    if a.gpu or os.path.isdir(os.path.join(cfg["dn"], "gpu", a.run)):
        g = gpu_dir(cfg, a)
        n = 0
        for dp, _dn, fns in os.walk(os.path.join(g, "out")):
            for fn in sorted(fns):
                if not fn.endswith(".marks.bin") or not os.path.getsize(os.path.join(dp, fn)):
                    continue
                pv = prov_read(os.path.join(dp, fn[:-len(".marks.bin")] + ".prov.txt"))
                runs_rel = pv["runs"].split()[0]
                rb = read(os.path.join(ind, runs_rel[3:]) if runs_rel.startswith("in/") else os.path.join(g, runs_rel))
                if sha(rb) != pv["runs"].split()[2]:
                    raise SystemExit("%s: the runs file found is not the one the run names" % fn)
                p = runs_parse(rb)
                f = {8: "fp64", 32: "fp256"}[p["esz"]]
                mk = read(os.path.join(dp, fn))
                for (rr, ss, ll, pre, post) in marks_list(mk, p["nscr"], p["esz"]):
                    same, _got, _fl = replay_one(cfg, f, rb, rr, words(pre, p["esz"]), words(post, p["esz"]), golden)
                    n += 1
                    log.check(True, "mark %s run %d segment %d lane %d: the replay %s the card's state" % (
                        fn, rr, ss, ll, "EQUALS" if same else "DIFFERS FROM"))
        log.w("the card's marks replayed: %d" % n)
    cpu.close()
    sys.exit(1 if log.close() else 0)


ANALYZE_CRIT = """analyze (phase 2, desktop): N1 to N3 from the card's own records (out/n1, n2, n3 .NNN/*.json, each run's calls
file and smi.tsv), as gpu-n1 to gpu-n3 defined them before the data, and the records that bear on the moving X, fixed
before this mode read the calls files:
 each run: R (the timed region's steps x 15 s / its wall time) and X = N R, X over J2's (a ratio of rates), the timed calls,
   the reopens, the largest call, the guard's stop;
 each run's calls (all its segment calls follow the warm-up, so all are timed): their times' 10th, 50th and 90th
   percentiles and largest (ms); the host's time between calls, inside a segment (a call's end to the next call's start)
   and between segments (a segment's last call's end to the next segment's first call's start), each as its median, any
   gap holding a reopen left out; and the share of the timed region spent inside calls;
 each run's card, from its smi.tsv: the rows inside its timed region at 50 % use or more, as the medians of the SM clock,
   the memory clock, the temperature, the power, the use and the memory used;
 the capacities, for each format: the largest size measured at R >= 1.0 and at R >= 1.1 in a valid run (a capacity is a
   size run, never an interpolation), with every valid run at that size; and the smallest size measured above it, with its
   R: between them the capacity is unmeasured;
 N3: R in each 10 minutes of wall time from the timed region's start (the part window given apart), the least and the
   trend over the whole windows (the last over the first). No pass condition.
 CLOCK (added in phase 2 on 2026-12-03, after load's mapping showed cft-gpu's wall and monotonic clocks drifting apart
   within runs: post hoc, and labelled so). n_run times its calls, and so the timed region, on CLOCK_MONOTONIC in cft-gpu.
   Each run's timed region is also put on cft-gpu's wall clock (its smi.tsv rows: local time + 0.5 s against each
   reading's monotonic end, linear between rows), which kept to Windows' clock (measured apart: the samplers' VM-load
   edges at each command's ends, and clock.tsv). R on the wall clock = the timed region's steps x 15 s / its wall-clock
   span: the plan's R, "the timed region's wall time"; its error is about the wall clock's largest step between rows plus
   1 s, over the span. The capacities, and N3's R in each 10 minutes of the wall clock, are given by it beside the
   driver's.
   analyze.003 (phase 2, 2026-12-03, at the lead's request after .002) adds no figure that .002 gave differently: it gives
   each N3 window's own wall-over-monotonic factor, and names the driver's windows by its clock. A wall-clock window has
   no factor applied to it: its edges are 600 s apart on the wall clock and each segment's end is put on that clock by
   the rows around it, so its factor is read back as its 600 s over the monotonic time between its edges (the same rows,
   inverted). A driver's window is 600 s of CLOCK_MONOTONIC, and its factor is the wall clock's span over those 600 s."""


def wall_fn(pre):
    """cft-gpu's wall clock (UTC epoch s) at a time on its monotonic clock (ns), from the run's smi.tsv rows: each row's
    local time (whole seconds, at -0700) + 0.5 s against its reading's monotonic end, linear between rows and at the
    monotonic rate beyond them. Its error is the wall clock's own: whole seconds, and the forward steps that keep it to
    real time. Returns (the function, the rows' points, the largest step between rows (s))."""
    pts = sorted((int(r["ta_ns"]), _local_epoch(r["local"]) + 0.5) for r in _tsv(pre + ".smi.tsv"))

    def f(m):
        if m <= pts[0][0]:
            return pts[0][1] - (pts[0][0] - m) / 1e9
        if m >= pts[-1][0]:
            return pts[-1][1] + (m - pts[-1][0]) / 1e9
        lo, hi = 0, len(pts) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if pts[mid][0] <= m:
                lo = mid
            else:
                hi = mid
        (m0, w0), (m1, w1) = pts[lo], pts[hi]
        return w0 + (w1 - w0) * (m - m0) / float(m1 - m0)
    steps = [(pts[i + 1][1] - pts[i][1]) - (pts[i + 1][0] - pts[i][0]) / 1e9 for i in range(len(pts) - 1)]
    return f, pts, max([abs(x) for x in steps] or [0.0])


def wall_inv(pts, w):
    """wall_fn's map turned round: the monotonic time (ns) at a wall-clock time (UTC epoch s), on the same rows (the
    wall clock's row times never fall: it was stepped forward only)."""
    if w <= pts[0][1]:
        return pts[0][0] - (pts[0][1] - w) * 1e9
    if w >= pts[-1][1]:
        return pts[-1][0] + (w - pts[-1][1]) * 1e9
    lo, hi = 0, len(pts) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if pts[mid][1] <= w:
            lo = mid
        else:
            hi = mid
    (m0, w0), (m1, w1) = pts[lo], pts[hi]
    return float(m0) if w1 == w0 else m0 + (m1 - m0) * (w - w0) / (w1 - w0)


def wall_windows(pre, f, t_a, span_s=600.0, s=S1, pts=None):
    """R in each 10 minutes of cft-gpu's wall clock from the timed region's start: a segment counts in the window where
    its last call ends (mapped to the wall clock); the last window is as long as the region's remainder. With the rows
    (pts), each window also carries its monotonic span and its factor (wall over monotonic)."""
    segk = {}
    for r in calls_rows(pre + ".calls.tsv"):
        if r["kind"] == "call":
            segk.setdefault((int(r["run"]), int(r["seg"])), []).append(int(r["t0_ns"]) + int(r["ns"]))
    ends = sorted(f(max(v)) for v in segk.values())
    w_a = f(t_a)
    out, k = [], 0
    while w_a + k * span_s < ends[-1]:
        w0, w1 = w_a + k * span_s, min(ends[-1], w_a + (k + 1) * span_s)
        n = sum(1 for x in ends if w0 < x <= w1)
        out.append({"window": k, "seconds": w1 - w0, "segments": n, "R": n * s * H_STEP / (w1 - w0) if w1 > w0 else None})
        if pts:
            ms = (wall_inv(pts, w1) - wall_inv(pts, w0)) / 1e9
            out[-1]["mono_s"], out[-1]["factor"] = ms, ((w1 - w0) / ms if ms > 0 else None)
        k += 1
    return out


def call_records(pre):
    """A run's calls: the times (ms), the host's gaps between calls inside a segment and between segments (ms; a gap that
    holds a reopen is left out), and the share of the timed region inside calls."""
    rows = calls_rows(pre + ".calls.tsv")
    ns, gin, gseg = [], [], []
    prev, reopen_between = None, False
    for r in rows:
        if r["kind"] == "reopen":
            reopen_between = True
            continue
        if r["kind"] != "call":
            continue
        ns.append(int(r["ns"]))
        if prev is not None and not reopen_between:
            gap = (int(r["t0_ns"]) - (int(prev["t0_ns"]) + int(prev["ns"]))) / 1e6
            ((gin if (r["run"], r["seg"]) == (prev["run"], prev["seg"]) else gseg)).append(gap)
        prev, reopen_between = r, False
    calls = [r for r in rows if r["kind"] == "call"]
    t_a = int(calls[0]["t0_ns"])
    t_b = max(int(r["t0_ns"]) + int(r["ns"]) for r in calls)
    return {"n": len(ns), "p10": _q(ns, 0.1) / 1e6, "p50": _med(ns) / 1e6, "p90": _q(ns, 0.9) / 1e6, "max": max(ns) / 1e6,
            "gap_in": _med(gin), "gap_seg": _med(gseg), "share": sum(ns) / float(t_b - t_a), "t_a": t_a, "t_b": t_b}


def smi_records(pre, t_a, t_b):
    rows = [x for x in _tsv(pre + ".smi.tsv") if int(x["tb_ns"]) >= t_a and int(x["ta_ns"]) <= t_b]
    busy = [x for x in rows if x["util"] not in ("None", "") and int(x["util"]) >= 50]

    def m(k, cast=float):
        v = [cast(x[k]) for x in busy if x[k] not in ("None", "", "[N/A]")]
        return _med(v)
    return {"rows": len(rows), "busy_rows": len(busy), "sm": m("sm_mhz"), "mem": m("mem_mhz"), "temp": m("temp"),
            "power": m("power_w"), "util": m("util"), "mem_mib": m("mem_mib")}


def mode_analyze(cfg, a):
    g = gpu_dir(cfg, a)
    log = i_lib.Log(cfg["logs"], "analyze", SCRIPT, [ANALYZE_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    cpu = i_lib.Cpu("analyze", os.path.join(cfg["scratch"], "cpu.tsv"))
    rows = card_rows(g)
    for r in rows:
        log.w("FIG %s %s N=%d %s: R %s, X %s obj-s/s (%s of J2's, rates over rates); %s timed calls, largest %.1f ms; %s "
              "reopens%s; the guard %s; %s" % (
                  r["mode"].upper(), r["fmt"], r["lanes"], r["tag"], "%.4f" % r["R"] if r["R"] else "-",
                  "%.1f" % r["X"] if r["X"] else "-", "%.4f" % (r["X"] / X_J2[r["fmt"]]) if r["X"] else "-",
                  r.get("timed_calls"), r.get("call_max_ms", 0), r.get("reopens"), " STORM" if r.get("reopen_storm") else "",
                  "stopped" if r.get("median_stop") else "not stopped", "valid" if r["valid"] else "void: " +
                  ",".join(r["failed"])))
    stops = [r for r in rows if r.get("median_stop")]
    log.w("FIG the guard's stops: %d%s" % (len(stops), "".join("; %s: the median %.1f ms over %s ms" % (
        r["tag"], r.get("median16_ms", -1), r.get("median_limit_ms")) for r in stops)))
    for r in rows:
        if not r.get("pre_l") or not os.path.isfile(r["pre_l"] + ".calls.tsv"):
            continue
        c = call_records(r["pre_l"])
        sm = smi_records(r["pre_l"], c["t_a"], c["t_b"])
        log.w("CALLS %s: %d calls; times p10/p50/p90/largest %.1f/%.1f/%.1f/%.1f ms; the host between calls %.2f ms inside a "
              "segment, %.2f ms between segments (medians); %.4f of the timed region inside calls; the card (%d of %d rows at "
              "50 %% use or more) SM %s MHz, memory %s MHz, %s C, %s W, use %s %%, %s MiB (medians)" % (
                  r["tag"], c["n"], c["p10"], c["p50"], c["p90"], c["max"], c["gap_in"] if c["gap_in"] is not None else -1,
                  c["gap_seg"] if c["gap_seg"] is not None else -1, c["share"], sm["busy_rows"], sm["rows"], sm["sm"],
                  sm["mem"], sm["temp"], sm["power"], sm["util"], sm["mem_mib"]))
    for r in rows:
        r["R_wall"] = r["X_wall"] = None
        if not r.get("pre_l") or not os.path.isfile(r["pre_l"] + ".smi.tsv") or not r.get("timed_segments"):
            continue
        c = call_records(r["pre_l"])
        fw, pts, step = wall_fn(r["pre_l"])
        W = fw(c["t_b"]) - fw(c["t_a"])
        M = (c["t_b"] - c["t_a"]) / 1e9
        r["F"], r["R_wall"] = W / M, r["timed_segments"] * S1 * H_STEP / W
        r["X_wall"] = r["lanes"] * r["R_wall"]
        log.w("CLOCK %s: the timed region %.1f s on cft-gpu's monotonic clock, %.1f s on its wall clock (wall over "
              "monotonic %.4f; the wall clock's largest step between rows %.2f s, so R is good to about %.2f %%); R %.4f by "
              "the driver, %.4f on the wall clock; X %.1f and %.1f obj-s/s; the median call %.1f ms by the driver, %.1f ms "
              "on the wall clock" % (r["tag"], M, W, r["F"], step, 100.0 * (step + 1.0) / W, r["R"], r["R_wall"], r["X"],
                                     r["X_wall"], c["p50"], c["p50"] * r["F"]))
    for f in FMTS:
        for t in (R_REAL, R_FAST):
            ok = [r for r in rows if r["fmt"] == f and r["valid"] and r.get("R_wall") and r["R_wall"] >= t]
            if not ok:
                log.w("FIG capacity on the wall clock %s R >= %.1f: no size measured" % (f, t))
                continue
            n = max(r["lanes"] for r in ok)
            above = sorted((r for r in rows if r["fmt"] == f and r["valid"] and r.get("R_wall") and r["lanes"] > n),
                           key=lambda r: r["lanes"])
            log.w("FIG capacity on the wall clock %s R >= %.1f: %d lanes; its runs %s; the next size measured above it %s" % (
                f, t, n, ", ".join("%s R %.4f X %.1f" % (r["tag"], r["R_wall"], r["X_wall"]) for r in rows
                                   if r["fmt"] == f and r["lanes"] == n and r.get("R_wall")),
                ("%d lanes (%s R %.4f): unmeasured between, a gap of %d lanes (%.1f %% of %d)" % (
                    above[0]["lanes"], above[0]["tag"], above[0]["R_wall"], above[0]["lanes"] - n,
                    100.0 * (above[0]["lanes"] - n) / n, n)) if above else "none (no larger size measured)"))
    for r in rows:
        if r["mode"] == "n3" and r.get("pre_l") and r.get("R_wall"):
            c = call_records(r["pre_l"])
            fw, pts, step = wall_fn(r["pre_l"])
            tm = wall_windows(r["pre_l"], fw, c["t_a"], pts=pts)
            whole = [w for w in tm if w["seconds"] >= 599.0]
            part = [w for w in tm if w["seconds"] < 599.0]
            log.w("FIG N3 on the wall clock %s: R in each whole 10 minutes %s; least %.4f; trend (the last over the first) "
                  "%.4f; the part window %s" % (r["tag"], [round(w["R"], 4) for w in whole], min(w["R"] for w in whole),
                                                whole[-1]["R"] / whole[0]["R"],
                                                ["%.1f s: R %.4f" % (w["seconds"], w["R"]) for w in part]))
            log.w("FIG N3 on the wall clock %s: each window's segments %s; its monotonic seconds %s; its factor (wall over "
                  "monotonic, read back from the rows) %s" % (
                      r["tag"], [w["segments"] for w in tm], ["%.1f" % w["mono_s"] for w in tm],
                      ["%.4f" % w["factor"] for w in tm]))
    for f in FMTS:
        valid = [r for r in rows if r["fmt"] == f and r["valid"] and r["R"]]
        for t in (R_REAL, R_FAST):
            n, r = capacity(rows, f, t, 1.0)
            if not n:
                log.w("FIG capacity %s R >= %.1f: no size measured" % (f, t))
                continue
            same = [x for x in valid if x["lanes"] == n]
            above = sorted((x for x in valid if x["lanes"] > n), key=lambda x: x["lanes"])
            log.w("FIG capacity %s R >= %.1f: %d lanes; its runs %s; the next size measured above it %s" % (
                f, t, n, ", ".join("%s R %.4f X %.1f" % (x["tag"], x["R"], x["X"]) for x in same),
                ("%d lanes (%s R %.4f): the capacity lies between, unmeasured, a gap of %d lanes (%.1f %% of %d)" % (
                    above[0]["lanes"], above[0]["tag"], above[0]["R"], above[0]["lanes"] - n,
                    100.0 * (above[0]["lanes"] - n) / n, n)) if above else "none (no larger size measured)"))
    for r in rows:
        if r["mode"] == "n3" and r.get("pre_l") and os.path.isfile(r["pre_l"] + ".calls.tsv"):
            P = row_proc_rep({"pre": r["pre_l"]})
            tm = ten_minute_rates(calls_rows(r["pre_l"] + ".calls.tsv"), rep_int(P, "timed_start_ns", 0))
            whole = [w for w in tm if w["seconds"] >= 599.0]
            part = [w for w in tm if w["seconds"] < 599.0]
            log.w("FIG N3 by the driver's clock (CLOCK_MONOTONIC in cft-gpu) %s: R in each whole 10 minutes of that clock "
                  "%s; least %.4f; trend (the last over the first) %.4f; the part window %s" % (
                      r["tag"], [round(w["R"], 4) for w in whole], min(w["R"] for w in whole),
                      whole[-1]["R"] / whole[0]["R"], ["%.1f s: R %.4f" % (w["seconds"], w["R"]) for w in part]))
            if os.path.isfile(r["pre_l"] + ".smi.tsv"):
                fw, _pts, _step = wall_fn(r["pre_l"])
                t0, fac = rep_int(P, "timed_start_ns", 0), []
                for w in tm:
                    m0 = t0 + w["window"] * 600 * 10 ** 9
                    m1 = m0 + w["seconds"] * 1e9
                    fac.append("%.4f" % ((fw(m1) - fw(m0)) / w["seconds"]))
                log.w("FIG N3 by the driver's clock %s: each window's segments %s; its factor (the wall clock's span over its "
                      "monotonic seconds) %s" % (r["tag"], [w["segments"] for w in tm], fac))
    cpu.close()
    sys.exit(1 if log.close() else 0)


LOAD_CRIT = """load (phase 2, desktop): the other load over each run's timed region (DEBRIS-N's plan, "Rates are measured on a
quiet card and a quiet desktop": each run states, over its timed region, the other processes' GPU use and processor use,
median and largest, and the card's memory beyond its own), from the lead's Windows samplers (ledger
debris-n/gpu/samplers/w1 and w2, written by tests/n_winsampler.ps1, whose header gives their format) and the card's records
(ledger debris-n/gpu/r1), fixed before this mode read the samplers' rows:
 the timed region of a run of N1 to N3: from its first call's start to its last call's end, by its calls file (cft-gpu's
   monotonic clock); mapped to cft-gpu's wall clock by the run's smi.tsv rows (each row's local time, whole seconds, at
   -0700, + 0.5 s, against its reading's monotonic end, linear between rows: n_harness's wall_fn; a change made in phase
   2 before load.002, after load.001's single offset per run met the clocks' drift within runs); then to Windows' clock by the window's
   clock.tsv (cft-gpu's lead over Windows', the mean of the readings with a round trip under 1 s at the window's start and
   at its end, taken as linear in time between them);
 the intervals counted: the sampler's rows whose whole interval [utc - dt_s, utc] lies inside the timed region;
 the processors: each counted row's 'others' (busy less the WSL VM, vmmem* and vmwp, less the sampler; cycles over 2.496
   GHz, in logical processors of 12), with the VM's and the machine's busy, and others_tick (the plan's counter, user +
   kernel time) beside them, each as the median and the largest over the counted rows; the 3 heaviest other processes by
   name (their mean share over the counted rows; ids stay in the ledger);
 the card: in each counted interval, on the card's adapter (meta.json's card_luid), the busiest engine's use summed over the
   processes other than the VM's (gpu.tsv, percent of the interval), as the median and the largest; System's Copy engine
   and the other Windows processes also apart. The VM's own figures under vmwp are catch-ups, not rates (lead.md 2026-12-02
   06:37), and are not used;
 the card's memory beyond the run's own: gpu-n1's rule (the lead's ruling of 2026-11-30) recomputed here from the run's
   smi.tsv and calls file, beside the harness's figure;
 the baselines: the rows wholly inside 08:00:00 to 08:10:00 (w1) and 17:30:00 to 17:40:00 (w2), local time.
No pass condition: a measurement, stated with each run."""


def _utc_epoch(iso):
    """'2026-12-02T14:49:24.135Z' to seconds since the epoch (UTC)."""
    import calendar
    base, _, frac = iso.rstrip("Z").partition(".")
    return calendar.timegm(time.strptime(base, "%Y-%m-%dT%H:%M:%S")) + (float("0." + frac) if frac else 0.0)


def _local_epoch(s, zone_h=-7):
    """'2026-12-02 08:16:45' at UTC+zone_h to seconds since the epoch."""
    import calendar
    return calendar.timegm(time.strptime(s, "%Y-%m-%d %H:%M:%S")) - zone_h * 3600


def _tsv(path):
    rows, cols = [], None
    for ln in read(path).decode("utf-8", "replace").splitlines():
        if not ln.strip() or ln.startswith("#"):
            continue
        w = ln.split("\t")
        if cols is None:
            cols = w
            continue
        rows.append(dict(zip(cols, w)))
    return rows


def _med(v):
    v = sorted(v)
    if not v:
        return None
    n = len(v)
    return v[n // 2] if n % 2 else 0.5 * (v[n // 2 - 1] + v[n // 2])


def _q(v, q):
    v = sorted(v)
    if not v:
        return None
    return v[min(len(v) - 1, max(0, int(round(q * (len(v) - 1)))))]


def run_region(pre):
    """A run's timed region on cft-gpu's monotonic clock (ns), from its calls file: (first call's start, last call's end,
    the calls file's rows)."""
    rows = calls_rows(pre + ".calls.tsv")
    calls = [r for r in rows if r["kind"] == "call"]
    return int(calls[0]["t0_ns"]), max(int(r["t0_ns"]) + int(r["ns"]) for r in calls), rows


def mono_to_wall(pre):
    """cft-gpu's wall clock (UTC epoch s) less its monotonic clock (s), from the run's smi.tsv: the median of local +
    0.5 s - ta over its rows, with the bounds max(local - ta) and min(local + 1 - ta)."""
    s = _tsv(pre + ".smi.tsv")
    est = [_local_epoch(r["local"]) + 0.5 - int(r["ta_ns"]) / 1e9 for r in s]
    lo = max(_local_epoch(r["local"]) - int(r["ta_ns"]) / 1e9 for r in s)
    hi = min(_local_epoch(r["local"]) + 1.0 - int(r["ta_ns"]) / 1e9 for r in s)
    return _med(est), lo, hi, s


def vm_lead(clock_rows, label_start, label_end):
    """cft-gpu's lead over Windows (s) as a function of Windows' UTC epoch, linear between the readings with a round trip
    under 1 s at the start and at the end."""
    def pick(lab):
        rr = [r for r in clock_rows if r["label"] == lab and float(r["rtt_ms"]) < 1000.0]
        t = _med([0.5 * (_utc_epoch(r["utc_before"]) + _utc_epoch(r["utc_after"])) for r in rr])
        return t, sum(float(r["offset_ms"]) for r in rr) / len(rr) / 1e3, len(rr)
    t0, o0, n0 = pick(label_start)
    t1, o1, n1 = pick(label_end)
    return (lambda t: o0 + (o1 - o0) * max(0.0, min(1.0, (t - t0) / (t1 - t0)))), (t0, o0, n0, t1, o1, n1)


def load_rows(sdir):
    meta = json.load(open(os.path.join(sdir, "meta.json"), "rb"))
    samples = _tsv(os.path.join(sdir, "samples.tsv"))
    for r in samples:
        r["t1"] = _utc_epoch(r["utc"])
        r["t0"] = r["t1"] - float(r["dt_s"])
    gpu = {}
    import re
    vmre = re.compile(meta.get("vm_pattern") or "^(vmmem|vmwp)")
    for r in _tsv(os.path.join(sdir, "gpu.tsv")):
        if r["luid"] != meta["card_luid"] or vmre.match(r["name"]):
            continue
        gpu.setdefault(int(r["k"]), []).append(r)
    return meta, samples, gpu


def others_on_card(grows):
    """An interval's other use of the card: the busiest engine's use summed over the other processes; System's Copy
    engine; the other Windows processes' busiest engine (percent of the interval)."""
    by_eng, sysc, rest = {}, 0.0, 0.0
    for r in grows:
        pct = float(r["pct"])
        key = (r["eng"], r["engtype"])
        by_eng[key] = by_eng.get(key, 0.0) + pct
        if r["pid"] == "4" and r["engtype"] == "Copy":
            sysc = max(sysc, pct)
        elif r["pid"] != "4":
            rest = max(rest, pct)
    return (max(by_eng.values()) if by_eng else 0.0), sysc, rest


def load_figures(samples, gpu, t_a, t_b):
    rows = [r for r in samples if r["t0"] >= t_a and r["t1"] <= t_b]
    f = {"rows": len(rows)}
    for k in ("others", "vm", "busy", "others_tick", "self"):
        v = [float(r[k]) for r in rows]
        f[k] = (_med(v), max(v) if v else None)
    oc = [others_on_card(gpu.get(int(r["k"]), [])) for r in rows]
    f["card_others"] = (_med([x[0] for x in oc]), max([x[0] for x in oc]) if oc else None)
    f["card_system_copy"] = (_med([x[1] for x in oc]), max([x[1] for x in oc]) if oc else None)
    f["card_windows_other"] = (_med([x[2] for x in oc]), max([x[2] for x in oc]) if oc else None)
    names = {}
    for r in rows:
        for it in (r.get("top_others") or "").split(";"):
            if ":" in it and "=" in it:
                nm, val = it.split(":", 1)[0], float(it.rsplit("=", 1)[1])
                names[nm] = names.get(nm, 0.0) + val
    f["top"] = sorted(((v / max(1, len(rows)), k) for k, v in names.items()), reverse=True)[:3]
    return f


def _fmt_pair(p, fmt="%.2f"):
    return "-" if p[0] is None else (fmt % p[0]) + "/" + (fmt % p[1])


def mode_load(cfg, a):
    g = gpu_dir(cfg, a)
    log = i_lib.Log(cfg["logs"], "load", SCRIPT, [LOAD_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    cpu = i_lib.Cpu("load", os.path.join(cfg["scratch"], "cpu.tsv"))
    sroot = a.samplers or os.path.join(cfg["dn"], "gpu", "samplers")
    W = {}
    for w in ("w1", "w2"):
        meta, samples, gpu = load_rows(os.path.join(sroot, w))
        lead_f, info = vm_lead(_tsv(os.path.join(sroot, w, "clock.tsv")), "%s start" % w, "%s end" % w)
        W[w] = (meta, samples, gpu, lead_f)
        log.w("%s: %d rows %s to %s UTC; cft-gpu's lead over Windows %.4f s (%d readings) at the start, %.4f s (%d) at the "
              "end; the sampler's script %s" % (w, len(samples), samples[0]["utc"], samples[-1]["utc"], info[1], info[2],
                                                info[4], info[5], meta["script_sha256"][:16]))
    for w, (lo, hi) in (("w1", ("2026-12-02 08:00:00", "2026-12-02 08:10:00")),
                        ("w2", ("2026-12-02 17:30:00", "2026-12-02 17:40:00"))):
        meta, samples, gpu, _lf = W[w]
        f = load_figures(samples, gpu, _local_epoch(lo), _local_epoch(hi))
        log.w("LOAD baseline %s %s to %s local: %d rows; others %s (by user + kernel %s), the VM %s, busy %s (median/largest, "
              "processors of 12); the card's others %s %% (System's Copy %s, other Windows %s); heaviest %s" % (
                  w, lo[11:], hi[11:], f["rows"], _fmt_pair(f["others"]), _fmt_pair(f["others_tick"]), _fmt_pair(f["vm"]),
                  _fmt_pair(f["busy"]), _fmt_pair(f["card_others"], "%.3f"), _fmt_pair(f["card_system_copy"], "%.3f"),
                  _fmt_pair(f["card_windows_other"], "%.4f"), ", ".join("%s %.2f" % (n, v) for v, n in f["top"])))
    for r in card_rows(g):
        if not r.get("pre_l") or not os.path.isfile(r["pre_l"] + ".calls.tsv"):
            continue
        t_a, t_b, crows = run_region(r["pre_l"])
        off, lo_, hi_, smi = mono_to_wall(r["pre_l"])
        fw, _pts, step = wall_fn(r["pre_l"])
        w = "w2" if r["mode"] == "n3" else "w1"
        meta, samples, gpu, lead_f = W[w]
        wa, wb = fw(t_a), fw(t_b)
        lead = lead_f(wa)
        A, B = wa - lead, wb - lead_f(wb)
        f = load_figures(samples, gpu, A, B)
        smi_s = [{"tb": int(x["tb_ns"]), "ta": int(x["ta_ns"]), "mem": int(x["mem_mib"]) if x["mem_mib"] not in ("None", "")
                  else None} for x in smi]
        worst, judged, fails, base, nobase = memory_beyond(smi_s, crows, t_b, CHUNK)
        log.w("LOAD %s (%s, %d lanes): timed region %s to %s local (Windows' clock: cft-gpu's wall clock at the region's "
              "ends, by its smi.tsv rows, wall over monotonic %.4f, the largest step %.2f s; its lead over Windows %.3f s), %d rows; others %s (by user + kernel %s), the VM %s, busy %s; the card's "
              "others %s %% (System's Copy %s, other Windows %s); heaviest %s; memory beyond the run's own %s MiB over %d "
              "samples (the harness's %s), %d failures" % (
                  r["tag"], r["fmt"], r["lanes"], time.strftime("%H:%M:%S", time.gmtime(A - 7 * 3600)),
                  time.strftime("%H:%M:%S", time.gmtime(B - 7 * 3600)), (wb - wa) / ((t_b - t_a) / 1e9), step, lead,
                  f["rows"], _fmt_pair(f["others"]), _fmt_pair(f["others_tick"]), _fmt_pair(f["vm"]), _fmt_pair(f["busy"]),
                  _fmt_pair(f["card_others"], "%.3f"), _fmt_pair(f["card_system_copy"], "%.3f"),
                  _fmt_pair(f["card_windows_other"], "%.4f"), ", ".join("%s %.2f" % (n, v) for v, n in f["top"]),
                  worst, judged, r.get("mem_beyond_max_mib"), len(fails)))
    cpu.close()
    sys.exit(1 if log.close() else 0)


GPUCOPY_CRIT = """gpucopy: the repository's copies of the card's aggregate records (studies/debris-n/gpu/<run>/), made from the ledger's
debris-n/gpu/<run>/: every log of logs/, and of each out/<mode>.<NNN>/ the json results (n0.json to n3.json), each run's
provenance (.prov.txt) and its nvidia-smi samples (.smi.tsv); never a .seg.bin, .marks.bin, INIT, .open.txt or stdout, and no
calls file (N3's binary64 calls file is 2.2 MB, past the repository's 2-MB line: the calls files stay in the ledger, and
analyze's log carries their aggregates); each with the run folder's path (found in every file to be copied)
written as <root>, every PCI bus address as "bus <redacted>" and the lock's path as <lock>. Asserted: no file copied holds a
bus address (with or without the word "bus"), the run folder's path, any /root/ or /home/ path, the lock's path or a home
path of the desktop. (gpucopy.001 and .002 looked for the run folder's path in logs/ alone and their check could not see
what they had not found: their copies kept it in the four json files. Both copies were removed by the folder's literal
path; this version's copy replaces them.)"""


def mode_gpucopy(cfg, a):
    import re
    g = gpu_dir(cfg, a)
    dest = os.path.join(cfg["study"], "gpu", a.run)
    if os.path.exists(dest):
        raise SystemExit("%s exists: the copy goes to a new folder" % redact(cfg, dest))
    log = i_lib.Log(cfg["logs"], "gpucopy", SCRIPT, [GPUCOPY_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    bus = re.compile(r"bus [0-9a-fA-F]{4,8}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-9a-fA-F]")
    pci = re.compile(r"(?<![0-9A-Za-z])[0-9a-fA-F]{4,8}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-9a-fA-F](?![0-9A-Za-z])")
    items = [(os.path.join(g, "logs", fn), os.path.join(dest, "logs", fn)) for fn in sorted(os.listdir(os.path.join(g, "logs")))]
    for d in sorted(os.listdir(os.path.join(g, "out"))):
        for fn in sorted(os.listdir(os.path.join(g, "out", d))):
            if fn.endswith((".json", ".prov.txt", ".smi.tsv")):
                items.append((os.path.join(g, "out", d, fn), os.path.join(dest, "out", d, fn)))
    # The run folder's path, wherever any file to be copied names it: an absolute path (its "/" not inside a word or a token)
    # that leads to in/, out/, work/, build/ or logs/. gpucopy.001 and .002 looked in logs/ alone and missed the json files'.
    roots = set()
    for src, _dst in items:
        for m in re.finditer(r"(?<![A-Za-z0-9._<>-])(/[A-Za-z0-9._/-]*?)/(in|out|work|build|logs)/",
                             read(src).decode("utf-8", "replace")):
            if not m.group(1).startswith("/mnt/"):
                roots.add(m.group(1))
    log.w("the run folder's paths found in the files to be copied: %d (each written as <root>)" % len(roots))
    for src, dst in items:
        text = read(src).decode("utf-8", "replace")
        outl, changed = [], 0
        for ln in text.split("\n"):
            new = bus.sub("bus <redacted>", ln)
            for r in sorted(roots, key=len, reverse=True):
                new = new.replace(r, "<root>")
            if a.lock_path:
                new = new.replace(a.lock_path, "<lock>")
            new = redact(cfg, new)
            changed += new != ln
            outl.append(new)
        write_new(dst, "\n".join(outl).encode("utf-8"))
        log.w("copied %s: %d lines changed; SHA-256 %s" % (os.path.relpath(dst, cfg["study"]).replace("\\", "/"), changed,
                                                           i_lib.sha256_file(dst)))
    bad = []
    # a home path's forms (compared in lower case, the json-escaped one too), built so that no literal one is here
    homes = ("c:" + "/users", "c:" + "\\" + "users", "c:" + "\\\\" + "users", "/c" + "/users", "/root" + "/", "/home" + "/")
    for dp, _dn, fns in os.walk(dest):
        for fn in fns:
            t = read(os.path.join(dp, fn)).decode("utf-8", "replace")
            tl = t.lower()
            if bus.search(t) or pci.search(t) or any(h in tl for h in homes) or any(r in t for r in roots) or \
                    (a.lock_path and a.lock_path in t):
                bad.append(fn)
    log.check(not bad and items, "%d files copied; none holds a bus address (with or without the word bus), the run folder's "
              "path, any /root/ or /home/ path, the lock's path or a home path of the desktop%s" % (
                  len(items), (": " + str(bad)) if bad else ""))
    sys.exit(1 if log.close() else 0)


# ------------------------------------------------------------------ main

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("mode")
    ap.add_argument("--cfg")
    ap.add_argument("--run", default="r1", help="the run folder's name (stage, and the card's records in the ledger)")
    ap.add_argument("--copies", default="c1", help="stage: n_copies.py's tag")
    ap.add_argument("--gpu", default="", help="compare, replay, analyze, gpucopy: the card's records in the ledger")
    ap.add_argument("--lanes", default="", help="n0bc: L (default 4,096)")
    ap.add_argument("--steps", default="", help="n0bc: S (default 40)")
    ap.add_argument("--width", default="", help="n0bc: processes at once (default 4)")
    ap.add_argument("--formats", default="")
    ap.add_argument("--lock-path", default="", help="gpucopy: the lock's path, written <lock>")
    ap.add_argument("--tag", default="", help="n0a: a second run's folder, n0a-<tag>")
    ap.add_argument("--samplers", default="", help="load: the samplers' folder (w1, w2)")
    # the card's modes (every path and the toolchain given by the lead)
    ap.add_argument("--root")
    ap.add_argument("--lock")
    ap.add_argument("--lock-wait", default="120")
    ap.add_argument("--expect-device")
    ap.add_argument("--other-device", default="NVIDIA GeForce RTX 4070")
    ap.add_argument("--smi-index")
    ap.add_argument("--cuda-visible")
    ap.add_argument("--hip-root")
    ap.add_argument("--hip-arch")
    ap.add_argument("--hip-cuda")
    ap.add_argument("--mem-max-mib")
    ap.add_argument("--util-max")
    ap.add_argument("--desktop-test", action="store_true", help="the card's modes on the desktop's software executor")
    ap.add_argument("--nrun", default="", help="desktop test: the n_run to run")
    ap.add_argument("--test-sizes", default="")
    ap.add_argument("--test-flight", default="", help="desktop test: 'ten' flies 10 minutes at every N1 size")
    ap.add_argument("--test-chunk", default="")
    ap.add_argument("--test-abort-ms", default="")
    ap.add_argument("--test-r-scale", default="")
    ap.add_argument("--test-reopen-slow", default="")
    ap.add_argument("--test-n0-lanes", default="")
    ap.add_argument("--test-n0-chunks", default="")
    ap.add_argument("--test-n0-every", default="")
    ap.add_argument("--test-n3-pieces", default="")
    ap.add_argument("--test-median-ref-ms", default="", help="desktop test: the guard's reference call time")
    a = ap.parse_args()
    for k in ("expect_device", "other_device"):       # '+' stands for a space (j_gpu.sh's note on wsl.exe)
        if getattr(a, k):
            setattr(a, k, getattr(a, k).replace("+", " "))
    desk = {"stage": mode_stage, "n0a": mode_n0a, "n0bc": mode_n0bc, "cn1probe": mode_cn1probe, "controls": mode_controls,
            "cn1b": mode_cn1b, "buildgate": mode_buildgate, "guard": mode_guard, "compare": mode_compare, "replay": mode_replay,
            "load": mode_load,
            "analyze": mode_analyze, "gpucopy": mode_gpucopy}
    gpu = {"gpu-n0": gpu_n0, "gpu-n1": gpu_n1, "gpu-n2": gpu_n2, "gpu-n3": gpu_n3}
    if a.mode in desk:
        desk[a.mode](cfg_load(a.cfg), a)
    elif a.mode in gpu:
        if not a.root:
            raise SystemExit("--root is required")
        if not a.desktop_test:
            need = ["lock", "expect_device", "smi_index", "cuda_visible"] + (
                ["hip_root", "hip_arch", "hip_cuda"] if a.mode == "gpu-n0" else []) + (
                ["mem_max_mib", "util_max"] if a.mode != "gpu-n0" else [])
            miss = [n for n in need if not getattr(a, n)]
            if miss:
                raise SystemExit("%s needs %s" % (a.mode, ", ".join("--" + n.replace("_", "-") for n in miss)))
            if any(getattr(a, n) for n in ("nrun", "test_sizes", "test_flight", "test_chunk", "test_abort_ms",
                                           "test_r_scale", "test_reopen_slow", "test_n0_lanes", "test_n0_chunks",
                                           "test_n0_every", "test_n3_pieces", "test_median_ref_ms")):
                raise SystemExit("the --test-* options and --nrun are for a desktop test only")
        gpu[a.mode](a)
    else:
        raise SystemExit("unknown mode %s" % a.mode)


if __name__ == "__main__":
    main()
