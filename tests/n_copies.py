"""n_copies.py - cft-debris DEBRIS-N: the population's copies, gate N0(d), and the SHA-256 every size's INIT must have.

cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-N, 2026-11-30. Its logs are DEBRIS-I's
tests/i_lib.py's (imported unchanged); the base it reads is DEBRIS-M's (tests/m_stage.py's mode base), and its widening
is DEBRIS-J's init_row's (tests/j_harness.py), all cft-debris's own, MIT.

usage (desktop): python -I -B tests/n_copies.py --cfg CFG.json [--tag T]
  CFG.json names every path: repo, scratch, ledger, py. No path is written in this script.

THE POPULATION (studies/DEBRIS-N-plan.md, "The population"), fixed here before any data:
  lane L carries object i = L mod 2,687 and copy c = floor(L / 2,687), for L = 0 .. 263,325 (2,687 x 98 lanes).
  Copy 0 is the object itself: lane i's row of DEBRIS-M's base (ledger debris-m/gpu-base/wk1/base-<fmt>.init.bin, the
  2,687 objects of seed 1 at T_s = 3,718,800 s TDB on M1's axis, 210 words a lane), bit for bit, at both formats.
  Copy c >= 1 starts at T_s on the object's osculating two-body orbit, its mean anomaly moved by c x 2 pi / 98:
    - the osculating elements come from the object's binary64 state (base-fp64's words 1 to 6, x y z vx vy vz) with
      M1's GM, 3.986004415e14 m^3/s^2 (EIGEN-6C4's: tests/g_pop.py, tests/i_harness.py; asserted to be a word of the
      binary64 bank of DEBRIS-M's first piece, ledger debris-m/gpu-stage/r3/in/runs/fp64/p0000.runs.bin);
    - every operation is binary64 (Python's float, its math module for sqrt, sin, cos and atan2), in this order:
        r = |(x, y, z)|; v2 = vx vx + vy vy + vz vz; rv = x vx + y vy + z vz; h = r x v; energy = v2 / 2 - GM / r;
        a = -GM / (2 energy); e_vec = ((v2 - GM / r) (x, y, z) - rv (vx, vy, vz)) / GM; e = |e_vec|;
        E0 = atan2(rv / sqrt(GM a), 1 - r / a); M0 = E0 - e sin(E0);
        dM = (2 pi c) / 98 (pi = math.pi); M = M0 + dM, reduced to (-pi, pi] by fmod;
        E: Newton's method on E - e sin E = M from E = M (e < 0.8) or pi (e >= 0.8), E -= (E - e sin E - M) /
           (1 - e cos E), until a step is at most 4e-16 (1 + |E|) in size, at most 60 steps (asserted to converge);
        P = e_vec / e; W = h / |h|; Q = W x P; b = a sqrt(1 - e e); n_ = sqrt(GM a);
        position = a (cos E - e) P + b sin E Q; rc = a (1 - e cos E);
        velocity = (n_ / rc) (-sin E P + sqrt(1 - e e) cos E Q);
    - where the object's e is below 1e-6 (no well-defined perigee) the copy is the object's state rotated about W by
      dM (Rodrigues: u cos dM + (W x u) sin dM + W (W . u)(1 - cos dM), for the position and the velocity alike);
    - its lane params, bc among them, are the object's own (the base row's words 7 to 209), and t is T_s (word 0);
    - its binary256 state is its binary64 state, widened exactly (DEBRIS-J's init_row's widening).
  THE COPIES FILE: copies-f64.bin, 97 x 2,687 records of 48 bytes (six little-endian binary64: x y z vx vy vz), in lane
  order from lane 2,687: record (c - 1) x 2,687 + i is copy c of object i. 12,510,672 bytes.
  THE INIT of a size N (a multiple of 2,048, at most 262,144): lanes 0 .. N - 1, lane L's row the base row of object i
  with words 1 to 6 replaced by copy c's state at the format (none replaced for c = 0). The populations nest: each
  size's INIT is the first rows of every larger size's.

GATE N0(d), asserted for every copy (the plan's tolerances, fixed before the data):
  (d1) energy: its two-body energy (binary64, as above) equals the object's within 1e-9 relative;
  (d2) angular momentum: |h_copy - h_object| <= 1e-9 |h_object|;
  (d3) phase, where the object's e >= 1e-6: the copy's mean anomaly, computed from its own binary64 state as M0 is,
       less the object's M0, equals dM modulo 2 pi within 1e-9 rad; where e < 1e-6: the angle from the object's position
       to the copy's about W, atan2(W . (r_o x r_c), r_o . r_c), equals dM modulo 2 pi within 1e-9 rad (no node needed);
  (d4) the exact widening: each binary256 word of every copy, made here by a vectorised route (numpy), decodes (an
       independent standard-library decoder) back to the binary64 word, bit for bit; and copy 0's binary256 words 1 to 6
       in the base are the widening of its binary64 words.
  Also asserted: every object's orbit is elliptic (energy < 0, e < 1); the base files carry the SHA-256 of DEBRIS-M's
  gpu-base/wk1/EXPECTED.sha256 and 2,687 lanes of 210 words; every copy's words are finite.
THE INIT SHA-256 (the stage and the card's runs check them): one streaming pass at each format over the 262,144-lane
  INIT, the row assembled by numpy from the base and the widened copies, the digest taken at every multiple of 2,048
  lanes, and at every multiple of 8 lanes to 1,024 for the desktop's functional tests (hashlib's copy of the running
  hash); nothing of it is stored.
Outputs (per-object states: the ledger's debris-n/copies/<tag>/, new): copies-f64.bin, copies.json (the definition's
constants, N0(d)'s results, the e < 1e-6 objects by lane number, the copies file's SHA-256, the INIT SHA-256 tables),
EXPECTED.sha256. The log (aggregates, counts and hashes only) is studies/debris-n/logs/copies.NNN.log.
"""
import argparse
import hashlib
import json
import math
import os
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i_lib  # noqa: E402  (DEBRIS-I's logs and CPU accounting, unchanged)

SCRIPT = os.path.abspath(__file__)
MODULES = [os.path.join(HERE, "i_lib.py")]
NOBJ = 2687                       # DEBRIS-M's base: seed 1's 2,687 objects (lanes.json)
NCOPY = 98                        # the object and its 97 copies
NSCR = 210                        # words a lane (lanes.json)
NST = 7                           # t, x, y, z, vx, vy, vz
CHUNK = 2048
NMAX = 262144                     # the largest size: 128 chunks
GM = 3.986004415e14               # M1's GM (EIGEN-6C4's), m^3/s^2
E_CIRC = 1e-6                     # below it, a rotation (no well-defined perigee)
TOL_E, TOL_H, TOL_PH = 1e-9, 1e-9, 1e-9
T_S = 3718800                     # DEBRIS-M's T_s, s TDB on M1's axis
BASE_SHA = {"fp64": "95f6b5499a22bb4beff0fd2b2666394c9d443ffda5df66914e6a0f8bcd0dd63c",
            "fp256": "97214e8b193eccdd3fe69e04f8252f6f26a5b29b0057e065ea578e4ffaa9d006"}
P0000_SHA = {"fp64": "709463b5dbdfabec6312436b0b976b918d1ae114e6c7dbabde734f8b773b18d8",
             "fp256": "a604c895f00d123ca8b9d47b7ced561aec4505afd073955c662220e70546e498"}
ESZ = {"fp64": 8, "fp256": 32}


def cfg_load(path):
    c = json.load(open(path, "rb"))
    for k in ("repo", "scratch", "ledger", "py"):
        if k not in c:
            raise SystemExit("cfg: %s missing" % k)
    c["study"] = os.path.join(c["repo"], "studies", "debris-n")
    c["logs"] = c.get("logs") or os.path.join(c["study"], "logs")
    c["kept"] = c.get("kept") or os.path.join(c["study"], "scripts")
    c["dn"] = c.get("dn") or os.path.join(c["ledger"], "debris-n")
    c["base"] = os.path.join(c["ledger"], "debris-m", "gpu-base", "wk1")
    c["mstage"] = os.path.join(c["ledger"], "debris-m", "gpu-stage", "r3", "in")
    for k in ("logs", "kept"):
        os.makedirs(c[k], exist_ok=True)
    return c


def read(path):
    with open(path, "rb") as f:
        return f.read()


# ------------------------------------------------------------------ binary64 vectors (the definition's order)

def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def norm(a):
    return math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])


def elements(st):
    """The osculating two-body elements of a binary64 state, in the definition's order."""
    r, v = st[:3], st[3:]
    rn = norm(r)
    v2 = v[0] * v[0] + v[1] * v[1] + v[2] * v[2]
    rv = dot(r, v)
    h = cross(r, v)
    energy = v2 / 2.0 - GM / rn
    a = -GM / (2.0 * energy)
    k = v2 - GM / rn
    ev = ((k * r[0] - rv * v[0]) / GM, (k * r[1] - rv * v[1]) / GM, (k * r[2] - rv * v[2]) / GM)
    e = norm(ev)
    E0 = math.atan2(rv / math.sqrt(GM * a), 1.0 - rn / a)
    M0 = E0 - e * math.sin(E0)
    return {"r": rn, "v2": v2, "h": h, "energy": energy, "a": a, "ev": ev, "e": e, "E0": E0, "M0": M0}


def kepler(M, e):
    """Newton's method on E - e sin E = M: (E, steps)."""
    E = M if e < 0.8 else math.pi
    for k in range(1, 61):
        d = (E - e * math.sin(E) - M) / (1.0 - e * math.cos(E))
        E -= d
        if abs(d) <= 4e-16 * (1.0 + abs(E)):
            return E, k
    raise SystemExit("Kepler's equation did not converge in 60 steps (e %r, M %r)" % (e, M))


def wrap(x):
    """x reduced to (-pi, pi]."""
    y = math.fmod(x, 2.0 * math.pi)
    if y > math.pi:
        y -= 2.0 * math.pi
    elif y <= -math.pi:
        y += 2.0 * math.pi
    return y


def dM_of(c):
    return (2.0 * math.pi * c) / 98.0


def rotate(u, W, th):
    """Rodrigues' rotation of u about the unit vector W by th."""
    ct, sn = math.cos(th), math.sin(th)
    wxu = cross(W, u)
    wu = dot(W, u)
    return tuple(u[j] * ct + wxu[j] * sn + W[j] * wu * (1.0 - ct) for j in range(3))


def make_copy(st, el, c):
    """Copy c (>= 1) of an object whose binary64 state is st and elements el: (the state, the branch, Newton's steps)."""
    dM = dM_of(c)
    h = el["h"]
    hn = norm(h)
    W = (h[0] / hn, h[1] / hn, h[2] / hn)
    if el["e"] < E_CIRC:
        return rotate(st[:3], W, dM) + rotate(st[3:], W, dM), "rot", 0
    e, a = el["e"], el["a"]
    M = wrap(el["M0"] + dM)
    E, steps = kepler(M, e)
    ev = el["ev"]
    P = (ev[0] / e, ev[1] / e, ev[2] / e)
    Q = cross(W, P)
    cE, sE = math.cos(E), math.sin(E)
    s1e = math.sqrt(1.0 - e * e)
    b = a * s1e
    nn = math.sqrt(GM * a)
    rc = a * (1.0 - e * cE)
    pos = tuple(a * (cE - e) * P[j] + b * sE * Q[j] for j in range(3))
    f = nn / rc
    vel = tuple(f * (-sE * P[j] + s1e * cE * Q[j]) for j in range(3))
    return pos + vel, "kep", steps


# ------------------------------------------------------------------ binary256: the standard library's decoder

def narrow256(b):
    """A binary256 encoding (32 bytes, little-endian) to the binary64 bits it holds exactly, or None if it is not a
    binary64 value (a low mantissa bit set, or an exponent outside binary64's normal and subnormal range)."""
    w = int.from_bytes(b, "little")
    sign, e, m = w >> 255, (w >> 236) & ((1 << 19) - 1), w & ((1 << 236) - 1)
    if e == 0:
        return (sign << 63) if m == 0 else None
    if e == (1 << 19) - 1:
        return None
    e2 = e - ((1 << 18) - 1)                      # the unbiased exponent
    if -1022 <= e2 <= 1023:
        if m & ((1 << 184) - 1):
            return None
        return (sign << 63) | ((e2 + 1023) << 52) | (m >> 184)
    if -1074 <= e2 < -1022:                       # a binary64 subnormal: 1.m x 2^e2 = 0.f x 2^-1022
        full = (1 << 236) | m
        shift = 236 - 52 + (-1022 - e2)
        if full & ((1 << shift) - 1):
            return None
        return (sign << 63) | (full >> shift)
    return None


def widen256_np(bits64):
    """The binary256 encodings of an array of binary64 bit patterns (numpy uint64), exactly: an (n, 32) uint8 array.
    Normal binary64 values only; a zero or subnormal is refused (none occurs here: asserted)."""
    import numpy as np
    sign = (bits64 >> np.uint64(63)).astype(np.uint64)
    e = ((bits64 >> np.uint64(52)) & np.uint64(0x7FF)).astype(np.int64)
    m = bits64 & np.uint64((1 << 52) - 1)
    if np.any(e == 0) or np.any(e == 0x7FF):
        raise SystemExit("a zero, subnormal or non-finite binary64 word: the vectorised widening refuses it")
    b19 = (e - 1023 + (1 << 18) - 1).astype(np.uint64)      # the rebiased 19-bit exponent
    lo = m | ((b19 & np.uint64(0xFFF)) << np.uint64(52))    # bits 184..247 of the encoding
    hi = (b19 >> np.uint64(12)) | (sign << np.uint64(7))    # bits 248..255
    out = np.zeros((bits64.shape[0], 32), dtype=np.uint8)
    out[:, 23:31] = lo.astype("<u8").view(np.uint8).reshape(-1, 8)
    out[:, 31] = hi.astype(np.uint8)
    return out


def widen_int(bits, fmt):
    """DEBRIS-J's init_row's widening (tests/j_harness.py's widen), on binary64 bits: the integer encoding at fmt."""
    if fmt == "fp64":
        return bits
    ew, mw = {"fp128": (15, 112), "fp256": (19, 236)}[fmt]
    sign, e, m = bits >> 63, (bits >> 52) & 0x7FF, bits & ((1 << 52) - 1)
    if e == 0x7FF:
        raise ValueError("not finite")
    if e == 0:
        if m == 0:
            return sign << (ew + mw)
        k = m.bit_length() - 1
        e2 = 1 - 1023 - 52 + k
        m2 = (m - (1 << k)) << (mw - k)
    else:
        e2 = e - 1023
        m2 = m << (mw - 52)
    return (sign << (ew + mw)) | ((e2 + (1 << (ew - 1)) - 1) << mw) | m2


# ------------------------------------------------------------------ main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cfg", required=True)
    ap.add_argument("--tag", default="c1")
    a = ap.parse_args()
    cfg = cfg_load(a.cfg)
    import numpy as np
    outdir = os.path.join(cfg["dn"], "copies", a.tag)
    if os.path.exists(outdir):
        raise SystemExit("<ledger>/debris-n/copies/%s exists: the copies go to a new folder" % a.tag)
    log = i_lib.Log(cfg["logs"], "copies", SCRIPT, ["THE POPULATION" + __doc__.split("THE POPULATION", 1)[1]],
                    keep_dir=cfg["kept"], modules=MODULES)
    cpu = i_lib.Cpu("copies", os.path.join(cfg["scratch"], "cpu.tsv"))
    t0 = time.time()
    # the base
    exp = {}
    for ln in read(os.path.join(cfg["base"], "EXPECTED.sha256")).decode("ascii").splitlines():
        if ln.strip():
            h, rel = ln.split(None, 1)
            exp[rel.strip().lstrip("*")] = h
    lanes = json.load(open(os.path.join(cfg["base"], "lanes.json"), "rb"))
    base = {}
    for fmt in ("fp64", "fp256"):
        b = read(os.path.join(cfg["base"], "base-%s.init.bin" % fmt))
        h = i_lib.sha256_bytes(b)
        ok = h == BASE_SHA[fmt] == exp.get("base-%s.init.bin" % fmt) and len(b) == NOBJ * NSCR * ESZ[fmt]
        log.check(ok, "the base at %s: %d bytes = %d lanes x %d words x %d; SHA-256 %s, DEBRIS-M's EXPECTED.sha256's and "
                  "the plan's" % (fmt, len(b), NOBJ, NSCR, ESZ[fmt], h))
        if not ok:
            sys.exit(log.close() or 1)
        base[fmt] = b
    log.check(lanes["lanes"] == NOBJ and lanes["seed_idx"] == list(range(NOBJ)) and lanes["T_s"] == float(T_S) and
              lanes["formats"]["fp64"]["nscr"] == NSCR, "lanes.json: %d lanes, seed indices 0 .. %d, T_s %r, %d words a "
              "lane" % (lanes["lanes"], NOBJ - 1, lanes["T_s"], lanes["formats"]["fp64"]["nscr"]))
    # GM in the program's bank
    rb = read(os.path.join(cfg["mstage"], "runs", "fp64", "p0000.runs.bin"))
    esz, ncon, nscr, nst, nruns, nsh = struct.unpack_from("<6I", rb, 8)
    off0 = 32 + 4 * nsh
    bank = rb[off0 + 8 + esz:off0 + 8 + esz + ncon * esz]
    gmw = struct.pack("<d", GM)
    hits = [k for k in range(ncon) if bank[8 * k:8 * k + 8] == gmw]
    gm_slot = None
    if cfg.get("img1"):
        man = json.load(open(os.path.join(cfg["img1"], "program-d7-fp64.manifest.json"), "rb"))
        gm_slot = [b_["slot"] for b_ in man["bank"] if b_["name"] == "gm" and b_["kind"] == "param"]
    log.check(i_lib.sha256_bytes(rb) == P0000_SHA["fp64"] and len(hits) >= 1 and nscr == NSCR and nst == NST and
              (gm_slot is None or (len(gm_slot) == 1 and gm_slot[0] in hits)),
              "M1's GM %r is word %s of the %d-word binary64 bank of DEBRIS-M's first piece (its runs file %s, the plan's); "
              "the program's param gm is bank slot %s (the s = 1 image's manifest); the runs file's n_scratch %d, n_state "
              "%d" % (GM, hits, ncon, i_lib.sha256_bytes(rb)[:16], gm_slot, nscr, nst))
    # the objects' binary64 states, and copy 0's binary256 words
    L64, L256 = NSCR * 8, NSCR * 32
    states, els = [], []
    bad0 = 0
    for i in range(NOBJ):
        row = base["fp64"][i * L64:(i + 1) * L64]
        words = struct.unpack_from("<7d", row, 0)
        if words[0] != float(T_S):
            raise SystemExit("lane %d: t is not T_s" % i)
        st = tuple(words[1:7])
        states.append(st)
        bits = struct.unpack_from("<7Q", row, 0)
        r256 = base["fp256"][i * L256:(i + 1) * L256]
        for j in range(7):
            if int.from_bytes(r256[32 * j:32 * j + 32], "little") != widen_int(bits[j], "fp256"):
                bad0 += 1
        el = elements(st)
        if not (el["energy"] < 0 and el["e"] < 1.0):
            raise SystemExit("lane %d: not an elliptic orbit (energy %r, e %r)" % (i, el["energy"], el["e"]))
        els.append(el)
    log.check(bad0 == 0, "copy 0: the base's binary256 words 0 to 6 are the exact widening of its binary64 words, every "
              "lane (%d words differ)" % bad0)
    circ = [i for i in range(NOBJ) if els[i]["e"] < E_CIRC]
    es = sorted(el["e"] for el in els)
    log.w("the objects' osculating e (binary64, GM %r): least %.3e, median %.3e, largest %.6f; %d below %g, by the "
          "rotation (lanes %s)" % (GM, es[0], es[len(es) // 2], es[-1], len(circ), E_CIRC, circ))
    # the copies, and N0(d)'s (d1) to (d3)
    out = bytearray()
    worst = {"d1": 0.0, "d2": 0.0, "d3kep": 0.0, "d3rot": 0.0}
    nkep = nrot = 0
    steps_max = 0
    fails = []
    for c in range(1, NCOPY):
        dM = dM_of(c)
        for i in range(NOBJ):
            st, el = states[i], els[i]
            cp, branch, steps = make_copy(st, el, c)
            if not all(math.isfinite(x) for x in cp):
                raise SystemExit("copy %d of lane %d is not finite" % (c, i))
            steps_max = max(steps_max, steps)
            ec = elements(cp)
            d1 = abs(ec["energy"] - el["energy"]) / abs(el["energy"])
            dh = (ec["h"][0] - el["h"][0], ec["h"][1] - el["h"][1], ec["h"][2] - el["h"][2])
            d2 = norm(dh) / norm(el["h"])
            if branch == "kep":
                nkep += 1
                d3 = abs(wrap(ec["M0"] - el["M0"] - dM))
                worst["d3kep"] = max(worst["d3kep"], d3)
            else:
                nrot += 1
                hn = norm(el["h"])
                W = (el["h"][0] / hn, el["h"][1] / hn, el["h"][2] / hn)
                ang = math.atan2(dot(W, cross(st[:3], cp[:3])), dot(st[:3], cp[:3]))
                d3 = abs(wrap(ang - dM))
                worst["d3rot"] = max(worst["d3rot"], d3)
            worst["d1"] = max(worst["d1"], d1)
            worst["d2"] = max(worst["d2"], d2)
            if d1 > TOL_E or d2 > TOL_H or d3 > TOL_PH:
                fails.append((c, i, branch, d1, d2, d3))
            out += struct.pack("<6d", *cp)
    ncp = (NCOPY - 1) * NOBJ
    log.check(len(out) == ncp * 48 == 12510672, "the copies file: %d copies (97 x 2,687), %d bytes" % (ncp, len(out)))
    log.check(not fails, "N0(d1) energy within %g relative: the largest %.3e" % (TOL_E, worst["d1"]))
    log.check(not fails, "N0(d2) angular momentum within %g of its length: the largest %.3e" % (TOL_H, worst["d2"]))
    log.check(not fails, "N0(d3) phase within %g rad: the largest %.3e by the mean anomaly (%d copies), %.3e by the angle "
              "about W (%d copies); Newton's steps at most %d" % (TOL_PH, worst["d3kep"], nkep, worst["d3rot"], nrot,
                                                                  steps_max))
    if fails:
        log.w("N0(d) failures (copy, lane, branch, d1, d2, d3), the first 20: %s" % fails[:20])
    # (d4) the widening, by the vectorised route, decoded back by the standard library's decoder
    bits = np.frombuffer(bytes(out), dtype="<u8")
    w256 = widen256_np(bits)
    bad4 = 0
    for k in range(bits.shape[0]):
        if narrow256(w256[k].tobytes()) != int(bits[k]):
            bad4 += 1
    spot = 0
    for k in range(0, bits.shape[0], 9973):
        spot += int.from_bytes(w256[k].tobytes(), "little") != widen_int(int(bits[k]), "fp256")
    log.check(bad4 == 0 and spot == 0, "N0(d4) the exact widening: %d binary256 words decode back to their binary64 words "
              "(%d do not); %d sampled words equal DEBRIS-J's integer widening (%d differ)" % (
                  bits.shape[0], bad4, len(range(0, bits.shape[0], 9973)), spot))
    # the INIT SHA-256 tables, one streaming pass a format
    tables = {}
    for fmt in ("fp64", "fp256"):
        e_ = ESZ[fmt]
        lane_b = NSCR * e_
        b0 = np.frombuffer(base[fmt], dtype=np.uint8).reshape(NOBJ, lane_b)
        words = w256 if fmt == "fp256" else bits.view(np.uint8).reshape(-1, 8)
        cpw = words.reshape(NCOPY - 1, NOBJ, 6 * e_)
        hsh = hashlib.sha256()
        tab = {}
        done = 0
        stops = sorted(set(range(CHUNK, NMAX + 1, CHUNK)) | set(range(8, 1025, 8)))
        si = 0
        for c in range(NCOPY):
            blk = b0.copy()
            if c:
                blk[:, e_:7 * e_] = cpw[c - 1]
            take = min(NOBJ, NMAX - done)
            if take <= 0:
                break
            # feed the block, taking the digest at every size inside it (each multiple of 2,048 lanes, and each
            # multiple of 8 to 1,024 for the desktop's functional tests)
            pos = 0
            while pos < take:
                nxt = take
                if si < len(stops) and stops[si] - done < take:
                    nxt = stops[si] - done
                hsh.update(blk[pos:nxt].tobytes())
                pos = nxt
                if si < len(stops) and done + pos == stops[si]:
                    tab[stops[si]] = hsh.copy().hexdigest()
                    si += 1
            done += take
        log.check(done == NMAX and len(tab) == len(stops) == NMAX // CHUNK + 128,
                  "the INIT SHA-256 at %s: %d lanes streamed, %d sizes (every multiple of 2,048 to %d, and of 8 to 1,024 "
                  "for the desktop's tests); 8,192 lanes %s, 262,144 lanes %s" % (fmt, done, len(tab), NMAX,
                                                                                tab.get(8192, "-"), tab.get(NMAX, "-")))
        tables[fmt] = {str(k): v for k, v in sorted(tab.items())}
    os.makedirs(outdir)
    cp_path = os.path.join(outdir, "copies-f64.bin")
    with open(cp_path, "xb") as f:
        f.write(bytes(out))
    cp_sha = i_lib.sha256_file(cp_path)
    meta = {"round": "DEBRIS-N", "what": "the population's copies (synthetic objects; never compared with the catalogue)",
            "objects": NOBJ, "copies_per_object": NCOPY - 1, "lanes_max": NOBJ * NCOPY, "nscr": NSCR, "nst": NST,
            "T_s": T_S, "GM": GM, "e_circ": E_CIRC, "tolerances": {"d1": TOL_E, "d2": TOL_H, "d3": TOL_PH},
            "dM": "(2 pi c) / 98, pi = math.pi", "copies_file": "copies-f64.bin", "copies_sha256": cp_sha,
            "copies_bytes": len(out), "record": "(c - 1) x 2687 + i, six little-endian binary64 x y z vx vy vz",
            "base": {f: {"sha256": BASE_SHA[f], "path": "debris-m/gpu-base/wk1/base-%s.init.bin" % f} for f in BASE_SHA},
            "circular_lanes": circ, "copies_kepler": nkep, "copies_rotation": nrot, "newton_steps_max": steps_max,
            "n0d_worst": worst, "n0d_failures": len(fails), "widening_bad": bad4,
            "init_sha256": tables, "script_sha256": i_lib.sha256_file(SCRIPT)}
    with open(os.path.join(outdir, "copies.json"), "x", encoding="ascii", newline="\n") as f:
        json.dump(meta, f, indent=1, sort_keys=True)
    lines = []
    for fn in sorted(os.listdir(outdir)):
        lines.append("%s  %s\n" % (i_lib.sha256_file(os.path.join(outdir, fn)), fn))
    with open(os.path.join(outdir, "EXPECTED.sha256"), "x", encoding="ascii", newline="\n") as f:
        f.write("".join(lines))
    log.w("written <ledger>/debris-n/copies/%s/: copies-f64.bin %s (%d bytes), copies.json %s, EXPECTED.sha256 %s" % (
        a.tag, cp_sha, len(out), i_lib.sha256_file(os.path.join(outdir, "copies.json")),
        i_lib.sha256_file(os.path.join(outdir, "EXPECTED.sha256"))))
    log.w("wall %.1f s" % (time.time() - t0))
    cpu.close()
    sys.exit(1 if log.close() else 0)


if __name__ == "__main__":
    main()
