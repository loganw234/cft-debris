"""m_stage.py - cft-debris DEBRIS-M: the stages of the GPU tracks, on the desktop.

cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-M, 2026-11-24. It fills the program's
values by DEBRIS-I's route, unchanged (tests/i_harness.py's Program, program_runs_spec, m1_frames, lanes_init and enc,
with tests/i_vals.py), and lays out folders as DEBRIS-J's tests/j_harness.py stage did (cft-debris's own, MIT).

usage: python -I -B tests/m_stage.py <mode> --cfg CFG.json [options]
  CFG.json names every path: repo, scratch, fp256 (the extracted archive 9e8ff270), downloads, frame_table, bin (m1i),
  img40 and img1 (the program's images at s = 40 and s = 1), ledger, py. No path is written in this script.
modes:
  card  --run R           the card's run folder <ledger>/debris-m/gpu-stage/R/in (new): the code, the archive, the
                          images, the weekend's 360 pieces a format, M2's inputs, plan.json, EXPECTED.sha256
  m1    --run R           M1's desktop stage <ledger>/debris-m/desktop/m1stage-R/in (new)
  base  --seed S [--exclude FILE] --tag T
                          the G tracks' base INIT from a seed file: <ledger>/debris-m/gpu-base/T (new)

THE PIECES (DEBRIS-M's plan, "Time, blocks and pieces"): the program keeps DEBRIS-I's hourly blocks, each fitted over its
own hour by program_runs_spec with 6 segments of 40 steps (an hour; at s = 1 that is 240 one-step segments), and each
hour is cut into six pieces of 40 one-step segments: piece p of the hour starting at T0 is one run with the hour's bank
and shared values, t's encoding at T0 + 600 p, and 40 segments. Only the segment count and t differ between the six.
"""
import argparse
import json
import os
import shutil
import struct
import sys
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i_lib  # noqa: E402
import m_lib as L  # noqa: E402

SCRIPT = os.path.abspath(__file__)
MODULES = [os.path.join(HERE, m) for m in ("m_lib.py", "i_lib.py", "i_harness.py", "i_vals.py")]
FMTS = ("fp64", "fp256")
T_S_M = L.T_S_M                 # 3,718,800 s: 2026-11-28 01:00:00 TDB (the plan's T_s)
T_S_H = L.T_S_H                 # 2,933,400 s: DEBRIS-H's T_s, 2026-11-18 22:50:00 TDB
HOURS_M = L.HOURS_M             # the plan's span, decision 7(a)
NSEG_PIECE = 40                 # one-step segments a piece
EXCLUDE_J3 = 1595               # J3's lanes: DEBRIS-H's seed less this index
CM3_LANE, CM3_WORD = 21, 1      # C-M3: lane 21's x one ulp up, binary256 (C-J1's lane and word)
ARCHIVE_SHA = "7814576d5d4d23fa4c1797553a32cd19b4e1d4c8f2d67fb7faecc9cfecb1c4bb"
IMG_SHA = {("fp64", 40): "d0a6558b12bf62070b38cf5dee715c9978a4eb68258cc2b74e499f5acbcd53b3",   # DEBRIS-I's
           ("fp256", 40): "974d6760c68399df1a4f1c93d5027c41e3f1d6eecb926ade0d0c52181c79f7d9",
           ("fp64", 1): "b7be3a3dba3068a363bbfbff42370294ddab5cfed38c5d32175732069ce63d23",    # DEBRIS-J's (J3's)
           ("fp256", 1): "e0ea920af60138105d10d225a574d5eec4e3e153ba250df613e0f06849413f5d"}
CARD_TESTS = ("m_gsvc.py", "m_lib.py", "m_card.py", "h_lib.py", "i_lib.py", "j_run.c", "build_j.sh", "m_build.sh",
              "m_gpu.sh")


def cfg_load(path):
    c = json.load(open(path, "rb"))
    for k in ("repo", "scratch", "fp256", "downloads", "frame_table", "bin", "img40", "img1", "ledger", "py"):
        if k not in c:
            raise SystemExit("cfg: %s missing" % k)
    c["img"] = c["img40"]
    c["work"] = os.path.join(c["scratch"], "work")
    # a CFG may send a development run's logs and outputs elsewhere (the runs of record use these defaults)
    c["logs"] = c.get("logs") or os.path.join(c["repo"], "studies", "debris-m", "logs")
    c["kept"] = c.get("kept") or os.path.join(c["repo"], "studies", "debris-m", "scripts")
    c["dm"] = c.get("dm") or os.path.join(c["ledger"], "debris-m")
    c["systems"] = os.path.join(c["repo"], "studies", "debris-i", "systems")
    for k in ("work", "logs", "kept"):
        os.makedirs(c[k], exist_ok=True)
    return c


def redact(cfg, s):
    s = str(s)
    for k, tok in sorted((("ledger", "<ledger>"), ("repo", "<repo>"), ("scratch", "<scratch>"),
                          ("downloads", "<downloads>")), key=lambda x: -len(cfg[x[0]])):
        for form in (cfg[k], cfg[k].replace("\\", "/"), cfg[k].replace("/", "\\")):
            s = s.replace(form, tok)
    return s


# ------------------------------------------------------------------ the program at a format (DEBRIS-I's route)

def program(cfg, fmt, log):
    """DEBRIS-I's Program for the degree-7 program at fmt, from the s = 40 image's manifest and bank; the s = 1 image
    is asserted to carry the same bank and layout (DEBRIS-J's E1), and both images to have the recorded SHA-256."""
    import i_harness as I
    stem = "program-d7-%s" % fmt
    src = os.path.join(cfg["systems"], stem + ".cftl")
    info = json.load(open(src + ".json", "rb"))
    man40 = json.load(open(os.path.join(cfg["img40"], stem + ".manifest.json"), "rb"))
    man1 = json.load(open(os.path.join(cfg["img1"], stem + ".manifest.json"), "rb"))
    ok = True
    for s, d in ((40, cfg["img40"]), (1, cfg["img1"])):
        h = L.sha256_file(os.path.join(d, stem + ".cftp"))
        ok &= log.check(h == IMG_SHA[(fmt, s)], "image %s at s = %d: SHA-256 %s, the recorded one (%s)" % (
            stem, s, h, "DEBRIS-I's" if s == 40 else "J3's"))
    same = (man40["bank"] == man1["bank"] and man40["scratch"] == man1["scratch"] and
            L.read(os.path.join(cfg["img40"], stem + ".bank")) == L.read(os.path.join(cfg["img1"], stem + ".bank")))
    ok &= log.check(same, "%s: the s = 1 image's bank, bank layout and scratch layout are the s = 40 image's" % stem)
    if not ok:
        raise SystemExit("the images are not the recorded ones")
    prog = I.Program(cfg, src, info, man40, fmt, stem)
    names = [e["name"] for e in man40["scratch"]["layout"] if e["kind"] == "state"]
    if names != ["t", "x", "y", "z", "vx", "vy", "vz"] or prog.nstate != L.NST:
        raise SystemExit("the state is not t, x, y, z, vx, vy, vz")
    return prog


def hour_spec(prog, T0):
    """The hour starting at T0: DEBRIS-I's program_runs_spec with 6 segments of 40 steps (the fit over T0 .. T0 +
    3600, DE421's sub-interval at T0)."""
    import i_harness as I
    return I.program_runs_spec(prog, [Fraction(T0)], 6)[0]


def hour_runs_bytes(prog, spec, nseg):
    """The hour as a one-run runs file of nseg segments (i_vals.write_runs's bytes, built in memory)."""
    shared_names = [nm for nm in prog.lane_names if nm in spec["shared"]]
    shared = [prog.scr_slot[nm] for nm in shared_names]
    out = bytearray(b"DBIR")
    out += struct.pack("<7I", 1, prog.esz, prog.nconst, prog.nscr, prog.nstate, 1, len(shared))
    out += struct.pack("<%dI" % len(shared), *shared)
    out += struct.pack("<2I", nseg, prog.scr_slot["t"])
    out += spec["t_enc"].to_bytes(prog.esz, "little") + spec["bank"]
    for nm in shared_names:
        out += spec["shared"][nm].to_bytes(prog.esz, "little")
    return bytes(out)


def pieces_of_hour(prog, spec, fmt):
    """The hour's six pieces: [(p, T0 + 600 p, runs bytes)], t's encoding asserted equal by two routes."""
    import i_harness as I
    hb = hour_runs_bytes(prog, spec, NSEG_PIECE)
    out = []
    for p in range(6):
        T = spec["T0"] + 600 * p
        e1 = I.enc(prog, T)
        e2 = L.enc_int(int(T), fmt)
        if e1 != e2:
            raise SystemExit("t's encoding at %s differs by the two routes" % T)
        out.append((p, T, L.piece_runs(hb, 0, NSEG_PIECE, L.to_bytes(e1, fmt))))
    return out


def where_text(where):
    return " ".join("%s rec %d sub %d [%s, %s]" % (k, w[0], w[1], w[2], w[3]) for k, w in sorted(where.items()))


# ------------------------------------------------------------------ mode card

CARD_CRIT = """card: the card's run folder in/ (written once: refused if it exists), every file in in/EXPECTED.sha256.
 C1 the images at s = 1 and s = 40 carry the recorded SHA-256 (DEBRIS-I's, J3's), and the s = 1 image's bank and layout
    are the s = 40 image's; the archive is 9e8ff270's (7814576d...); no staged script holds a CR byte;
 C2 the weekend's blocks: 60 hours from T_s = 3,718,800 s (2026-11-28 01:00:00 TDB), each by program_runs_spec with 6
    segments of 40 steps; DE421's sub-interval chosen at each hour's start holds the whole hour for the Sun, the Moon and
    the EMB (no block crosses a boundary);
 C3 each hour cut into 6 pieces of 40 one-step segments: every piece of an hour carries the hour's bank and shared
    values, byte for byte, and t at T0 + 600 p (one route: i_harness.enc, the other: m_lib.enc_int, equal);
 C4 M2's inputs: J3's first hour (run 0 of DEBRIS-J's staged day-<fmt>-s1.runs.bin) cut into 6 pieces the same way
    (each piece's bank and shared bytes asserted equal to J3's run 0's); J3's lanes (DEBRIS-J's staged base less seed
    index 1595, 2,687 lanes) with their SHA-256 asserted equal to J3's prov's INIT; J3's first 6 records cut from its
    .seg.bin (each record (0, 40 k)); C-M3's INIT (binary256: one lane's x one ulp up, the lane the first from 21 up
    whose plant survives piece 0 on the desktop's executor, by one-lane runs planted and not)."""


def mode_card(cfg, a):
    root = os.path.join(cfg["dm"], "gpu-stage", a.run)
    ind = os.path.join(root, "in")
    if os.path.exists(root):
        raise SystemExit("%s exists: stage writes a new folder only" % redact(cfg, root))
    # the staged scripts that write logs on the card (m_gsvc.py, m_card.py) are kept by their hash with this log
    log = i_lib.Log(cfg["logs"], "stage_card", SCRIPT, [CARD_CRIT], keep_dir=cfg["kept"],
                    modules=MODULES + [os.path.join(HERE, n) for n in CARD_TESTS if n.endswith(".py") and n not in
                                       ("m_lib.py", "i_lib.py")])
    cpu = i_lib.Cpu("stage_card", os.path.join(cfg["scratch"], "cpu.tsv"))
    # tests
    for n in CARD_TESTS:
        b = L.read(os.path.join(HERE, n))
        if b"\r" in b:
            raise SystemExit("tests/%s holds a CR byte" % n)
        L.write_new(os.path.join(ind, "tests", n), b)
    log.check(True, "C1 tests: %s (no CR byte in any)" % ", ".join(
        "%s %s" % (n, L.sha256_file(os.path.join(ind, "tests", n))[:16]) for n in CARD_TESTS))
    tp = os.path.join(cfg["ledger"], "tools", "cft-fp256-9e8ff270.tar")
    log.check(L.sha256_file(tp) == ARCHIVE_SHA, "C1 the archive is 9e8ff270's (%s)" % ARCHIVE_SHA[:16])
    shutil.copyfile(tp, os.path.join(ind, "cft-fp256-9e8ff270.tar"))
    shutil.copyfile(os.path.join(cfg["downloads"], "tai-utc.dat", "tai-utc.dat"), os.path.join(ind, "tai-utc.dat"))
    plan = {"round": "DEBRIS-M", "run": a.run, "T_s": T_S_M, "T_s_label": "2026-11-28T01:00:00 TDB", "hours": HOURS_M,
            "pieces": 6 * HOURS_M, "nseg_piece": NSEG_PIECE, "s": 1, "depth": 512, "keep_every": 40,
            "warmup_lanes": 8, "abort_ms": 1000, "formats": {}, "m2": {"T_s": T_S_H, "pieces": 6, "formats": {}}}
    for fmt in FMTS:
        prog = program(cfg, fmt, log)
        rel_img = "img/s1/program-d7-%s.cftp" % fmt
        L.write_new(os.path.join(ind, rel_img), L.read(os.path.join(cfg["img1"], "program-d7-%s.cftp" % fmt)))
        F = {"image": rel_img, "image_sha256": IMG_SHA[(fmt, 1)], "esz": prog.esz, "nscr": prog.nscr,
             "nst": prog.nstate, "nconst": prog.nconst, "runs": "runs/%s/p%%04d.runs.bin" % fmt, "piece_sha256": [],
             "hour_bank_sha256": [], "hour_shared_sha256": [], "bc_slot": prog.scr_slot["bc"],
             "t_slot": prog.scr_slot["t"]}
        bad3 = 0
        for h in range(HOURS_M):
            T0 = T_S_M + 3600 * h
            spec = hour_spec(prog, T0)
            whole = all(w[2] <= T0 and T0 + 3600 <= w[3] for w in spec["where"].values())
            if not whole:
                log.check(False, "C2 %s hour %d: a DE421 sub-interval ends inside the block: %s" % (
                    fmt, h, where_text(spec["where"])))
            if h in (0, HOURS_M - 1) or not whole:
                log.w("%s hour %d (t = %d s): DE421 %s; fit over %s to %s, tc %s" % (
                    fmt, h, T0, where_text(spec["where"]), spec["fit"]["T0"], spec["fit"]["T1"], spec["fit"]["tc"]))
            F["hour_bank_sha256"].append(L.sha256_bytes(spec["bank"]))
            hb = hour_runs_bytes(prog, spec, NSEG_PIECE)
            hp = L.runs_parse(hb)["runs"][0]
            F["hour_shared_sha256"].append(L.sha256_bytes(hp["shared"]))
            for p, T, b in pieces_of_hour(prog, spec, fmt):
                q = L.runs_parse(b)["runs"][0]
                bad3 += not (q["bank"] == hp["bank"] and q["shared"] == hp["shared"] and q["nseg"] == NSEG_PIECE and
                             q["tenc"] == L.to_bytes(L.enc_int(int(T), fmt), fmt))
                rel = F["runs"] % (6 * h + p)
                L.write_new(os.path.join(ind, rel), b)
                F["piece_sha256"].append(L.sha256_bytes(b))
        log.check(True, "C2 %s: 60 hourly blocks fitted, each within its DE421 sub-intervals (a FAIL line above if not)"
                  % fmt)
        log.check(bad3 == 0 and len(F["piece_sha256"]) == 6 * HOURS_M,
                  "C3 %s: %d pieces, each with its hour's bank and shared values and t at T0 + 600 p (%d bad)" % (
                      fmt, len(F["piece_sha256"]), bad3))
        plan["formats"][fmt] = F
        # M2's inputs
        jst = os.path.join(cfg["ledger"], "debris-j", "gpu-stage", "r1", "in")
        jplan = json.load(open(os.path.join(jst, "plan.json"), "rb"))
        day = L.read(os.path.join(jst, jplan["i3"]["runs"][fmt]["1"]))
        dp = L.runs_parse(day)
        r0 = dp["runs"][0]
        bad4 = 0
        M = {"runs": "m2/runs/%s/p%%04d.runs.bin" % fmt, "piece_sha256": [], "j3_run0_bank_sha256": L.sha256_bytes(r0["bank"])}
        for p in range(6):
            b = L.piece_runs(day, 0, NSEG_PIECE, L.to_bytes(L.enc_int(T_S_H + 600 * p, fmt), fmt))
            q = L.runs_parse(b)["runs"][0]
            bad4 += not (q["bank"] == r0["bank"] and q["shared"] == r0["shared"])
            L.write_new(os.path.join(ind, M["runs"] % p), b)
            M["piece_sha256"].append(L.sha256_bytes(b))
        base = L.read(os.path.join(jst, jplan["base"][fmt]["path"]))
        lane = jplan["base"][fmt]["lane_bytes"]
        order = [i for i in range(2688) if i != EXCLUDE_J3]
        init = b"".join(base[i * lane:(i + 1) * lane] for i in order)
        ih = L.sha256_bytes(init)
        L.write_new(os.path.join(ind, "m2", "init-%s.bin" % fmt), init)
        jprov = L.read(os.path.join(cfg["ledger"], "debris-j", "gpu", "r1", "out", "j3.001",
                                    "j3-%s.prov.txt" % fmt)).decode("ascii")
        prov_init = [ln.split()[3] for ln in jprov.splitlines() if ln.startswith("init ")][0]
        jseg = L.read(os.path.join(cfg["ledger"], "debris-j", "gpu", "r1", "out", "j3.001", "j3-%s.seg.bin" % fmt))
        rs = L.rec_size(len(order), prog.esz)
        heads = [struct.unpack_from("<2I", jseg, k * rs) for k in range(6)]
        L.write_new(os.path.join(ind, "m2", "j3ref-%s.seg.bin" % fmt), jseg[:6 * rs])
        log.check(bad4 == 0 and ih == prov_init and heads == [(0, 40 * (k + 1)) for k in range(6)],
                  "C4 %s: M2's 6 pieces carry J3's run 0's bank (%s) and shared values (%d bad); J3's INIT %s (J3's "
                  "prov: %s); J3's first 6 records %s" % (fmt, M["j3_run0_bank_sha256"][:16], bad4, ih[:16],
                                                           prov_init[:16], heads))
        M.update({"init": "m2/init-%s.bin" % fmt, "init_sha256": ih, "lanes": len(order),
                  "j3ref": "m2/j3ref-%s.seg.bin" % fmt, "j3ref_records": 6})
        if fmt == "fp256":
            cl, probe = cm3_lane(cfg, ind, a.run, init, lane, prog.esz, log)
            o = cl * lane + CM3_WORD * prog.esz
            pl = bytearray(init)
            pl[o:o + prog.esz] = L.plant_up(init[o:o + prog.esz])
            L.write_new(os.path.join(ind, "m2", "cm3-init-fp256.bin"), bytes(pl))
            M["cm3"] = {"init": "m2/cm3-init-fp256.bin", "lane": cl, "word": CM3_WORD, "probe": probe}
        plan["m2"]["formats"][fmt] = M
    plan["m2"]["exclude"] = EXCLUDE_J3
    with open(os.path.join(ind, "plan.json"), "x", encoding="ascii", newline="\n") as f:
        json.dump(plan, f, indent=1, sort_keys=True)
    n, eh = L.expected_write(ind)
    tot = sum(os.path.getsize(os.path.join(dp_, fn)) for dp_, _dn, fns in os.walk(ind) for fn in fns)
    log.w("staged %d files and EXPECTED.sha256 (%s), %d bytes, in <ledger>/debris-m/gpu-stage/%s/in; plan.json %s" % (
        n, eh, tot, a.run, L.sha256_file(os.path.join(ind, "plan.json"))))
    cpu.close()
    sys.exit(1 if log.close() else 0)


def cm3_lane(cfg, ind, run, init, lane_b, esz, log):
    """C-M3's lane, by a rule fixed before any card run: from lane 21 (C-J1's) up, the first lane whose x one unit in
    the last place up survives M2's piece 0 at binary256 on the desktop's executor (one-lane j_run runs from J3's INIT,
    planted and not, whose end states must differ). A one-ulp plant can be rounded away: lane 21's x grows across a
    binade in the piece (the scratch probe of 2026-11-24 08:43)."""
    import subprocess
    jrun = os.path.join(cfg["jbuild"], "j_run.exe")
    img = os.path.join(ind, "img", "s1", "program-d7-fp256.cftp")
    runs = os.path.join(ind, "m2", "runs", "fp256", "p0000.runs.bin")
    wd = os.path.join(cfg["work"], "cm3probe-%s" % run)
    os.makedirs(wd)
    probe = []
    for ln in range(CM3_LANE, 64):
        st = {}
        for planted in (0, 1):
            row = bytearray(init[ln * lane_b:(ln + 1) * lane_b])
            if planted:
                o = CM3_WORD * esz
                row[o:o + esz] = L.plant_up(bytes(row[o:o + esz]))
            ip = os.path.join(wd, "l%d-p%d.init.bin" % (ln, planted))
            L.write_new(ip, bytes(row))
            pre = os.path.join(wd, "l%d-p%d" % (ln, planted))
            r = subprocess.run([jrun, "run", "--image", img, "--runs", runs, "--init", ip, "--lanes", "1", "--depth", "512",
                                "--out", pre, "--seg-steps", "1", "--keep-every", "40"], capture_output=True)
            if r.returncode:
                raise SystemExit("C-M3's probe: j_run exit %d" % r.returncode)
            st[planted] = L.read(pre + ".seg.bin")[8:8 + L.NST * esz]
        differs = [i for i in range(L.NST) if st[0][i * esz:(i + 1) * esz] != st[1][i * esz:(i + 1) * esz]]
        probe.append({"lane": ln, "words_differing": differs})
        log.w("C-M3's probe: lane %d, x one ulp up: the state words differing at piece 0's end on the executor: %s" % (
            ln, differs or "none (the plant is rounded away)"))
        if differs:
            return ln, probe
    raise SystemExit("C-M3's probe: no lane from 21 to 63 carries the plant")


# ------------------------------------------------------------------ mode m1

M1S_CRIT = """m1: M1's desktop stage (written once), every file in in/EXPECTED.sha256.
 S1 the images as card's C1;
 S2 DEBRIS-H's first 4 hours from its T_s (2,933,400 s), each by program_runs_spec with 6 segments of 40 steps (this
    script's route), equal byte for byte to runs 0 to 3 of DEBRIS-I's staged I3 runs file (bank, shared values, t);
 S3 the 24 pieces cut from them as card's C3; the reference runs file: runs 0 to 3 of DEBRIS-J's staged
    day-<fmt>-s1.runs.bin (4 runs of 240 one-step segments), asserted to carry the same banks;
 S4 the 64 lanes: DEBRIS-I's I3 sample in batch order, their INIT made here by i_harness.lanes_init from DEBRIS-H's
    seed, equal byte for byte to DEBRIS-J's staged init64-<fmt>.bin (DEBRIS-I's 8 batch files joined)."""


def mode_m1(cfg, a):
    import i_harness as I
    root = os.path.join(cfg["dm"], "desktop", "m1stage-%s" % a.run)
    ind = os.path.join(root, "in")
    if os.path.exists(root):
        raise SystemExit("%s exists" % redact(cfg, root))
    log = i_lib.Log(cfg["logs"], "stage_m1", SCRIPT, [M1S_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    cpu = i_lib.Cpu("stage_m1", os.path.join(cfg["scratch"], "cpu.tsv"))
    ist = os.path.join(cfg["ledger"], "debris-i", "box-stage", "r1", "in", "i3")
    iplan = json.load(open(os.path.join(ist, "plan.json"), "rb"))
    jst = os.path.join(cfg["ledger"], "debris-j", "gpu-stage", "r1", "in")
    jplan = json.load(open(os.path.join(jst, "plan.json"), "rb"))
    seed = os.path.join(cfg["ledger"], "debris-h", "box", "r2", "seed", "seed1.txt")
    import i_vals as V
    rows = V.read_seed(seed)
    sel = [i for bt in iplan["batches"] for i in bt["idx"]]
    plan = {"round": "DEBRIS-M", "stage": "m1", "T_s": T_S_H, "hours": 4, "pieces": 24, "nseg_piece": NSEG_PIECE, "s": 1,
            "depth": 512, "lanes": len(sel), "seed_idx": sel, "formats": {}}
    shutil.copyfile(os.path.join(cfg["downloads"], "tai-utc.dat", "tai-utc.dat"), os.path.join(_mk(ind), "tai-utc.dat"))
    for fmt in FMTS:
        prog = program(cfg, fmt, log)
        rel_img = "img/s1/program-d7-%s.cftp" % fmt
        L.write_new(os.path.join(ind, rel_img), L.read(os.path.join(cfg["img1"], "program-d7-%s.cftp" % fmt)))
        ir = L.runs_parse(L.read(os.path.join(ist, iplan["runs"][fmt])))
        F = {"image": rel_img, "image_sha256": IMG_SHA[(fmt, 1)], "esz": prog.esz, "nscr": prog.nscr, "nst": prog.nstate,
             "runs": "runs/%s/p%%04d.runs.bin" % fmt, "piece_sha256": [], "hour_bank_sha256": [], "hour_shared_sha256": []}
        bad2 = bad3 = 0
        for h in range(4):
            T0 = T_S_H + 3600 * h
            spec = hour_spec(prog, T0)
            mine = L.runs_parse(hour_runs_bytes(prog, spec, 6))["runs"][0]
            ref = ir["runs"][h]
            same = mine["bank"] == ref["bank"] and mine["shared"] == ref["shared"] and mine["tenc"] == ref["tenc"]
            bad2 += not same
            log.w("%s hour %d: DE421 %s; bank %s, DEBRIS-I's run %d's %s: %s" % (
                fmt, h, where_text(spec["where"]), L.sha256_bytes(mine["bank"])[:16], h,
                L.sha256_bytes(ref["bank"])[:16], "equal (bank, shared, t)" if same else "DIFFERENT"))
            F["hour_bank_sha256"].append(L.sha256_bytes(spec["bank"]))
            hb = hour_runs_bytes(prog, spec, NSEG_PIECE)
            hp = L.runs_parse(hb)["runs"][0]
            F["hour_shared_sha256"].append(L.sha256_bytes(hp["shared"]))
            for p, T, b in pieces_of_hour(prog, spec, fmt):
                q = L.runs_parse(b)["runs"][0]
                bad3 += not (q["bank"] == hp["bank"] and q["shared"] == hp["shared"])
                L.write_new(os.path.join(ind, F["runs"] % (6 * h + p)), b)
                F["piece_sha256"].append(L.sha256_bytes(b))
        log.check(bad2 == 0, "S2 %s: 4 hours, this route's banks, shared values and t equal DEBRIS-I's runs 0 to 3 (%d "
                  "differ)" % (fmt, bad2))
        day = L.read(os.path.join(jst, jplan["i3"]["runs"][fmt]["1"]))
        dp = L.runs_parse(day)
        head = bytearray(dp["head"])
        struct.pack_into("<I", head, 24, 4)
        ref4 = bytes(head) + day[dp["off0"]:dp["off0"] + 4 * dp["rec"]]
        r4 = L.runs_parse(ref4)
        okr = all(r4["runs"][h]["nseg"] == 240 and L.sha256_bytes(r4["runs"][h]["bank"]) == F["hour_bank_sha256"][h]
                  for h in range(4))
        L.write_new(os.path.join(ind, "ref", "day4-%s.runs.bin" % fmt), ref4)
        log.check(bad3 == 0 and okr, "S3 %s: 24 pieces with their hours' banks (%d bad); the reference: 4 runs of 240 "
                  "segments carrying the same banks (%s)" % (fmt, bad3, okr))
        F["ref_runs"] = "ref/day4-%s.runs.bin" % fmt
        mine = b"".join(L.to_bytes(w, fmt) for ln in I.lanes_init(prog, [(rows[i][0], rows[i][1], rows[i][2], rows[i][3])
                                                                   for i in sel], Fraction(rows[0][1])) for w in ln)
        j64 = L.read(os.path.join(jst, jplan["i3"]["init64"][fmt]))
        log.check(mine == j64 and len(mine) == 64 * prog.nscr * prog.esz,
                  "S4 %s: the 64 lanes' INIT by lanes_init equals DEBRIS-J's init64 (%s): %s" % (
                      fmt, L.sha256_bytes(j64)[:16], mine == j64))
        L.write_new(os.path.join(ind, "base", "base-%s.init.bin" % fmt), mine)
        F["base"] = "base/base-%s.init.bin" % fmt
        F["base_sha256"] = L.sha256_bytes(mine)
        plan["formats"][fmt] = F
    with open(os.path.join(ind, "plan.json"), "x", encoding="ascii", newline="\n") as f:
        json.dump(plan, f, indent=1, sort_keys=True)
    n, eh = L.expected_write(ind)
    log.w("staged %d files and EXPECTED.sha256 (%s) in <ledger>/debris-m/desktop/m1stage-%s/in" % (n, eh, a.run))
    cpu.close()
    sys.exit(1 if log.close() else 0)


def _mk(d):
    os.makedirs(d, exist_ok=True)
    return d


# ------------------------------------------------------------------ mode base

BASE_CRIT = """base: the G tracks' base INIT from a seed file (DEBRIS-H's format: idx cat flags T_s x y z vx vy vz bc cram),
written once to <ledger>/debris-m/gpu-base/<tag>/ with lanes.json and EXPECTED.sha256.
 B1 the seed's indices run 0, 1, 2, ...; one T_s for every object, and it is the plan's (3,718,800 s, 2026-11-28
    01:00:00 TDB) unless --ts-any (tests only);
 B2 the lanes: the seed's objects in index order, less those the screen logged (--exclude: m_screen.py's list), each
    exclusion counted; every index excluded is in the seed;
 B3 each lane's INIT by DEBRIS-I's route (i_harness.lanes_init: t = T_s, the state, bc; the shared lane params 0) at
    binary64 and binary256, equal byte for byte to the standard library's route (exact widening of the binary64 values,
    DEBRIS-J's init_row); 210 words a lane."""


def mode_base(cfg, a):
    import i_harness as I
    import i_vals as V
    out = os.path.join(cfg["dm"], "gpu-base", a.tag)
    if os.path.exists(out):
        raise SystemExit("%s exists" % redact(cfg, out))
    log = i_lib.Log(cfg["logs"], "stage_base", SCRIPT, [BASE_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    cpu = i_lib.Cpu("stage_base", os.path.join(cfg["scratch"], "cpu.tsv"))
    rows = V.read_seed(a.seed)
    tss = {r[1] for r in rows}
    ts = tss.pop() if len(tss) == 1 else None
    ok1 = ts is not None and (a.ts_any or ts == float(T_S_M))
    log.check(ok1, "B1 seed sha256 %s: %d objects, T_s %s (the plan's %d)" % (
        L.sha256_file(a.seed), len(rows), ts, T_S_M))
    if not ok1:
        sys.exit(log.close() or 1)
    excl = set()
    if a.exclude:
        for ln in open(a.exclude, encoding="ascii"):
            if ln.strip() and not ln.startswith("#"):
                excl.add(int(ln.split()[0]))
    bad = sorted(i for i in excl if not 0 <= i < len(rows))
    lanes = [r[0] for r in rows if r[0] not in excl]
    log.check(not bad, "B2 lanes %d: %d seed objects less %d the screen logged (%s)%s" % (
        len(lanes), len(rows), len(excl), "seed indices " + ",".join(str(i) for i in sorted(excl)) if excl else "none",
        "; NOT IN THE SEED: %s" % bad if bad else ""))
    os.makedirs(out)
    info = {"seed_sha256": L.sha256_file(a.seed), "T_s": ts, "lanes": len(lanes), "seed_idx": lanes,
            "excluded": sorted(excl), "exclude_file_sha256": L.sha256_file(a.exclude) if a.exclude else None,
            "formats": {}}
    for fmt in FMTS:
        prog = program(cfg, fmt, log)
        sel = [rows[i] for i in lanes]
        mine = b"".join(L.to_bytes(w, fmt) for ln in I.lanes_init(prog, [(r[0], r[1], r[2], r[3]) for r in sel],
                                                                   Fraction(ts)) for w in ln)
        std = b"".join(std_row(r, fmt, prog.nscr, prog.scr_slot["bc"], ts) for r in sel)
        ok = log.check(mine == std and len(mine) == len(lanes) * prog.nscr * prog.esz,
                       "B3 %s: %d lanes x %d words; lanes_init and the standard library's route equal: %s; SHA-256 %s" % (
                           fmt, len(lanes), prog.nscr, mine == std, L.sha256_bytes(mine)))
        if not ok:
            sys.exit(log.close() or 1)
        L.write_new(os.path.join(out, "base-%s.init.bin" % fmt), mine)
        info["formats"][fmt] = {"init": "base-%s.init.bin" % fmt, "sha256": L.sha256_bytes(mine), "nscr": prog.nscr,
                                "esz": prog.esz}
    with open(os.path.join(out, "lanes.json"), "x", encoding="ascii", newline="\n") as f:
        json.dump(info, f, indent=1, sort_keys=True)
    n, eh = L.expected_write(out)
    log.w("written %d files and EXPECTED.sha256 (%s) to <ledger>/debris-m/gpu-base/%s" % (n, eh, a.tag))
    cpu.close()
    sys.exit(1 if log.close() else 0)


def std_row(row, fmt, nscr, bc_slot, ts):
    """DEBRIS-J's init_row (tests/j_harness.py): t, x..vz, then the lane params: bc, the others 0 - exact widening."""
    def widen(x):
        bits = struct.unpack("<Q", struct.pack("<d", x))[0]
        if fmt == "fp64":
            return bits
        ew, mw = L.EXP[fmt]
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
    words = [widen(ts)] + [widen(x) for x in row[2]] + [0] * (nscr - L.NST)
    words[bc_slot] = widen(row[3])
    return b"".join(L.to_bytes(w, fmt) for w in words)


# ------------------------------------------------------------------ mode box

BOX_CRIT = """box: the box's stage for gate M4 and the weekend: <ledger>/debris-m/box-stage/R (new).
 X1 in/ by DEBRIS-H's tests/h_stage.py, unchanged (its own checks: src/ from commit 1646c96 and the working tree equal,
    the archive and DEBRIS-F's table as the ledger records, frame_h0.bin from the ledger's debris-h\\), with its own
    in/EXPECTED.sha256; frame_h0.bin in it carries DEBRIS-H's SHA-256 (dd69fe0b...);
 X2 m/ beside it: tests/m_screen.c and tests/m_screen.py (no CR byte), with m/EXPECTED.sha256; m_screen.c equals
    in/tests/m1h.c but for its header comment and the RMIN line (m_screen.py's own rule, asserted here too)."""


def mode_box(cfg, a):
    import subprocess
    root = os.path.join(cfg["dm"], "box-stage", a.run)
    if os.path.exists(root):
        raise SystemExit("%s exists" % redact(cfg, root))
    log = i_lib.Log(cfg["logs"], "stage_box", SCRIPT, [BOX_CRIT], keep_dir=cfg["kept"],
                    modules=MODULES + [os.path.join(HERE, "h_stage.py"), os.path.join(HERE, "m_screen.py")])
    cpu = i_lib.Cpu("stage_box", os.path.join(cfg["scratch"], "cpu.tsv"))
    os.makedirs(root)
    r = subprocess.run([cfg["py"], "-I", "-B", os.path.join(HERE, "h_stage.py"), cfg["repo"], cfg["ledger"], cfg["downloads"],
                        root], capture_output=True, text=True)
    out = redact(cfg, (r.stdout + r.stderr).strip())
    log.w("h_stage.py (sha256 %s): exit %d: %s" % (L.sha256_file(os.path.join(HERE, "h_stage.py")), r.returncode, out))
    ind = os.path.join(root, "in")
    n, bad, unl = L.expected_check(ind)
    fh = L.sha256_file(os.path.join(ind, "frame_h0.bin")) if os.path.exists(os.path.join(ind, "frame_h0.bin")) else None
    log.check(r.returncode == 0 and n > 0 and not bad and not unl and fh == "dd69fe0bc21e903bb3af9f4ee6711a0487cc96d040629bf26e3a3b62a635c82f",
              "X1 in/: %d files listed in its EXPECTED.sha256 (%s), %d differ, %d unlisted; frame_h0.bin %s" % (
                  n, L.sha256_file(os.path.join(ind, "EXPECTED.sha256")), len(bad), len(unl), fh))
    md = os.path.join(root, "m")
    for nme in ("m_screen.c", "m_screen.py"):
        b = L.read(os.path.join(HERE, nme))
        if b"\r" in b:
            raise SystemExit("tests/%s holds a CR byte" % nme)
        L.write_new(os.path.join(md, "tests", nme), b)
    sys.path.insert(0, HERE)
    import m_screen as MS
    ok, why = MS.m_vs_h(L.read(os.path.join(md, "tests", "m_screen.c")), L.read(os.path.join(ind, "tests", "m1h.c")))
    nm, eh = L.expected_write(md)
    log.check(ok, "X2 m/: m_screen.c %s and m_screen.py %s (%d files, EXPECTED.sha256 %s); m_screen.c against in/tests/m1h.c: "
              "%s" % (L.sha256_file(os.path.join(md, "tests", "m_screen.c")), L.sha256_file(os.path.join(md, "tests", "m_screen.py")),
                      nm, eh, why))
    tot = sum(os.path.getsize(os.path.join(dp, fn)) for dp, _dn, fns in os.walk(root) for fn in fns)
    log.w("staged <ledger>/debris-m/box-stage/%s: in/ and m/, %d bytes" % (a.run, tot))
    cpu.close()
    sys.exit(1 if log.close() else 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["card", "m1", "base", "box"])
    ap.add_argument("--cfg", required=True)
    ap.add_argument("--run", default="r1")
    ap.add_argument("--seed")
    ap.add_argument("--exclude")
    ap.add_argument("--tag")
    ap.add_argument("--ts-any", action="store_true", help="base, tests only: accept a seed whose T_s is not the plan's")
    a = ap.parse_args()
    cfg = cfg_load(a.cfg)
    if a.mode == "card":
        return mode_card(cfg, a)
    if a.mode == "m1":
        return mode_m1(cfg, a)
    if a.mode == "box":
        return mode_box(cfg, a)
    if not (a.seed and a.tag):
        raise SystemExit("base needs --seed and --tag")
    return mode_base(cfg, a)


if __name__ == "__main__":
    main()
