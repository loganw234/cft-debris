"""p_harness.py - cft-debris DEBRIS-P: the card harness. It stages the card's run folder for the three programs (S, F and
Z, DEBRIS-P's plan "The design" sections 3 to 8), runs the lead's card modes in cft-gpu (P0's card half, P3 the launch,
P2-day and P2-tier, P4 the capacity, P5 Z's hour), and on the desktop holds the s = 1 images to their parents and runs
P2's desktop half and the controls.

cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-P, 2026-12-08, from DEBRIS-N's
tests/n_harness.py (cft-debris's own, MIT), which it IMPORTS UNCHANGED for its readers, comparisons, Proc, Gpu, Sampler,
memory rule and projection; the pieces of n_harness.py that change are COPIED here, each copy saying so (run_rate,
evaluate, one_rate_run, the N1/N2/N3 loops). The changes from DEBRIS-N's harness, as the brief lists them:
  - three programs, each at its own depth (S 512, F 2,048, Z 4,096) and three formats (binary64, binary128, binary256),
    each program at each format with its own kmax (2026-12-09, after P0.001 at G3G's pin: the card's kmax is the least
    of the scratch pool's bound, which the depth sets, and the 64-MiB stage's, which a lane's staged bytes and so the
    format set; one kmax a program was refused at binary256). --kmax S=a/b/c,F=d/e/f,Z=g/h/i gives them at binary64/
    binary128/binary256; gpu-p0 --kmax probe reads all nine from libcft's own refusal (P0(k)) and prints the K line,
    and every later mode takes P0's kmax (a --kmax given must equal it);
  - every call is kmax lanes (n_run --chunk kmax, the last call partial), in one of two cases fixed by the plan:
    case H, the chunk holds: the pin's chunk setting set to kmax (--hold-env, written <G3G chunk setting = kmax> until
    the lead fills it; the harness refuses case H while it is unfilled), and no reopen rule;
    case N, it does not: DEBRIS-N's --reopen-slow 1.6 with its guard (--median-ref-ms: P3's kmax call median here);
  - the abort rule at 5,000 ms (decision 6);
  - the tier named: the pin's default (the fixed tier) unless --tier generic (CFT_HIP_TIER=generic, P2-tier);
  - the population is DEBRIS-N's (DEBRIS-M's seed's 2,687 objects at T_s = 3,718,800 s and DEBRIS-N's copies c1), each
    program's INIT laid out by DEBRIS-O's tests/o_vals.py and o_harness.py lanes_init (bc and cram each object's own,
    every shared lane param 0; each run's shared values in its runs file), staged as one base per program and format;
    binary128's base is the seed's binary64 values encoded exactly, as binary64's and binary256's are;
  - the card runs s = 1 images: each program's 40-step image with its step loop set to 1 (tests/p_p0.py patch_s1, the
    lead's ruling of 2026-12-08), each with its record (parent's SHA-256, offset, 40 -> 1, its own SHA-256);
  - R from the wall clock (this harness's time.time() from the release byte to TIMED_DONE), n_run's monotonic R beside;
    2026-12-09 (the lead's ruling on P5's clock): P5's 10-minute windows are cut on the wall clock and each window's R
    is the wall clock's, the monotonic beside; a run stopped by the abort rule reports its partial R on the wall clock,
    the monotonic beside (n_run's call times put on the wall clock through the harness's (monotonic, wall) pairs:
    SamplerW, wall_at); mode wallcheck holds this on made-up calls with a planted slow clock;
  - P2-draw's lanes: 16 drawn by random.Random(20261210) plus 0, kmax - 1, kmax and N - 1.
Standard library only in the gpu-* modes (cft-gpu); the desktop's modes import DEBRIS-O's o_harness.py and o_vals.py.

usage (desktop): python -I -B tests/p_harness.py <stage|s1nest|p2desk|controls|wallcheck> --cfg CFG.json [options]
  CFG.json: DEBRIS-P's p_o.py cfg (repo, scratch, fp256, downloads, frame_table, seed, test_seed, bin, py, ledger, ...),
  with oimg (DEBRIS-O's images, copied into the scratch). No path is written in this script.
usage (cft-gpu, the lead's): bash <in>/tests/p_gpu.sh <p0|p3|p2day|p4|p5> <in> <run> <lock> --expect-device NAME
  --smi-index I --cuda-visible V --case H|N [--kmax probe | S=a/b/c,F=d/e/f,Z=g/h/i] [--hold-env NAME=VALUE]
  [--tier generic] [options]   (--kmax: gpu-p0's; later modes take P0's)
"""
import argparse
import hashlib
import json
import math
import os
import random
import re
import struct
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i_lib  # noqa: E402  (DEBRIS-I's, unchanged)
import n_harness as N  # noqa: E402  (DEBRIS-N's, unchanged)

SCRIPT = os.path.abspath(__file__)
MODULES = [os.path.join(HERE, m) for m in ("n_harness.py", "i_lib.py")]
PROGS = ("S", "F", "Z")
DEPTH = {"S": 512, "F": 2048, "Z": 4096}
NSCR = {"S": 295, "F": 803, "Z": 1759}      # each manifest's scratch "in" (asserted at the stage)
FMTS = ("fp64", "fp128", "fp256")
ESZ = {"fp64": 8, "fp128": 16, "fp256": 32}
NOBJ, NCOPY, NST = 2687, 98, 7
T_S = 3718800                              # DEBRIS-M's T_s (its seed and base), DEBRIS-N's flights' start
H_STEP, S1, KEEP, WARMUP = 15, 1, 40, 8
ABORT_MS = 5000.0                          # decision 6
REOPEN_SLOW = 1.6                          # case N: DEBRIS-N's rule
MEDIAN_FACTOR = 1.3
STORM = 0.01
DRAW_SEED, DRAW_N = 20261210, 16
N1_FROM = 2048
HOUR, TEN = 240, 40
PROJ_HOUR_MAX_S = 1200.0
R_REAL, R_FAST, R_SKIP = 1.0, 1.1, 0.8
LADDER_FRAC, LADDER_STEPS = 0.96, 2
PIECE_S, N3_PIECES_MAX = 600.0, 36
P3_POINTS, P3_CALLS = (8, 64, 2048), 5
HOLD_PLACEHOLDER = "<G3G chunk setting = kmax>"
SMALL_GRID, BIG_GRID, SMALL_MAX = 8, 256, 16384     # the INIT table: every 8 lanes to 16,384, then every 256
INIT_CAP_BYTES = 4 << 30                   # the INIT table's largest size: 4 GiB of INIT (a host-memory bound, stated)
P4_FMTS = {"Z": ("fp64", "fp256", "fp128"), "F": ("fp64", "fp256"), "S": ("fp64", "fp256")}   # section 7's order
STAGE_TESTS = ("p_harness.py", "n_harness.py", "i_lib.py", "n_run.c", "build_p.sh", "p_gpu.sh")


# ------------------------------------------------------------------ encodings and the population

def widen3(bits, fmt):
    """n_harness.widen (DEBRIS-J's init_row's widening), for binary128 too: binary64 bits as the exact encoding at fmt."""
    if fmt == "fp64":
        return bits.to_bytes(8, "little")
    ew, mw, nb = {"fp128": (15, 112, 16), "fp256": (19, 236, 32)}[fmt]
    sign, e, m = bits >> 63, (bits >> 52) & 0x7FF, bits & ((1 << 52) - 1)
    if e == 0x7FF:
        raise ValueError("not finite")
    if e == 0:
        if m == 0:
            return (sign << (ew + mw)).to_bytes(nb, "little")
        k = m.bit_length() - 1
        e2 = 1 - 1023 - 52 + k
        m2 = (m - (1 << k)) << (mw - k)
    else:
        e2 = e - 1023
        m2 = m << (mw - 52)
    return ((sign << (ew + mw)) | ((e2 + (1 << (ew - 1)) - 1) << mw) | m2).to_bytes(nb, "little")


class PopP:
    """DEBRIS-N's population for one program (n_harness.Pop, generalised): lane L is object L mod 2,687, copy L div 2,687;
    copy 0 is the program's base row (2,687 rows staged, the program's layout), copy c >= 1 the base row with words 1 to
    6 (x .. vz) its binary64 state from the copies file, encoded exactly at the format."""

    def __init__(self, P, base_paths, copies_path):
        self.P = P
        self.base = {f: N.read(p) for f, p in base_paths.items()}
        for f, b in self.base.items():
            if len(b) != NOBJ * NSCR[P] * ESZ[f]:
                raise SystemExit("the base of %s at %s is not %d lanes of %d words" % (P, f, NOBJ, NSCR[P]))
        self.cp = N.read(copies_path)
        if len(self.cp) != (NCOPY - 1) * NOBJ * 48:
            raise SystemExit("the copies file is not 97 x 2,687 x 48 bytes")

    def row(self, fmt, L):
        if not 0 <= L < NOBJ * NCOPY:
            raise ValueError("lane %d is not in the population" % L)
        i, c = L % NOBJ, L // NOBJ
        e = ESZ[fmt]
        lb = NSCR[self.P] * e
        b = self.base[fmt][i * lb:(i + 1) * lb]
        if c == 0:
            return b
        o = (L - NOBJ) * 48
        st = self.cp[o:o + 48] if fmt == "fp64" else b"".join(
            widen3(int.from_bytes(self.cp[o + 8 * j:o + 8 * j + 8], "little"), fmt) for j in range(6))
        return b[:e] + st + b[7 * e:]

    def rows(self, fmt, lanes, plant=None):
        out = []
        for L in lanes:
            r = self.row(fmt, L)
            if plant and L == plant[0]:
                e = ESZ[fmt]
                rb = bytearray(r)
                rb[plant[1] * e:(plant[1] + 1) * e] = N.plant_up(r[plant[1] * e:(plant[1] + 1) * e])
                r = bytes(rb)
            out.append(r)
        return b"".join(out)

    def build(self, fmt, n, dst, want, plant=None):
        """n_harness.Pop.build's rule: the INIT of n lanes built into a .part file and renamed to dst only if its SHA-256
        is `want` (the stage's table); an existing dst is reused only if its SHA-256 is want. Lanes 0 .. min(n, 2,687) - 1
        are asserted equal to the base's rows. Returns (sha256, built?, the base check)."""
        if os.path.exists(dst):
            h = i_lib.sha256_file(dst)
            return h, False, None if h != want else True
        k = 1
        while os.path.exists("%s.part%d" % (dst, k)):
            k += 1
        part = "%s.part%d" % (dst, k)
        hh = hashlib.sha256()
        lb = NSCR[self.P] * ESZ[fmt]
        nb = min(n, NOBJ)
        base_ok = True
        with open(part, "xb") as f:
            for L0 in range(0, n, 2048):
                blk = self.rows(fmt, range(L0, min(n, L0 + 2048)), plant)
                if L0 < nb:
                    kk = min(nb, L0 + 2048) - L0
                    base_ok &= blk[:kk * lb] == self.base[fmt][L0 * lb:(L0 + kk) * lb]
                hh.update(blk)
                f.write(blk)
        h = hh.hexdigest()
        if h != want:
            return h, False, base_ok
        os.rename(part, dst)
        return h, True, base_ok


def grid_sizes(cap):
    out = list(range(SMALL_GRID, min(cap, SMALL_MAX) + 1, SMALL_GRID))
    out += list(range(SMALL_MAX + BIG_GRID, cap + 1, BIG_GRID))
    return out


def init_cap(P, fmt):
    """The INIT table's largest size for P at fmt: 4 GiB of INIT or 262,144 lanes, a multiple of 256 (P4's formats);
    16,384 lanes for a format P4 does not run (P3 and P0 need at most 2 kmax + 8)."""
    if fmt not in P4_FMTS[P]:
        return SMALL_MAX
    return min(262144, INIT_CAP_BYTES // (NSCR[P] * ESZ[fmt]) // BIG_GRID * BIG_GRID)


def draw_lanes_p(n, kmax):
    """P2-draw's lanes of a run of n lanes, fixed before the run: lanes 0, kmax - 1, kmax and n - 1 (those below n), and
    16 drawn by random.Random(20261210).sample from the others, in lane order (n_harness.draw_lanes, with P's lanes)."""
    fixed = sorted({x for x in (0, kmax - 1, kmax, n - 1) if 0 <= x < n})
    cand = [x for x in range(n) if x not in set(fixed)]
    drawn = sorted(random.Random(DRAW_SEED).sample(cand, min(DRAW_N, len(cand))))
    return sorted(fixed + drawn), drawn


def runs_one(b, r):
    """Run r of a runs file as a one-run runs file (its header with nruns 1, its record byte for byte)."""
    q = N.runs_parse(b)
    head = bytearray(q["head"])
    struct.pack_into("<I", head, 24, 1)
    return bytes(head) + b[q["off0"] + r * q["rec"]:q["off0"] + (r + 1) * q["rec"]]


def host_bytes(P, fmt, n):
    """n_run's host memory for n lanes, ESTIMATE from n_run.c's buffers: INIT, cur, out and pre (4 x n x n_scratch x
    esz), plus the kept records (small)."""
    return 4 * n * NSCR[P] * ESZ[fmt]


# ------------------------------------------------------------------ the card: context, runs and figures

def parse_kmax(s):
    """--kmax S=a/b/c,F=d/e/f,Z=g/h/i: each program's kmax at binary64, binary128 and binary256, in that order
    (2026-12-09: one value a program is refused, since the card's kmax depends on the format)."""
    out = {}
    try:
        for part in (s or "").split(","):
            if part.strip():
                k, v = part.split("=")
                w = [int(x) for x in v.split("/")]
                if len(w) != len(FMTS):
                    raise ValueError
                out[k.strip()] = dict(zip(FMTS, w))
    except ValueError:
        out = {}
    if sorted(out) != sorted(PROGS) or any(v <= 0 or v % 8 for d in out.values() for v in d.values()):
        raise SystemExit("--kmax gives S, F and Z three values each, a/b/c at binary64/binary128/binary256, each a "
                         "positive multiple of 8 (the card's kmax depends on the format: P0.001 at G3G's pin refused "
                         "one kmax a program at binary256; gpu-p0 --kmax probe reads them): %r" % s)
    return out


def two_calls(k):
    """P0's run size at kmax k: 2 k + 8 lanes (two whole calls and a part); past 16,384, the stage's INIT table holds
    multiples of 256 alone, so the next of those (two whole calls and a part still, asserted) (2026-12-09)."""
    n = 2 * k + 8
    if n > 16384:
        n = -(-n // 256) * 256
        if not 2 * k < n < 3 * k:
            raise SystemExit("P0's size %d at kmax %d is not two whole calls and a part" % (n, k))
    return n


def kmax_line(km):
    """The K line's value: S=a/b/c,F=d/e/f,Z=g/h/i (binary64/binary128/binary256)."""
    return ",".join("%s=%s" % (P, "/".join(str(km[P][f]) for f in FMTS)) for P in PROGS if P in km)


KMAX_PROBE = 1073741824     # the largest chunk libcft takes (docs/HOSTAPI.md, G3G): past every kmax, so a call refuses
KMAX_RE = re.compile(r"is more lanes than this program's kmax on hip:\d+, (\d+), which the ([a-z ]+?) sets \((\d+) bytes"
                     r"[^,)]*, (\d+)(?: bytes)? a lane\)")     # the stage's wording (P0.001); the pool's may add "bytes"
# libcft's refusals in P0.001 (cft-fp256 d364fa38, the RTX 5060 Ti, 2026-12-09 14:2x; the lead's run), each cut to the
# clause P0(k) reads: C-K's test vectors, with the kmax each named.
KMAX_SEEN = [("CFT_HIP_PROG_CHUNK=8064 is more lanes than this program's kmax on hip:0, 3520, which the stage sets "
              "(66728432 bytes for lanes, 18917 a lane)", 3520),
             ("CFT_HIP_PROG_CHUNK=2016 is more lanes than this program's kmax on hip:0, 1296, which the stage sets "
              "(66771952 bytes for lanes, 51429 a lane)", 1296),
             ("CFT_HIP_PROG_CHUNK=1008 is more lanes than this program's kmax on hip:0, 584, which the stage sets "
              "(66559472 bytes for lanes, 112613 a lane)", 584)]


def kmax_read(text):
    """libcft's refusal read: (kmax, the bound, its bytes, a lane's bytes, consistent), consistent meaning kmax is the
    bound's bytes over a lane's, rounded down to 8 (docs/HOSTAPI.md); None when no refusal is in the text."""
    m = KMAX_RE.search(text or "")
    if not m:
        return None
    k, bound, B, b = int(m.group(1)), m.group(2), int(m.group(3)), int(m.group(4))
    return k, bound, B, b, (b > 0 and k == B // b // 8 * 8)


def kmaxes_of(a, p):
    """The kmaxes a mode runs at: gpu-p0's are given (or probed by P0(k)); every later mode's are P0's (the latest
    passing out/p0.NNN/p0.json), and a --kmax given must equal them."""
    if a.mode == "gpu-p0":
        if not a.kmax:
            raise SystemExit("gpu-p0 needs --kmax: probe, or S=a/b/c,F=d/e/f,Z=g/h/i")
        if a.kmax == "probe" and a.desktop_test:
            raise SystemExit("--kmax probe needs the card: the desktop test's software executor refuses nothing")
        return None if a.kmax == "probe" else parse_kmax(a.kmax)
    d = N.latest_json(p["out"], "p0", "p0.json")
    km = d.get("kmax")
    if not (d.get("pass") and isinstance(km, dict) and all(isinstance(km.get(P), dict) for P in km)):
        raise SystemExit("P0's latest p0.json holds no passing kmax a program and format: run gpu-p0 first")
    km = {P: {f: int(v) for f, v in km[P].items()} for P in km}
    if a.kmax and a.kmax != "p0":
        g = parse_kmax(a.kmax)
        if any(g[P] != km.get(P) for P in km):
            raise SystemExit("--kmax %s differs from P0's %s: refused (P0's are libcft's)" % (a.kmax, kmax_line(km)))
    return km


class GpuP(N.Gpu):
    """n_harness.Gpu (the lock, nvidia-smi, the process list), with the program's depth in every n_run, the case's chunk
    setting in its environment and the tier named. The desktop test (--desktop-test) runs the same code on the
    software executor, as DEBRIS-N's."""

    def __init__(self, a, p, log, plan, P):
        super().__init__(a, p, log, plan)
        self.P, self.depth = P, DEPTH[P]
        self.kmaxes = kmaxes_of(a, p)
        self.kmax = self.fmt = self.chunk = None     # set by use(fmt): each format's kmax (2026-12-09)
        self.case = a.case
        self.abort = float(a.test_abort_ms) if a.test_abort_ms else ABORT_MS
        self.reopen_slow = REOPEN_SLOW
        self.tier = a.tier or "fixed (the pin's default)"
        if a.tier == "generic":
            self.env["CFT_HIP_TIER"] = "generic"
        elif a.tier:
            raise SystemExit("--tier is generic or not given")
        else:
            self.env.pop("CFT_HIP_TIER", None)
        self.hold = self.hold_tmpl = None
        if self.case == "H":
            if not a.hold_env or HOLD_PLACEHOLDER in a.hold_env or "=" not in a.hold_env:
                raise SystemExit("case H needs the pin's chunk setting: --hold-env NAME=VALUE (VALUE may say {kmax}); it "
                                 "is %s until the lead fills it: refused" % HOLD_PLACEHOLDER)
            self.hold_tmpl = a.hold_env.split("=", 1)
        elif self.case != "N":
            raise SystemExit("--case is H or N")
        log.w("program %s: depth %d, kmax %s at binary64/binary128/binary256 (%s), case %s (%s), tier %s, abort %g ms; "
              "every call is its format's kmax lanes" % (
                  P, self.depth, "/".join(str(self.kmaxes[P][f]) for f in FMTS) if self.kmaxes else "to be probed",
                  "P0's" if a.mode != "gpu-p0" else ("given" if self.kmaxes else "P0(k) reads them from libcft"),
                  self.case, ("chunk setting %s=%s" % (self.hold_tmpl[0], self.hold_tmpl[1])) if self.hold_tmpl else
                  "--reopen-slow %g with the guard" % REOPEN_SLOW, self.tier, self.abort))

    def use(self, fmt):
        """The format's kmax: the calls' lanes and (case H) the chunk setting, each run at fmt (2026-12-09)."""
        if not self.kmaxes:
            raise SystemExit("no kmax yet (P0(k) reads them first)")
        self.fmt, self.kmax = fmt, self.kmaxes[self.P][fmt]
        self.set_chunk(self.kmax)
        return self.kmax

    def set_chunk(self, c):
        """The calls' lanes: kmax, or for S in P4 P3's point with the most lanes a second (2,048 or kmax; the plan's
        section 4). Case H sets the pin's chunk setting to the same value."""
        self.chunk = c
        if self.hold_tmpl:
            k, v = self.hold_tmpl
            self.hold = (k, v.replace("{kmax}", str(c)).replace("{chunk}", str(c)))
            self.env[k] = self.hold[1]

    def argv(self, mode, prefix_rel, extra):
        a = [self.nrun, mode, "--depth", str(self.depth), "--out", prefix_rel]
        if not self.test:
            a += ["--artifact", "hip:0", "--expect-device", self.a.expect_device]
        return a + list(extra)

    def call_opts(self, median_ref_ms=None):
        """Every measured or checked run's options: --chunk kmax, the warm-up, the abort; case N's reopen rule and guard."""
        if self.chunk is None:
            raise SystemExit("a run before its format's kmax was chosen (GpuP.use): refused")
        o = ["--keep-every", str(KEEP), "--warmup-lanes", str(WARMUP), "--abort-ms", "%g" % self.abort, "--chunk",
             str(self.chunk)]
        if self.case == "N":
            o += ["--reopen-slow", "%g" % self.reopen_slow]
            if median_ref_ms:
                o += ["--median-ref-ms", "%g" % median_ref_ms]
        return o


def run_rate_w(G, tag, od, image, runs, init, n, extra, timeout_s):
    """A COPY of n_harness.run_rate (DEBRIS-N's), with this harness's wall clock (time.time()) read just before the
    release byte and when TIMED_DONE is read, so that R is computed from the wall clock (DEBRIS-P's plan, READY: cft-gpu's
    CLOCK_MONOTONIC ran slow in DEBRIS-N). Everything else is run_rate's. 2026-12-09: the monotonic clock is read beside
    each of the two wall readings, and the sampler (SamplerW) reads the wall clock beside each reading, so that a time
    on n_run's clock can be put on the wall clock (P5's windows, the partial R)."""
    pre = os.path.join(od, tag)
    argv = G.argv("rate", G.rel(pre), ["--image", G.rel(image), "--runs", G.rel(runs), "--init", G.rel(init), "--lanes",
                                       str(n), "--seg-steps", str(S1)] + list(extra))
    res = {"tag": tag, "argv": " ".join(str(x) for x in argv[1:])}
    G.lock_take(tag)
    w_go = w_done = m_go = m_done = None
    try:
        sb = G.smi("before " + tag)
        G.ps()
        P = N.Proc(argv, pre + ".stdout.txt", cwd=G.p["root"], env=G.env)
        ok_ready = P.wait("READY", 1800)
        samp = SamplerW(G, pre + ".smi.tsv")
        ready = G.smi_raw()
        t_go = time.monotonic_ns()
        if ok_ready:
            samp.start()
            w_go = time.time()
            m_go = time.monotonic_ns()
            P.send(b"G")
            if not P.wait("TIMED_DONE", timeout_s):
                P.kill("no TIMED_DONE within %.0f s" % timeout_s)
            w_done = time.time()
            m_done = time.monotonic_ns()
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
                "samples": samp.rows, "ready_ok": ok_ready, "wall_go": w_go, "wall_done": w_done, "mono_go": m_go,
                "mono_done": m_done})
    return res


class SamplerW(N.Sampler):
    """A COPY of n_harness.Sampler's run (DEBRIS-N's), with this harness's wall clock (time.time(), to the microsecond)
    read just after each reading's monotonic end: a last column wall_s, and "wall" in the reading's record. Added
    2026-12-09 on the lead's ruling (P5's windows and R on wall time, the monotonic figure beside). Everything else is
    Sampler's."""

    def run(self):
        with open(self.path, "x", encoding="ascii", newline="\n") as f:
            f.write("tb_ns\tta_ns\tlocal\tmem_mib\tutil\ttemp\tsm_mhz\tmem_mhz\tpower_w\tpstate\trc\twall_s\n")
            nxt = time.monotonic()
            while not self.stop_ev.is_set():
                d = self.G.smi_raw()
                d["wall"] = time.time()
                self.rows.append(d)
                f.write("%d\t%d\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%.6f\n" % (
                    d["tb"], d["ta"], time.strftime("%Y-%m-%d %H:%M:%S"), d.get("mem"), d.get("util"), d.get("temp"),
                    d.get("sm_mhz"), d.get("mem_mhz"), d.get("power"), d.get("pstate"), d.get("rc"), d["wall"]))
                f.flush()
                nxt += self.period
                self.stop_ev.wait(max(0.0, nxt - time.monotonic()))


def wall_pts_of(res):
    """The run's (monotonic ns, wall s) pairs: the harness's own pair at the release byte and at TIMED_DONE, and each
    sampler reading's (every 10 s), sorted by the monotonic clock (the clock n_run's call times are on)."""
    pts = [(int(d["ta"]), float(d["wall"])) for d in res.get("samples") or [] if "wall" in d]
    for m, w in ((res.get("mono_go"), res.get("wall_go")), (res.get("mono_done"), res.get("wall_done"))):
        if m is not None and w is not None:
            pts.append((int(m), float(w)))
    return sorted(set(pts))


def wall_at(pts, m):
    """The wall clock (s) at a monotonic time (ns): linear between the pairs, at the monotonic rate beyond them."""
    if not pts:
        return None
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


def mono_at(pts, w):
    """wall_at turned round: the monotonic time (ns) at a wall-clock time (s)."""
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


def seg_ends(rows):
    """Each segment's end on the monotonic clock (ns): its last call's end (the calls file's rows of kind call)."""
    segk = {}
    for r in rows:
        if r["kind"] == "call":
            segk.setdefault((int(r["run"]), int(r["seg"])), []).append(int(r["t0_ns"]) + int(r["ns"]))
    return sorted(max(v) for v in segk.values())


def wall_windows_p(rows, pts, w_go, span_s=600.0, s=S1):
    """R in each span_s seconds of WALL time (the plan's section 8; the lead's ruling of 2026-12-08): windows cut on the
    wall clock from the release byte (w_go), a segment counted in the window where its last call ends (mapped to the
    wall clock), the last window as long as the region's remainder; each window's R on the wall clock, and beside it
    its monotonic seconds, R_mono and the factor (wall over monotonic)."""
    ends = [wall_at(pts, m) for m in seg_ends(rows)]
    out, k = [], 0
    while ends and w_go + k * span_s < ends[-1]:
        w0, w1 = w_go + k * span_s, min(ends[-1], w_go + (k + 1) * span_s)
        n = sum(1 for x in ends if w0 < x <= w1)
        ms = (mono_at(pts, w1) - mono_at(pts, w0)) / 1e9
        out.append({"window": k, "w0": w0, "w1": w1, "seconds": w1 - w0, "segments": n,
                    "R": n * s * H_STEP / (w1 - w0) if w1 > w0 else None, "mono_s": ms,
                    "R_mono": n * s * H_STEP / ms if ms > 0 else None, "factor": (w1 - w0) / ms if ms > 0 else None})
        k += 1
    return out


def partial_rates(rows, done, t_start_mono, pts, w_go, s=S1):
    """A run stopped by the abort rule: R over the whole segments it flew, on the wall clock (from the release byte to
    the last whole segment's end, mapped to the wall clock), and on the monotonic clock beside it."""
    ends = seg_ends(rows)
    if not done or not ends:
        return None, None
    t_last = ends[done - 1] if len(ends) >= done else ends[-1]
    m2 = (t_last - t_start_mono) / 1e9
    w2 = (wall_at(pts, t_last) - w_go) if (pts and w_go is not None) else 0.0
    return (done * s * H_STEP / w2 if w2 > 0 else None), (done * s * H_STEP / m2 if m2 > 0 else None)


WALLCHECK_CRIT = """wallcheck (desktop, no executor; 2026-12-09, the lead's ruling on P5's clock): the wall-time windows and the
partial R held on made-up calls, fixed before the data.
 - The calls: 1,800 one-call segments, one every 2.000 s of the monotonic clock from 0; the pairs (monotonic, wall)
   every 10 s with the wall clock running 1.05 times the monotonic (a planted slow monotonic clock, as cft-gpu's
   was in DEBRIS-N), the release byte at monotonic 0.
 - W1 every whole window of wall_windows_p spans 600 s of wall time (to 1e-6 s), and its R (wall) equals its R_mono /
   1.05 to 1e-9 relative; the windows' segments sum to 1,800;
 - W2 partial_rates over the first 900 segments: R (wall) equals R_mono / 1.05 to 1e-9 relative;
 - C-W1 (control) the old cut (n_harness.ten_minute_rates, on the monotonic clock) fails W1's first test: its whole
   windows, their edges mapped to the wall clock, span 630 s, not 600."""


def mode_wallcheck(cfg, a):
    log = i_lib.Log(cfg["logs"], "wallcheck", SCRIPT, [WALLCHECK_CRIT], keep_dir=cfg["kept"], modules=D_MODULES)
    F = 1.05
    rows = [{"kind": "call", "run": 0, "seg": k, "t0_ns": 2 * 10 ** 9 * k + 10 ** 9, "ns": 10 ** 9} for k in range(1800)]
    pts = [(10 ** 10 * j, 1.0e9 + F * 10.0 * j) for j in range(0, 362)]
    w_go = 1.0e9
    tm = wall_windows_p(rows, pts, w_go)
    whole = [w for w in tm if w["seconds"] >= 599.0]
    ok1 = (all(abs(w["seconds"] - 600.0) < 1e-6 for w in whole) and
           all(abs(w["R"] - w["R_mono"] / F) <= 1e-9 * w["R"] for w in whole) and sum(w["segments"] for w in tm) == 1800)
    log.check(ok1 and len(whole) >= 5, "W1 %d windows (%d whole): spans %s s; R (wall) %s; R_mono %s; factors %s; "
              "segments %s (sum %d)" % (len(tm), len(whole), sorted(set(round(w["seconds"], 6) for w in whole)),
                                        ["%.6f" % w["R"] for w in tm], ["%.6f" % w["R_mono"] for w in tm],
                                        sorted(set("%.9f" % w["factor"] for w in whole)), [w["segments"] for w in tm],
                                        sum(w["segments"] for w in tm)))
    rw, rm = partial_rates(rows, 900, 0, pts, w_go)
    log.check(rw is not None and rm is not None and abs(rw - rm / F) <= 1e-9 * rw,
              "W2 partial over 900 segments: R (wall) %.9f, R_mono %.9f, their ratio %.9f" % (rw, rm, rm / rw))
    old = N.ten_minute_rates(rows, 0)
    spans = [wall_at(pts, (w["window"] + 1) * 600 * 10 ** 9) - wall_at(pts, w["window"] * 600 * 10 ** 9)
             for w in old if w["seconds"] >= 599.0]
    log.check(spans and all(abs(x - 600.0) > 1.0 for x in spans), "C-W1 (control) the monotonic cut's whole windows "
              "span %s s of wall time: not 600, so W1 fails it, as it must" % sorted(set(round(x, 6) for x in spans)))
    sys.exit(1 if log.close() else 0)


def evaluate_p(G, res, n, nsegs, init_ok, line0, fmt):
    """A COPY of n_harness.evaluate (DEBRIS-N's validity and figures), with P's changes: the marks file's records carry
    the program's n_scratch; R is the wall clock's (R_mono beside it); the median guard only in case N; every row names
    the program, depth, kmax, case, chunk setting and tier."""
    P = res["P"]
    tseg = N.rep_int(P, "timed_segments", 0)
    mono = (N.rep_int(P, "timed_end_ns", 0) - N.rep_int(P, "timed_start_ns", 0)) / 1e9
    wall = (res["wall_done"] - res["wall_go"]) if res.get("wall_done") and res.get("wall_go") else 0.0
    R = tseg * S1 * H_STEP / wall if wall > 0 and tseg else None
    R_mono = tseg * S1 * H_STEP / mono if mono > 0 and tseg else None
    rows = N.calls_rows(res["pre"] + ".calls.tsv") if os.path.isfile(res["pre"] + ".calls.tsv") else []
    calls = [r for r in rows if r["kind"] == "call"]
    tcalls = N.rep_int(P, "timed_calls", 0)
    reopens = N.rep_int(P, "reopens", 0)
    worst, judged, mfails, base, nobase = (None, 0, [], {}, [])
    if res["ready_ok"] and not G.test:
        worst, judged, mfails, base, nobase = N.memory_beyond(res["samples"], rows, res["t_done"], G.kmax)
    fails = []
    if not G.test and P.device != line0:
        fails.append("device")
    if N.rep_int(P, "reopen_line_mismatches", 0) or N.rep_int(P, "reopen_caps_mismatches", 0):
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
    if N.rep_int(P, "median_stop", 0):
        fails.append("median_stop")
    if P.rc != 0:
        fails.append("exit %s%s" % (P.rc, (" " + P.killed) if P.killed else ""))
    if N.rep_int(P, "segments", -1) != sum(nsegs):
        fails.append("segments %s of %d" % (P.rep.get("segments"), sum(nsegs)))
    marks = []
    mp = res["pre"] + ".marks.bin"
    if os.path.isfile(mp) and os.path.getsize(mp):
        ml = N.marks_list(N.read(mp), NSCR[G.P], ESZ[fmt])
        marks = [(r, s, l) for (r, s, l, _a, _b) in ml]
    out = {"tag": res["tag"], "program": G.P, "fmt": fmt, "lanes": n, "depth": G.depth, "kmax": G.kmax, "case": G.case,
           "chunk_setting": ("%s=%s" % G.hold) if G.hold else None, "reopen_slow": G.reopen_slow if G.case == "N" else None,
           "tier": G.tier, "rc": P.rc, "killed": P.killed, "abort": P.abort, "R": R, "R_mono": R_mono,
           "X": n * R if R else None, "wall_s": wall, "mono_s": mono, "timed_segments": tseg, "steps": tseg * S1,
           "flight_steps": sum(nsegs), "timed_calls": tcalls, "calls": N.rep_int(P, "calls"),
           "call_max_ms": N.rep_int(P, "call_max_ns", 0) / 1e6, "call_min_ms": N.rep_int(P, "call_min_ns", 0) / 1e6,
           "median16_ms": N.rep_int(P, "median16_ns", -1) / 1e6, "warmup_ms": N.rep_int(P, "warmup_ns", 0) / 1e6,
           "reopens": reopens, "reopens_slow": N.rep_int(P, "reopens_slow", 0),
           "reopen_s_total": N.rep_int(P, "reopen_ns_total", 0) / 1e9,
           "reopen_storm": bool(tcalls and reopens > STORM * tcalls), "marks": marks,
           "median_stop": N.rep_int(P, "median_stop", 0), "median_limit_ms": P.rep.get("median_limit_ms"),
           "mem_beyond_max_mib": worst, "mem_samples_judged": judged, "mem_baselines": base,
           "smi_before": res["smi_before"].get("line"), "smi_after": res["smi_after"].get("line"),
           "device": P.device, "build": P.lines[0] if P.lines else None, "failed": fails, "valid": not fails,
           "seg_sha256": P.rep.get("seg_sha256"), "calls_sha256": P.rep.get("calls_sha256"), "argv": res["argv"],
           "partial_R": None, "partial_R_mono": None, "wall_go": res.get("wall_go"), "wall_done": res.get("wall_done"),
           "wall_pts": [list(x) for x in wall_pts_of(res)],
           "utc_start": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(time.time() - P.wall)),
           "utc_end": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime())}
    if P.rc == 6 and calls:
        done = N.rep_int(P, "segments", 0)
        if done:        # 2026-12-09: on the wall clock, the monotonic beside (the lead's ruling)
            out["partial_R"], out["partial_R_mono"] = partial_rates(rows, done, N.rep_int(P, "timed_start_ns", 0),
                                                                    wall_pts_of(res), res.get("wall_go"))
    G.log.w("RUN %s: %s %s, %d lanes (depth %d, kmax %d, case %s, tier %s): R %s (wall clock; monotonic %s), X %s obj-s/s; "
            "%s steps in %.2f s; %d calls (largest %.1f ms, median of the first 16 %.1f ms%s), %d reopens (%.2f s)%s; "
            "marks %d; memory beyond the run's own at most %s MiB over %d samples; %s" % (
                res["tag"], G.P, fmt, n, G.depth, G.kmax, G.case, G.tier, "%.4f" % R if R else "-",
                "%.4f" % R_mono if R_mono else "-", "%.1f" % (n * R) if R else "-", out["steps"], wall, tcalls,
                out["call_max_ms"], out["median16_ms"], ("; MEDIAN STOP: over %s ms" % out["median_limit_ms"])
                if out["median_stop"] else "", reopens, out["reopen_s_total"],
                " REOPEN STORM" if out["reopen_storm"] else "", len(marks), worst, judged,
                "VALID" if out["valid"] else "VOID: " + ", ".join(fails)))
    return out


# ------------------------------------------------------------------ the card's modes (cft-gpu; standard library only)

def gp_open(a, name, crit):
    p = N.gp_paths(os.path.abspath(a.root))
    log = i_lib.Log(p["logs"], name, SCRIPT, [crit], keep_dir=None, modules=MODULES)
    n, bad, unl = N.expected_check(p["in"])
    if not log.check(n > 0 and not bad and not unl, "B0 the %d staged files carry the SHA-256 of in/EXPECTED.sha256 (%d "
                     "differ or are missing%s; %d unlisted)" % (n, len(bad), (": " + ", ".join(bad[:5])) if bad else "",
                                                               len(unl))):
        sys.exit(log.close() or 1)
    plan = json.load(open(os.path.join(p["in"], "plan.json"), "rb"))
    log.w("case %s; kmax %s; tier %s; abort %s ms; hold %s" % (a.case, a.kmax or "P0's (out/p0.NNN/p0.json)",
                                                                a.tier or "the pin's default (fixed)",
                                                                a.test_abort_ms or ABORT_MS, a.hold_env))
    for P_ in sorted(plan["programs"]):     # every card run names both images (the lead's condition, 2026-12-08)
        for f_, s_ in sorted(plan["programs"][P_]["s1"].items()):
            log.w("image %s %s: the s = 1 image %s (in/%s); its 40-step parent %s (in/%s), compiled by 9e8ff270's cftc" % (
                P_, f_, s_["sha256"], s_["path"], s_["parent_sha256"], s_["parent"]))
    return p, log, plan


def pop_of_p(p, plan, P):
    return PopP(P, {f: os.path.join(p["in"], plan["base"][P][f]["path"]) for f in plan["base"][P]},
                os.path.join(p["in"], plan["copies"]["path"]))


def init_for_p(G, pop, fmt, n, plant=None, tag=None):
    """The INIT of n lanes of G's program at fmt, built in work/ and checked against the stage's SHA-256 before use."""
    want = G.plan["init_sha256"][G.P][fmt].get(str(n))
    if want is None:
        raise SystemExit("no SHA-256 from the stage for %s at %s, %d lanes: refused (the table holds multiples of 8 to "
                         "16,384 and of 256 beyond, to its cap)" % (G.P, fmt, n))
    dst = os.path.join(G.p["work"], tag or "init-%s-%s-%d.bin" % (G.P, fmt, n))
    t0 = time.time()
    h, built, base_ok = pop.build(fmt, n, dst, want, plant)
    ok = h == want and base_ok is not False
    G.log.check(ok, "INIT %s %s %d lanes (%s): SHA-256 %s, the stage's %s; lanes 0 to %d the base's: %s; %.1f s" % (
        G.P, fmt, n, "built" if built else ("reused" if h == want else "REFUSED"), h, want, min(n, NOBJ) - 1,
        "checked" if base_ok else ("unchanged, checked at its build" if base_ok is None else "NO"), time.time() - t0))
    return dst, ok


def img_of(p, plan, P, fmt):
    return os.path.join(p["in"], plan["programs"][P]["s1"][fmt]["path"])


def runs_of(p, plan, P, fmt, key):
    r = plan["runs"][P][fmt][key]
    return os.path.join(p["in"], r["path"]), r["nseg"]


def p0_info(p):
    d = N.latest_json(p["out"], "p0", "p0.json")
    if not d.get("pass"):
        raise SystemExit("P0's card half did not pass: nothing more runs on the card")
    return d


def device_expected(G, line0):
    """P0's device line as a run at G's tier prints it: under --tier generic, P0's "tier fixed" becomes "tier generic"
    and nothing else changes (P0's line must hold "tier fixed" exactly once, else None, which no line equals); at the
    fixed tier, P0's line as it is. A line naming the wrong tier still differs (2026-12-09, after P2-tier.001 on the
    card failed only on that word)."""
    if line0 is None or G.a.tier != "generic":
        return line0
    return line0.replace("tier fixed", "tier generic") if line0.count("tier fixed") == 1 else None


def nrun_is_p0s(G, p0):
    h = i_lib.sha256_file(G.nrun if os.path.isfile(G.nrun) else G.nrun + ".exe")
    if not G.log.check(h == p0["n_run_sha256"], "n_run %s is P0's build (%s, out/%s)" % (h, p0["n_run_sha256"],
                                                                                        p0["_dir"])):
        sys.exit(G.log.close() or 1)
    G.log.w("P0's build line (cft_build_id): %s; P0's device line: %s; each run's own lines are in its stdout and "
            "provenance files, and its device line is compared with P0's (device_ok in its record)" % (
                p0.get("build_line"), p0.get("device")))
    return h


def host_ok(G, fmt, n, log):
    lim = float(G.a.host_mem_max_gib) * (1 << 30) if G.a.host_mem_max_gib else None
    need = host_bytes(G.P, fmt, n)
    if lim is not None and need > lim:
        log.w("NOT RUN %s %s %d lanes: n_run's host memory, ESTIMATE %.2f GiB (4 x lanes x n_scratch x esz), passes "
              "--host-mem-max-gib %s" % (G.P, fmt, n, need / 2 ** 30, G.a.host_mem_max_gib))
        return False
    return True


GPU_P0_CRIT = """gpu-p0: P0's card half (cft-gpu, the lead's run; DEBRIS-P's plan "The design" sections 3 and 4), every criterion fixed
before the data:
 B0 every staged file carries its SHA-256 (in/EXPECTED.sha256), and no file is unlisted;
 B1 python3, flock, nvidia-smi, make, tar and sha256sum present; every n_run starts with CUDA_DEVICE_ORDER=PCI_BUS_ID,
    CUDA_VISIBLE_DEVICES=<given> and CFT_HIP_INFO=1, the case's chunk setting (case H) and the tier's variable (named);
 P0(f) the build: tests/build_p.sh gpu with HIP=1 HIP_PLATFORM=nvidia and HIP_ROOT, HIP_ARCH and HIP_CUDA as given, from
    the pin's archive (--pin-tar, its SHA-256 --pin-sha and commit --pin-commit, the lead's from lead.md), libcft.a in
    <root>/build (hip-symcheck passing), n_run linked: "BUILD PASS (gpu)", the n_run.c compiled the staged one; n_run's
    first line names cft_build_id(), logged;
 C-K (control, before P0(k); 2026-12-09) libcft's three refusals in P0.001 (G3G's pin, the RTX 5060 Ti; in this
    script) read as kmax 3520, 1296 and 584, each the stage's bytes for lanes over a lane's, rounded down to 8; the
    first with its kmax changed to 3528 must FAIL that arithmetic;
 P0(k) (2026-12-09) on the card, for each program and format: n_run run of 8 lanes (f40) with the chunk setting (case H's
    variable; in case N G3G's CFT_HIP_PROG_CHUNK, for these runs alone) at 1,073,741,824 (past every kmax): exit 2 at the warm-up, libcft's refusal naming the call's kmax, the bound that
    sets it, its bytes and a lane's, each kmax consistent with that arithmetic; with --kmax probe the nine are taken,
    with a K line given each must equal libcft's (if one differs P0 stops here); the K line logged and in p0.json.
    In the desktop test the software executor refuses nothing: the given K stands, labelled so;
 then inside the lock for each run, nvidia-smi read before and after and the processes listed, the controls first:
 C-N4 (control) n_run run --expect-device <another card's name> with Z's binary256 image at depth 4,096: exit 5, a device
    line, no image line;
 C-N5 (control) Z's INIT at binary256 of 2 kmax + 8 lanes, with lane kmax's x one unit in the last place up: its SHA-256
    differs from the stage's, so it is refused and no driver starts;
 C-N3 (control) n_run rate on Z at binary256, 2 kmax + 8 lanes, the case's settings with --abort-ms 1: exit 6 after its
    first timed call (REPORT timed_calls 1), its provenance's status ABORTED;
 P0(f) n_run load of each program's three s = 1 images at its depth with --expect-device: each CFT_OK with the staged
    SHA-256; the device line's name exactly the given one, "of 1 visible", CUDA_VISIBLE_DEVICES the given value, HIP
    platform nvidia, HIP_ARCH the given value, the same line for every program; cft_get_caps: backend hip and
    max_scratch the program's depth;
 P0(e) every INIT built here has the stage's SHA-256, and its first lanes equal the program's staged base;
 P0(b) for each program at binary64 and binary256: 2 kmax + 8 lanes of the population (past 16,384 the stage table's
    next multiple of 256: two whole calls and a part still; 2026-12-09), 40 one-step segments from T_s
    (f40), mode run with the case's settings: --chunk kmax and --chunk kmax / 2 (a multiple of 8) give the same
    .seg.bin and .marks.bin byte for byte, and the same flags, bus and marks on every segment line;
 validity of every run: its device line is the load's, nvidia-smi within --mem-max-mib and --util-max before and after
    when given, and no call past the abort rule (5,000 ms) after the warm-up (an exit 6 other than C-N3's fails P0).
 Every run at a format uses that format's kmax (calls of kmax lanes, case H's chunk setting at it).
 P0's card half passes when every check passes; out/p0.NNN/p0.json then holds the device line, the build line, the case,
 the kmaxes a program and format (P0(k)'s), the tier and n_run's SHA-256."""


def p0_kmax(a, p, log, plan, od, progs, G):
    """C-K, then P0(k): each program's kmax at each format, read from libcft's refusal of a chunk past every kmax."""
    for txt, want in KMAX_SEEN:
        r = kmax_read(txt)
        log.check(r is not None and r[0] == want and r[1] == "stage" and r[4], "C-K libcft's refusal in P0.001 reads "
                  "kmax %s, bound %s, %s bytes for lanes, %s a lane; the arithmetic (bytes // a lane // 8 x 8) holds: %s" % (
                      r[0] if r else None, r[1] if r else None, r[2] if r else None, r[3] if r else None,
                      r[4] if r else None))
    bad = kmax_read(KMAX_SEEN[0][0].replace(", 3520, ", ", 3528, "))
    log.check(bad is not None and not bad[4], "C-K (control) the first refusal with its kmax changed to 3528: the "
              "arithmetic FAILS, as it must")
    given = parse_kmax(a.kmax) if a.kmax != "probe" else None
    name = G.hold_tmpl[0] if G.hold_tmpl else "CFT_HIP_PROG_CHUNK"     # case N: G3G's name (docs/HOSTAPI.md), for P0(k) alone
    km, rows = {}, []
    for P_ in progs:
        GP = GpuP(a, p, log, plan, P_)
        pop = pop_of_p(p, plan, P_)
        km[P_] = {}
        for f in FMTS:
            ii, ok = init_for_p(GP, pop, f, 8)
            if not ok:
                sys.exit(log.close() or 1)
            runs, _n = runs_of(p, plan, P_, f, "f40")
            GP.env[name], GP.chunk = str(KMAX_PROBE), 8
            Pk = N.run_mode(GP, "p0k-%s-%s" % (P_, f), od, img_of(p, plan, P_, f), runs, ii, 8, GP.call_opts())
            r = kmax_read(" ".join(Pk.errs + Pk.lines))
            if G.test:
                k = given[P_][f]
                log.w("P0(k) %s %s: exit %s; DESKTOP TEST: the software executor holds no kmax and refuses nothing "
                      "(refusal read: %s); the given %d stands" % (P_, f, Pk.rc, r, k))
                rows.append({"program": P_, "fmt": f, "kmax": k, "desktop_test": True, "rc": Pk.rc})
            else:
                ok = Pk.rc == 2 and r is not None and r[4]
                log.check(ok, "P0(k) %s %s: exit %s; libcft's refusal: kmax %s, set by the %s (%s bytes, %s a lane); the "
                          "arithmetic holds: %s" % (P_, f, Pk.rc, r[0] if r else None, r[1] if r else None,
                                                     r[2] if r else None, r[3] if r else None, r[4] if r else None))
                if not ok:
                    sys.exit(log.close() or 1)
                k = r[0]
                rows.append({"program": P_, "fmt": f, "kmax": k, "bound": r[1], "bound_bytes": r[2], "lane_bytes": r[3],
                             "rc": Pk.rc})
            km[P_][f] = k
            GP.env.pop(name, None)
    line = kmax_line(km)
    log.w("P0(k) the K line: --kmax %s (binary64/binary128/binary256)" % line)
    if given is not None and not G.test:
        if not log.check(all(given[P_] == km[P_] for P_ in km), "P0(k) the given --kmax %s equals libcft's %s" % (
                a.kmax, line)):
            log.w("P0 stops here: run gpu-p0 again with --kmax %s (or --kmax probe)" % line)
            sys.exit(log.close() or 1)
    a.kmax = line               # every GpuP after this reads it
    G.kmaxes = km
    return km, rows


def gpu_p0(a):
    import shutil
    p, log, plan = gp_open(a, "gpu_p0", GPU_P0_CRIT)
    progs = [x for x in PROGS if x in plan["programs"]]
    PC = "Z" if "Z" in progs else progs[0]
    G = GpuP(a, p, log, plan, PC)
    od, sub = N.attempt_dir(p["out"], "p0")
    log.w("this attempt's outputs: out/%s" % sub)
    tools = {t: shutil.which(t) for t in ("python3", "flock", "nvidia-smi", "make", "tar", "sha256sum")}
    log.check(G.test or all(tools.values()), "B1 tools: %s" % ", ".join("%s %s" % kv for kv in sorted(tools.items())))
    log.w("B1 python %s; environment for n_run: %s; case %s; tier %s" % (
        sys.version.split()[0], "desktop test" if G.test else "CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=%s "
        "CFT_HIP_INFO=1" % a.cuda_visible, a.case, G.tier))
    if not G.test:
        if not (a.pin_tar and a.pin_sha and a.pin_commit and a.hip_root and a.hip_arch and a.hip_cuda):
            raise SystemExit("--pin-tar, --pin-sha, --pin-commit, --hip-root, --hip-arch and --hip-cuda (the lead's, from "
                             "lead.md; no default is taken) are required")
        env = dict(os.environ)
        env.update({"HIP": "1", "HIP_PLATFORM": "nvidia", "HIP_ROOT": a.hip_root, "HIP_ARCH": a.hip_arch,
                    "HIP_CUDA": a.hip_cuda})
        P = N.Proc(["bash", os.path.join(p["in"], "tests", "build_p.sh"), "gpu", p["build"], a.pin_tar, a.pin_sha,
                    a.pin_commit, os.path.join(p["in"], "tests")], os.path.join(od, "build.txt"), env=env)
        P.finish(7200)
        for ln in P.lines + P.errs:
            log.w("  " + ln.replace(p["root"], "<root>"))
        ok = log.check(P.rc == 0 and "BUILD PASS (gpu)" in P.lines and any(
            ln.startswith("B3: tests/n_run.c ") and ln.split()[2] == i_lib.sha256_file(os.path.join(p["in"], "tests",
                                                                                                    "n_run.c"))
            for ln in P.lines), "P0(f) build_p.sh gpu at the pin %s: exit %s, BUILD PASS, n_run.c the staged one" % (
                a.pin_commit, P.rc))
        if not ok:
            sys.exit(log.close() or 1)
    nsha = i_lib.sha256_file(G.nrun if os.path.isfile(G.nrun) else G.nrun + ".exe")
    log.w("n_run: %s" % nsha)
    km, krows = p0_kmax(a, p, log, plan, od, progs, G)
    res = {"desktop_test": G.test, "n_run_sha256": nsha, "case": a.case, "kmax": km, "kmax_line": kmax_line(km),
           "kmax_probe": krows, "tier": G.tier, "hold": a.hold_env, "pin": [a.pin_commit, a.pin_sha]}
    # the controls, on Z at binary256 (the first staged program in a desktop test's stage without Z)
    popZ = pop_of_p(p, plan, PC)
    G.use("fp256")
    nz = two_calls(G.kmax)
    iz, ok = init_for_p(G, popZ, "fp256", nz)
    if not ok:
        sys.exit(log.close() or 1)
    imgZ = img_of(p, plan, PC, "fp256")
    f40, nseg40 = runs_of(p, plan, PC, "fp256", "f40")
    argv = G.argv("run", G.rel(os.path.join(od, "cn4")), [])
    if G.test:
        log.w("C-N4: not run in the desktop test (the software executor names no device)")
    else:
        argv[argv.index("--expect-device") + 1] = a.other_device
        argv += ["--image", G.rel(imgZ), "--runs", G.rel(f40), "--init", G.rel(iz), "--lanes", str(nz)]
        G.lock_take("cn4")
        try:
            P = N.Proc(argv, os.path.join(od, "cn4.stdout.txt"), cwd=p["root"], env=G.env)
            P.finish(300)
        finally:
            G.lock_drop("cn4")
        log.check(P.rc == 5 and P.device is not None and P.image is None, "C-N4 (control) --expect-device \"%s\": exit "
                  "%s, device line %s, image line %s: stopped before any image loads, as it must" % (
                      a.other_device, P.rc, "present" if P.device else "absent", P.image is not None))
    want = plan["init_sha256"][PC]["fp256"][str(nz)]
    dst = os.path.join(p["work"], "cn5-init-%s-fp256-%d.bin" % (PC, nz))
    h, built, _b = popZ.build("fp256", nz, dst, want, plant=(G.kmax, 1))
    log.check(h != want and not built and not os.path.exists(dst), "C-N5 (control) the INIT with lane %d's x one unit "
              "in the last place up: SHA-256 %s against the stage's %s: refused before any driver starts, as it must" % (
                  G.kmax, h[:16], want[:16]))
    od3 = os.path.join(od, "cn3")
    os.makedirs(od3)
    opts = [x for x in G.call_opts()]
    opts[opts.index("--abort-ms") + 1] = "1"
    r3 = run_rate_w(G, "cn3", od3, imgZ, f40, iz, nz, opts, 900)
    P3 = r3["P"]
    pv = N.prov_read(r3["pre"] + ".prov.txt") if os.path.isfile(r3["pre"] + ".prov.txt") else {}
    log.check(P3.rc == 6 and N.rep_int(P3, "timed_calls") == 1 and pv.get("status", "").startswith("ABORTED"),
              "C-N3 (control) --abort-ms 1: exit %s, calls %s, timed calls %s, provenance %r: stopped after its first "
              "timed call, as it must" % (P3.rc, P3.rep.get("calls"), P3.rep.get("timed_calls"),
                                          pv.get("status", "")[:80]))
    # the loads, the device line, the caps
    line0 = None
    for P_ in progs:
        GP = GpuP(a, p, log, plan, P_)
        GP.use("fp256")     # a load makes no call: the setting is the deepest format's, which libcft reads at open
        argv = GP.argv("load", GP.rel(os.path.join(od, "load-%s" % P_)), [])
        for f in FMTS:
            argv += ["--image", GP.rel(img_of(p, plan, P_, f))]
        GP.lock_take("load " + P_)
        try:
            sb = GP.smi("before load " + P_)
            GP.ps()
            P = N.Proc(argv, os.path.join(od, "load-%s.stdout.txt" % P_), cwd=p["root"], env=GP.env)
            P.finish(600)
            sa = GP.smi("after load " + P_, settle=2.0)
        finally:
            GP.lock_drop("load " + P_)
        shas = [plan["programs"][P_]["s1"][f]["sha256"] for f in FMTS]
        good = [x for x in P.loads if " status CFT_OK " in x and x.split()[2] in shas]
        log.check(P.rc == 0 and len(good) == 3, "P0(f) %s's three s = 1 images load at depth %d: %d of 3 CFT_OK with the "
                  "staged SHA-256, exit %s" % (P_, DEPTH[P_], len(good), P.rc))
        df = N.device_fields(P.device)
        if G.test:
            log.w("P0(f) device line: %s (desktop test: the software executor prints none)" % P.device)
        else:
            log.check(df["name"] == a.expect_device and df.get("visible") == "1" and df.get("cvd") == a.cuda_visible and
                      df.get("platform") == "nvidia" and df.get("hip_arch") == a.hip_arch and
                      (line0 is None or P.device == line0),
                      "P0(f) %s device line: name %r, arch %s, %s visible, CUDA_VISIBLE_DEVICES %s, platform %s, HIP_ARCH "
                      "%s; the first program's line: %s" % (P_, df["name"], df.get("arch"), df.get("visible"),
                                                           df.get("cvd"), df.get("platform"), df.get("hip_arch"),
                                                           line0 is None or P.device == line0))
            log.check(sb.get("name") == a.expect_device and sa.get("name") == a.expect_device,
                      "P0(f) nvidia-smi index %s names %r before and %r after" % (a.smi_index, sb.get("name"),
                                                                                  sa.get("name")))
        cw = (P.caps or "").split()
        log.check(len(cw) >= 6 and cw[1] == ("software" if G.test else "hip") and cw[5] == str(DEPTH[P_]),
                  "P0(f) %s caps: %s" % (P_, P.caps))
        log.w("P0(f) %s build line: %s" % (P_, P.lines[0] if P.lines else "-"))
        if line0 is None:
            line0 = P.device
            res["build_line"] = P.lines[0] if P.lines else None
    res["device"] = line0
    # P0(b): the chunk's halving changes no bit
    for P_ in progs:
        GP = GpuP(a, p, log, plan, P_)
        pop = pop_of_p(p, plan, P_)
        for f in ("fp64", "fp256"):
            GP.use(f)
            n = two_calls(GP.kmax)
            half = max(8, GP.kmax // 2 // 8 * 8)
            ii, ok = init_for_p(GP, pop, f, n)
            if not ok:
                continue
            runs, nsegs = runs_of(p, plan, P_, f, "f40")
            base = GP.call_opts()
            alt = list(base)
            alt[alt.index("--chunk") + 1] = str(half)
            Pb = N.run_mode(GP, "p0b-%s-%s-c%d" % (P_, f, GP.kmax), od, img_of(p, plan, P_, f), runs, ii, n, base)
            Pa = N.run_mode(GP, "p0b-%s-%s-c%d-half" % (P_, f, half), od, img_of(p, plan, P_, f), runs, ii, n, alt)
            sb_, sa_ = N.read(Pb.pre + ".seg.bin"), N.read(Pa.pre + ".seg.bin")
            same = Pb.rc == 0 and Pa.rc == 0 and sb_ == sa_ and N.read(Pb.pre + ".marks.bin") == \
                N.read(Pa.pre + ".marks.bin") and [N.seg_line_key(x) for x in Pb.segs] == \
                [N.seg_line_key(x) for x in Pa.segs] and len(Pb.segs) == 40
            dev_ok = G.test or (Pb.device == line0 and Pa.device == line0)
            log.check(same and dev_ok, "P0(b) %s %s, %d lanes, 40 one-step segments: --chunk %d and --chunk %d give the "
                      "same records (%s), marks and segment lines: %s; device lines the load's: %s" % (
                          P_, f, n, GP.kmax, half, N.sha(sb_)[:16], same, dev_ok))
    passed = log.fails == 0
    with open(os.path.join(od, "p0.json"), "x", encoding="ascii", newline="\n") as f_:
        json.dump(dict(res, **{"pass": passed, "time": time.strftime("%Y-%m-%d %H:%M:%S %z")}), f_, indent=1,
                  sort_keys=True)
    log.w("P0's card half %s; out/%s/p0.json written" % ("PASS" if passed else "FAIL", sub))
    sys.exit(1 if log.close() else 0)


GPU_P3_CRIT = """gpu-p3: P3, the launch (a measurement with no pass condition; DEBRIS-P's plan "The design" section 6), fixed before
the data: for each program and format named (default every program at binary64, binary128 and binary256), one process
a point (a fresh handle), n_run rate with the case's settings (case N: no reopen rule in P3), the warm-up call of 8
lanes, then 5 timed calls of L lanes at s = 1 (in/runs/<P>/<fmt>/p3: one run of 5 one-step segments from T_s), for
L = 8, 64 and 2,048 where each is below kmax, and kmax; nvidia-smi (temperature, clocks) before and after each process
and every 10 s during it. Reported: each point's 5 calls (the calls file), their median and spread (largest over
least); kmax x 15 s / the kmax call's median, the projection P4 starts from (X_proj, object-seconds a second). In case
N a slow warm-up may halve the pin's launch chunk, so a kmax call runs as more launches: the calls are reported as
they are. Written: out/p3.NNN/p3.json."""


def gpu_p3(a):
    p, log, plan = gp_open(a, "gpu_p3", GPU_P3_CRIT)
    p0 = p0_info(p)
    od, sub = N.attempt_dir(p["out"], "p3")
    log.w("this attempt's outputs: out/%s; P0's: %s; the device line: %s" % (sub, p0["_dir"], p0["device"]))
    progs = a.programs.split(",") if a.programs else [x for x in PROGS if x in plan["programs"]]
    fmts = a.formats.split(",") if a.formats else list(FMTS)
    rows = []
    for P_ in progs:
        G = GpuP(a, p, log, plan, P_)
        nrun_is_p0s(G, p0)
        G.reopen_slow = None
        pop = pop_of_p(p, plan, P_)
        for f in fmts:
            G.use(f)
            pts = [L for L in P3_POINTS if L < G.kmax] + [G.kmax]
            runs, nsegs = runs_of(p, plan, P_, f, "p3")
            for L in pts:
                ii, ok = init_for_p(G, pop, f, L)
                opts = ["--warmup-lanes", str(WARMUP), "--abort-ms", "%g" % G.abort, "--chunk", str(G.kmax),
                        "--keep-every", "5"]
                res = run_rate_w(G, "p3-%s-%s-L%d" % (P_, f, L), od, img_of(p, plan, P_, f), runs, ii, L, opts, 1800)
                Pp = res["P"]
                cr = N.calls_rows(res["pre"] + ".calls.tsv") if os.path.isfile(res["pre"] + ".calls.tsv") else []
                ns = [int(r["ns"]) for r in cr if r["kind"] == "call"]
                med = sorted(ns)[len(ns) // 2] / 1e6 if ns else None
                row = {"program": P_, "fmt": f, "L": L, "kmax": G.kmax, "case": G.case, "tier": G.tier,
                       "calls_ms": [x / 1e6 for x in ns], "median_ms": med,
                       "spread": (max(ns) / min(ns)) if ns and min(ns) > 0 else None, "rc": Pp.rc,
                       "device_ok": G.test or Pp.device == device_expected(G, p0["device"]),
                       "smi_before": res["smi_before"].get("line"),
                       "smi_after": res["smi_after"].get("line"), "init_ok": ok, "launches_note":
                       "calls as they are; case N's pin may halve its launch chunk after a slow launch",
                       "image_sha256": plan["programs"][P_]["s1"][f]["sha256"],
                       "parent_sha256": plan["programs"][P_]["s1"][f]["parent_sha256"]}
                if L == G.kmax and med:
                    row["x_proj"] = G.kmax * H_STEP / (med / 1e3)
                rows.append(row)
                log.w("FIG P3 %s %s L=%d (kmax %d, case %s, tier %s, depth %d): calls %s ms; median %s ms, spread %s; "
                      "exit %s; device line P0's: %s%s" % (
                    P_, f, L, G.kmax, G.case, G.tier, DEPTH[P_], ["%.2f" % (x / 1e6) for x in ns],
                    "%.2f" % med if med else "-", "%.3f" % row["spread"] if row["spread"] else "-", Pp.rc, row["device_ok"],
                    ("; X_proj = kmax x 15 s / median = %.1f object-s/s" % row["x_proj"]) if "x_proj" in row else ""))
    jp = os.path.join(od, "p3.json")
    with open(jp, "x", encoding="ascii", newline="\n") as f_:
        json.dump({"rows": rows, "desktop_test": bool(a.desktop_test), "case": a.case, "kmax": G.kmaxes}, f_, indent=1,
                  sort_keys=True)
    log.w("per-point records: out/%s/p3.json SHA-256 %s" % (sub, i_lib.sha256_file(jp)))
    sys.exit(1 if log.close() else 0)


GPU_P2DAY_CRIT = """gpu-p2day: P2-day and P2-tier on the card (DEBRIS-P's plan "The design" section 5), fixed before the data:
 for each program and format named (default every program at binary64, binary128 and binary256): I3's 64 objects
    (DEBRIS-O's O4 sample, batches 0 to 7 in order: lane 8b + j is batch b's lane j), O4's INIT and O4's first hour (its
    runs file's run 0: t, bank and shared values byte for byte) flown at s = 1 for 240 one-step segments (in/p2day/),
    n_run run with the case's settings, --keep-every 40; its records at steps 40, 80, ..., 240 are written;
 where the stage holds the software executor's records (ref/p2day-<P>-<fmt>.seg.bin: DEBRIS-O's box O4 records for F
    and S, hour 0's six boundaries, its 64 lanes in the same order), every lane unmarked on both sides equals them at
    every boundary, states, t and lane flags, byte for byte; Z's comparison, against P1's O4 box records, is phase 2's;
 --tier generic: the same runs under CFT_HIP_TIER=generic (P2-tier: S at binary256 in the plan), each held byte for
    byte to the fixed tier's run of the same program and format in the latest out/p2day.NNN (it must exist); each run's
    device line is P0's with "tier generic" for P0's one "tier fixed", nothing else changed (2026-12-09, after P2-tier.001);
 every mark is counted by program, format and lane; a marked lane is judged after the desktop's replay (phase 2)."""


def gpu_p2day(a):
    p, log, plan = gp_open(a, "gpu_p2day", GPU_P2DAY_CRIT)
    p0 = p0_info(p)
    prior = None
    if a.tier == "generic":
        prior = N.latest_json(p["out"], "p2day", "p2day.json")
    od, sub = N.attempt_dir(p["out"], "p2day")
    log.w("this attempt's outputs: out/%s; P0's: %s; tier %s%s" % (sub, p0["_dir"], a.tier or "fixed", (
        "; the fixed tier's runs: out/%s" % prior["_dir"]) if prior else ""))
    progs = a.programs.split(",") if a.programs else [x for x in PROGS if x in plan["programs"]]
    fmts = a.formats.split(",") if a.formats else list(FMTS)
    rows = []
    for P_ in progs:
        G = GpuP(a, p, log, plan, P_)
        nrun_is_p0s(G, p0)
        for f in fmts:
            G.use(f)
            d = plan["p2day"][P_][f]
            init = os.path.join(p["in"], d["init"]["path"])
            runs = os.path.join(p["in"], d["runs"]["path"])
            ok_in = i_lib.sha256_file(init) == d["init"]["sha256"] and i_lib.sha256_file(runs) == d["runs"]["sha256"]
            tag = "p2day-%s-%s%s" % (P_, f, "-generic" if a.tier == "generic" else "")
            Pp = N.run_mode(G, tag, od, img_of(p, plan, P_, f), runs, init, 64, G.call_opts(), watchdog_s=600)
            seg = N.read(Pp.pre + ".seg.bin") if os.path.isfile(Pp.pre + ".seg.bin") else b""
            marks = N.marks_list(N.read(Pp.pre + ".marks.bin"), NSCR[P_], ESZ[f]) if os.path.isfile(
                Pp.pre + ".marks.bin") else []
            mk = set(m[2] for m in marks)
            row = {"program": P_, "fmt": f, "tag": tag, "rc": Pp.rc, "seg_sha256": N.sha(seg),
                   "device_ok": G.test or Pp.device == device_expected(G, p0["device"]),
                   "marks": [(m[0], m[1], m[2]) for m in marks],
                   "tier": G.tier, "case": G.case, "kmax": G.kmax, "inputs_ok": ok_in,
                   "image_sha256": plan["programs"][P_]["s1"][f]["sha256"],
                   "parent_sha256": plan["programs"][P_]["s1"][f]["parent_sha256"]}
            log.check(Pp.rc == 0 and ok_in and row["device_ok"] and len(Pp.segs) == 240, "P2-day %s %s: exit %s, inputs "
                      "the stage's: %s, 240 segments: %d, device line P0's: %s; records %s; marks %d" % (
                          P_, f, Pp.rc, ok_in, len(Pp.segs), row["device_ok"], N.sha(seg)[:16], len(marks)))
            if "ref" in d:
                ref = N.read(os.path.join(p["in"], d["ref"]["path"]))
                diffs, common, _k = N.draw_compare(seg, 64, [240], list(range(64)), ref, [240], ESZ[f])
                hard = [x for x in diffs if x[1] not in mk]
                row["ref_diffs"], row["ref_steps"] = len(diffs), common
                log.check(common == [40, 80, 120, 160, 200, 240] and not hard, "P2-day %s %s against the software "
                          "executor's records (%s): %d boundaries, %d differences (%d in marked lanes, pending the "
                          "replay)%s" % (P_, f, d["ref"]["source"], len(common), len(diffs), len(diffs) - len(hard),
                                         (": " + str(hard[:6])) if hard else ""))
            else:
                log.w("P2-day %s %s: no reference staged; the comparison with P1's O4 box records is phase 2's" % (P_, f))
            if prior:
                fx = [r for r in prior["rows"] if r["program"] == P_ and r["fmt"] == f and r["rc"] == 0]
                if fx:
                    log.check(fx[-1]["seg_sha256"] == row["seg_sha256"], "P2-tier %s %s: the generic tier's records %s, "
                              "the fixed tier's %s (out/%s)" % (P_, f, row["seg_sha256"][:16], fx[-1]["seg_sha256"][:16],
                                                                prior["_dir"]))
                else:
                    log.check(False, "P2-tier %s %s: no fixed-tier run in out/%s to compare" % (P_, f, prior["_dir"]))
            rows.append(row)
    # C-P1 (control): Z's P2-day records against F's software records must fail at the first boundary
    for f in fmts:
        zr = [r for r in rows if r["program"] == "Z" and r["fmt"] == f and r["rc"] == 0]
        fref = plan["p2day"].get("F", {}).get(f, {}).get("ref")
        if zr and fref:
            zs = N.read(os.path.join(od, zr[-1]["tag"] + ".seg.bin"))
            ref = N.read(os.path.join(p["in"], fref["path"]))
            diffs, common, _k = N.draw_compare(zs, 64, [240], list(range(64)), ref, [240], ESZ[f])
            first = sorted(set(x[0] for x in diffs))
            log.check(bool(diffs) and first and first[0] == TEN, "C-P1 (control) Z's P2-day records at %s against F's "
                      "software records: %d differences, the first at step %s of %s: the comparison fails at the first "
                      "boundary, as it must" % (f, len(diffs), first[0] if first else None, common))
    jp = os.path.join(od, "p2day.json")
    with open(jp, "x", encoding="ascii", newline="\n") as f_:
        json.dump({"rows": rows, "tier": a.tier or "fixed", "desktop_test": bool(a.desktop_test)}, f_, indent=1,
                  sort_keys=True)
    log.w("records: out/%s/p2day.json SHA-256 %s" % (sub, i_lib.sha256_file(jp)))
    sys.exit(1 if log.close() else 0)


def p3_median(p, P_, f, kmax):
    """P3's kmax call median (ms) for P at f, from the latest out/p3.NNN/p3.json, and its X_proj."""
    d = N.latest_json(p["out"], "p3", "p3.json")
    r = [x for x in d["rows"] if x["program"] == P_ and x["fmt"] == f and x["L"] == kmax and x.get("median_ms")]
    if not r:
        raise SystemExit("P3 holds no kmax point for %s at %s: run gpu-p3 first" % (P_, f))
    return r[-1]["median_ms"], r[-1]["x_proj"], d["_dir"]


def one_rate_run_p(G, pop, fmt, n, runs_key, tag, od, p0, timeout_s, median_ref):
    """A COPY of n_harness.one_rate_run (DEBRIS-N's), for P: the INIT checked, P2-draw's lanes logged before the run, the
    run with the case's settings, its figures; a repeat waits 60 s."""
    if tag.endswith("-a2") and not G.test:
        G.log.w("%s: the repeat waits 60 s" % tag)
        time.sleep(60.0)
    lanes, drawn = draw_lanes_p(n, G.chunk)
    G.log.w("P2-draw %s: lanes %s (drawn %s; fixed before the run; the call's edge at %d)" % (tag, lanes, drawn, G.chunk))
    runs, nsegs = runs_of(G.p, G.plan, G.P, fmt, runs_key)
    init, ok = init_for_p(G, pop, fmt, n)
    if not ok:
        return {"tag": tag, "program": G.P, "fmt": fmt, "lanes": n, "valid": False, "failed": ["init"], "R": None,
                "X": None, "rc": None, "draw": lanes, "nsegs": nsegs, "pre": None, "marks": [], "median_stop": 0,
                "partial_R": None}
    res = run_rate_w(G, tag, od, img_of(G.p, G.plan, G.P, fmt), runs, init, n, G.call_opts(median_ref), timeout_s)
    row = evaluate_p(G, res, n, nsegs, ok, device_expected(G, p0["device"]), fmt)
    row.update({"draw": lanes, "nsegs": nsegs, "pre": res["pre"], "runs": runs_key,
                "runs_sha256": G.plan["runs"][G.P][fmt][runs_key]["sha256"],
                "init_sha256": G.plan["init_sha256"][G.P][fmt][str(n)],
                "image_sha256": G.plan["programs"][G.P]["s1"][fmt]["sha256"],
                "parent_sha256": G.plan["programs"][G.P]["s1"][fmt]["parent_sha256"]})
    return row


def nest_against_p(G, fmt, row, earlier):
    """n_harness.nest_against, for P's rows (the same program and format)."""
    out = []
    for q in earlier:
        if q.get("program") != G.P or q["fmt"] != fmt or not q["valid"] or q["tag"] == row["tag"]:
            continue
        a_, b_ = (q, row) if q["lanes"] <= row["lanes"] else (row, q)
        sa_, sb_ = N.read(a_["pre"] + ".seg.bin"), N.read(b_["pre"] + ".seg.bin")
        d, common = N.nest_compare(sa_, a_["lanes"], a_["nsegs"], sb_, b_["lanes"], b_["nsegs"], ESZ[fmt])
        mk = set(m[2] for r in (a_, b_) for m in (r.get("marks") or []))
        hard = [x for x in d if x[1] not in mk]
        G.log.check(not hard and common, "P2-nest %s %s: %s (%d lanes) against %s (%d lanes) at steps %s: %d differences "
                    "(%d in marked lanes, pending the replay)%s" % (G.P, fmt, a_["tag"], a_["lanes"], b_["tag"],
                                                                  b_["lanes"], common, len(d), len(d) - len(hard),
                                                                  (": " + str(hard[:6])) if hard else ""))
        out.append({"a": a_["tag"], "b": b_["tag"], "steps": common, "diffs": len(d), "pending": len(d) - len(hard)})
    return out


def flight_key(x_proj, n):
    """N1's flight (DEBRIS-N's rule, P3's projection): the hour unless N x 3,600 s / X_proj passes 20 minutes."""
    proj_h = n * 3600.0 / x_proj
    if proj_h > PROJ_HOUR_MAX_S:
        return "f40", TEN, n * 600.0 / x_proj, proj_h
    return "f240", HOUR, proj_h, proj_h


def size_step(n):
    """N2's sizes: multiples of 2,048 as DEBRIS-N's, and below 2,048 multiples of 256 (the plan names no size below
    N1's first; DEBRIS-P's proposal, the lead's to rule)."""
    return 2048 if n >= 2048 else 256


GPU_P4_CRIT = """gpu-p4: P4, the capacity of one program (a measurement; DEBRIS-P's plan "The design" section 7, DEBRIS-N's method with
its changes), fixed before the data:
 sizes: N1 from 2,048 lanes, doubling, at each format named in order (default the plan's: Z binary64, binary256,
    binary128; F and S binary64, binary256), each format's sweep to its stop rule; then N2 at that format;
 every call kmax lanes (--chunk kmax, the last partial); case H: the pin's chunk setting at kmax, no reopen rule; case N:
    --reopen-slow 1.6 with its guard, --median-ref-ms P3's kmax call median (the run stops, exit 7, if the median of its
    first 16 timed calls passes 1.3 times it); s = 1 images; depth the program's; --keep-every 40; --warmup-lanes 8;
    --abort-ms 5000; tier named; the INIT built here and checked against the stage's SHA-256; P2-draw's lanes logged
    before each run; nvidia-smi before, after and every 10 s; host memory ESTIMATE checked against --host-mem-max-gib;
 the projection: X_proj = kmax x 15 s / P3's kmax call median (the latest out/p3.NNN); N1's flight is the hour (240
    one-step segments, 6 records) unless N x 3,600 s / X_proj passes 20 minutes, then 10 minutes (40, 1 record);
 the statistic: R = the timed region's steps x 15 s / its wall time on this harness's clock (from the release byte to
    TIMED_DONE), n_run's monotonic R beside it; X = N R; real time is R >= 1.0;
 validity, repeats, stop rules and N2 are DEBRIS-N's (tests/n_harness.py GPU_N1_CRIT and GPU_N2_CRIT): a void run repeats
    once 60 s later; a format's sweep stops after its first size with R below 1.0, or when the next size projects below
    0.8 by R x N / N'; N2: the 1.1 ladder from the largest size projected (1/R linear in N between N1's sizes) at >= 1.1,
    stepping to 96% for at most two steps, then the 1.0 run; N2's sizes are multiples of 2,048, and below 2,048
    multiples of 256 (DEBRIS-P's proposal);
 P2-nest against every valid run of the program and format; marks counted; P2-draw's replay is phase 2's (desktop).
 Written: out/p4-<P>.NNN/p4.json."""


def gpu_p4(a):
    p, log, plan = gp_open(a, "gpu_p4_%s" % a.program, GPU_P4_CRIT)
    p0 = p0_info(p)
    P_ = a.program
    G = GpuP(a, p, log, plan, P_)
    nrun_is_p0s(G, p0)
    if not G.test and (a.mem_max_mib is None or a.util_max is None):
        raise SystemExit("--mem-max-mib and --util-max (the idle thresholds) are required")
    od, sub = N.attempt_dir(p["out"], "p4-%s" % P_)
    log.w("this attempt's outputs: out/%s; P0's: %s; the device line: %s" % (sub, p0["_dir"], p0["device"]))
    pop = pop_of_p(p, plan, P_)
    fmts = a.formats.split(",") if a.formats else list(P4_FMTS[P_])
    rows, nests = [], []
    for fmt in fmts:
        G.use(fmt)
        med, xp, p3dir = p3_median(p, P_, fmt, G.kmax)
        if P_ == "S" and G.kmax > N1_FROM:
            d3 = N.latest_json(p["out"], "p3", "p3.json")
            r2 = [x for x in d3["rows"] if x["program"] == "S" and x["fmt"] == fmt and x["L"] == N1_FROM and
                  x.get("median_ms")]
            if r2 and N1_FROM / r2[-1]["median_ms"] > G.kmax / med:
                log.w("S %s: P3's 2,048-lane point carries more lanes a second (%.1f) than kmax's (%.1f): calls of 2,048 "
                      "lanes (the plan's section 4)" % (fmt, N1_FROM / r2[-1]["median_ms"] * 1e3, G.kmax / med * 1e3))
                G.set_chunk(N1_FROM)
                med, xp = r2[-1]["median_ms"], N1_FROM * H_STEP / (r2[-1]["median_ms"] / 1e3)
            else:
                G.set_chunk(G.kmax)
        mref = med if G.case == "N" else None
        cap = init_cap(P_, fmt)
        log.w("%s %s: P3's kmax call median %.2f ms (out/%s), X_proj %.1f object-s/s; INIT table to %d lanes" % (
            P_, fmt, med, p3dir, xp, cap))
        sizes = []
        n = int(a.test_from) if a.test_from else N1_FROM
        while n <= cap:
            sizes.append(n)
            n *= 2
        prev, first_rows = None, []
        for n in sizes:
            if prev is not None:
                proj = prev["R"] * prev["lanes"] / float(n)
                if proj < R_SKIP * G.rscale:
                    log.w("STOP %s %s: %d lanes not started: R %.4f at %d x %d / %d = %.4f, below %.2f" % (
                        P_, fmt, n, prev["R"], prev["lanes"], prev["lanes"], n, proj, R_SKIP * G.rscale))
                    break
            if not host_ok(G, fmt, n, log):
                break
            key, nseg, proj_s, proj_h = flight_key(xp, n)
            if G.test and a.test_flight == "ten":
                key, nseg = "f40", TEN
            log.w("%s %s %d lanes: the hour projects to %.1f s; the flight is %s (%d segments), projected %.1f s" % (
                P_, fmt, n, proj_h, key, nseg, proj_s))
            row = None
            for attempt in (1, 2):
                tag = "n1-%s-%s-N%d-a%d" % (P_, fmt, n, attempt)
                row = one_rate_run_p(G, pop, fmt, n, key, tag, od, p0, max(1800.0, 1.5 * proj_s + 600.0), mref)
                row.update({"attempt": attempt, "role": "N1"})
                rows.append(row)
                if row["valid"]:
                    break
                log.w("%s is void (%s)%s" % (tag, ", ".join(row["failed"]), "; it repeats once" if attempt == 1 else
                                             "; void twice: the size counts as not carried"))
            if row["valid"]:
                nests += nest_against_p(G, fmt, row, rows)
            else:
                log.w("STOP %s %s: %d lanes void twice; the sweep stops" % (P_, fmt, n))
                break
            prev = row
            if row["R"] < R_REAL * G.rscale:
                log.w("STOP %s %s: R %.4f at %d lanes, below %.2f; the sweep stops after this size" % (
                    P_, fmt, row["R"], n, R_REAL * G.rscale))
                break
        # N2
        pts = [(r["lanes"], r["R"] / G.rscale) for r in rows if r["fmt"] == fmt and r["valid"] and r["role"] == "N1"]
        if len(pts) < 2:
            log.w("%s %s: N1 has %d valid sizes; N2's projection needs two: no N2" % (P_, fmt, len(pts)))
            continue

        def largest(target):
            best = None
            hi = min(cap, max(x for x, _r in pts) * 4)
            for m in sorted(set(list(range(256, 2048, 256)) + list(range(2048, hi + 1, 2048)))):
                r_ = N.project(pts, m)
                if r_ is not None and r_ >= target:
                    best = m
            return best
        n = largest(R_FAST)
        if not n:
            log.w("%s %s: no N2 size projects to R >= 1.1 (N1's points %s)" % (P_, fmt, pts))
        steps = 0
        while n:
            if not host_ok(G, fmt, n, log):
                break
            log.w("%s %s ladder step %d: %d lanes, projected R %.4f" % (P_, fmt, steps, n, N.project(pts, n)))
            row = None
            for attempt in (1, 2):
                tag = "n2-%s-%s-N%d-a%d" % (P_, fmt, n, attempt)
                row = one_rate_run_p(G, pop, fmt, n, "f40", tag, od, p0, max(1800.0, 1.5 * n * 600.0 / xp + 600.0), mref)
                row.update({"attempt": attempt, "role": "1.1 ladder %d" % steps})
                rows.append(row)
                if row["valid"]:
                    break
            if row["valid"]:
                nests += nest_against_p(G, fmt, row, rows)
            if row["valid"] and row["R"] >= R_FAST * G.rscale:
                log.w("%s %s: %d lanes measured at R %.4f >= 1.1: the ladder stops" % (P_, fmt, n, row["R"] / G.rscale))
                break
            steps += 1
            if steps > LADDER_STEPS:
                log.w("%s %s: all three ladder sizes below 1.1 (or void)" % (P_, fmt))
                break
            m = int(LADDER_FRAC * n)
            n = m // size_step(m) * size_step(m)
        n10 = largest(R_REAL)
        if not n10:
            log.w("%s %s: no N2 size projects to R >= 1.0: no 1.0 run" % (P_, fmt))
        if n10 and host_ok(G, fmt, n10, log):
            log.w("%s %s the 1.0 run: %d lanes, projected R %.4f" % (P_, fmt, n10, N.project(pts, n10)))
            for attempt in (1, 2):
                tag = "n2-%s-%s-N%d-r10-a%d" % (P_, fmt, n10, attempt)
                row = one_rate_run_p(G, pop, fmt, n10, "f40", tag, od, p0, max(1800.0, 1.5 * n10 * 600.0 / xp + 600.0),
                                     mref)
                row.update({"attempt": attempt, "role": "1.0 run"})
                rows.append(row)
                if row["valid"]:
                    nests += nest_against_p(G, fmt, row, rows)
                    break
    jp = os.path.join(od, "p4.json")
    with open(jp, "x", encoding="ascii", newline="\n") as f_:
        json.dump({"rows": rows, "nests": nests, "desktop_test": G.test, "r_scale": G.rscale, "program": P_,
                   "formats": fmts, "case": G.case, "kmax": G.kmaxes[P_], "tier": G.tier}, f_, indent=1, sort_keys=True)
    log.w("per-run records: out/%s/p4.json SHA-256 %s" % (sub, i_lib.sha256_file(jp)))
    for r in rows:
        log.w("FIG P4 %s %s N=%d %s try %d: R %s (monotonic %s), X %s obj-s/s, %s" % (
            r["program"], r["fmt"], r["lanes"], r.get("role"), r.get("attempt", 1), "%.4f" % r["R"] if r["R"] else "-",
            "%.4f" % r["R_mono"] if r.get("R_mono") else "-", "%.1f" % r["X"] if r["X"] else "-",
            "valid" if r["valid"] else "void: " + ",".join(r["failed"])))
        if r.get("rc") == 6:        # 2026-12-09: the partial R on the wall clock, the monotonic beside
            log.w("FIG P4 %s %s N=%d STOPPED by the abort rule: R over the part it flew %s (PARTIAL, wall clock; "
                  "monotonic %s)" % (r["program"], r["fmt"], r["lanes"], r.get("partial_R"), r.get("partial_R_mono")))
    sys.exit(1 if log.close() else 0)


GPU_P5_CRIT = """gpu-p5: P5, Z's hour (a measurement; DEBRIS-P's plan "The design" section 8, DEBRIS-N's N3 for Z), fixed before the data:
 at each format named (default binary64 then binary256): the largest size measured at R >= 1.1 in a valid P4 run of Z
    at that format (the latest out/p4-Z.NNN/p4.json); if none is 2,048 lanes or more, the largest measured at R >= 1.0,
    labelled so;
 its length: the fewest whole 10-minute pieces (40 one-step segments) that fill 60 minutes of wall time at that R:
    P = ceil(6 R), at most 36 (in/runs/Z/<fmt>/n3-pNN: hour h's run from T_s + 3,600 h, 240 segments, the last the rest);
 the run: P4's settings and validity; the lock held across this command's runs; its projected end printed before it
    starts; nvidia-smi every 10 s (the card's temperature and clocks every 60 s are every sixth sample);
 reported: R over the run (wall clock; monotonic beside); R in each 10 minutes of wall time from the calls file, the
    windows cut on the wall clock from the release byte (each segment's end put on the wall clock through the
    harness's (monotonic, wall) pairs: at the release byte, at TIMED_DONE and beside each 10-s sample), each window's R
    on the wall clock with its monotonic seconds, monotonic R and factor beside (2026-12-09, the lead's ruling); its
    least and its trend, the monotonic ones beside; the reopens; a run stopped by the abort rule reports its R over the
    whole segments it flew, labelled partial, on the wall clock with the monotonic beside, and is not repeated here;
 P2-nest against every valid P4 run of Z at the format; marks counted; P2-draw's lanes logged before it starts."""


def gpu_p5(a):
    p, log, plan = gp_open(a, "gpu_p5", GPU_P5_CRIT)
    p0 = p0_info(p)
    p4 = N.latest_json(p["out"], "p4-Z", "p4.json")
    G = GpuP(a, p, log, plan, "Z")
    nrun_is_p0s(G, p0)
    if not G.test and (a.mem_max_mib is None or a.util_max is None):
        raise SystemExit("--mem-max-mib and --util-max (the idle thresholds) are required")
    od, sub = N.attempt_dir(p["out"], "p5")
    log.w("this attempt's outputs: out/%s; P0's %s, P4's %s" % (sub, p0["_dir"], p4["_dir"]))
    pop = pop_of_p(p, plan, "Z")
    span = 600.0
    if a.test_window_s:
        if not G.test:
            raise SystemExit("--test-window-s is a desktop test's")
        span = float(a.test_window_s)
    fmts = a.formats.split(",") if a.formats else ["fp64", "fp256"]
    jobs = []
    for fmt in fmts:
        n, r = N.capacity(p4["rows"], fmt, R_FAST, G.rscale)
        label = "1.1"
        if not n or n < 2048:
            n, r = N.capacity(p4["rows"], fmt, R_REAL, G.rscale)
            label = "1.0 (no 1.1 size of 2,048 lanes or more)"
        if not n:
            log.check(False, "Z %s: no size measured at R >= 1.0 in P4: no P5 run" % fmt)
            continue
        Rm = r["R"] / G.rscale
        P = int(math.ceil(6.0 * Rm - 1e-12))
        if a.test_n3_pieces:
            P = int(a.test_n3_pieces)
        if P > N3_PIECES_MAX or "n3-p%02d" % P not in plan["runs"]["Z"][fmt]:
            log.check(False, "Z %s: P5 needs %d pieces at R %.4f; the stage carries 1 to %d" % (fmt, P, Rm, N3_PIECES_MAX))
            continue
        proj = P * PIECE_S / r["R"]
        jobs.append((fmt, n, r, Rm, P, proj, label))
        log.w("Z %s: P5 at %d lanes (its %s size, from %s, R %.4f): %d pieces of 10 minutes, projected %.1f s" % (
            fmt, n, label, r["tag"], Rm, P, proj))
    t_end = time.time() + sum(j[5] + 180.0 for j in jobs)
    log.w("PROJECTED END of this command: %s local (ESTIMATE)" % time.strftime("%Y-%m-%d %H:%M:%S %z",
                                                                                time.localtime(t_end)))
    rows, nests = [], []
    G.lock_take("p5 (held across this command's runs)")
    held = G.held
    lt, ld = G.lock_take, G.lock_drop
    G.lock_take = lambda label: G.log.w("lock (%s): held by this command" % label)
    G.lock_drop = lambda label: None
    try:
        for fmt, n, r, Rm, P, proj, label in jobs:
            key = "n3-p%02d" % P
            tag = "p5-Z-%s-N%d-p%02d" % (fmt, n, P)
            G.use(fmt)
            med, _xp, _d = p3_median(p, "Z", fmt, G.kmax)
            row = one_rate_run_p(G, pop, fmt, n, key, tag, od, p0, 1.5 * proj + 900.0, med if G.case == "N" else None)
            row.update({"pieces": P, "R_basis": {"tag": r["tag"], "R": Rm}, "size_label": label})
            if row.get("pre") and os.path.isfile(row["pre"] + ".calls.tsv") and row.get("wall_go"):
                tm = wall_windows_p(N.calls_rows(row["pre"] + ".calls.tsv"), row["wall_pts"], row["wall_go"], span)
                row["ten_minute"], row["window_s"] = tm, span
                whole = [w for w in tm if w["seconds"] >= span - 1.0 and w["R"]]
                if whole:
                    row["ten_minute_least"] = min(w["R"] for w in whole)
                    row["ten_minute_trend"] = whole[-1]["R"] / whole[0]["R"]
                    row["ten_minute_least_mono"] = min(w["R_mono"] for w in whole)
                    row["ten_minute_trend_mono"] = whole[-1]["R_mono"] / whole[0]["R_mono"]
                log.w("P5 %s: R in each %.0f s of wall time (cut on the harness's wall clock from the release byte) %s; "
                      "beside it, each window's monotonic R %s, monotonic seconds %s and factor (wall over monotonic) %s; "
                      "segments %s (sum %d); least %s (monotonic %s); trend %s (monotonic %s)" % (
                          tag, span, ["%.4f" % w["R"] for w in tm if w["R"]],
                          ["%.4f" % w["R_mono"] for w in tm if w["R_mono"]], ["%.1f" % w["mono_s"] for w in tm],
                          ["%.4f" % w["factor"] for w in tm if w["factor"]], [w["segments"] for w in tm],
                          sum(w["segments"] for w in tm), row.get("ten_minute_least"), row.get("ten_minute_least_mono"),
                          row.get("ten_minute_trend"), row.get("ten_minute_trend_mono")))
            if row.get("rc") == 6:
                log.w("P5 %s STOPPED by the abort rule: R over the part it flew %s (PARTIAL, wall clock; monotonic %s)" % (
                    tag, row.get("partial_R"), row.get("partial_R_mono")))
            rows.append(row)
            if row["valid"]:
                nests += nest_against_p(G, fmt, row, [x for x in p4["rows"] if x["valid"]] + rows)
    finally:
        G.lock_take, G.lock_drop = lt, ld
        G.held = held
        G.lock_drop("p5")
    jp = os.path.join(od, "p5.json")
    with open(jp, "x", encoding="ascii", newline="\n") as f_:
        json.dump({"rows": rows, "nests": nests, "desktop_test": G.test, "r_scale": G.rscale}, f_, indent=1, sort_keys=True)
    log.w("per-run records: out/%s/p5.json SHA-256 %s" % (sub, i_lib.sha256_file(jp)))
    sys.exit(1 if log.close() else 0)


# ------------------------------------------------------------------ the desktop: programs, drivers and the stage

D_MODULES = MODULES + [os.path.join(HERE, m) for m in ("o_harness.py", "o_vals.py", "p_o.py", "p_p0.py")]
SEED_SHA = "534b8e45207aac55a080608375a2e69c5aa5233998be451a2a21e997fc88b862"   # DEBRIS-M's seed1.txt (stage_base.002)


def d_cfg(a):
    """DEBRIS-P's p_o.py cfg (its cfg_load), with DEBRIS-O's images as copied into the scratch (--oimg)."""
    import p_o
    cfg = p_o.cfg_load(a.cfg)
    if not a.oimg:
        raise SystemExit("--oimg (DEBRIS-O's images, copied into the scratch) is required")
    cfg["oimg"] = os.path.abspath(a.oimg)
    return cfg


def d_program(cfg, P, fmt):
    """Program P at fmt as DEBRIS-O's o_harness.Program: S and F DEBRIS-O's (studies/debris-o/programs.json, its images as
    copied into the scratch), Z DEBRIS-P's (studies/debris-p/programs.json, p_o.py's, its images in the scratch). The
    source and the image are held to programs.json's SHA-256; nothing is compiled or generated here."""
    import o_harness as O
    pj = os.path.join(cfg["repo"], "studies", "debris-p" if P == "Z" else "debris-o", "programs.json")
    pr = json.load(open(pj, "rb"))["programs"][P]
    img = cfg["img"] if P == "Z" else cfg["oimg"]
    src = os.path.join(cfg["repo"], pr["source"])
    if i_lib.sha256_file(src) != pr["source_sha256"]:
        raise SystemExit("program %s: its source is not programs.json's" % P)
    stem = pr["images"][fmt]
    if i_lib.sha256_file(os.path.join(img, stem + ".cftp")) != pr["cftp_sha256"][fmt]:
        raise SystemExit("program %s %s: the image is not programs.json's" % (P, fmt))
    info = json.load(open(src + ".json", "rb"))
    man = json.load(open(os.path.join(img, stem + ".manifest.json"), "rb"))
    c2 = dict(cfg)
    c2["img"] = img
    prog = O.Program(c2, src, info, man, fmt, stem)
    prog.name = P
    if prog.nscr != NSCR[P] or prog.nstate != NST or prog.depth != DEPTH[P]:
        raise SystemExit("program %s %s: n_scratch %d, n_state %d, depth %d; DEBRIS-P's plan's %d, %d, %d" % (
            P, fmt, prog.nscr, prog.nstate, prog.depth, NSCR[P], NST, DEPTH[P]))
    return prog, img, stem


def d_drv(cfg, prefix, image, runs, init, n, depth, seg_steps, extra=(), timeout=14400):
    """n_run (DEBRIS-N's, unchanged, built here) in mode run on the desktop's software executor (no artifact)."""
    argv = [N.exe(os.path.join(cfg["bin"], "n_run")), "run", "--image", image, "--runs", runs, "--init", init, "--lanes",
            str(n), "--depth", str(depth), "--seg-steps", str(seg_steps), "--out", prefix] + list(extra)
    P = N.Proc(argv, prefix + ".stdout.txt")
    P.finish(timeout)
    P.pre = prefix
    return P


def last_record(b, n, esz):
    """The last record of a .seg.bin of n lanes: (run, seg, the states' bytes, the lane flags' bytes)."""
    r, s, so, lo = N.seg_records(b, n, esz)[-1]
    return r, s, b[so:so + n * NST * esz], b[lo:lo + n]


def one_run_file(prog, spec_run, path):
    """One run of six 40-step segments (DEBRIS-O's hour) in o_vals.write_runs's format: the spec's t, bank and shared lane
    params (every lane param but bc and cram), as o_harness.run_driver writes them."""
    import o_vals as V
    names = [nm for nm in prog.lane_names if nm in spec_run["shared"]]
    V.write_runs(path, prog.esz, prog.nconst, prog.nscr, prog.nstate, [prog.scr_slot[nm] for nm in names],
                 [(6, prog.scr_slot["t"], spec_run["t_enc"], spec_run["bank"], [spec_run["shared"][nm] for nm in names])])
    return N.read(path)


def init_table(pop, fmt, cap):
    """The SHA-256 of the INIT of n lanes for every n of the grid to cap, in one pass (the INIT of n lanes is the first n
    rows of any larger one)."""
    h = hashlib.sha256()
    out = {}
    L = 0
    while L < cap:
        k = SMALL_GRID if L < SMALL_MAX else BIG_GRID
        h.update(pop.rows(fmt, range(L, L + k)))
        L += k
        out[str(L)] = h.copy().hexdigest()
    return out


STAGE_CRIT = """stage: the card's run folder <root>/in for DEBRIS-P's card runs (written once: refused if it exists), every file
listed in in/EXPECTED.sha256, fixed before the data:
 tests/ p_harness.py, n_harness.py, i_lib.py, n_run.c, build_p.sh, p_gpu.sh (no CR byte in any); the pin's archive is
    the lead's (lead.md), given to gpu-p0, not staged;
 img/<P>/ each program's s = 1 image at each format, written by tests/p_p0.py write_s1 from its 40-step parent (S and F
    DEBRIS-O's, Z DEBRIS-P's; each held to programs.json's SHA-256), with its record (.s1.json: the parent's SHA-256,
    the step loop's instruction and offset, 40 -> 1, the image's SHA-256, exactly one byte differing, the parent's bank
    untouched), the parent image and the parent's manifest beside them;
 base/<P>/ each program's base at each format: the seed's 2,687 objects (DEBRIS-M's seed1.txt, its SHA-256 534b8e45...,
    every T_s 3,718,800 s), laid out by o_harness.lanes_init at T_s (t, x .. vz, then bc and cram each object's own and
    every shared lane param 0); asserted: at binary64 and binary256 every lane's 7 state words equal DEBRIS-M's base's
    (gpu-base/wk1, DEBRIS-N's BASE_SHA), byte for byte; binary128 is the seed's binary64 values encoded exactly (M flew
    no binary128: DEBRIS-P's choice, stated);
 copies/ DEBRIS-N's copies file (copies.json's SHA-256);
 runs/<P>/<fmt>/ from DEBRIS-O's program_runs_spec for each hour h from T_s + 3,600 h (t, bank, shared values; the
    frame fitted over the hour): p3 (5 one-step segments), f40 (40), f240 (240), par1 (one 40-step segment, the parent's,
    for the desktop) from hour 0; for Z at binary64 and binary256 n3-p06 .. n3-p36 (P5's: hour h's run, 240 segments, the
    last the rest; hours 0 to 5); asserted: t at hour h is T_s + 3,600 h encoded, every run's bank and shared values are
    the spec's byte for byte, nseg as named;
 p2day/<P>/<fmt>/ (S and F from DEBRIS-O's box stage r2's o4/ and box records; Z from DEBRIS-P's box stage when given):
    I3's 64 objects, O4's 8 batches' INITs in order (lane 8b + j is batch b's lane j), O4's runs file's run 0 byte for
    byte with nseg 240 (its nseg in O4: 6), and where the box's records are given, ref.seg.bin: the first hour's six
    records (run 0, segments 1 .. 6) of the 8 batches merged into 64-lane records labelled (0, 40 k); O4's image at each
    format is the s = 1 image's parent (SHA-256); hour 0's marks in the box's records counted;
 plan.json: the constants, the programs (depth, n_scratch, the s = 1 images and parents), the runs (SHA-256 and nseg),
    p2day, and the INIT table: the SHA-256 of the INIT of every multiple of 8 lanes to 16,384 and every multiple of 256
    beyond, to 4 GiB of INIT or 262,144 lanes at P4's formats (16,384 at the others), from this harness's PopP; asserted:
    the INIT of 2,687 lanes is the base byte for byte."""


def box_ref(src_out, P, f, e, bats):
    """The box's O4 records of the first hour (run 0, segments 1 .. 6) of the 8 batches, merged into 64-lane records
    labelled (0, 40 k) (lane 8b + j is batch b's lane j), and the count of the box's marks in run 0."""
    w = NST * e
    recs, nmarks = [], 0
    segs = [N.read(os.path.join(src_out, "prog-%s-%s-b%d.seg.bin" % (P, f, bt["n"]))) for bt in bats]
    for bt in bats:
        mp = os.path.join(src_out, "prog-%s-%s-b%d.marks.bin" % (P, f, bt["n"]))
        if os.path.isfile(mp) and os.path.getsize(mp):
            nmarks += sum(1 for m in N.marks_list(N.read(mp), NSCR[P], e) if m[0] == 0)
    for k in range(6):
        st, lf = b"", b""
        for sg in segs:
            r_, s_, so, lo = N.seg_records(sg, 8, e)[k]
            if (r_, s_) != (0, k + 1):
                raise SystemExit("p2day %s %s: a box record is not run 0's segment %d" % (P, f, k + 1))
            st += sg[so:so + 8 * w]
            lf += sg[lo:lo + 8]
        recs.append(struct.pack("<2I", 0, TEN * (k + 1)) + st + lf)
    return b"".join(recs), nmarks


def stage_p2day(log, ind, P, f, e, rec, src_in, src_p, src_out):
    """P2-day's inputs (and its reference, where the box's records are given) for P at f, from an O4 stage."""
    pr = src_p["programs"][P]
    oimg = os.path.join(os.path.dirname(src_in), "img", pr["image"][f])
    same_img = i_lib.sha256_file(oimg) == rec["parent_sha256"]
    rb = N.read(os.path.join(src_in, pr["runs"][f]))
    q = N.runs_parse(rb)
    rj = N.runs_join([runs_one(rb, 0)], [HOUR])
    bats = src_p["batches"]
    ib = b"".join(N.read(os.path.join(src_in, bt["init"][P][f])) for bt in bats)
    okd = (same_img and q["nseg"][0] == 6 and len(bats) == 8 and len(ib) == 64 * NSCR[P] * e and
           rj[len(rj) - q["rec"] + 8:] == rb[q["off0"] + 8:q["off0"] + q["rec"]])
    d = {"init": {"path": "p2day/%s/%s/init.bin" % (P, f), "sha256": N.sha(ib)},
         "runs": {"path": "p2day/%s/%s/runs.bin" % (P, f), "sha256": N.sha(rj)},
         "objects": [i for bt in bats for i in bt["idx"]], "o4_image": pr["image"][f], "o4_runs_sha256": N.sha(rb),
         "t0": rb[q["off0"] + 8:q["off0"] + 8 + e].hex()}
    N.write_new(os.path.join(ind, d["init"]["path"]), ib)
    N.write_new(os.path.join(ind, d["runs"]["path"]), rj)
    msg = ""
    if src_out:
        ref, nmarks = box_ref(src_out, P, f, e, bats)
        d["ref"] = {"path": "p2day/%s/%s/ref.seg.bin" % (P, f), "sha256": N.sha(ref),
                    "source": "the box's O4 records (software executor), hour 0, 8 batches merged",
                    "box_marks_hour0": nmarks}
        N.write_new(os.path.join(ind, d["ref"]["path"]), ref)
        msg = "; ref %s (%d marks in hour 0 on the box)" % (N.sha(ref)[:16], nmarks)
    log.check(okd, "p2day %s %s: O4's image is the parent: %s; O4's run 0 (nseg %d) as one run of 240, its record byte for "
              "byte; 64 lanes from 8 batches; init %s, runs %s%s" % (P, f, same_img, q["nseg"][0], d["init"]["sha256"][:16],
                                                                    d["runs"]["sha256"][:16], msg))
    return d


def mode_stage(cfg, a):
    from fractions import Fraction
    import o_harness as O
    import o_vals as V
    import p_p0
    root = os.path.abspath(a.root)
    ind = os.path.join(root, "in")
    if os.path.exists(ind):
        raise SystemExit("<root>/in exists: stage writes a new folder only")
    progs = a.programs.split(",") if a.programs else list(PROGS)
    log = i_lib.Log(cfg["logs"], "stage" if not a.test_stage else "stage_test", SCRIPT, [STAGE_CRIT],
                    keep_dir=cfg["kept"], modules=D_MODULES)
    log.w("programs %s; root <root> (%s)%s" % (progs, "the ledger's" if not a.test_stage else "a desktop test's",
                                                "; INIT tables to %s lanes (a test)" % a.test_stage if a.test_stage else ""))
    work = os.path.join(cfg["work"], "stage-%s-%s" % (os.path.basename(root), time.strftime("%Y%m%d-%H%M%S")))
    os.makedirs(work)
    for n in STAGE_TESTS:
        b = N.read(os.path.join(HERE, n))
        if b"\r" in b:
            raise SystemExit("tests/%s holds a CR byte" % n)
        N.write_new(os.path.join(ind, "tests", n), b)
    log.check(True, "tests: %s (no CR byte in any)" % ", ".join(
        "%s %s" % (n, i_lib.sha256_file(os.path.join(ind, "tests", n))[:16]) for n in STAGE_TESTS))
    seed = os.path.abspath(a.mseed)
    sh = i_lib.sha256_file(seed)
    rows = V.read_seed(seed)
    log.check(sh == SEED_SHA and len(rows) == NOBJ and all(r[1] == T_S for r in rows), "seed: DEBRIS-M's seed1.txt %s, %d "
              "objects, every T_s %s" % (sh, len(rows), sorted(set(r[1] for r in rows))))
    mbase = {}
    for f in ("fp64", "fp256"):
        b = N.read(os.path.join(a.mbase, "base-%s.init.bin" % f))
        log.check(N.sha(b) == N.BASE_SHA[f] and len(b) == NOBJ * 210 * ESZ[f], "DEBRIS-M's base %s: %s (DEBRIS-N's "
                  "BASE_SHA), %d bytes" % (f, N.sha(b), len(b)))
        mbase[f] = b
    cmeta = json.load(open(os.path.join(a.copies, "copies.json"), "rb"))
    cb = N.read(os.path.join(a.copies, "copies-f64.bin"))
    log.check(N.sha(cb) == cmeta["copies_sha256"] and len(cb) == (NCOPY - 1) * NOBJ * 48, "copies: %s, %d bytes "
              "(copies.json's)" % (N.sha(cb), len(cb)))
    N.write_new(os.path.join(ind, "copies", "copies-f64.bin"), cb)
    plan = {"round": "DEBRIS-P", "run": os.path.basename(root), "T_s": T_S, "s": S1, "depth": DEPTH, "nscr": NSCR,
            "keep_every": KEEP, "warmup_lanes": WARMUP, "abort_ms": ABORT_MS, "reopen_slow": REOPEN_SLOW,
            "median_factor": MEDIAN_FACTOR, "draw_seed": DRAW_SEED, "hold_placeholder": HOLD_PLACEHOLDER,
            "programs": {}, "base": {}, "runs": {}, "p2day": {}, "init_sha256": {},
            "copies": {"path": "copies/copies-f64.bin", "sha256": cmeta["copies_sha256"],
                       "n_copies_sha256": cmeta.get("script_sha256")},
            "seed": {"sha256": sh, "objects": NOBJ}, "test_stage": a.test_stage or None}
    srcs = {}
    if a.o4in:
        srcs["SF"] = (os.path.abspath(a.o4in), json.load(open(os.path.join(a.o4in, "plan.json"), "rb")), a.o4out)
    if a.zo4in:
        srcs["Z"] = (os.path.abspath(a.zo4in), json.load(open(os.path.join(a.zo4in, "plan.json"), "rb")), a.zo4out)
    for P in progs:
        plan["programs"][P] = {"depth": DEPTH[P], "nscr": NSCR[P], "s1": {}}
        plan["base"][P], plan["runs"][P], plan["p2day"][P], plan["init_sha256"][P] = {}, {}, {}, {}
        fmts = [f for f in FMTS if not a.formats or f in a.formats.split(",")]
        for f in fmts:
            prog, img, stem = d_program(cfg, P, f)
            e = ESZ[f]
            # the s = 1 image, its record, its parent and the parent's manifest
            od = os.path.join(ind, "img", P)
            os.makedirs(od, exist_ok=True)
            rec = p_p0.write_s1(img, stem, od, "s1p-" + stem)
            for ext in (".cftp", ".manifest.json"):
                N.write_new(os.path.join(od, stem + ext), N.read(os.path.join(img, stem + ext)))
            pb, sb = N.read(os.path.join(od, stem + ".cftp")), N.read(os.path.join(od, rec["s1"]))
            ok = (rec["bytes_differing"] == 1 and N.sha(pb) == rec["parent_sha256"] and N.sha(sb) == rec["s1_sha256"] and
                  N.image_parse(sb)["repeats"][0][1] == 1 and N.image_parse(pb)["repeats"][0][1] == 40)
            log.check(ok, "img %s %s: s = 1 image %s from its parent %s (%s): step loop instruction %d, offset %d, 40 -> 1, "
                      "%d byte differing" % (P, f, rec["s1_sha256"], stem, rec["parent_sha256"], rec["instruction"],
                                            rec["offset"], rec["bytes_differing"]))
            plan["programs"][P]["s1"][f] = {"path": "img/%s/%s" % (P, rec["s1"]), "sha256": rec["s1_sha256"],
                                            "parent": "img/%s/%s.cftp" % (P, stem), "parent_sha256": rec["parent_sha256"],
                                            "record": "img/%s/s1p-%s.s1.json" % (P, stem), "stem": stem}
            # the base
            lanes = O.lanes_init(prog, rows, Fraction(T_S))
            bb = b"".join(x.to_bytes(e, "little") for ln in lanes for x in ln)
            if len(bb) != NOBJ * NSCR[P] * e:
                raise SystemExit("base %s %s: %d bytes" % (P, f, len(bb)))
            if f in mbase:
                lb, mb = NSCR[P] * e, 210 * e
                bad = [i for i in range(NOBJ) if bb[i * lb:i * lb + NST * e] != mbase[f][i * mb:i * mb + NST * e]]
                log.check(not bad, "base %s %s: every lane's 7 state words equal DEBRIS-M's base's (%d differ%s)" % (
                    P, f, len(bad), (": " + str(bad[:5])) if bad else ""))
            else:
                log.w("base %s %s: the seed's binary64 values encoded exactly (DEBRIS-M flew no binary128)" % (P, f))
            rel = "base/%s/base-%s.init.bin" % (P, f)
            N.write_new(os.path.join(ind, rel), bb)
            plan["base"][P][f] = {"path": rel, "sha256": N.sha(bb)}
            # the runs
            hours = range(6) if (P == "Z" and f in ("fp64", "fp256") and not a.test_stage) else range(1)
            spec = O.program_runs_spec(prog, [Fraction(T_S + 3600 * h) for h in hours], 6, log=log)
            parts = []
            for h, sr in enumerate(spec):
                b1 = one_run_file(prog, sr, os.path.join(work, "%s-%s-h%d.runs.bin" % (P, f, h)))
                q = N.runs_parse(b1)
                t = b1[q["off0"] + 8:q["off0"] + 8 + e]
                if t != sr["t_enc"].to_bytes(e, "little") or sr["T0"] != T_S + 3600 * h or q["nseg"] != [6]:
                    raise SystemExit("runs %s %s hour %d: t or nseg is not the hour's" % (P, f, h))
                parts.append(b1)
            R = {"p3": ([parts[0]], [P3_CALLS]), "f40": ([parts[0]], [TEN]), "f240": ([parts[0]], [HOUR]),
                 "par1": ([parts[0]], [1])}
            if len(parts) == 6:
                for k in range(6, N3_PIECES_MAX + 1):
                    segs = TEN * k
                    nsegs = [HOUR] * (segs // HOUR) + ([segs % HOUR] if segs % HOUR else [])
                    R["n3-p%02d" % k] = (parts[:len(nsegs)], nsegs)
            plan["runs"][P][f] = {}
            for key, (ps, nsegs) in sorted(R.items()):
                b = N.runs_join(ps, nsegs)
                q = N.runs_parse(b)
                same = all(b[q["off0"] + r * q["rec"] + 8:q["off0"] + (r + 1) * q["rec"]] ==
                           ps[r][q["off0"] + 8:q["off0"] + q["rec"]] for r in range(q["nruns"]))
                if not same or q["nseg"] != nsegs:
                    raise SystemExit("runs %s %s %s: a run is not its hour's" % (P, f, key))
                rel_r = "runs/%s/%s/%s.runs.bin" % (P, f, key)
                N.write_new(os.path.join(ind, rel_r), b)
                plan["runs"][P][f][key] = {"path": rel_r, "sha256": N.sha(b), "nseg": nsegs}
            log.check(True, "runs %s %s: %s written from hours %s; f240 %s" % (
                P, f, ", ".join(sorted(plan["runs"][P][f])), list(hours), plan["runs"][P][f]["f240"]["sha256"][:16]))
            # P2-day
            src = srcs.get("Z" if P == "Z" else "SF")
            if src and P in src[1]["programs"]:
                plan["p2day"][P][f] = stage_p2day(log, ind, P, f, e, rec, src[0], src[1], src[2])
            else:
                log.w("p2day %s %s: no O4 stage given; staged in a later stage" % (P, f))
            # the INIT table
            pop = PopP(P, {f: os.path.join(ind, rel)}, os.path.join(ind, "copies", "copies-f64.bin"))
            cap = int(a.test_stage) if a.test_stage else init_cap(P, f)
            t0_ = time.time()
            tab = init_table(pop, f, cap)
            okb = hashlib.sha256(pop.rows(f, range(NOBJ))).hexdigest() == N.sha(bb)
            log.check(okb and len(tab) == len(grid_sizes(cap)), "INIT %s %s: %d sizes to %d lanes (%.2f GiB) in %.1f s; the "
                      "INIT of 2,687 lanes is the base: %s" % (P, f, len(tab), cap, cap * NSCR[P] * e / 2.0 ** 30,
                                                                time.time() - t0_, okb))
            plan["init_sha256"][P][f] = tab
    with open(os.path.join(ind, "plan.json"), "x", encoding="ascii", newline="\n") as f_:
        json.dump(plan, f_, indent=1, sort_keys=True)
    lines = []
    for dp, _dn, fns in os.walk(ind):
        for fn in fns:
            pth = os.path.join(dp, fn)
            lines.append((os.path.relpath(pth, ind).replace("\\", "/"), i_lib.sha256_file(pth)))
    lines.sort()
    data = "".join("%s  %s\n" % (h, rel) for rel, h in lines).encode("ascii")
    N.write_new(os.path.join(ind, "EXPECTED.sha256"), data)
    tot = sum(os.path.getsize(os.path.join(dp, fn)) for dp, _dn, fns in os.walk(ind) for fn in fns)
    log.w("staged %d files and EXPECTED.sha256 (%s), %d bytes, in <root>/in; plan.json %s" % (
        len(lines), N.sha(data), tot, i_lib.sha256_file(os.path.join(ind, "plan.json"))))
    sys.exit(1 if log.close() else 0)


# ------------------------------------------------------------------ the desktop: P2's desktop half and the controls

def d_open(cfg, a, name, crit):
    root = os.path.abspath(a.root)
    ind = os.path.join(root, "in")
    log = i_lib.Log(cfg["logs"], name, SCRIPT, [crit], keep_dir=cfg["kept"], modules=D_MODULES)
    n, bad, unl = N.expected_check(ind)
    if not log.check(n > 0 and not bad and not unl, "B0 the %d staged files carry the SHA-256 of in/EXPECTED.sha256 (%d "
                     "differ or are missing; %d unlisted)" % (n, len(bad), len(unl))):
        sys.exit(log.close() or 1)
    plan = json.load(open(os.path.join(ind, "plan.json"), "rb"))
    od = os.path.join(cfg["work"], "%s-%s" % (name, time.strftime("%Y%m%d-%H%M%S")))
    os.makedirs(od)
    log.w("outputs in the scratch's work/%s" % os.path.basename(od))
    return ind, plan, log, od


def d_init(log, ind, plan, P, fmt, lanes, path, plant=None):
    """The INIT of the given lanes in that order (PopP's rows); held to the stage's table when they are 0 .. n - 1."""
    pop = PopP(P, {fmt: os.path.join(ind, plan["base"][P][fmt]["path"])}, os.path.join(ind, plan["copies"]["path"]))
    lanes = list(lanes)
    b = pop.rows(fmt, lanes, plant)
    if lanes == list(range(len(lanes))) and not plant:
        want = plan["init_sha256"][P][fmt].get(str(len(lanes)))
        if want is None:
            log.w("INIT %s %s %d lanes: %s (not a size of the stage's table, whose sizes are multiples of 8)" % (
                P, fmt, len(lanes), N.sha(b)))
        else:
            log.check(want == N.sha(b), "INIT %s %s %d lanes: %s, the stage's %s" % (P, fmt, len(lanes), N.sha(b), want))
    with open(path, "xb") as f:
        f.write(b)
    return path


P2DESK_CRIT = """p2desk: P2's desktop half for one program (Z: the lead's ruling of 2026-12-08, item 3, and the brief's "stage, nest
and draw replay on 4,096 lanes of Z binary64 for 40 steps") on the desktop's software executor (n_run with no
artifact), from the staged files (in/EXPECTED.sha256 checked first), fixed before the data:
 S1 at each format and size given (default binary64 on 4,096 lanes, binary128 and binary256 on 8): the s = 1 image, 40
    one-step segments from T_s (runs f40, --seg-steps 1, --keep-every 40; at the first format with --chunk C, so that
    the run is split into calls of C lanes as the card's are), against the 40-step parent, one segment (runs par1,
    --seg-steps 40): every lane's 7 state words and its lane flags at step 40 equal byte for byte; marks counted on
    both sides (a marked lane is judged by the interpreter's replay, never assumed);
 NEST at the first format: a run of 64 lanes of the s = 1 image, no --chunk, against the first 64 lanes of the S1 run at
    step 40 (DEBRIS-N's nest_compare): no difference;
 DRAW at the first format: P2-draw's lanes of the S1 run (0, C - 1, C and N - 1, and 16 drawn by
    random.Random(20261210)), run alone in that order with no --chunk, against the S1 run's lanes at step 40 (DEBRIS-N's
    draw_compare): no difference;
 every INIT of lanes 0 .. n - 1 has the stage's SHA-256.
 Z's cross-compile equality stays INFERRED (the lead's ruling); P2-day on the card is the end-to-end check."""


def mode_p2desk(cfg, a):
    ind, plan, log, od = d_open(cfg, a, "p2desk_%s" % a.program, P2DESK_CRIT)
    P = a.program
    C = int(a.chunk)
    jobs = [(x.split(":")[0], int(x.split(":")[1])) for x in a.sizes.split(",")]
    for k, (f, n) in enumerate(jobs):
        e = ESZ[f]
        pr = plan["programs"][P]["s1"][f]
        s1 = os.path.join(ind, pr["path"])
        par = os.path.join(ind, pr["parent"])
        ok_img = N.sha(N.read(s1)) == pr["sha256"] and N.sha(N.read(par)) == pr["parent_sha256"]
        log.w("S1 %s %s %d lanes: s = 1 image %s, parent %s (held: %s)" % (P, f, n, pr["sha256"], pr["parent_sha256"],
                                                                           ok_img))
        ip = d_init(log, ind, plan, P, f, range(n), os.path.join(od, "init-%s-%s-%d.bin" % (P, f, n)))
        f40 = os.path.join(ind, plan["runs"][P][f]["f40"]["path"])
        par1 = os.path.join(ind, plan["runs"][P][f]["par1"]["path"])
        ext = ["--keep-every", str(KEEP)] + (["--chunk", str(C)] if k == 0 and C < n else [])
        t0 = time.time()
        Ps = d_drv(cfg, os.path.join(od, "s1-%s-%s-%d" % (P, f, n)), s1, f40, ip, n, DEPTH[P], 1, ext)
        t1 = time.time()
        Pp = d_drv(cfg, os.path.join(od, "par-%s-%s-%d" % (P, f, n)), par, par1, ip, n, DEPTH[P], 40, ["--keep-every", "1"])
        t2 = time.time()
        a_ = last_record(N.read(Ps.pre + ".seg.bin"), n, e) if Ps.rc == 0 else None
        b_ = last_record(N.read(Pp.pre + ".seg.bin"), n, e) if Pp.rc == 0 else None
        ms = N.marks_list(N.read(Ps.pre + ".marks.bin"), NSCR[P], e) if os.path.isfile(Ps.pre + ".marks.bin") else []
        mp = N.marks_list(N.read(Pp.pre + ".marks.bin"), NSCR[P], e) if os.path.isfile(Pp.pre + ".marks.bin") else []
        same = bool(a_ and b_ and a_[:2] == (0, TEN) and b_[:2] == (0, 1) and a_[2:] == b_[2:])
        nd = 0
        if a_ and b_ and not same:
            w = NST * e
            nd = sum(1 for L in range(n) if a_[2][L * w:(L + 1) * w] != b_[2][L * w:(L + 1) * w] or a_[3][L] != b_[3][L])
        log.check(ok_img and same, "S1 %s %s %d lanes%s: the s = 1 image's step 40 (record %s) against the parent's one "
                  "40-step segment (record %s): states and lane flags equal byte for byte: %s (%d lanes differ); exits %s "
                  "and %s; marks %d and %d; wall %.0f s and %.0f s" % (
                      P, f, n, (" in calls of %d lanes" % C) if "--chunk" in ext else "", a_[:2] if a_ else None,
                      b_[:2] if b_ else None, same, nd, Ps.rc, Pp.rc, len(ms), len(mp), t1 - t0, t2 - t1))
        if k:
            continue
        seg = N.read(Ps.pre + ".seg.bin")
        if n > 64:
            ip64 = d_init(log, ind, plan, P, f, range(64), os.path.join(od, "init-%s-%s-64.bin" % (P, f)))
            Pn = d_drv(cfg, os.path.join(od, "nest-%s-%s-64" % (P, f)), s1, f40, ip64, 64, DEPTH[P], 1,
                       ["--keep-every", str(KEEP)])
            d, common = N.nest_compare(N.read(Pn.pre + ".seg.bin"), 64, [TEN], seg, n, [TEN], e)
            log.check(Pn.rc == 0 and not d and common == [TEN], "NEST %s %s: 64 lanes alone against the first 64 of %d at "
                      "steps %s: %d differences%s" % (P, f, n, common, len(d), (": " + str(d[:6])) if d else ""))
        lanes, drawn = draw_lanes_p(n, C)
        log.w("DRAW %s %s: lanes %s (drawn %s)" % (P, f, lanes, drawn))
        ipd = d_init(log, ind, plan, P, f, lanes, os.path.join(od, "init-%s-%s-draw.bin" % (P, f)))
        Pd = d_drv(cfg, os.path.join(od, "draw-%s-%s" % (P, f)), s1, f40, ipd, len(lanes), DEPTH[P], 1,
                   ["--keep-every", str(KEEP)])
        d, common, _k = N.draw_compare(seg, n, [TEN], lanes, N.read(Pd.pre + ".seg.bin"), [TEN], e)
        log.check(Pd.rc == 0 and not d and common == [TEN], "DRAW %s %s: %d lanes run alone against the %d-lane run at "
                  "steps %s: %d differences%s" % (P, f, len(lanes), n, common, len(d), (": " + str(d[:6])) if d else ""))
    sys.exit(1 if log.close() else 0)


CONTROLS_CRIT = """controls: DEBRIS-N's C-N1 (by C-N1b's lane rule), C-N2 and C-N6 for one program (Z) at binary256 on the desktop's
software executor, from the staged files, each of which must fail (the comparison reports exactly the planted
difference and nothing without it), fixed before the data:
 C-N1: the probe: the first copy lane from 2,687 up (at most --probe-max) whose x one unit in the last place up survives
    every one of the hour's 6 boundaries (one-lane runs, planted and not, runs f240, the s = 1 image, --keep-every 40: at
    each record some state word differs); then P2-draw's lanes of an N-lane run (--draw-n, default 4,096, above the
    probe lane, as DEBRIS-N's 8,192 was) with chunk C
    (--chunk, default 584, Z's binary256 kmax at G3G's pin, libcft's in P0.001; 1,008 before 2026-12-09) and the probe lane, run unplanted as the card's side (set at their lane
    numbers in an N-lane record), and run planted as the replay: draw_compare must report exactly the probe lane, its
    state, at all 6 boundaries, and no other lane;
 C-N2: lanes C - 1 and C swapped in a copy of the first record (step 40) of that card side: draw_compare reports
    exactly both lanes at that boundary, and nothing without the swap;
 C-N6: one state byte flipped (lane 5's x, step 20) in a copy of a 16-lane run's records (runs f40, --keep-every 1):
    nest_compare of an 8-lane run against it reports exactly (step 20, lane 5), and nothing without the flip.
 C-P1 (Z's P2-day records against F's) needs the card's records: gpu-p2day runs it where both are present."""


def mode_controls(cfg, a):
    ind, plan, log, od = d_open(cfg, a, "controls_%s" % a.program, CONTROLS_CRIT)
    P, f = a.program, a.formats or "fp256"
    e = ESZ[f]
    w = NST * e
    C = int(a.chunk)
    s1 = os.path.join(ind, plan["programs"][P]["s1"][f]["path"])
    f240 = os.path.join(ind, plan["runs"][P][f]["f240"]["path"])
    f40 = os.path.join(ind, plan["runs"][P][f]["f40"]["path"])
    nsegs = plan["runs"][P][f]["f240"]["nseg"]
    opts = ["--keep-every", str(KEEP)]
    probe = None
    for L in range(NOBJ, NOBJ + int(a.probe_max)):
        i0 = d_init(log, ind, plan, P, f, [L], os.path.join(od, "probe-%d.init.bin" % L))
        i1 = d_init(log, ind, plan, P, f, [L], os.path.join(od, "probe-%d-plant.init.bin" % L), plant=(L, 1))
        A = d_drv(cfg, os.path.join(od, "probe-%d" % L), s1, f240, i0, 1, DEPTH[P], 1, opts)
        B = d_drv(cfg, os.path.join(od, "probe-%d-plant" % L), s1, f240, i1, 1, DEPTH[P], 1, opts)
        sa, sb = N.read(A.pre + ".seg.bin"), N.read(B.pre + ".seg.bin")
        ra, rb = N.seg_records(sa, 1, e), N.seg_records(sb, 1, e)
        surv = [sa[x[2]:x[2] + w] != sb[y[2]:y[2] + w] for x, y in zip(ra, rb)]
        log.w("C-N1 probe lane %d: exits %s %s, %d records each; the plant survives at boundaries %s" % (
            L, A.rc, B.rc, len(ra), [TEN * (k + 1) for k, s in enumerate(surv) if s]))
        if A.rc == 0 and B.rc == 0 and len(surv) == 6 and all(surv):
            probe = L
            break
    if not log.check(probe is not None, "C-N1 probe: lane %s (the first from 2,687 up whose plant survives all 6 "
                     "boundaries, at most %s probed)" % (probe, a.probe_max)):
        sys.exit(log.close() or 1)
    n = int(a.draw_n)
    if probe >= n:
        raise SystemExit("--draw-n %d: the probe lane %d is not in the run" % (n, probe))
    lanes, _d = draw_lanes_p(n, C)
    lanes1 = sorted(set(lanes) | {probe})
    ic = d_init(log, ind, plan, P, f, lanes1, os.path.join(od, "cn1-card.init.bin"))
    ir = d_init(log, ind, plan, P, f, lanes1, os.path.join(od, "cn1-replay.init.bin"), plant=(probe, 1))
    Pc = d_drv(cfg, os.path.join(od, "cn1-card"), s1, f240, ic, len(lanes1), DEPTH[P], 1, opts)
    Pr = d_drv(cfg, os.path.join(od, "cn1-replay"), s1, f240, ir, len(lanes1), DEPTH[P], 1, opts)
    rep_c = N.read(Pc.pre + ".seg.bin")
    card = N.synth_record_file(rep_c, lanes1, nsegs, n, e)
    d, common, _k = N.draw_compare(card, n, nsegs, lanes1, N.read(Pr.pre + ".seg.bin"), nsegs, e)
    got = sorted(set((x[1], x[2]) for x in d))
    steps = sorted(set(x[0] for x in d if x[1] == probe))
    log.check(Pc.rc == 0 and Pr.rc == 0 and got == [(probe, "state")] and steps == common and len(common) == 6,
              "C-N1 (control) lane %d's x one unit in the last place up at %s, in the replay of %d lanes of a %d-lane run's "
              "draw: draw_compare reports %s at steps %s of %s: exactly that lane at every boundary, as it must" % (
                  probe, f, len(lanes1), n, got, steps, common))
    d0, _c, _k = N.draw_compare(card, n, nsegs, lanes1, rep_c, nsegs, e)
    sw = bytearray(card)
    so, lo = 8, 8 + n * w
    x_, y_ = bytes(sw[so + (C - 1) * w:so + C * w]), bytes(sw[so + C * w:so + (C + 1) * w])
    sw[so + (C - 1) * w:so + C * w], sw[so + C * w:so + (C + 1) * w] = y_, x_
    sw[lo + C - 1], sw[lo + C] = sw[lo + C], sw[lo + C - 1]
    d1, _c, _k = N.draw_compare(bytes(sw), n, nsegs, lanes1, rep_c, nsegs, e)
    got = sorted(set((x[0], x[1]) for x in d1))
    log.check(not d0 and got == [(TEN, C - 1), (TEN, C)], "C-N2 (control) lanes %d and %d swapped in a copy of the first "
              "record (step 40) of the card's side: draw_compare reports %s (and %d differences without the swap): "
              "exactly both lanes at that boundary, as it must" % (C - 1, C, got, len(d0)))
    i8 = d_init(log, ind, plan, P, f, range(8), os.path.join(od, "cn6-8.init.bin"))
    i16 = d_init(log, ind, plan, P, f, range(16), os.path.join(od, "cn6-16.init.bin"))
    P8 = d_drv(cfg, os.path.join(od, "cn6-8"), s1, f40, i8, 8, DEPTH[P], 1, ["--keep-every", "1"])
    P16 = d_drv(cfg, os.path.join(od, "cn6-16"), s1, f40, i16, 16, DEPTH[P], 1, ["--keep-every", "1"])
    small, big = N.read(P8.pre + ".seg.bin"), N.read(P16.pre + ".seg.bin")
    d0, common = N.nest_compare(small, 8, [TEN], big, 16, [TEN], e)
    fl = bytearray(big)
    so_, _lo = N.by_step(big, 16, e, [TEN])[20]
    fl[so_ + 5 * w + e + 3] ^= 0x01
    d1, _c = N.nest_compare(small, 8, [TEN], bytes(fl), 16, [TEN], e)
    log.check(P8.rc == 0 and P16.rc == 0 and not d0 and len(common) == TEN and [(x[0], x[1]) for x in d1] == [(20, 5)],
              "C-N6 (control) one state byte flipped (lane 5's x, step 20) in a copy of the 16-lane records: nest_compare "
              "reports %s (and %d differences over %d steps without the flip): exactly that lane, as it must" % (
                  [(x[0], x[1], x[2]) for x in d1], len(d0), len(common)))
    sys.exit(1 if log.close() else 0)


# ------------------------------------------------------------------ the desktop, phase 2: P2-draw's replay and the marks

DESK_RATE = {("S", "fp64"): 3398.0, ("S", "fp128"): 2700.0, ("S", "fp256"): 2026.0, ("F", "fp64"): 2685.0,
             ("F", "fp128"): 2240.0, ("F", "fp256"): 1574.0, ("Z", "fp64"): 1790.0, ("Z", "fp128"): 1490.0,
             ("Z", "fp256"): 1050.0}
# object-seconds a CPU-second on the desktop's software executor at 64 lanes: S and F READ from DEBRIS-O's calib
# (S fp128 INFERRED between its fp64 and fp256), Z INFERRED as F's / 1.5 until P1's calib measures it; used only to
# estimate a replay's cost before it runs.

REPLAY_CRIT = """replay (phase 2, desktop): P2-draw's replay and the marks, for the card's runs, from a copy-back folder (p_gpu.sh
back: its logs/ and out/) and the stage the runs used (in/EXPECTED.sha256 checked first), fixed before the data:
 DRAW: for each valid run of P4 and P5 (out/p4-<P>.NNN/p4.json and out/p5.NNN/p5.json, the latest of each, or the
    folders named by --only), its P2-draw lanes (each row's "draw", logged before the run) run alone in that order on the
    desktop's n_run (no artifact, no --chunk) from the stage's INIT rows of those lanes and the run's own runs file
    (held to the row's runs SHA-256), --keep-every 40: every lane equals the card's at every boundary both kept
    (DEBRIS-N's draw_compare), states and lane flags, byte for byte; a difference in a lane the card marked is reported
    apart, pending the marks' replay;
 MARKS: every mark of every run named: the interpreter's one step (cft_golden lang.run on the program's graph, compiled
    from its source at the format) from the mark's pre-scratch with its run's bank equals the card's post-state (the
    NaN rule: equal bits or both NaN), or it is reported as differing;
 cost: each draw replay's cost is estimated first (lanes x steps x 15 s / the desktop's rate, DESK_RATE); a replay
    estimated above --max-cpu-min is not run and is listed (the lead's to choose)."""


def golden3(cfg):
    sys.path.insert(0, os.path.join(cfg["fp256"], "python"))
    from cft_golden import formats, lang, softfloat
    return lang, softfloat, {"fp64": formats.FP64, "fp128": formats.FP128, "fp256": formats.FP256}


GRAPHS = {}


def replay_mark(cfg, ind, plan, P, fmt, runs_b, r, pre, post, golden):
    """The interpreter's state after one step from a mark's pre-scratch (n_harness.replay_one, for P's programs)."""
    lang, sf, F = golden
    e = ESZ[fmt]
    src = os.path.join(cfg["repo"], "studies", "debris-p" if P == "Z" else "debris-o", "systems",
                       "program-d20-LF.cftl" if P == "Z" else ("program-d12-LF.cftl" if P == "F" else
                                                                "program-d8-L2.cftl"))
    if (P, fmt) not in GRAPHS:
        GRAPHS[(P, fmt)] = lang.compile_text(N.read(src), os.path.basename(src), fmt).graph
    gph = GRAPHS[(P, fmt)]
    pr = plan["programs"][P]["s1"][fmt]
    man = json.load(open(os.path.join(ind, "img", P, pr["stem"] + ".manifest.json"), "rb"))
    lane_names = [x["name"] for x in man["scratch"]["layout"] if x["kind"] != "state"]
    if [x[0] for x in gph.lane] != lane_names:
        raise SystemExit("the graph's lane params are not the manifest's order")
    q = N.runs_parse(runs_b)
    rec = runs_b[q["off0"] + r * q["rec"]:q["off0"] + (r + 1) * q["rec"]]
    bank = rec[8 + e:8 + e + q["ncon"] * e]
    bankv = {}
    for bk in man["bank"]:
        if bk["kind"] == "param":
            bankv[bk["name"]] = int.from_bytes(bank[bk["slot"] * e:(bk["slot"] + 1) * e], "little")
    pw, qw = N.words(pre, e), N.words(post, e)
    rr = lang.run(gph, [pw[:NST]], S1, lane_params=[pw[NST:]], param_bits=bankv)
    got = rr.states[0]
    fm = F[fmt]
    return all(x == y or (sf.is_nan(fm, x) and sf.is_nan(fm, y)) for x, y in zip(got, qw))


def replay_selftest(cfg, ind, plan, log, od, golden):
    """The marks' replay held to the executor first (n_harness's selftest, for P's programs): lanes 0 and 1 of each staged
    program and format, one step from T_s on the desktop's n_run (runs p3, --keep-every 1); the interpreter's step from
    each lane's INIT row with the run's shared values set must equal the first record."""
    for P in [x for x in PROGS if x in plan["programs"]]:
        for f in [x for x in FMTS if x in plan["programs"][P]["s1"]]:
            e = ESZ[f]
            rp = os.path.join(ind, plan["runs"][P][f]["p3"]["path"])
            rb = N.read(rp)
            ip = d_init(log, ind, plan, P, f, [0, 1], os.path.join(od, "self-%s-%s.init.bin" % (P, f)))
            Pd = d_drv(cfg, os.path.join(od, "self-%s-%s" % (P, f)), os.path.join(ind, plan["programs"][P]["s1"][f]["path"]),
                       rp, ip, 2, DEPTH[P], 1, ["--keep-every", "1"])
            seg = N.read(Pd.pre + ".seg.bin")
            q = N.runs_parse(rb)
            shv = rb[q["off0"] + 8 + e + q["ncon"] * e:q["off0"] + q["rec"]]
            shslots = struct.unpack_from("<%dI" % q["nsh"], rb, 32)
            init = N.read(ip)
            lb = NSCR[P] * e
            _r, _s, so, _lo = N.seg_records(seg, 2, e)[0]
            for L in (0, 1):
                pre = bytearray(init[L * lb:(L + 1) * lb])
                for i, sl in enumerate(shslots):
                    pre[sl * e:(sl + 1) * e] = shv[i * e:(i + 1) * e]
                post = seg[so + L * NST * e:so + (L + 1) * NST * e]
                t0 = time.process_time()
                ok = Pd.rc == 0 and replay_mark(cfg, ind, plan, P, f, rb, 0, bytes(pre), post, golden)
                log.check(ok, "selftest %s %s lane %d: the interpreter's first step equals the executor's (%.1f CPU-s)" % (
                    P, f, L, time.process_time() - t0))


def mode_replay(cfg, a):
    ind, plan, log, od = d_open(cfg, a, "replay" if not a.desktop_test else "replay_test", REPLAY_CRIT)
    g = os.path.abspath(a.gpu)
    golden = golden3(cfg)
    dirs = [x for x in a.only.split(",") if x] if a.only else []
    if not dirs:
        for name in ("p4-S", "p4-F", "p4-Z", "p5"):
            try:
                dirs.append(N.latest_json(os.path.join(g, "out"), name, "p4.json" if name != "p5" else "p5.json")["_dir"])
            except SystemExit:
                pass
    if a.selftest:
        replay_selftest(cfg, ind, plan, log, od, golden)
    log.w("copy-back <gpu> folders replayed: %s; at most %s CPU-min a replay" % (dirs, a.max_cpu_min))
    skipped, nmarks = [], 0
    for dname in dirs:
        jd = json.load(open(os.path.join(g, "out", dname, "p5.json" if dname.startswith("p5") else "p4.json"), "rb"))
        for row in jd["rows"]:
            if not row.get("valid"):
                continue
            P, f, n = row["program"], row["fmt"], row["lanes"]
            e = ESZ[f]
            tag = row["tag"]
            card = os.path.join(g, "out", dname, tag + ".seg.bin")
            rkey = row["runs"]
            rp = os.path.join(ind, plan["runs"][P][f][rkey]["path"])
            rb = N.read(rp)
            if N.sha(rb) != row["runs_sha256"]:
                raise SystemExit("%s: the stage's runs file is not the run's" % tag)
            nsegs = plan["runs"][P][f][rkey]["nseg"]
            lanes = row["draw"]
            est = len(lanes) * sum(nsegs) * S1 * H_STEP / DESK_RATE[(P, f)] / 60.0
            if est > float(a.max_cpu_min):
                skipped.append((dname, tag, round(est, 1)))
                log.w("DRAW %s/%s: NOT RUN, ESTIMATE %.1f CPU-min above %s" % (dname, tag, est, a.max_cpu_min))
                continue
            ip = d_init(log, ind, plan, P, f, lanes, os.path.join(od, "%s.draw.init.bin" % tag))
            Pd = d_drv(cfg, os.path.join(od, "%s.draw" % tag), os.path.join(ind, plan["programs"][P]["s1"][f]["path"]),
                       rp, ip, len(lanes), DEPTH[P], 1, ["--keep-every", str(KEEP)])
            cb = N.read(card)
            d, common, kept = N.draw_compare(cb, n, nsegs, lanes, N.read(Pd.pre + ".seg.bin"), nsegs, e)
            mk = set(m[2] for m in (row.get("marks") or []))
            hard = [x for x in d if x[1] not in mk]
            log.check(Pd.rc == 0 and common and not hard, "DRAW %s/%s (%s %s, %d lanes): %d lanes replayed alone (ESTIMATE "
                      "%.1f CPU-min) against the card's at steps %s: %d differences (%d in marked lanes, pending the "
                      "marks' replay)%s" % (dname, tag, P, f, n, len(lanes), est, common, len(d), len(d) - len(hard),
                                            (": " + str(hard[:6])) if hard else ""))
            mp = os.path.join(g, "out", dname, tag + ".marks.bin")
            if os.path.isfile(mp) and os.path.getsize(mp):
                for (rr, ss, ll, pre, post) in N.marks_list(N.read(mp), NSCR[P], e):
                    ok = replay_mark(cfg, ind, plan, P, f, rb, rr, pre, post, golden)
                    nmarks += 1
                    log.check(True, "MARK %s/%s run %d segment %d lane %d: the interpreter %s the card's state" % (
                        dname, tag, rr, ss, ll, "EQUALS" if ok else "DIFFERS FROM"))
    if a.p2day_box:
        # P2-day against box records given now (Z's: P1's O4 on the box, after the card's run), the stage's O4 plan
        o4p = json.load(open(os.path.join(a.p2day_in, "plan.json"), "rb"))
        if a.p2day_dir:     # phase 2 (2026-12-11): the fixed tier's full P2-day, named, not the latest folder (P2-tier's)
            jd = json.load(open(os.path.join(g, "out", a.p2day_dir, "p2day.json"), "rb"))
            jd["_dir"] = a.p2day_dir
        else:
            jd = N.latest_json(os.path.join(g, "out"), "p2day", "p2day.json")
        if jd.get("tier", "fixed") != "fixed":
            raise SystemExit("P2-day's comparison with the box takes the fixed tier's runs: out/%s is %s" % (
                jd["_dir"], jd.get("tier")))
        for row in jd["rows"]:
            P, f = row["program"], row["fmt"]
            if P not in o4p["programs"] or row["rc"] != 0:
                continue
            e = ESZ[f]
            ref, nm = box_ref(a.p2day_box, P, f, e, o4p["batches"])
            cs = N.read(os.path.join(g, "out", jd["_dir"], row["tag"] + ".seg.bin"))
            d, common, _k = N.draw_compare(cs, 64, [HOUR], list(range(64)), ref, [HOUR], e)
            mk = set(m[2] for m in row.get("marks") or [])
            hard = [x for x in d if x[1] not in mk]
            log.check(common == [40, 80, 120, 160, 200, 240] and not hard, "P2-day %s %s (%s/%s) against the box's O4 "
                      "records (hour 0, 8 batches merged, %d box marks): %d boundaries, %d differences (%d in marked "
                      "lanes)%s" % (P, f, jd["_dir"], row["tag"], nm, len(common), len(d), len(d) - len(hard),
                                    (": " + str(hard[:6])) if hard else ""))
    log.w("marks replayed: %d; draw replays not run (above the cost given): %s" % (nmarks, skipped))
    sys.exit(1 if log.close() else 0)


# ------------------------------------------------------------------ main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode")
    # the desktop's
    ap.add_argument("--cfg")
    ap.add_argument("--oimg")
    ap.add_argument("--root")
    ap.add_argument("--programs", default="")
    ap.add_argument("--formats", default="")
    ap.add_argument("--mseed")
    ap.add_argument("--mbase")
    ap.add_argument("--copies")
    ap.add_argument("--o4in")
    ap.add_argument("--o4out")
    ap.add_argument("--zo4in")
    ap.add_argument("--zo4out")
    ap.add_argument("--test-stage", default="")
    ap.add_argument("--program", default="Z")
    ap.add_argument("--sizes", default="fp64:4096,fp128:8,fp256:8")
    ap.add_argument("--chunk", default="584")
    ap.add_argument("--probe-max", default="8")
    ap.add_argument("--draw-n", default="4096")
    ap.add_argument("--gpu", help="replay: a copy-back folder (p_gpu.sh back)")
    ap.add_argument("--only", default="", help="replay: out/ folders to replay (default the latest of each)")
    ap.add_argument("--max-cpu-min", default="10")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--p2day-in", help="replay: the box stage's in/o4 (its plan.json) for P2-day's later comparison")
    ap.add_argument("--p2day-box", help="replay: the box's O4 records (out/o4) for P2-day's later comparison")
    ap.add_argument("--p2day-dir", help="replay: the out/ folder of the fixed tier's P2-day (default the latest)")
    # the card's (cft-gpu), as n_harness's
    ap.add_argument("--lock")
    ap.add_argument("--expect-device")
    ap.add_argument("--other-device", default="NVIDIA GeForce RTX 4070")     # n_harness's: no such card here
    ap.add_argument("--smi-index")
    ap.add_argument("--cuda-visible")
    ap.add_argument("--hip-root")
    ap.add_argument("--hip-arch")
    ap.add_argument("--hip-cuda")
    ap.add_argument("--pin-tar")
    ap.add_argument("--pin-sha")
    ap.add_argument("--pin-commit")
    ap.add_argument("--case")
    ap.add_argument("--kmax")
    ap.add_argument("--hold-env")
    ap.add_argument("--tier")
    ap.add_argument("--mem-max-mib", type=float)
    ap.add_argument("--util-max", type=float)
    ap.add_argument("--host-mem-max-gib")
    ap.add_argument("--nrun")
    ap.add_argument("--desktop-test", action="store_true")
    ap.add_argument("--cpu-ledger", help="desktop test: the CPU ledger (i_lib.Cpu, by cycles)")
    ap.add_argument("--test-abort-ms")
    ap.add_argument("--test-r-scale")
    ap.add_argument("--test-chunk")
    ap.add_argument("--test-median-ref-ms")
    ap.add_argument("--test-reopen-slow")
    ap.add_argument("--test-from")
    ap.add_argument("--test-flight")
    ap.add_argument("--test-n3-pieces")
    ap.add_argument("--test-window-s", help="desktop test of gpu-p5: P5's window in wall seconds (600 on the card)")
    a = ap.parse_args()
    for k in ("expect_device", "other_device"):       # '+' stands for a space (n_harness's, j_gpu.sh's note on wsl.exe)
        if getattr(a, k):
            setattr(a, k, getattr(a, k).replace("+", " "))
    if a.mode.startswith("gpu-"):
        if a.desktop_test and not a.nrun:
            raise SystemExit("--desktop-test needs --nrun (the desktop's n_run)")
        if not a.desktop_test and not (a.lock and a.expect_device and a.smi_index is not None and a.cuda_visible):
            raise SystemExit("--lock, --expect-device, --smi-index and --cuda-visible are required on the card")
        if a.case not in ("H", "N"):
            raise SystemExit("--case H or --case N (the plan's section 4) is required")
        fn = {"gpu-p0": gpu_p0, "gpu-p3": gpu_p3, "gpu-p2day": gpu_p2day, "gpu-p4": gpu_p4, "gpu-p5": gpu_p5}.get(a.mode)
        if fn is None:
            raise SystemExit("no mode %s" % a.mode)
        cpu = i_lib.Cpu("p_harness-%s-desktop-test" % a.mode, a.cpu_ledger) if (a.desktop_test and a.cpu_ledger) else None
        try:
            fn(a)
        finally:
            if cpu:
                cpu.close()
        return
    cfg = d_cfg(a)
    cpu = i_lib.Cpu("p_harness-%s" % a.mode, cfg.get("cpu_ledger"))
    try:
        fn = {"stage": mode_stage, "p2desk": mode_p2desk, "controls": mode_controls, "replay": mode_replay,
              "wallcheck": mode_wallcheck}.get(a.mode)
        if fn is None:
            raise SystemExit("no mode %s" % a.mode)
        fn(cfg, a)
    finally:
        cpu.close()


if __name__ == "__main__":
    main()
