"""q_replay.py - cft-debris DEBRIS-Q: the hourly replays of the v1.0 service (DEBRIS-Q's plan section 7), run by the
Windows companion (tests/q_win.py) on the desktop's software executor.

cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-Q, 2026-12-14. The comparison is
DEBRIS-N's lanes_differing (copied: states and lane bytes, byte for byte); the marks' replay is DEBRIS-P's replay_mark
(tests/p_harness.py, copied: cft_golden's interpreter, one step from the mark's pre-scratch, against its post state,
NaN equal to NaN of any payload); the draw is DEBRIS-P's rule (tests/q_lib.py draw_lanes).

THE REPLAY (fixed before any data):
- Each hour h of a track (its pieces 6h .. 6h + 5 all recorded), one piece drawn by random.Random("<seed>/<track>/<h>/
  piece").randrange(6), seed 20261214 (q_lib.REPLAY_SEED); its lanes: 16 drawn by random.Random("<seed>/<track>/<h>")
  from the others, plus lanes 0, kmax - 1, kmax and N - 1 (kmax the track's chunk, the card's lanes a call).
- The piece's INIT is rebuilt as the service built it (the base, or the base with piece p - 1's record's state, that
  record held to the manifest's SHA-256) and its runs file likewise (its hour's runs file, t at the piece's start); both
  must carry the manifest's SHA-256 for the piece (else the replay reports "inputs differ"). The drawn lanes' rows are
  run alone, in ascending order, by the desktop's n_run (DEBRIS-N's, the software executor, mingw64, cft-fp256
  9e8ff270's libcft) on the track's s = 1 image: 40 one-step segments, --keep-every 40, --depth 4096.
- EQUAL: n_run exits 0 and its one record's states and lane bytes equal the card's record's for every drawn lane, byte
  for byte, but for lanes the card marked in that piece (their difference waits for the marks' replay).
- EVERY MARK, always: each mark of every piece (run, segment, lane, pre-scratch, post state) replayed one step by
  cft_golden's interpreter from the pre-scratch with the run's bank values; EQUAL if every post word is the
  interpreter's (NaN against NaN of any payload equal).
- A difference raises an alert and marks the track's states from that piece on void for the checks; it does not stop
  the service.
"""
import json
import os
import struct
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h_lib as H  # noqa: E402
import m_lib as L  # noqa: E402
import q_lib as Q  # noqa: E402

SEG, PIECE_S, NSCR, DEPTH = 40, 600, 1759, 4096
GRAPHS = {}


def lanes_differing(a, sa, la, b, sb, lb, lanes_a, lanes_b, esz):
    """DEBRIS-N's n_harness.lanes_differing, copied: [(k, 'state' | 'byte')]"""
    w = L.NST * esz
    out = []
    for k, (x, y) in enumerate(zip(lanes_a, lanes_b)):
        if a[sa + x * w:sa + (x + 1) * w] != b[sb + y * w:sb + (y + 1) * w]:
            out.append((k, "state"))
        if a[la + x] != b[lb + y]:
            out.append((k, "byte"))
    return out


def stage_path(stage, rel):
    """a path the service wrote relative to its root ("in/...") as this host sees it"""
    return os.path.join(stage, rel[3:]) if rel.startswith("in/") else rel


def piece_inputs(svc, d, stage, root, rows, p):
    """(INIT bytes, runs bytes) of piece p, rebuilt as q_svc.py built them; rows: the track's manifest rows by piece."""
    base = L.read(stage_path(stage, d["base"]) if d["base"].startswith("in/") else os.path.join(root, d["base"]))
    if L.sha256_bytes(base) != d["base_sha256"]:
        raise RuntimeError("the base does not match service.json")
    if p == 0:
        init = base
    else:
        rec = L.read(os.path.join(root, rows[p - 1]["record"]))
        if L.sha256_bytes(rec) != rows[p - 1]["sha"]:
            raise RuntimeError("piece %d's record does not match the manifest" % (p - 1))
        init = L.chain_init(base, rec, d["lanes"], d["nscr"], d["esz"])
    h = p // 6
    hr = d["hours"][h]
    hb = L.read(stage_path(stage, hr["path"]))
    if L.sha256_bytes(hb) != hr["sha256"]:
        raise RuntimeError("hour %d's runs file does not match service.json" % h)
    tenc = L.to_bytes(L.enc_int(int(svc["t_s"]) + PIECE_S * p, d["fmt"]), d["fmt"])
    runs = L.piece_runs(hb, 0, SEG, tenc)
    return init, runs


def golden(fp256):
    sys.path.insert(0, os.path.join(fp256, "python"))
    from cft_golden import formats, lang, softfloat
    return lang, softfloat, {"fp64": formats.FP64, "fp256": formats.FP256}


def replay_mark(c, fmt, manifest, runs_b, pre, post, gold):
    """DEBRIS-P's replay_mark, copied for Z: the interpreter's state after one step from the mark's pre-scratch."""
    lang, sf, F = gold
    e = L.ESZ[fmt]
    src = os.path.join(c["repo"], "studies", "debris-p", "systems", "program-d20-LF.cftl")
    if fmt not in GRAPHS:
        GRAPHS[fmt] = lang.compile_text(L.read(src), os.path.basename(src), fmt).graph
    gph = GRAPHS[fmt]
    man = json.load(open(manifest, "rb"))
    lane_names = [x["name"] for x in man["scratch"]["layout"] if x["kind"] != "state"]
    if [x[0] for x in gph.lane] != lane_names:
        raise RuntimeError("the graph's lane params are not the manifest's order")
    q = L.runs_parse(runs_b)
    bank = q["runs"][0]["bank"]
    bankv = {}
    for bk in man["bank"]:
        if bk["kind"] == "param":
            bankv[bk["name"]] = int.from_bytes(bank[bk["slot"] * e:(bk["slot"] + 1) * e], "little")
    pw = [int.from_bytes(pre[i:i + e], "little") for i in range(0, len(pre), e)]
    qw = [int.from_bytes(post[i:i + e], "little") for i in range(0, len(post), e)]
    rr = lang.run(gph, [pw[:L.NST]], 1, lane_params=[pw[L.NST:]], param_bits=bankv)
    got = rr.states[0]
    fm = F[fmt]
    return all(x == y or (sf.is_nan(fm, x) and sf.is_nan(fm, y)) for x, y in zip(got, qw))


def replay_piece(c, svc, d, stage, root, rows, p, lanes, work, tag, plant=None):
    """The drawn lanes of piece p replayed and compared. Returns a dict: equal, diffs, inputs_ok, rc, wall, files."""
    t0 = time.time()
    init, runs = piece_inputs(svc, d, stage, root, rows, p)
    r = rows[p]
    inputs_ok = L.sha256_bytes(init) == r["init_sha"] and L.sha256_bytes(runs) == r["runs_sha"]
    out = {"piece": p, "lanes": lanes, "inputs_ok": inputs_ok, "equal": False, "diffs": [], "rc": None}
    if not inputs_ok:
        out["why"] = "inputs differ from the manifest's"
        return out
    lb = d["nscr"] * d["esz"]
    sub = b"".join(init[l * lb:(l + 1) * lb] for l in lanes)
    os.makedirs(work, exist_ok=True)
    pre = os.path.join(work, tag)
    ip, rp = pre + ".init.bin", pre + ".runs.bin"
    H.write_new(ip, sub)
    H.write_new(rp, runs)
    img = stage_path(stage, d["image"])
    if L.sha256_file(img) != d["image_sha256"]:
        raise RuntimeError("the image does not match service.json")
    argv = [c["nrun"], "run", "--image", img, "--runs", rp, "--init", ip, "--lanes", str(len(lanes)), "--depth",
            str(DEPTH), "--seg-steps", "1", "--keep-every", str(SEG), "--out", pre]
    with open(pre + ".stdout.txt", "xb") as fo:
        rc = subprocess.call(argv, stdout=fo, stderr=subprocess.STDOUT)
    out["rc"] = rc
    if rc != 0:
        out["why"] = "n_run exit %d" % rc
        return out
    card = L.read(os.path.join(root, r["record"]))
    if L.sha256_bytes(card) != r["sha"]:
        raise RuntimeError("piece %d's record does not match the manifest" % p)
    if plant is not None:
        card = bytearray(card)
        _r, _s, so, _lo = L.records(bytes(card), d["lanes"], d["esz"])[0]
        o = so + plant * L.NST * d["esz"] + d["esz"]
        card[o:o + d["esz"]] = L.plant_up(bytes(card[o:o + d["esz"]]))
        card = bytes(card)
        out["planted"] = "lane %d's x one unit up in the card's record (a control)" % plant
    rep = L.read(pre + ".seg.bin")
    cr = L.records(card, d["lanes"], d["esz"])
    rr = L.records(rep, len(lanes), d["esz"])
    if len(cr) != 1 or len(rr) != 1 or cr[0][:2] != rr[0][:2]:
        out["why"] = "records: card %s, replay %s" % ([x[:2] for x in cr], [x[:2] for x in rr])
        return out
    marked = set()
    if r["marked"]:
        for (_r, _s, l, _pre, _post) in L.marks_list(L.read(os.path.join(root, r["marks"])), d["nscr"], d["esz"]):
            marked.add(l)
    diffs = lanes_differing(card, cr[0][2], cr[0][3], rep, rr[0][2], rr[0][3], lanes, list(range(len(lanes))), d["esz"])
    hard = [(lanes[k], kind) for k, kind in diffs if lanes[k] not in marked]
    out["diffs"] = hard
    out["pending_marked"] = [(lanes[k], kind) for k, kind in diffs if lanes[k] in marked]
    out["equal"] = not hard
    out["wall"] = time.time() - t0
    out["replay_sha256"] = L.sha256_bytes(rep)
    return out


def replay_marks(c, d, stage, root, rows, p, manifest, gold, runs_b):
    """Every mark of piece p: [(run, seg, lane, equal)]"""
    r = rows[p]
    mk = L.read(os.path.join(root, r["marks"]))
    if L.sha256_bytes(mk) != r["marks_sha"]:
        raise RuntimeError("piece %d's marks do not match the manifest" % p)
    out = []
    for (rr, ss, ll, pre, post) in L.marks_list(mk, d["nscr"], d["esz"]):
        out.append((rr, ss, ll, replay_mark(c, d["fmt"], manifest, runs_b, pre, post, gold)))
    return out


def selftest_mark(c, svc, d, stage, root, rows, manifest, gold, work, tag):
    """The marks' replay held to the executor first (DEBRIS-P's replay_selftest, for a track): lanes 0 and 1 of piece 0,
    one step from T_s on the desktop's n_run (--keep-every 1, one one-step segment); the interpreter's step from each
    lane's INIT row with the run's shared values set must equal the first record. Returns [(lane, equal, CPU s)]."""
    init, runs = piece_inputs(svc, d, stage, root, rows, 0)
    e = d["esz"]
    q = L.runs_parse(runs)
    one = L.piece_runs(runs, 0, 1, q["runs"][0]["tenc"])
    lb = d["nscr"] * e
    os.makedirs(work, exist_ok=True)
    pre = os.path.join(work, tag)
    H.write_new(pre + ".init.bin", init[:2 * lb])
    H.write_new(pre + ".runs.bin", one)
    argv = [c["nrun"], "run", "--image", stage_path(stage, d["image"]), "--runs", pre + ".runs.bin", "--init",
            pre + ".init.bin", "--lanes", "2", "--depth", str(DEPTH), "--seg-steps", "1", "--keep-every", "1", "--out", pre]
    with open(pre + ".stdout.txt", "xb") as fo:
        rc = subprocess.call(argv, stdout=fo, stderr=subprocess.STDOUT)
    if rc:
        return [(0, False, 0.0), (1, False, 0.0)]
    seg = L.read(pre + ".seg.bin")
    shv = q["runs"][0]["shared"]
    shslots = struct.unpack_from("<%dI" % q["nsh"], runs, 32)
    _r, _s, so, _lo = L.records(seg, 2, e)[0]
    out = []
    for ln in (0, 1):
        pw = bytearray(init[ln * lb:(ln + 1) * lb])
        for i, sl in enumerate(shslots):
            pw[sl * e:(sl + 1) * e] = shv[i * e:(i + 1) * e]
        post = seg[so + ln * L.NST * e:so + (ln + 1) * L.NST * e]
        t0 = time.process_time()
        ok = replay_mark(c, d["fmt"], manifest, one, bytes(pw), post, gold)
        out.append((ln, ok, time.process_time() - t0))
    return out
