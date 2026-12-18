"""m_lib.py - cft-debris DEBRIS-M: what the GPU tracks' scripts share. Standard library only: it runs in WSL's cft-gpu,
on nvidia-box and on the desktop.

cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-M, 2026-11-24. The files it reads and
writes are DEBRIS-I's and DEBRIS-J's (tests/i_vals.py's runs and INIT layout, tests/j_run.c's records and marks), and
its pieces follow DEBRIS-J's tests/j_harness.py (runs_parse, seg_records, plant_up), cft-debris's own, MIT.

THE FILES (little-endian):
  runs (DBIR 1): "DBIR", u32 1, esz, n_consts, n_scratch, n_state, nruns, n_shared, n_shared u32 slots; then each run:
      u32 nseg, u32 t_slot, esz bytes of t's encoding at the run's start, n_consts x esz (the run's bank), n_shared x esz.
  INIT: lanes x n_scratch x esz; a lane is its state (t, x, y, z, vx, vy, vz) then its lane params (bc its own, the
      shared ones rewritten by j_run at each run's start).
  a j_run record (.seg.bin, one a kept segment): u32 run, u32 seg, lanes x n_state x esz, lanes lane bytes.
  a mark (.marks.bin, one a marked lane-segment): u32 run, u32 seg, u32 lane, n_scratch x esz before, n_state x esz after.
A PIECE is one run of 40 one-step segments of an hour's block: the hour's bank and shared values, t at the piece's
start. Its INIT is the base INIT with each lane's state replaced by the previous piece's end record.
"""
import hashlib
import os
import struct

ESZ = {"fp64": 8, "fp256": 32}
NST = 7
# the times, TDB seconds on M1's axis from JD 2461329.5 (2026-10-16 00:00 TDB)
T_S_M = 3718800            # DEBRIS-M's T_s: 2026-11-28 01:00:00 TDB, 43 days and 1 hour (the plan)
T_S_H = 2933400            # DEBRIS-H's T_s: 2026-11-18 22:50:00 TDB, 33 days 22 h 50 min
HOURS_M = 60               # the plan's span, decision 7(a)
MOON_B = 4060800           # a DE421 Moon boundary after the run: 2026-12-02 00:00 TDB, 47 days (gate M6)
EXP = {"fp64": (11, 52), "fp256": (19, 236)}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def read(path):
    with open(path, "rb") as f:
        return f.read()


def write_new(path, data):
    """Bytes to a new file: refused if the file exists (nothing is ever overwritten)."""
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    with open(path, "xb") as f:
        f.write(data)


# ------------------------------------------------------------------ encodings

def enc_int(n, fmt):
    """The encoding of an integer exactly representable at fmt (t at a piece's start is a whole second)."""
    if fmt == "fp64":
        v = float(n)
        if v != n:
            raise ValueError("%d is not exact at binary64" % n)
        return struct.unpack("<Q", struct.pack("<d", v))[0]
    ew, mw = EXP[fmt]
    if n == 0:
        return 0
    sign = 1 if n < 0 else 0
    m = abs(n)
    e = m.bit_length() - 1
    if e > mw:
        raise ValueError("%d is not exact at %s" % (n, fmt))
    frac = (m - (1 << e)) << (mw - e)
    return (sign << (ew + mw)) | ((e + (1 << (ew - 1)) - 1) << mw) | frac


def to_bytes(word, fmt):
    return word.to_bytes(ESZ[fmt], "little")


def dec_int(b, fmt):
    """The value of an encoding as an exact rational (num, den) with den a power of two; None if not finite."""
    ew, mw = EXP[fmt]
    w = int.from_bytes(b, "little")
    sign = w >> (ew + mw)
    e = (w >> mw) & ((1 << ew) - 1)
    m = w & ((1 << mw) - 1)
    bias = (1 << (ew - 1)) - 1
    if e == (1 << ew) - 1:
        return None
    if e == 0:
        num, ex = m, 1 - bias - mw
    else:
        num, ex = (1 << mw) | m, e - bias - mw
    if sign:
        num = -num
    if ex >= 0:
        return num * (1 << ex), 1
    return num, 1 << (-ex)


def to_f64(b, fmt):
    """An encoding's value rounded to the nearest binary64 (exact for fp64; correctly rounded for fp256)."""
    if fmt == "fp64":
        return struct.unpack("<d", b)[0]
    from fractions import Fraction
    r = dec_int(b, fmt)
    if r is None:
        return float("nan")
    return float(Fraction(r[0], r[1]))


def plant_up(word_bytes):
    """One unit in the last place up (toward +infinity): +1 if the sign is clear, -1 if set (j_harness's)."""
    v = int.from_bytes(word_bytes, "little")
    top = 1 << (8 * len(word_bytes) - 1)
    v = v + 1 if not v & top else v - 1
    return v.to_bytes(len(word_bytes), "little")


# ------------------------------------------------------------------ runs files

def runs_parse(b):
    if len(b) < 32 or b[:4] != b"DBIR" or struct.unpack_from("<I", b, 4)[0] != 1:
        raise ValueError("not a DBIR version 1 runs file")
    esz, ncon, nscr, nst, nruns, nsh = struct.unpack_from("<6I", b, 8)
    off0 = 32 + 4 * nsh
    rec = 8 + esz + ncon * esz + nsh * esz
    if len(b) != off0 + nruns * rec:
        raise ValueError("a runs file whose length is not its header's")
    runs = []
    for r in range(nruns):
        o = off0 + r * rec
        nseg, tslot = struct.unpack_from("<2I", b, o)
        runs.append({"nseg": nseg, "tslot": tslot, "tenc": b[o + 8:o + 8 + esz],
                     "bank": b[o + 8 + esz:o + 8 + esz + ncon * esz],
                     "shared": b[o + 8 + esz + ncon * esz:o + rec], "off": o})
    return {"esz": esz, "ncon": ncon, "nscr": nscr, "nst": nst, "nruns": nruns, "nsh": nsh, "off0": off0,
            "rec": rec, "head": b[:off0], "runs": runs}


def piece_runs(hour_bytes, run_index, nseg, tenc_bytes):
    """A one-run runs file from run `run_index` of an hour's runs file: the same bank and shared values, nseg
    segments, and t's encoding at the piece's start. Every other byte is the source's."""
    p = runs_parse(hour_bytes)
    r = p["runs"][run_index]
    if len(tenc_bytes) != p["esz"]:
        raise ValueError("t's encoding is not esz bytes")
    head = bytearray(p["head"])
    struct.pack_into("<I", head, 24, 1)
    return bytes(head) + struct.pack("<2I", nseg, r["tslot"]) + tenc_bytes + r["bank"] + r["shared"]


# ------------------------------------------------------------------ records and the chain

def rec_size(n, esz):
    return 8 + n * NST * esz + n


def records(b, n, esz):
    """[(run, seg, offset of the states, offset of the lane bytes)] of a .seg.bin of n lanes."""
    rs = rec_size(n, esz)
    if len(b) % rs:
        raise ValueError("not whole records (%d bytes, records of %d)" % (len(b), rs))
    out = []
    for o in range(0, len(b), rs):
        r, s = struct.unpack_from("<2I", b, o)
        out.append((r, s, o + 8, o + 8 + n * NST * esz))
    return out


def rec_slice(b, n_all, esz, n, rec_index=0):
    """Record rec_index of a .seg.bin of n_all lanes, cut to its first n lanes (header, states, lane bytes)."""
    _r, _s, so, lo = records(b, n_all, esz)[rec_index]
    hdr = b[so - 8:so]
    return hdr + b[so:so + n * NST * esz] + b[lo:lo + n]


def chain_init(base, rec, n, nscr, esz, rec_index=-1):
    """The base INIT with each lane's state replaced by record rec_index's state (the last, by default)."""
    lane = nscr * esz
    if len(base) != n * lane:
        raise ValueError("the base INIT is not lanes x n_scratch x esz bytes")
    rr = records(rec, n, esz)
    _r, _s, so, _lo = rr[rec_index]
    out = bytearray(base)
    w = NST * esz
    for l in range(n):
        out[l * lane:l * lane + w] = rec[so + l * w:so + (l + 1) * w]
    return bytes(out)


def record_t(rec, n, esz, fmt, rec_index=-1):
    """Every lane's t in a record, as encodings (bytes); the set of distinct ones."""
    rr = records(rec, n, esz)
    _r, _s, so, _lo = rr[rec_index]
    w = NST * esz
    return {rec[so + l * w:so + l * w + esz] for l in range(n)}


def marks_count(mbytes, nscr, esz):
    m = 12 + nscr * esz + NST * esz
    if len(mbytes) % m:
        raise ValueError("not whole mark records")
    return len(mbytes) // m


def marks_list(mbytes, nscr, esz):
    m = 12 + nscr * esz + NST * esz
    out = []
    for o in range(0, len(mbytes), m):
        r, s, l = struct.unpack_from("<3I", mbytes, o)
        out.append((r, s, l, mbytes[o + 12:o + 12 + nscr * esz], mbytes[o + 12 + nscr * esz:o + m]))
    return out


def lanes_differ(a, b, n, esz):
    """Two .seg.bin files of n lanes, record by record: [(record, lane, 'state' | 'byte')]."""
    ra, rb = records(a, n, esz), records(b, n, esz)
    out = []
    if len(ra) != len(rb):
        out.append((-1, -1, "records %d / %d" % (len(ra), len(rb))))
    w = NST * esz
    for i in range(min(len(ra), len(rb))):
        (r1, s1, so1, lo1), (r2, s2, so2, lo2) = ra[i], rb[i]
        if (r1, s1) != (r2, s2):
            out.append((i, -1, "header"))
        for l in range(n):
            if a[so1 + l * w:so1 + (l + 1) * w] != b[so2 + l * w:so2 + (l + 1) * w]:
                out.append((i, l, "state"))
            if a[lo1 + l] != b[lo2 + l]:
                out.append((i, l, "byte"))
    return out


# ------------------------------------------------------------------ EXPECTED.sha256

def expected_read(path):
    out = {}
    with open(path, "r", encoding="ascii") as f:
        for ln in f:
            ln = ln.rstrip("\n")
            if not ln:
                continue
            h, rel = ln.split(None, 1)
            out[rel.strip().lstrip("*")] = h
    return out


def expected_check(folder, exp_name="EXPECTED.sha256"):
    """Every file listed carries its SHA-256, and no file under the folder is unlisted: (listed, bad, unlisted)."""
    exp = expected_read(os.path.join(folder, exp_name))
    bad = []
    for rel, h in sorted(exp.items()):
        p = os.path.join(folder, rel)
        if not os.path.isfile(p) or sha256_file(p) != h:
            bad.append(rel)
    have = set()
    for dp, _dn, fns in os.walk(folder):
        for fn in fns:
            rel = os.path.relpath(os.path.join(dp, fn), folder).replace("\\", "/")
            if rel != exp_name:
                have.add(rel)
    return len(exp), bad, sorted(have - set(exp))


def expected_write(folder, exp_name="EXPECTED.sha256"):
    """EXPECTED.sha256 over every file under folder but itself: "<sha256>  <relative path>", sorted; LF only."""
    lines = []
    for dp, _dn, fns in os.walk(folder):
        for fn in fns:
            p = os.path.join(dp, fn)
            rel = os.path.relpath(p, folder).replace("\\", "/")
            if rel == exp_name:
                continue
            lines.append((rel, sha256_file(p)))
    lines.sort()
    data = "".join("%s  %s\n" % (h, rel) for rel, h in lines).encode("ascii")
    write_new(os.path.join(folder, exp_name), data)
    return len(lines), sha256_bytes(data)
