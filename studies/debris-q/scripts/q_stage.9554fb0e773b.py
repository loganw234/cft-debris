"""q_stage.py - cft-debris DEBRIS-Q: the card's stage for the v1.0 service (tests/q_svc.py). It writes Z's hourly runs at
binary64 and binary256 for a T_s, its bases from a seed, a seed from h_seed.py's fit table (seed 1 alone), and the stage
folder with its plan.json and EXPECTED.sha256. Q2's stage is written from DEBRIS-P's card stage as it is.

cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-Q, 2026-12-14. It imports DEBRIS-O's
tests/o_harness.py and o_vals.py and DEBRIS-M's tests/m_lib.py unchanged (Z's values, lanes and runs are made as
DEBRIS-P's tests/p_harness.py mode_stage made them: o_harness.lanes_init at T_s, program_runs_spec for each hour with
the frame fitted over the hour). mode seed1 is a COPY of the seed-1 half of DEBRIS-H's tests/h_seed.py combine (its
rules unchanged; seed 2 is not made: v1.0 runs seed 1, as DEBRIS-M and DEBRIS-P did).

usage (the desktop; CFG is tests/q_lib.py's configuration):
  python -I -B tests/q_stage.py bank   --cfg CFG --p-stage <P's stage in/> --img <folder, new>
  python -I -B tests/q_stage.py runs   --cfg CFG --img <bank's folder> --ts T_s --hours H --out <folder, new>
  python -I -B tests/q_stage.py ctl    --cfg CFG --img <bank's folder> --p-stage <P's stage in/> --hours 0,1
  python -I -B tests/q_stage.py seed1  --cfg CFG --fit1 <h_seed's fit1.NNN.tsv> --out <folder, new>
  python -I -B tests/q_stage.py base   --cfg CFG --img <bank's folder> --seed <seed1.txt> --out <folder, new>
  python -I -B tests/q_stage.py stage  --cfg CFG --p-stage <P's stage in/> --runs <runs' folder> --base <base folder>
                                       --seed-dir <seed folder> --out <stage in/, new>
  python -I -B tests/q_stage.py q2     --cfg CFG --p-stage <P's stage in/> --out <stage in/, new>
"""
import argparse
import json
import os
import shutil
import struct
import sys
import time
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h_lib as H  # noqa: E402
import m_lib as L  # noqa: E402
import q_lib as Q  # noqa: E402

SCRIPT = os.path.abspath(__file__)
FMTS = ("fp64", "fp256")
NSCR, NST, DEPTH, HOUR = 1759, 7, 4096, 240
KMAX = {"fp64": 1008, "fp256": 584}        # P0's kmax of Z on the RTX 5060 Ti at G3G's pin (DEBRIS-P, READ)
P_T_S = 3718800                            # DEBRIS-P's stage's T_s (DEBRIS-M's seed)
STAGE_TESTS = ("q_svc.py", "m_lib.py", "h_lib.py", "n_run.c", "build_p.sh", "q_gpu.sh")

CRIT = {
    "bank": """bank: each format's whole bank recovered from DEBRIS-P's stage's runs/Z/<fmt>/f40.runs.bin (run 0's bank, every slot);
the parent image and its manifest copied beside it, each held to studies/debris-p/programs.json's SHA-256 (cftp,
manifest); the recovered bank's param slots are overwritten by every run made from it (o_vals.bank_bytes), so only its
other slots are used; asserted: the bank is n_const x esz bytes, n_const the runs file's header's.""",
    "runs": """runs: Z's run for each hour h = 0 .. H-1 of a T_s at binary64 and binary256: o_harness.program_runs_spec at
T_s + 3,600 h with six 40-step segments' span (the frame fitted over the hour), written as one run of 240 one-step
segments (the s = 1 image's hour) in o_vals.write_runs's form, t's slot the manifest's; asserted for each: one run,
t at T_s + 3,600 h encoded, nseg 240, the bank n_const x esz bytes; runs.json lists each file's SHA-256.""",
    "ctl": """ctl (the control of the runs path): this script's runs for DEBRIS-P's T_s (3,718,800 s) at the hours given equal
DEBRIS-P's staged n3-p36 runs (its run h) byte for byte, every byte of the run's record and the header's; it must
fail on a planted change: the same comparison with one bank byte of the rebuilt hour 0 flipped must report a
difference.""",
    "seed1": """seed1: DEBRIS-H's h_seed.py combine's seed-1 half: the fit table's objects whose catch-up is "ok", in
ascending catalogue number, indices from 0; each line "idx cat flags T_s x y z vx vy vz bc cram" (C99 hex floats);
seed_meta.tsv beside it (its seed-1 columns); asserted: one T_s, every state finite and above 120 km.""",
    "base": """base: each format's base INIT from the seed at its T_s, o_harness.lanes_init (t, x .. vz, then bc and cram the
object's own, every shared lane param 0), n_scratch 1,759; asserted: every row's T_s the seed's, the base N x 1,759 x
esz bytes, every lane's t T_s encoded.""",
    "stage": """stage: the card's run folder in/ for q_svc.py (written once: refused if it exists): tests/ (q_svc.py, m_lib.py,
h_lib.py, n_run.c, build_p.sh, q_gpu.sh; no CR byte in any), img/Z/ (the s = 1 images and records from DEBRIS-P's
stage, held to its plan.json, and the parents' manifests, held to programs.json), base/Z/, runs/Z/<fmt>/hNNN.runs.bin, seed/ (seed1.txt, seed_meta.tsv) and plan.json;
EXPECTED.sha256 over every file; asserted: each hour's runs file is one run at T_s + 3,600 h, the bases N x 1,759 x
esz bytes with t T_s, the seed's T_s the runs' T_s.""",
}
CRIT["q2"] = """q2: Q2's stage, from DEBRIS-P's card stage as it is (DEBRIS-M's seed, 2,687 objects, T_s 3,718,800 s): each
hour h = 0 .. 5 of runs/Z/<fmt>/n3-p36.runs.bin as its own one-run file (its record byte for byte, header nruns 1),
P's bases and s = 1 images (each held to P's plan.json's SHA-256); then as stage. """ + CRIT["stage"]


def programs():
    pj = json.load(open(os.path.join(os.path.dirname(HERE), "studies", "debris-p", "programs.json"), "rb"))
    return pj["programs"]["Z"]


def p_plan(pst):
    return json.load(open(os.path.join(pst, "plan.json"), "rb"))


def runs_one(b, r):
    """Run r of a runs file as a one-run runs file (DEBRIS-P's p_harness.runs_one, copied)."""
    q = L.runs_parse(b)
    head = bytearray(q["head"])
    struct.pack_into("<I", head, 24, 1)
    return bytes(head) + b[q["off0"] + r * q["rec"]:q["off0"] + (r + 1) * q["rec"]]


# ------------------------------------------------------------------ Z as DEBRIS-O's Program

def z_cfg(cfg, img):
    return {"repo": cfg["repo"], "scratch": cfg["scratch"], "fp256": cfg["fp256"], "downloads": cfg["downloads"],
            "frame_table": cfg["frame_table"], "test_seed": None, "seed": None, "bin": cfg["m1bin"], "py": cfg["py"],
            "work": os.path.join(cfg["work"], "stage"), "img": img}


def z_program(cfg, img, fmt):
    import o_harness as O
    pr = programs()
    c2 = z_cfg(cfg, img)
    os.makedirs(c2["work"], exist_ok=True)
    src = os.path.join(cfg["repo"], pr["source"])
    if H.sha256(src) != pr["source_sha256"]:
        raise SystemExit("Z's source is not programs.json's")
    stem = pr["images"][fmt]
    if H.sha256(os.path.join(img, stem + ".cftp")) != pr["cftp_sha256"][fmt]:
        raise SystemExit("Z %s: the image is not programs.json's" % fmt)
    info = json.load(open(src + ".json", "rb"))
    man = json.load(open(os.path.join(img, stem + ".manifest.json"), "rb"))
    prog = O.Program(c2, src, info, man, fmt, stem)
    if prog.nscr != NSCR or prog.nstate != NST or prog.depth != DEPTH:
        raise SystemExit("Z %s: n_scratch %d, n_state %d, depth %d" % (fmt, prog.nscr, prog.nstate, prog.depth))
    return prog


def hour_run(prog, spec_run):
    """One run of 240 one-step segments: the spec's t, bank and shared lane params (DEBRIS-P's one_run_file, nseg 240)."""
    import o_vals as V
    names = [nm for nm in prog.lane_names if nm in spec_run["shared"]]
    tmp = os.path.join(prog.cfg["work"], "hour-%s-%d.%d.runs.bin" % (prog.fmt, int(spec_run["T0"]), os.getpid()))
    V.write_runs(tmp, prog.esz, prog.nconst, prog.nscr, prog.nstate, [prog.scr_slot[nm] for nm in names],
                 [(HOUR, prog.scr_slot["t"], spec_run["t_enc"], spec_run["bank"], [spec_run["shared"][nm] for nm in names])])
    b = L.read(tmp)
    os.remove(tmp)
    return b


def make_hours(cfg, img, ts, hours, log):
    """{fmt: [bytes of hour h's runs file]} for the hours given."""
    import o_harness as O
    out = {}
    for f in FMTS:
        t0 = time.time()
        prog = z_program(cfg, img, f)
        spec = O.program_runs_spec(prog, [Fraction(ts + 3600 * h) for h in hours], 6, log=log)
        bl = []
        for h, sr in zip(hours, spec):
            b = hour_run(prog, sr)
            q = L.runs_parse(b)
            r = q["runs"][0]
            ok = (q["nruns"] == 1 and r["nseg"] == HOUR and r["tenc"] == L.to_bytes(L.enc_int(ts + 3600 * h, f), f) and
                  len(r["bank"]) == q["ncon"] * L.ESZ[f] and sr["T0"] == ts + 3600 * h)
            if not ok:
                raise SystemExit("runs %s hour %d: not one run of 240 at T_s + 3,600 h" % (f, h))
            bl.append(b)
        out[f] = bl
        log.w("runs %s: %d hours in %.1f s (wall)" % (f, len(hours), time.time() - t0))
    return out


# ------------------------------------------------------------------ modes

def mode_bank(cfg, a):
    log = Q.open_log(cfg, "q_stage_bank", SCRIPT, CRIT["bank"])
    pr = programs()
    pst = a.p_stage
    os.makedirs(a.img)
    if os.listdir(a.img):
        raise SystemExit("the image folder is not empty")
    for f in FMTS:
        stem = pr["images"][f]
        for ext, key in ((".cftp", "cftp_sha256"), (".manifest.json", "manifest_sha256")):
            b = L.read(os.path.join(pst, "img", "Z", stem + ext))
            log.check(L.sha256_bytes(b) == pr[key][f], "%s%s: %s, programs.json's" % (stem, ext, L.sha256_bytes(b)))
            H.write_new(os.path.join(a.img, stem + ext), b)
        rb = L.read(os.path.join(pst, "runs", "Z", f, "f40.runs.bin"))
        q = L.runs_parse(rb)
        bank = q["runs"][0]["bank"]
        log.check(len(bank) == q["ncon"] * L.ESZ[f], "bank %s: n_const %d x %d bytes from f40's run 0 (f40 %s)" % (
            f, q["ncon"], L.ESZ[f], L.sha256_bytes(rb)))
        H.write_new(os.path.join(a.img, stem + ".bank"), bank)
        log.w("bank %s: %s" % (f, L.sha256_bytes(bank)))
    return log.close()


def mode_runs(cfg, a):
    log = Q.open_log(cfg, "q_stage_runs", SCRIPT, CRIT["runs"], extra=[os.path.join(HERE, m) for m in (
        "o_harness.py", "o_vals.py", "m_lib.py")])
    ts = int(a.ts)
    if ts % 600:
        raise SystemExit("T_s is not a multiple of 600 s")
    if os.path.exists(a.out):
        raise SystemExit("the runs folder exists")
    log.w("T_s %d (%s TDB); hours 0 .. %d; frame table %s sha256 %s" % (ts, H.tdb_label(float(ts)), a.hours - 1,
                                                                   cfg["frame_table"], H.sha256(cfg["frame_table"])))
    t0 = time.time()
    hrs = make_hours(cfg, a.img, ts, list(range(a.hours)), log)
    meta = {"T_s": ts, "hours": a.hours, "frame_table_sha256": H.sha256(cfg["frame_table"]), "formats": {}}
    for f in FMTS:
        meta["formats"][f] = []
        for h, b in enumerate(hrs[f]):
            rel = "%s/h%03d.runs.bin" % (f, h)
            H.write_new(os.path.join(a.out, rel), b)
            meta["formats"][f].append({"hour": h, "path": rel, "sha256": L.sha256_bytes(b), "nseg": HOUR})
    H.write_new(os.path.join(a.out, "runs.json"), json.dumps(meta, indent=1).encode("ascii"))
    log.check(True, "runs: %d hours at %s written; runs.json sha256 %s; %.1f s wall" % (
        a.hours, ", ".join(FMTS), H.sha256(os.path.join(a.out, "runs.json")), time.time() - t0))
    return log.close()


def mode_ctl(cfg, a):
    log = Q.open_log(cfg, "q_stage_ctl", SCRIPT, CRIT["ctl"], extra=[os.path.join(HERE, m) for m in (
        "o_harness.py", "o_vals.py", "m_lib.py")])
    hours = [int(x) for x in a.hours.split(",")]
    pst = a.p_stage
    pp = p_plan(pst)
    log.check(pp["T_s"] == P_T_S, "DEBRIS-P's stage: T_s %s" % pp["T_s"])
    hrs = make_hours(cfg, a.img, P_T_S, hours, log)
    for f in FMTS:
        pb = L.read(os.path.join(pst, "runs", "Z", f, "n3-p36.runs.bin"))
        ok_all = True
        for h, b in zip(hours, hrs[f]):
            want = runs_one(pb, h)
            same = b == want
            ok_all &= same
            log.w("ctl %s hour %d: rebuilt %s, P's n3-p36 run %d %s: %s" % (
                f, h, L.sha256_bytes(b)[:16], h, L.sha256_bytes(want)[:16], "EQUAL" if same else "DIFFERENT"))
        log.check(ok_all, "ctl %s: the rebuilt hours %s equal P's n3-p36 runs byte for byte" % (f, hours))
        b0 = bytearray(hrs[f][0])
        q = L.runs_parse(bytes(b0))
        b0[q["runs"][0]["off"] + 8 + L.ESZ[f] + 5] ^= 0x01
        log.check(bytes(b0) != runs_one(pb, hours[0]), "ctl %s control: one bank byte flipped in hour %d is reported as "
                  "different" % (f, hours[0]))
    return log.close()


def mode_seed1(cfg, a):
    from h_seed import read_fit_table, flags_of
    log = Q.open_log(cfg, "q_stage_seed1", SCRIPT, CRIT["seed1"], extra=[os.path.join(HERE, "h_seed.py")])
    f1 = read_fit_table(a.fit1)
    log.w("fit table %s sha256 %s (%d objects)" % (os.path.basename(a.fit1), H.sha256(a.fit1), len(f1)))
    ok1 = sorted(c for c, d in f1.items() if d["catch"] == "ok")
    log.w("left out for the catch-up: %d (%s)" % (len(f1) - len(ok1), ", ".join(
        "%s %d" % (k, sum(1 for d in f1.values() if d["catch"] == k)) for k in ("stopped", "nonfinite", "below", "skipped"))))
    hdr = [ln for ln in open(a.fit1, encoding="ascii") if ln.startswith("# h_seed fit")][0]
    ts = float.fromhex(hdr.split("T_s ")[1].split(",")[0])
    if not log.check(len(ok1) > 0, "objects in the seed: %d" % len(ok1)):
        return log.close()
    os.makedirs(a.out)
    lines = ["# m1h seed 1: T_s %s (%s); objects %d; q_stage.py sha256 %s (h_seed.py combine's seed-1 half); fit table "
             "%s sha256 %s" % (float.hex(ts), H.tdb_label(ts), len(ok1), H.sha256(SCRIPT), os.path.basename(a.fit1),
                               H.sha256(a.fit1)),
             "# columns: idx cat flags T_s x y z vx vy vz bc cram (every real a C99 hex float; flags 1 iteration limit, "
             "2 singular, 4 bc estimated, 8 bc negative)"]
    for i, c in enumerate(ok1):
        d = f1[c]
        y = [float.fromhex(x) for x in d["y_Ts"].split(",")]
        lines.append("%d %d %d %s %s %s %s" % (i, c, flags_of(d), float.hex(ts), " ".join(float.hex(x) for x in y),
                                                float.hex(float.fromhex(d["bc"])), float.hex(H.CRAM)))
    p = os.path.join(a.out, "seed1.txt")
    H.write_new(p, ("\n".join(lines) + "\n").encode("ascii"))
    meta = ["# q_stage seed1: the seed's objects, per object (the ledger only); log %s" % os.path.basename(log.path),
            "idx\tcat\tgroup\tepoch\te0q\tO\tperigee_km\tage_s\tflags1\tconv1\titer1\trms1_m\tbc1"]
    for i, c in enumerate(ok1):
        d = f1[c]
        meta.append("\t".join([str(i), str(c), d["group"], d["epoch"], d["e0q"], d["O"], d["perigee_km"], d["age_s"],
                               str(flags_of(d)), d["conv"], d["iter"], d["rms_m"], d["bc"]]))
    mp = os.path.join(a.out, "seed_meta.tsv")
    H.write_new(mp, ("\n".join(meta) + "\n").encode("ascii"))
    s1 = H.read_seed(p)
    import math
    log.check(all(math.isfinite(x) for r in s1["rows"].values() for x in r[3]) and
              all(math.sqrt(sum(x * x for x in r[3][:3])) > H.RMIN for r in s1["rows"].values()),
              "every seed state finite and above 120 km")
    log.w("seed1.txt: %d objects, T_s %r, sha256 %s; seed_meta.tsv sha256 %s" % (len(ok1), ts, H.sha256(p), H.sha256(mp)))
    return log.close()


def mode_base(cfg, a):
    import o_harness as O
    import o_vals as V
    log = Q.open_log(cfg, "q_stage_base", SCRIPT, CRIT["base"], extra=[os.path.join(HERE, m) for m in (
        "o_harness.py", "o_vals.py", "m_lib.py")])
    rows = V.read_seed(a.seed)
    tss = sorted({r[1] for r in rows})
    if not log.check(len(tss) == 1 and tss[0] % 600 == 0, "seed %s sha256 %s: %d objects, T_s %s" % (
            os.path.basename(a.seed), H.sha256(a.seed), len(rows), tss)):
        return log.close()
    ts = int(tss[0])
    os.makedirs(a.out)
    info = {"T_s": ts, "objects": len(rows), "seed_sha256": H.sha256(a.seed), "formats": {}}
    for f in FMTS:
        prog = z_program(cfg, a.img, f)
        e = L.ESZ[f]
        lanes = O.lanes_init(prog, rows, Fraction(ts))
        bb = b"".join(x.to_bytes(e, "little") for ln in lanes for x in ln)
        tenc = L.to_bytes(L.enc_int(ts, f), f)
        okt = all(bb[i * NSCR * e:i * NSCR * e + e] == tenc for i in range(len(rows)))
        log.check(len(bb) == len(rows) * NSCR * e and okt, "base %s: %d bytes, every lane's t T_s encoded: %s, sha256 %s" % (
            f, len(bb), okt, L.sha256_bytes(bb)))
        H.write_new(os.path.join(a.out, "base-%s.init.bin" % f), bb)
        info["formats"][f] = {"path": "base-%s.init.bin" % f, "sha256": L.sha256_bytes(bb)}
    H.write_new(os.path.join(a.out, "base.json"), json.dumps(info, indent=1).encode("ascii"))
    return log.close()


def write_stage(cfg, log, pst, out, ts, objects, seed_info, bases, hours, seed_dir):
    """The stage folder: tests/, img/Z/ (P's s = 1 images), base/Z/, runs/Z/<fmt>/, seed/, plan.json, EXPECTED.sha256.
    bases: {fmt: bytes}; hours: {fmt: [bytes]}."""
    if os.path.exists(out):
        raise SystemExit("the stage folder exists: a stage is written once")
    pp = p_plan(pst)
    for n in STAGE_TESTS:
        b = L.read(os.path.join(HERE, n))
        if b"\r" in b:
            raise SystemExit("tests/%s holds a CR byte" % n)
        H.write_new(os.path.join(out, "tests", n), b)
    log.check(True, "tests: %s (no CR byte in any)" % ", ".join(
        "%s %s" % (n, H.sha256(os.path.join(out, "tests", n))[:16]) for n in STAGE_TESTS))
    plan = {"round": "DEBRIS-Q", "program": "Z", "T_s": ts, "objects": objects, "nscr": NSCR, "depth": DEPTH,
            "kmax_card": KMAX, "seed": seed_info, "formats": {}, "frame_table_sha256": H.sha256(cfg["frame_table"]),
            "replay_seed": Q.REPLAY_SEED, "made": time.strftime("%Y-%m-%d %H:%M:%S %z"),
            "made_by": "q_stage.py sha256 %s" % H.sha256(SCRIPT)}
    for f in FMTS:
        s1 = pp["programs"]["Z"]["s1"][f]
        for key in ("path", "record"):
            b = L.read(os.path.join(pst, s1[key]))
            if key == "path" and L.sha256_bytes(b) != s1["sha256"]:
                raise SystemExit("P's s = 1 image %s is not its plan's" % s1[key])
            H.write_new(os.path.join(out, s1[key]), b)
        man_rel = "img/Z/%s.manifest.json" % s1["stem"]
        mb = L.read(os.path.join(pst, man_rel))
        if L.sha256_bytes(mb) != programs()["manifest_sha256"][f]:
            raise SystemExit("P's manifest %s is not programs.json's" % man_rel)
        H.write_new(os.path.join(out, man_rel), mb)
        e = L.ESZ[f]
        bb = bases[f]
        tenc = L.to_bytes(L.enc_int(ts, f), f)
        okb = len(bb) == objects * NSCR * e and all(bb[i * NSCR * e:i * NSCR * e + e] == tenc for i in range(objects))
        rel = "base/Z/base-%s.init.bin" % f
        H.write_new(os.path.join(out, rel), bb)
        runs = []
        okr = True
        for h, b in enumerate(hours[f]):
            q = L.runs_parse(b)
            okr &= q["nruns"] == 1 and q["runs"][0]["tenc"] == L.to_bytes(L.enc_int(ts + 3600 * h, f), f) and \
                q["nscr"] == NSCR
            rr = "runs/Z/%s/h%03d.runs.bin" % (f, h)
            H.write_new(os.path.join(out, rr), b)
            runs.append({"hour": h, "path": rr, "sha256": L.sha256_bytes(b), "nseg": q["runs"][0]["nseg"]})
        log.check(okb and okr, "stage %s: base %s (%d lanes, t T_s in each), image %s, %d hours of runs, each one run at "
                  "T_s + 3,600 h" % (f, L.sha256_bytes(bb)[:16], objects, s1["sha256"][:16], len(runs)))
        plan["formats"][f] = {"image": s1["path"], "image_sha256": s1["sha256"], "record": s1["record"],
                              "manifest": man_rel, "manifest_sha256": L.sha256_bytes(mb),
                              "parent_sha256": s1["parent_sha256"], "base": rel, "base_sha256": L.sha256_bytes(bb),
                              "runs": runs}
    if seed_dir:
        for n in ("seed1.txt", "seed_meta.tsv"):
            H.write_new(os.path.join(out, "seed", n), L.read(os.path.join(seed_dir, n)))
        plan["seed"]["files"] = {n: H.sha256(os.path.join(out, "seed", n)) for n in ("seed1.txt", "seed_meta.tsv")}
    H.write_new(os.path.join(out, "plan.json"), json.dumps(plan, indent=1).encode("ascii"))
    n, es = L.expected_write(out)
    nn, bad, unl = L.expected_check(out)
    log.check(nn == n and not bad and not unl, "EXPECTED.sha256: %d files, its own sha256 %s; checked: %d bad, %d unlisted"
              % (n, es, len(bad), len(unl)))
    log.w("STAGE plan.json sha256 %s; EXPECTED.sha256 %s" % (H.sha256(os.path.join(out, "plan.json")), es))
    return plan


def mode_stage(cfg, a):
    log = Q.open_log(cfg, "q_stage_stage", SCRIPT, CRIT["stage"], extra=[os.path.join(HERE, "m_lib.py")])
    rj = json.load(open(os.path.join(a.runs, "runs.json"), "rb"))
    bj = json.load(open(os.path.join(a.base, "base.json"), "rb"))
    seedp = os.path.join(a.seed_dir, "seed1.txt")
    sd = H.read_seed(seedp)
    ok = rj["T_s"] == bj["T_s"] and bj["seed_sha256"] == H.sha256(seedp) and rj["frame_table_sha256"] == H.sha256(
        cfg["frame_table"])
    if not log.check(ok, "the runs' T_s %s, the base's %s; the base from this seed: %s; the frame table the runs': %s" % (
            rj["T_s"], bj["T_s"], bj["seed_sha256"] == H.sha256(seedp), rj["frame_table_sha256"] == H.sha256(
                cfg["frame_table"]))):
        return log.close()
    hours, bases = {}, {}
    for f in FMTS:
        bases[f] = L.read(os.path.join(a.base, bj["formats"][f]["path"]))
        if L.sha256_bytes(bases[f]) != bj["formats"][f]["sha256"]:
            raise SystemExit("base %s does not match base.json" % f)
        hours[f] = []
        for h in rj["formats"][f]:
            b = L.read(os.path.join(a.runs, h["path"]))
            if L.sha256_bytes(b) != h["sha256"]:
                raise SystemExit("runs %s does not match runs.json" % h["path"])
            hours[f].append(b)
    seed_info = {"sha256": H.sha256(seedp), "objects": bj["objects"], "source": "h_seed.py fit (seed 1) and q_stage.py "
                 "seed1", "t_s": sd["ts"]}
    write_stage(cfg, log, a.p_stage, a.out, rj["T_s"], bj["objects"], seed_info, bases, hours, a.seed_dir)
    return log.close()


def mode_q2(cfg, a):
    log = Q.open_log(cfg, "q_stage_q2", SCRIPT, CRIT["q2"], extra=[os.path.join(HERE, "m_lib.py")])
    pst = a.p_stage
    pp = p_plan(pst)
    n, bad, unl = L.expected_check(pst)
    log.check(n > 0 and not bad and not unl, "DEBRIS-P's stage: %d files of its EXPECTED.sha256 checked, %d bad, %d unlisted"
              % (n, len(bad), len(unl)))
    log.check(pp["T_s"] == P_T_S and pp["seed"]["objects"] == 2687, "DEBRIS-P's stage: T_s %s, seed %s (%d objects): "
              "DEBRIS-M's seed1.txt" % (pp["T_s"], pp["seed"]["sha256"], pp["seed"]["objects"]))
    hours, bases = {}, {}
    for f in FMTS:
        bp = pp["base"]["Z"][f]
        bases[f] = L.read(os.path.join(pst, bp["path"]))
        log.check(L.sha256_bytes(bases[f]) == bp["sha256"], "P's base Z %s: %s" % (f, bp["sha256"]))
        rp = pp["runs"]["Z"][f]["n3-p36"]
        rb = L.read(os.path.join(pst, rp["path"]))
        log.check(L.sha256_bytes(rb) == rp["sha256"] and rp["nseg"] == [HOUR] * 6, "P's n3-p36 Z %s: %s, nseg %s" % (
            f, rp["sha256"], rp["nseg"]))
        hours[f] = [runs_one(rb, h) for h in range(6)]
    seed_info = {"sha256": pp["seed"]["sha256"], "objects": pp["seed"]["objects"],
                 "source": "DEBRIS-M's seed1.txt, through DEBRIS-P's card stage r4 (plan.json); not staged here"}
    write_stage(cfg, log, pst, a.out, P_T_S, 2687, seed_info, bases, hours, None)
    return log.close()


def mode_redact(cfg, a):
    """A log written by another script with the desktop's roots in it (h_seed.py's logs its command lines) is kept as it
    is in the ledger (--src), and a copy with every root written as a token is written to studies/debris-q/logs under the
    same name, headed by the source's SHA-256. Nothing is overwritten."""
    raw = L.read(a.src).decode("utf-8")
    red = Q.Redacted.__new__(Q.Redacted)
    red.pairs = []
    roots = [(cfg[k], "<%s>" % k) for k in Q.ROOT_KEYS if cfg.get(k)]
    for v, tok in sorted(roots, key=lambda x: -len(x[0])):
        for form in (v, v.replace("\\", "/"), v.replace("/", "\\")):
            red.pairs.append((form, tok))
    home = os.path.expanduser("~")
    for form in (home, home.replace("\\", "/"), home.replace("/", "\\")):
        red.pairs.append((form, "<home>"))
    out = "# a copy of the ledger's %s (sha256 %s), the desktop's roots written as tokens by q_stage.py redact (sha256 %s)\n" % (
        os.path.basename(a.src), H.sha256(a.src), H.sha256(SCRIPT)) + red.red(raw)
    dst = os.path.join(cfg["logs"], os.path.basename(a.src))
    H.write_new(dst, out.encode("utf-8"))
    left = [x for x in ("C:/Users", "C:\\Users", os.path.expanduser("~")) if x in out]
    print("redacted copy %s (%d bytes); roots left: %s" % (os.path.basename(dst), len(out), left or "none"))
    return 1 if left else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["bank", "runs", "ctl", "seed1", "base", "stage", "q2", "redact"])
    ap.add_argument("--cfg", required=True)
    for o in ("--p-stage", "--img", "--ts", "--out", "--fit1", "--seed", "--runs", "--base", "--seed-dir", "--src"):
        ap.add_argument(o)
    ap.add_argument("--hours", default=None)
    a = ap.parse_args()
    cfg = Q.cfg_load(a.cfg)
    if a.mode == "runs":
        a.hours = int(a.hours)
    return {"bank": mode_bank, "runs": mode_runs, "ctl": mode_ctl, "seed1": mode_seed1, "base": mode_base,
            "stage": mode_stage, "q2": mode_q2, "redact": mode_redact}[a.mode](cfg, a)


if __name__ == "__main__":
    sys.exit(main())
