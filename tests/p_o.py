"""p_o.py - cft-debris DEBRIS-P: P1, DEBRIS-O's gates for Z ("The design" section 2), on the desktop and the box.

cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-P, 2026-12-08. It imports
tests/o_harness.py (DEBRIS-O's, cft-debris's own, MIT) UNCHANGED and runs its gates on Z, with these changes:
  - the paths are DEBRIS-P's (studies/debris-p/: logs, scripts, systems, programs.json); compiles go through
    tests/p_compile.py (a copy of tests/o_compile.py) into studies/debris-p/compiles.tsv;
  - every log names this script's SHA-256 and o_harness.py's beside it (o_harness's SCRIPT and MODULES are set here);
  - programs.json holds Z alone (mode programs, from Z's rows in studies/debris-p/compiles.tsv);
  - O1 (mode o1) is P1's: the pin and src/ checked again, the builds' sources and libcft held to DEBRIS-O's build
    record, and the binaries held by function (o_m1i: DEBRIS-I's I0 lines; i_run: DEBRIS-O's staged O2 cases);
  - O3's parts other than gravity, and O5 (a) and (b), carry over by their images' SHA-256 (mode o3carry);
  - o4d and stage are copies of o_harness.py's mode_o4d and mode_stage (marked below), for Z: M1 at Z's forces is M1's
    full model (--model prog --nmax 20 --srp 1, which tests/o_m1i.c's model_of makes --model full; o4d also measures
    the two equal), no O7 (Z is the full model); the stage carries p_o.py and p_compile.py, and the sample's ledger
    copy is the ledger's debris-p/;
  - O2 (mode o2), calib and the box's modes are o_harness.py's own functions, with their criteria's texts naming Z.
  - Held by the lead (2026-12-08): O3 (b), Z's gravity part at degree 20 (DEBRIS-O's letter (b); the plan's "(a)"),
    and O5 (c), which runs through it. 2026-12-09: the part compiled on aibox (tests/p_z.py) and merged; on the lead's
    GO (05:2x) modes o3b and o5c run them from that image (never compiled here), at binary256 (decision 5).

usage: python -I -B p_o.py <mode> --cfg CFG.json [options]      (the desktop)
       python3 p_o.py box-build|box-o1|box-o4|box-o6 --root <root> [--width 18] [--only ...]   (the box, the lead's)
  modes: programs, o1, o2 (--formats fp64,fp128,fp256), o3carry, o3b, o5c, o4d, calib, stage (--root <ledger>/debris-p/
  box-stage/rN). CFG.json names repo, scratch, fp256 (the extracted archive), downloads, frame_table, test_seed, seed,
  bin, py, tools, ledger, bash, build_log (this desktop's tests/build_o.sh output), o_build_log (DEBRIS-O's
  studies/debris-o/logs/build_desktop.001.txt), o_stage (DEBRIS-O's box stage's in/, for R1 on the desktop),
  cpu_ledger. No path is written in this script.
"""
import argparse
import csv
import json
import math
import os
import shutil
import subprocess
import sys
import time
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i_lib  # noqa: E402  (DEBRIS-I's, reused unchanged)
import o_vals as V  # noqa: E402  (DEBRIS-O's, reused unchanged)
import o_harness as O  # noqa: E402  (DEBRIS-O's, reused unchanged)
from o_harness import (ARCHIVES, G4_FULL_CFT256_W1, G4_FULL_CFT256_W18, I5_SPEED, I5_W18, I5_W36, O6_FMTS,  # noqa: E402
                       O6_TARGET_S, WIDTH,
                       band_of, build_program_runs, build_program_runs_n, cr_args, drive, exe, fwd, get_program,
                       i3_sample, interp_lane, lanes_init, m1_configs, m1_traj, m1env, o4_m1_runs, perigee_km,
                       programs, same, tar_check, traj_lines)

SCRIPT = os.path.abspath(__file__)
MODULES = [os.path.join(HERE, m) for m in ("o_harness.py", "o_vals.py", "o_gen.py", "i_lib.py", "p_compile.py")]
O.SCRIPT = SCRIPT              # o_harness's own logs name this script, and o_harness.py among the modules
O.MODULES = list(MODULES)
Z_STEMS = {f: "z-d20-LF-%s-sw4096" % f for f in ("fp64", "fp128", "fp256")}     # tests/p_z.py launch's stems
Z_SRC = "studies/debris-p/systems/program-d20-LF.cftl"
A_SHA = "b2d061b291f1abc6700a313ce51352904590546bd21169bc6e3447d562b2b0f8"      # (a)'s source (tests/p_z.py)
NONGRAV = ("central", "tides", "bodies", "frame", "drag", "shadow", "srp")
LETTER = O.PART_LETTER


def cfg_load(path):
    c = json.load(open(path, "rb"))
    for k in ("repo", "scratch", "fp256", "downloads", "frame_table", "test_seed", "seed", "bin", "py"):
        if k not in c:
            raise SystemExit("cfg: %s missing" % k)
    c["logs"] = os.path.join(c["repo"], "studies", "debris-p", "logs")
    c["kept"] = os.path.join(c["repo"], "studies", "debris-p", "scripts")
    c["systems"] = os.path.join(c["repo"], "studies", "debris-p", "systems")
    c["programs"] = os.path.join(c["repo"], "studies", "debris-p", "programs.json")
    c["work"] = os.path.join(c["scratch"], "work")
    c["img"] = os.path.join(c["scratch"], "images")
    for k in ("work", "img", "systems"):
        os.makedirs(c[k], exist_ok=True)
    return c


def compile_sys(cfg, src, fmt, target, stem, steps=O.STEPS_SEG, cap=600.0, log=None, probe="P-part"):
    """o_harness.py's compile_sys through tests/p_compile.py (DEBRIS-P's record, studies/debris-p/compiles.tsv), at
    below-normal priority. Set into o_harness, so its need_image compiles through it."""
    cmd = [cfg["py"], "-I", "-B", os.path.join(HERE, "p_compile.py"), "--fp256", os.path.join(cfg["fp256"], "python"),
           "--repo", cfg["repo"], "--src", src, "--fmt", fmt, "--target", target, "--stem", stem, "--img", cfg["img"],
           "--cap", "%.0f" % cap, "--probe", probe, "--steps", str(steps), "--archive", "9e8ff270"]
    r = subprocess.run(cmd, capture_output=True, text=True, creationflags=0x4000 if sys.platform == "win32" else 0)
    out = [ln for ln in (r.stdout + r.stderr).strip().splitlines() if ln.strip()]
    if log:
        for ln in out:
            log.w("  " + ln.replace(cfg["repo"].replace("\\", "/"), "<repo>").replace(cfg["repo"], "<repo>")
                  .replace(cfg["scratch"].replace("\\", "/"), "<scratch>").replace(cfg["scratch"], "<scratch>"))
    man = None
    if r.returncode == 0:
        man = json.load(open(os.path.join(cfg["img"], stem + ".manifest.json"), "rb"))
    return r.returncode, man, {"result": out[-1] if out else ""}


O.compile_sys = compile_sys


def rows_of(path):
    return list(csv.DictReader(open(path, newline="", encoding="ascii"), delimiter="\t"))


# ------------------------------------------------------------------ programs.json (Z)

PROG_CRIT = """programs: studies/debris-p/programs.json, Z's entry, from Z's rows in studies/debris-p/compiles.tsv (tests/p_z.py
launch), fixed before the record is read:
 (1) for each format, Z's LAST row (stem z-d20-LF-<fmt>-sw4096, probe P-Z) is taken; if its result is "compiled": its
     source is studies/debris-p/systems/program-d20-LF.cftl with (a)'s SHA-256 (b2d061b2...b0f8); its image, bank and
     manifest in the scratch carry the row's SHA-256s; the manifest's format is the row's, its target sw:4096 at
     scratch depth 4,096, its source's SHA-256 (a)'s, and its scratch layout's lane params 1,752; and the row's
     scratch slots are at most 4,096;
 (2) a format whose last row is refused or not determined is left out, and the row is logged as it stands (a compile
     not determined is never written as refused);
 (3) programs.json is written when it is new, or when every format it already holds is unchanged (formats only added);
     otherwise refused."""


def mode_programs(cfg, a):
    log = i_lib.Log(cfg["logs"], "programs", SCRIPT, [PROG_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    rows = rows_of(os.path.join(cfg["repo"], "studies", "debris-p", "compiles.tsv"))
    src = os.path.join(cfg["repo"], Z_SRC)
    log.check(i_lib.sha256_file(src) == A_SHA, "(1) Z's source %s has (a)'s SHA-256 %s" % (Z_SRC, A_SHA))
    entry = {"degree": 20, "depth": 4096, "layout": "LF", "source": Z_SRC, "source_sha256": A_SHA,
             "target": "sw:4096", "images": {}, "cftp_sha256": {}, "bank_sha256": {}, "manifest_sha256": {},
             "scratch_slots": {}, "spill_slots": {}, "instructions": {}, "compile_cpu_s": {}, "compile_times": {}}
    for fmt, stem in sorted(Z_STEMS.items()):
        mine = [r for r in rows if r["stem"] == stem]
        if not mine:
            log.w("(2) %s: no row yet" % fmt)
            continue
        r = mine[-1]
        log.w("%s: last row of %d: %s to %s, result %s, CPU %s s (cycles), cap %s" % (
            fmt, len(mine), r["time_start"], r["time_end"], r["result"][:160], r["cpu_cycles_s"], r["cap_cpu_s"]))
        if r["result"] != "compiled":
            log.w("(2) %s left out: %s" % (fmt, r["result"][:200]))
            continue
        f = {x: os.path.join(cfg["img"], stem + "." + x) for x in ("cftp", "bank", "manifest.json")}
        man = json.load(open(f["manifest.json"], "rb"))
        nlane = sum(1 for e in man["scratch"]["layout"] if e["kind"] != "state")
        ok = (r["source_sha256"] == A_SHA and i_lib.sha256_file(f["cftp"]) == r["cftp_sha256"] and
              i_lib.sha256_file(f["bank"]) == r["bank_sha256"] and
              i_lib.sha256_file(f["manifest.json"]) == r["manifest_sha256"] and man["format"] == fmt and
              man["target"]["name"] == "sw:4096" and man["target"]["scratch_depth"] == 4096 and
              man["source"]["sha256"] == A_SHA and nlane == 1752 and int(r["scratch_slots"]) <= 4096)
        log.check(ok, "(1) Z %s: image %s, bank %s, manifest %s; format %s, target %s depth %s; lane params %d; scratch "
                  "slots %s (spills %s), instructions %s" % (fmt, r["cftp_sha256"], r["bank_sha256"],
                                                             r["manifest_sha256"], man["format"], man["target"]["name"],
                                                             man["target"]["scratch_depth"], nlane, r["scratch_slots"],
                                                             r["spill_slots"], r["instructions"]))
        if not ok:
            continue
        entry["images"][fmt] = stem
        for k, col in (("cftp_sha256", "cftp_sha256"), ("bank_sha256", "bank_sha256"),
                       ("manifest_sha256", "manifest_sha256"), ("scratch_slots", "scratch_slots"),
                       ("spill_slots", "spill_slots"), ("instructions", "instructions"),
                       ("compile_cpu_s", "cpu_cycles_s")):
            entry[k][fmt] = r[col]
        entry["compile_times"][fmt] = [r["time_start"], r["time_end"]]
    pj = {"programs": {"Z": entry}, "route": "P (Z alone; S and F are DEBRIS-O's, studies/debris-o/programs.json)",
          "written": time.strftime("%Y-%m-%d %H:%M:%S %z")}
    if os.path.exists(cfg["programs"]):
        old = json.load(open(cfg["programs"], "rb"))["programs"]["Z"]
        keep = all(old[k].get(f) == entry[k].get(f) for k in ("images", "cftp_sha256", "bank_sha256") for f in old["images"])
        if not log.check(keep, "(3) programs.json exists; every format it holds is unchanged (%s now, %s before)" % (
                sorted(entry["images"]), sorted(old["images"]))):
            sys.exit(log.close() or 1)
        prev = cfg["programs"] + ".%s" % time.strftime("%Y%m%d-%H%M%S")
        shutil.copyfile(cfg["programs"], prev)
        log.w("the earlier programs.json kept as %s (SHA-256 %s)" % (os.path.basename(prev), i_lib.sha256_file(prev)))
        os.remove(cfg["programs"])
    with open(cfg["programs"], "x", encoding="ascii", newline="\n") as f:
        json.dump(pj, f, indent=1, sort_keys=True)
        f.write("\n")
    log.w("programs.json written: Z at %s; SHA-256 %s" % (sorted(entry["images"]), i_lib.sha256_file(cfg["programs"])))
    sys.exit(1 if log.close() else 0)


# ------------------------------------------------------------------ O1 (P1's)

O1_CRIT = """O1 for P1 (the desktop's half; the box's is the lead's, modes box-build and box-o1). DEBRIS-O's O1 is reused by
hash where the hash holds, and by function where it does not:
 P1 the archive's SHA-256 equals lead.md's (9e8ff270 7814576d...);
 P2 every member of the archive equals its file in the scratch's extracted tree, byte for byte;
 P3 src/ is byte-identical to commit 1646c96 (tests/build_o.sh check against studies/debris-i/src_1646c96.sha256);
 P3b this desktop's build log (tests/build_o.sh, unchanged) ends in BUILD PASS, and every source line it prints (the
     SHA-256 of src/, tests/o_m1i.c, tests/i_run.c and the libcft headers and archive) equals DEBRIS-O's build record's
     (studies/debris-o/logs/build_desktop.001.txt), libcft.a's SHA-256 included; the binaries' SHA-256 are the ones
     this build printed (each is reported beside DEBRIS-O's: equal or not, no criterion: a PE link stamp may differ);
 P4o o_m1i built here reproduces DEBRIS-I's I0 at all 8 kinds (DEBRIS-O's o_harness.py I0_KINDS and I0_LINES): the
     test seed's objects 0..15, 240 steps, M1's full model;
 R1d i_run built here reproduces every O2 case DEBRIS-O staged for the box (its stage r2's in/o2/: runs, INIT, image
     by SHA-256 in its in/EXPECTED.sha256), its segment file's SHA-256 the desktop's in in/o2/EXPECTED-segs.sha256;
 C1 (control) a copy of src/ with one byte of m1_consts.h changed must FAIL P3's check, naming m1_consts.h;
 C2 (control) the cft64 run with object 3's x one binary64 ulp up must FAIL P4o, in object 3 alone;
 C-R1 (control, first) R1d's comparison on a copy of the first case's segment file with one byte changed must FAIL."""


def p3b(cfg, log):
    """O1's P3b: the build log's source lines against DEBRIS-O's, and the binaries' SHA-256 beside DEBRIS-O's.
    Fixed 2026-12-08 18:2x (DEBRIS-P's slip, its ledger file): the guard against an empty list read len > 20, and
    both build records hold exactly 20 source lines; it reads len > 0 (the criterion names no count)."""
    mine = open(cfg["build_log"], "rb").read().decode("ascii", "replace").replace("\r", "").splitlines()
    theirs = open(cfg["o_build_log"], "rb").read().decode("ascii", "replace").replace("\r", "").splitlines()

    def src_lines(lines):
        return [x for x in lines if len(x) > 66 and x[64] == " " and not x.endswith(".exe") and
                all(ch in "0123456789abcdef" for ch in x[:64])]
    ms, ts = src_lines(mine), src_lines(theirs)
    log.w("P3b this build log %s SHA-256 %s: %d source lines; DEBRIS-O's %s SHA-256 %s: %d" % (
        os.path.basename(cfg["build_log"]), i_lib.sha256_file(cfg["build_log"]), len(ms),
        os.path.basename(cfg["o_build_log"]), i_lib.sha256_file(cfg["o_build_log"]), len(ts)))
    log.check("BUILD PASS" in mine and ms == ts and len(ms) > 0, "P3b the build's %d source lines equal DEBRIS-O's, "
              "line for line (%d differ)" % (len(ms), sum(1 for x, y in zip(ms, ts) if x != y) + abs(len(ms) - len(ts))))
    lib = os.path.join(cfg["fp256"], "host", "libcft.a")
    log.w("libcft.a here: SHA-256 %s" % i_lib.sha256_file(lib))
    exes = dict((x.split()[1].lstrip("*"), x.split()[0]) for x in mine if x.endswith(".exe") and len(x.split()) == 2)
    oexes = dict((x.split()[1].lstrip("*"), x.split()[0]) for x in theirs if x.endswith(".exe") and len(x.split()) == 2)
    for nm in ("o_m1i", "i_run"):
        got = i_lib.sha256_file(exe(cfg, nm))
        log.check(got == exes.get(nm + ".exe"), "P3b %s: SHA-256 %s is the one this build printed" % (nm, got))
        log.w("P3b %s beside DEBRIS-O's build: %s (%s)" % (nm, oexes.get(nm + ".exe"), "equal" if
                                                           oexes.get(nm + ".exe") == got else "different"))
    for nm in ("n_run", "j_run"):
        if os.path.isfile(exe(cfg, nm)):
            log.w("%s here (tests/%s.c unchanged, SHA-256 %s): SHA-256 %s" % (nm, nm, i_lib.sha256_file(
                os.path.join(HERE, nm + ".c")), i_lib.sha256_file(exe(cfg, nm))))


def mode_o1(cfg, a):
    log = i_lib.Log(cfg["logs"], "o1_desktop", SCRIPT, [O1_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    for c, sha in ARCHIVES.items():
        tp = os.path.join(cfg["tools"], "cft-fp256-%s.tar" % c)
        h = i_lib.sha256_file(tp)
        log.check(h == sha, "P1 archive %s SHA-256 %s equals lead.md's" % (c, h))
        n, nf, bad = tar_check(tp, cfg["fp256"])
        log.check(not bad and n > 2000, "P2 tree %s: %d archive members, each equal to its extracted file (%d differ or "
                  "are missing); the tree holds %d files, the rest the build's outputs" % (c, n, len(bad), nf))
    bsh = fwd(os.path.join(HERE, "build_o.sh"))
    bash = cfg.get("bash", "bash")
    exp = fwd(os.path.join(cfg["repo"], "studies", "debris-i", "src_1646c96.sha256"))
    r = subprocess.run([bash, bsh, "check", fwd(os.path.join(cfg["repo"], "src")), exp], capture_output=True, text=True)
    log.check(r.returncode == 0 and "CRITERION S1 PASS (18 files)" in r.stdout,
              "P3 src/ equals commit 1646c96 (build_o.sh check; build_o.sh SHA-256 %s)" % i_lib.sha256_file(bsh))
    tmp = os.path.join(cfg["work"], "o1-c1-src")
    if os.path.exists(tmp):
        raise SystemExit("%s exists: C1 never overwrites" % tmp)
    shutil.copytree(os.path.join(cfg["repo"], "src"), tmp)
    p = os.path.join(tmp, "m1_consts.h")
    b = bytearray(open(p, "rb").read())
    b[100] ^= 0x01
    open(p, "wb").write(bytes(b))
    r = subprocess.run([bash, bsh, "check", fwd(tmp), exp], capture_output=True, text=True)
    named = [ln.split()[1] for ln in r.stdout.splitlines() if ln.endswith("DIFFERS")]
    log.check(r.returncode != 0 and named == ["m1_consts.h"], "C1 (control) one byte of m1_consts.h changed: the check "
              "FAILS, naming %s" % named)
    p3b(cfg, log)
    # P4o and C2: DEBRIS-O's code, run here
    seed = cfg["test_seed"]
    ss = "%s:%s" % (seed, i_lib.sha256_file(seed))
    idx = ",".join(str(i) for i in range(16))
    outs = {}
    for kind, extra in O.I0_KINDS:
        name = kind + ("-cr" if extra else "")
        op = os.path.join(cfg["work"], "o1-%s.txt" % name)
        cmd = [exe(cfg, O.M1EXE), "traj", kind, "--table", cfg["frame_table"], "--seed", ss, "--idx", idx, "--nsteps",
               "240", "--every", "40", "--out", op, "--model", "full"] + extra
        r = subprocess.run(cmd, capture_output=True, text=True, env=m1env(cfg))
        if r.returncode:
            raise SystemExit("o_m1i %s: %s" % (name, r.stderr))
        outs[name] = op
        la = traj_lines(op)
        h = i_lib.sha256_bytes("\n".join(la).encode())
        log.check(h == O.I0_LINES[name] and len(la) == 16 * 7, "P4o %s: %d state lines, SHA-256 of the lines %s, "
                  "DEBRIS-I's I0 %s" % (name, len(la), h, O.I0_LINES[name]))
    op = os.path.join(cfg["work"], "o1-cft64-plant3.txt")
    cmd = [exe(cfg, O.M1EXE), "traj", "cft64", "--table", cfg["frame_table"], "--seed", ss, "--idx", idx, "--nsteps",
           "240", "--every", "40", "--out", op, "--model", "full", "--plant-x", "3"]
    subprocess.run(cmd, capture_output=True, text=True, env=m1env(cfg))
    la, lb = traj_lines(op), traj_lines(outs["cft64"])
    diff_obj = sorted(set(x.split()[1] for x, y in zip(la, lb) if x != y))
    log.check(diff_obj == ["3"], "C2 (control) object 3's x one ulp up: P4o's equality FAILS in object 3 alone (objects "
              "differing: %s)" % diff_obj)
    # R1d: DEBRIS-O's staged O2 cases on this i_run
    st = cfg["o_stage"]
    ex = {}
    for line in open(os.path.join(st, "EXPECTED.sha256"), "rb").read().decode("ascii").splitlines():
        h, rel = line.split(None, 1)
        ex[rel.strip().lstrip("*")] = h
    want = {}
    for line in open(os.path.join(st, "o2", "EXPECTED-segs.sha256"), "rb").read().decode("ascii").splitlines():
        h, case = line.split()
        want[case] = h
    first = True
    for case in sorted(want):
        meta = json.load(open(os.path.join(st, "o2", case + ".json"), "rb"))
        files = ["o2/%s.runs.bin" % case, "o2/%s.init.bin" % case, "img/%s" % meta["image"]]
        okin = all(i_lib.sha256_file(os.path.join(st, x)) == ex.get(x) for x in files)
        pre = os.path.join(cfg["work"], "r1d-" + case)
        r = subprocess.run([exe(cfg, "i_run"), "run", "--image", os.path.join(st, "img", meta["image"]), "--runs",
                            os.path.join(st, "o2", case + ".runs.bin"), "--init", os.path.join(st, "o2", case + ".init.bin"),
                            "--lanes", str(meta["lanes"]), "--depth", str(meta["depth"]), "--out", pre],
                           capture_output=True, text=True)
        got = i_lib.sha256_file(pre + ".seg.bin") if r.returncode == 0 else "-"
        if first:
            bb = bytearray(open(pre + ".seg.bin", "rb").read())
            bb[len(bb) // 2] ^= 0x01
            log.check(i_lib.sha256_bytes(bytes(bb)) != want[case], "C-R1 (control) %s's segment file with one byte "
                      "changed: R1d's comparison FAILS" % case)
            first = False
        log.check(okin and r.returncode == 0 and got == want[case], "R1d %s: inputs DEBRIS-O's staged ones: %s; segments "
                  "%s, the desktop's %s" % (case, okin, got, want[case]))
    log.w("Z's images, banks and manifests are recorded by mode programs (programs.json, its log)")
    sys.exit(1 if log.close() else 0)


# ------------------------------------------------------------------ O2 (o_harness.py's mode_o2, on Z)

O.O2_CRIT = O.O2_CRIT.replace("S at binary32, binary64, binary128 and binary256; F at binary64, binary128 and binary256 "
                              "(the plan's section 11).",
                              "For DEBRIS-P: Z (degree 20, LF, sw:4096, so 8 lanes) at binary64, binary128 and binary256, "
                              "its images from programs.json (DEBRIS-P's plan, \"The design\" section 2).")


# ------------------------------------------------------------------ O3 and O5 carried over by hash

O3C_CRIT = """o3carry: O3's parts other than the gravity part, for Z, carried over by hash (DEBRIS-P's plan, "The design" section 2;
DEBRIS-O's letters: (a) central, (c) tides, (d) bodies, (e) frame, (f) drag, (g) shadow, (h) srp), fixed before the data:
 C-O3c (control, first): the comparison below, given DEBRIS-O's planted srp image (part-srp-d8-noclamp_xa at binary256,
     its row in studies/debris-o/compiles.tsv) for srp at binary256, must FAIL; equal = control FAILED;
 (1) each part, generated for Z by DEBRIS-O's harness (o_harness.py gen_system: tests/o_gen.py part(<p>, 20, "fp64",
     28, 7, 3)) into studies/debris-p/systems/part-<p>-d20.cftl, differs from DEBRIS-O's part-<p>-d8.cftl in its
     first line alone, and that line is a comment (it starts with ';');
 (2) each, compiled by 9e8ff270's cftc at sw:512, --steps 40, at binary32, binary64, binary128 and binary256
     (tests/p_compile.py, capped at 600 CPU-s, one at a time), has an image and a bank with the SHA-256 of DEBRIS-O's
     compile of part-<p>-d8 at that format; so every result DEBRIS-O logged on those images holds for Z's parts:
     O2's part runs, O3 (a) and (c) to (f), o3gh's (g) and (h), and O5 (a) (testpo, through (d) bodies) and O5 (b)
     (Lasser's tides, through (c) tides);
 not carried, held by the lead (2026-12-08): O3 (b), Z's gravity part at degree 20, and O5 (c), its truncation, which
     runs through it: recorded as waiting."""


O1P3B_CRIT = """o1p3b: O1's P3b alone, after DEBRIS-P's slip in o1_desktop.001.log (its guard read more than 20 source lines,
and both records hold 20): this desktop's build log (tests/build_o.sh, unchanged) holds BUILD PASS, and every
source line it prints equals DEBRIS-O's build record's (studies/debris-o/logs/build_desktop.001.txt), line for
line, at least one line; the binaries' SHA-256 are the ones this build printed, each reported beside DEBRIS-O's
(equal or not, no criterion: a PE link stamp may differ, INFERRED)."""


def mode_o1p3b(cfg, a):
    log = i_lib.Log(cfg["logs"], "o1p3b_desktop", SCRIPT, [O1P3B_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    p3b(cfg, log)
    sys.exit(1 if log.close() else 0)


def mode_o3carry(cfg, a):
    log = i_lib.Log(cfg["logs"], "o3carry", SCRIPT, [O3C_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    orow = {}
    for r in rows_of(os.path.join(cfg["repo"], "studies", "debris-o", "compiles.tsv")):
        if r["result"] == "compiled":
            orow[r["stem"]] = r
    planted = orow["part-srp-d8-noclamp_xa-fp256"]

    def same_as_o(cftp_sha, bank_sha, orr):
        return cftp_sha == orr["cftp_sha256"] and bank_sha == orr["bank_sha256"]
    ok_c = not same_as_o(planted["cftp_sha256"], planted["bank_sha256"], orow["part-srp-d8-fp256"])
    log.check(ok_c, "C-O3c (control) DEBRIS-O's planted srp image %s against DEBRIS-O's srp at binary256 %s: the "
              "comparison FAILS" % (planted["cftp_sha256"], orow["part-srp-d8-fp256"]["cftp_sha256"]))
    for p in NONGRAV:
        path, _info, stem = O.gen_system(cfg, p, degree=20)
        mine = open(path, "rb").read().decode("ascii").split("\n")
        theirs = open(os.path.join(cfg["repo"], "studies", "debris-o", "systems", "part-%s-d8.cftl" % p),
                      "rb").read().decode("ascii").split("\n")
        d = [k for k, (x, y) in enumerate(zip(mine, theirs)) if x != y]
        log.check(len(mine) == len(theirs) and d == [0] and mine[0].startswith(";"),
                  "(1) %s (%s): part-%s-d20.cftl (SHA-256 %s) differs from DEBRIS-O's part-%s-d8.cftl in line(s) %s, a "
                  "comment" % (p, LETTER[p], p, i_lib.sha256_file(path), p, [k + 1 for k in d]))
        for fmt in ("fp32", "fp64", "fp128", "fp256"):
            st = "%s-%s" % (stem, fmt)
            rc, man, row = compile_sys(cfg, path, fmt, "sw:512", st, cap=600.0, log=log, probe="P1 O3 carry")
            if rc != 0:
                log.check(False, "(2) %s %s: %s" % (p, fmt, row["result"]))
                continue
            c = i_lib.sha256_file(os.path.join(cfg["img"], st + ".cftp"))
            b = i_lib.sha256_file(os.path.join(cfg["img"], st + ".bank"))
            orr = orow["part-%s-d8-%s" % (p, fmt)]
            log.check(same_as_o(c, b, orr), "(2) %s (%s) at %s: image %s, bank %s; DEBRIS-O's part-%s-d8-%s image %s, "
                      "bank %s" % (p, LETTER[p], fmt, c, b, p, fmt, orr["cftp_sha256"], orr["bank_sha256"]))
    log.w("WAITING (held by the lead, 2026-12-08): O3 (b), Z's gravity part at degree 20 "
          "(studies/debris-p/systems/part-grav-d20.cftl), and O5 (c), its truncation")
    sys.exit(1 if log.close() else 0)


# ------------------------------------------------------------------ O3 (b) and O5 (c) for Z: the gravity part at degree 20
# (held by the lead 2026-12-08; GO 2026-12-09 05:2x, after its compile on aibox and merge-aibox). Built from
# o_harness.py's own functions (gen_system, need_image with no compile, Program, i2_inputs, part_values, part_run,
# m1_kern, Cmp, rel_check, i2_margins, scaled, read_lasser_rows); the loop is mode_o3's and mode_o5's, cut to the
# gravity part at degree 20 and binary256 (decision 5), with the controls run before the criterion's data.

GRAV_DEG = 20
GRAV_FMT = "fp256"
GRAV_STEM = "z-grav-d20-fp256-sw4096"        # tests/p_z.py's stem; compiled on aibox, merged by p_z.py merge-aibox
GRAV_SRC = "studies/debris-p/systems/part-grav-d20.cftl"
GRAV_SRC_SHA = "0d708aab31b7f3d163ee4fdc0aaac48c8f7f04a1c9996272b94b8a44f7aa9c0c"
GRAV_IMG_SHA = "42ee1f619f50a7545dcefb240781ff713e3dd49567395b6b30337c3388374a36"   # the lead's 05:00 relay; its row
GRAV_BANK_SHA = "8731914f3c4678715bfe48bbc6935bcc729cabcec839aa356ab13e05ce2ba5aa"
GRAV_MAN_SHA = "d5a3a3984638b6dbc3c66b5485a1ab222c7ecf56f0d8de1f5151e18ec4984e94"


def grav_program(cfg, log):
    """Z's gravity part at degree 20, binary256: the source generated again by DEBRIS-O's gen_system and held to its
    SHA-256; the image aibox compiled, held to its row in studies/debris-p/compiles.tsv (machine aibox) and to the
    constants above; never compiled here (need_image with compile_ok False)."""
    src, info, _stem0 = O.gen_system(cfg, "grav", degree=GRAV_DEG)
    s_sha = i_lib.sha256_file(src)
    rows = [r for r in rows_of(os.path.join(cfg["repo"], "studies", "debris-p", "compiles.tsv"))
            if r["stem"] == GRAV_STEM and r["result"] == "compiled"]
    got = {k: i_lib.sha256_file(os.path.join(cfg["img"], GRAV_STEM + ext))
           for k, ext in (("cftp", ".cftp"), ("bank", ".bank"), ("manifest", ".manifest.json"))}
    ok = (s_sha == GRAV_SRC_SHA and len(rows) == 1 and rows[0].get("machine") == "aibox" and
          rows[0]["source_sha256"] == GRAV_SRC_SHA and rows[0]["format"] == GRAV_FMT and rows[0]["target"] == "sw:4096"
          and rows[0]["cftp_sha256"] == got["cftp"] == GRAV_IMG_SHA and rows[0]["bank_sha256"] == got["bank"] ==
          GRAV_BANK_SHA and rows[0]["manifest_sha256"] == got["manifest"] == GRAV_MAN_SHA)
    log.check(ok, "G0 the gravity part at degree %d: source %s (generated again: %s; want %s); the record's rows for "
              "%s: %d (machine %s); image %s, bank %s, manifest %s, each equal to its row's and to the lead's relay" % (
                  GRAV_DEG, os.path.relpath(src, cfg["repo"]).replace("\\", "/"), s_sha, GRAV_SRC_SHA, GRAV_STEM,
                  len(rows), rows[0].get("machine") if rows else None, got["cftp"], got["bank"], got["manifest"]))
    if not ok:
        sys.exit(log.close() or 1)
    man = O.need_image(cfg, src, GRAV_FMT, GRAV_STEM, log, target="sw:4096", compile_ok=False)
    prog = O.Program(cfg, src, info, man, GRAV_FMT, GRAV_STEM)
    log.w("part grav %s: %d lane params, %d outputs, depth %d, steps %s" % (
        GRAV_FMT, len(prog.lane_names), len(info["state"]), prog.depth, man.get("steps")))
    return prog


O3B_CRIT = """o3b: O3 (b) for Z (DEBRIS-P's plan "The design" section 2 and decision 5; DEBRIS-O's letter (b), the plan's "(a)";
the lead's GO, 2026-12-09 05:2x), fixed before the data:
 G0 the gravity part at degree 20 (studies/debris-p/systems/part-grav-d20.cftl, generated again by DEBRIS-O's gen_system
    and held to SHA-256 0d708aab...) at binary256 alone, from the image compiled on aibox and merged
    (z-grav-d20-fp256-sw4096: image, bank and manifest held to its row in studies/debris-p/compiles.tsv, machine aibox,
    and to the lead's relay, image 42ee1f61...); nothing is compiled here;
 inputs: I2's for (b) (o_harness.i2_inputs, PRNG seed I2_SEED: 936 lanes by E1's recipe, |r| 6,600 to 8,000 km, and
    the test seed's 64), binary64; one segment on the executor (i_run); M1's kernel o_m1i kern grav cft256 --nmax 20;
 the margins first (o_harness.i2_margins, unchanged: every plant's estimated movement at least 2^20 x its tolerance);
 controls, before the criterion's data, on the first 100 lanes, each of which must FAIL (b)'s criterion:
    C5 c2_2 (C22) scaled by (1 + 2^-100); C10 every C and S taken through binary64 (and P1, PZ0 from them) at
    binary256 (no binary128: decision 5);
 criterion (b) at binary256: |program - M1| <= 2^-200 x each component's largest |M1| over the 1,000 inputs; the lane
    marks counted and reported."""


def ctl_run(log, prog, lv, M, name, idx, plant, k=200):
    lv2 = [dict(lv[i]) for i in idx]
    for d in lv2:
        plant(prog, d)
    segs, _m, _o, _h, _i = O.part_run(prog, "p-o3b-%s-%s" % (name, prog.stem), lv2)
    P = segs[0][2]
    dl = O.Cmp(prog, "fp256").diffs(P, [M[i] for i in idx])
    ok, worst, over = O.rel_check(dl, len(P[0]), k)
    log.check(not ok, "%s (control) grav d%d fp256 on %d lanes: the criterion FAILS, as it must (largest share of the "
              "bound %.3g, %d values over)" % (name, GRAV_DEG, len(idx), worst, over))


def mode_o3b(cfg, a):
    log = i_lib.Log(cfg["logs"], "o3b", SCRIPT, [O3B_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    O.i2_margins(cfg, log)
    prog = grav_program(cfg, log)
    inp = O.i2_inputs(cfg)
    lanes = inp["grav"]
    h_in = i_lib.sha256_bytes(json.dumps([{k: repr(v) for k, v in sorted(x.items())} for x in lanes]).encode())
    lv = [O.part_values(prog, "grav", x) for x in lanes]
    M, hi, ho, model = O.m1_kern(cfg, "grav", "cft256", lanes, "p-o3b-m1-grav-d%d-cft256" % GRAV_DEG, nmax=GRAV_DEG)
    log.w("M1 cft256 (%s): %d lanes, its input file %s, its output file %s; the inputs as text %s" % (
        model, len(M), hi, ho, h_in))
    log.check(len(M) == len(lanes) == 1000, "the lanes: %d inputs, %d M1 outputs (want 1,000)" % (len(lanes), len(M)))
    first = list(range(100))

    def p_c22(prog_, d):
        d["c2_2"] = O.scaled(prog_, d["c2_2"])
    ctl_run(log, prog, lv, M, "C5", first, p_c22)
    via64 = prog.vals.grav(prog.vals.Cs, prog.vals.Ss, conv=lambda s_: prog.vals.q(Fraction(float(V.dec(s_)))))
    moved = [nm for nm in via64 if (nm[0] in "cs" and nm[1].isdigit()) or nm.startswith("p1_") or nm.startswith("pz_")]

    def p_64(prog_, d):
        for nm in moved:
            d[nm] = via64[nm]
    log.w("C10's plant: %d lane params taken through binary64, %d of them changed" % (
        len(moved), sum(1 for nm in moved if via64[nm] != lv[0].get(nm))))
    ctl_run(log, prog, lv, M, "C10-fp256", first, p_64)
    segs, _m, _o, hashes, _i = O.part_run(prog, "p-o3b-%s" % prog.stem, lv)
    P = segs[0][2]
    nmk = sum(1 for b in segs[0][3] if b & 0x80)
    log.w("(b) grav d%d: program fp256 image %s depth %d, %d lanes, marks %d; runs %s, init %s, segments %s" % (
        GRAV_DEG, i_lib.sha256_file(os.path.join(cfg["img"], prog.stem + ".cftp")), prog.depth, len(lv), nmk,
        hashes["runs"], hashes["init"], hashes["segs"]))
    dl = O.Cmp(prog, "fp256").diffs(P, M)
    ok, worst, over = O.rel_check(dl, len(P[0]), 200)
    nz = sum(1 for (_i, _c, d, _a) in dl if d)
    log.check(ok, "O3 (b) grav d%d fp256: |program - M1| <= 2^-200 of each component's largest |M1|; largest share "
              "%.3g, values differing %d of %d" % (GRAV_DEG, worst, nz, len(dl)))
    sys.exit(1 if log.close() else 0)


O5C_CRIT = """o5c: O5 (c) for Z (DEBRIS-P's plan "The design" section 2, O5; DEBRIS-O's O5 (c); the lead's GO, 2026-12-09 05:2x,
which asks for both readings below), reported, NO criterion; the gravity part as o3b's G0 (degree 20, binary256, the
aibox image held to its row; nothing compiled here); Lasser et al.'s two files read from --lasser (the downloads
folder; this desktop's cfg names the box stage's dl, which lacks them), held first to the SHA-256 DEBRIS-O's o5.001.log
logged for them (00orbit_itrf.txt ff7d151c..., 02gravityfield_itrf.txt dc74fcde...):
 (i) DEBRIS-O's measure: at every tenth of the 2,880 epochs (288), the part at Lasser et al.'s TRF position
     (00orbit_itrf.txt, the decimal strings rounded once into binary256) against their degree 2..180 field
     (02gravityfield_itrf.txt): the largest |da| (the norm) over the epochs, m/s^2: the truncation past degree 20,
     reported beside DEBRIS-O's d8 1.549e-04 and d12 1.145e-04 m/s^2 (studies/debris-o/logs/o5.001.log, binary64);
 (ii) the plan's letter ("its truncation against degree 20 ... it should be 0 at degree 20"): the same 288 positions,
     rounded to binary64 for both sides, through the part against M1's kernel at degree 20 (o_m1i kern grav cft256
     --nmax 20): the largest |difference| per component and as a norm (m/s^2), the count of values differing, and
     the largest share of 2^-200 x the component's largest |M1| over the 288 (1 or less: at rounding; 0: equal).
 Both are reported; the hand-off says which the plan's line can have meant."""


LASSER_SHA = {"00orbit_itrf.txt": "ff7d151c16fdfe325d1d3a50ca59d260be73d122711ef2297b6fe98994b1b783",
              "02gravityfield_itrf.txt": "dc74fcdefcd8818cde4213938f9bd312e18ffe63e7fbf8471aa0acbf723bb38c"}   # o5.001.log


def mode_o5c(cfg, a):
    import math
    if not a.lasser:
        raise SystemExit("o5c needs --lasser (the downloads folder holding Lasser et al.'s files)")
    log = i_lib.Log(cfg["logs"], "o5c", SCRIPT, [O5C_CRIT], keep_dir=cfg["kept"], modules=MODULES)
    dl_ = os.path.abspath(a.lasser)
    got = {n: i_lib.sha256_file(os.path.join(dl_, n, n)) for n in sorted(LASSER_SHA)}
    if not log.check(got == LASSER_SHA, "L0 Lasser et al.'s files: %s; DEBRIS-O's o5.001.log: %s" % (
            sorted(got.items()), sorted(LASSER_SHA.items()))):
        sys.exit(log.close() or 1)
    prog = grav_program(cfg, log)
    orbt = O.read_lasser_rows(os.path.join(dl_, "00orbit_itrf.txt", "00orbit_itrf.txt"))
    LG = O.read_lasser_rows(os.path.join(dl_, "02gravityfield_itrf.txt", "02gravityfield_itrf.txt"))
    eps = list(range(0, 2880, 10))
    log.check(len(orbt) >= 2880 and len(LG) >= 2880 and all(orbt[e][0] == LG[e][0] for e in eps),
              "the files: %d orbit rows, %d field rows; the 288 epochs' labels agree" % (len(orbt), len(LG)))
    # (i)
    lv = []
    for e in eps:
        d = {"rbx": prog.vals.d(orbt[e][4]), "rby": prog.vals.d(orbt[e][5]), "rbz": prog.vals.d(orbt[e][6])}
        for nm in prog.lane_names:
            d.setdefault(nm, prog.vals.v.get(nm))
        lv.append(d)
    segs, _m, _o, h1, _i = O.part_run(prog, "p-o5c-i-%s" % prog.stem, lv)
    w = 0.0
    for k, e in enumerate(eps):
        av = [prog.vals.value(x) for x in segs[0][2][k]]
        w = max(w, math.sqrt(float(sum((av[i] - LG[e][1 + i]) ** 2 for i in range(3)))))
    log.w("O5 (c)(i) reported, fp256: degrees 2..%d against Lasser et al.'s 2..180 at %d TRF epochs: largest |da| "
          "%.3e m/s^2 (truncation, no criterion); DEBRIS-O's, binary64: d8 1.549e-04, d12 1.145e-04 m/s^2; segments %s" % (
              GRAV_DEG, len(eps), w, h1["segs"]))
    # (ii)
    lanes = [{"rbx": float(orbt[e][1]), "rby": float(orbt[e][2]), "rbz": float(orbt[e][3])} for e in eps]
    lv2 = [O.part_values(prog, "grav", x) for x in lanes]
    segs2, _m2, _o2, h2, _i2 = O.part_run(prog, "p-o5c-ii-%s" % prog.stem, lv2)
    P = segs2[0][2]
    M, hi, ho, model = O.m1_kern(cfg, "grav", "cft256", lanes, "p-o5c-m1-grav-d%d-cft256" % GRAV_DEG, nmax=GRAV_DEG)
    dl = O.Cmp(prog, "fp256").diffs(P, M)
    _ok, worst, over = O.rel_check(dl, len(P[0]), 200)
    nz = sum(1 for (_i, _c, d, _a) in dl if d)
    big = [max((float(d) for (_i, c, d, _a) in dl if c == cc and d is not None), default=0.0) for cc in range(3)]
    nrm = 0.0
    for k in range(len(P)):
        dd = [x for (i_, _c, x, _a) in dl if i_ == k]
        nrm = max(nrm, math.sqrt(sum(float(x) ** 2 for x in dd if x is not None)))
    log.w("O5 (c)(ii) reported, fp256: degrees 2..%d against M1's kernel at degree %d (%s), %d positions (binary64 for "
          "both): largest |difference| per component %s m/s^2, as a norm %.3e m/s^2; values differing %d of %d; largest "
          "share of 2^-200 x the component's largest |M1| %.3g (%d over); segments %s; M1's output file %s" % (
              GRAV_DEG, GRAV_DEG, model, len(P), ["%.3e" % x for x in big], nrm, nz, len(dl), worst, over, h2["segs"],
              ho))
    log.w("O5 (c)(ii) reads: %s" % ("0: every value equal" if nz == 0 else
                                    "at rounding: every difference within 2^-200 of its component's largest |M1|"
                                    if over == 0 else "NOT at rounding: %d values past 2^-200" % over))
    sys.exit(1 if log.close() else 0)


# ------------------------------------------------------------------ O4 on the desktop: a COPY of tests/o_harness.py's
# O4D_CRIT and mode_o4d (DEBRIS-O's, 2026-12-07), for Z; the changes: the criterion's text names Z; the loop runs Z alone;
# Z-full, M1's two spellings of the full model held equal (DEBRIS-P, 2026-12-08)

O4D_CRIT = """O4 on the desktop for Z (a functional test only, no control; the full run is the box's): 8 of I3's 64 (the
first 2 drawn in each band), 2 hours from DEBRIS-H's T_s (480 steps, two one-hour runs of 6 segments); Z at binary64,
binary128 and binary256 where its image compiled (programs.json), against M1 set to Z's forces, M1's full model
(o_m1i traj --model prog --nmax 20 --srp 1: central, degrees 2..20, the Sun, the Moon, 28-band drag, radiation pressure
with the conical shadow, frame = 1) at native64 --cr, cft64, cft128 and cft256, from the seed's binary64 states and cram
at T_s.
Criterion (tests/i_analyze.py's, DEBRIS-I's, reused unchanged): |program at p - M1 at the matching kind| <=
64 n 2^-p S + T_frame at every boundary and object, S = 7e6 m and T_frame = 1e-3 m for positions, S = 8e3 m/s and
T_frame = 1e-6 m/s for velocities; binary64 / native64 --cr reported beside; t equals M1's host stage time at every
boundary, exactly. Every mark is replayed by lang.run before its state is used; a criterion is evaluated only on unmarked
or replayed-equal states.
Measurements: the share of each tolerance used (median and largest); binary64 against binary256, position, at 1 and 2
hours.
Z-full (DEBRIS-P): M1's --model prog --nmax 20 --srp 1 equals --model full (tests/o_m1i.c model_of, READ): at native64
--cr and cft64 the two runs' state lines are equal, line for line."""


def mode_o4d(cfg, a):
    import i_analyze as A
    log = i_lib.Log(cfg["logs"], "o4_desktop", SCRIPT, [O4D_CRIT], keep_dir=cfg["kept"],
                    modules=MODULES + [os.path.join(HERE, "i_analyze.py")])
    picks, rows = i3_sample(cfg, log)
    sel = sorted([p[0] for p in picks] + [p[1] for p in picks])
    log.w("desktop objects: 8 (2 a band), seed indices %s" % sel)
    rows_sel = [rows[i] for i in sel]
    T0 = Fraction(rows[0][1])
    nsteps = 480
    steps = list(range(40, nsteps + 1, 40))
    pj = programs(cfg)
    for P in [p for p in ("Z",) if p in pj["programs"]]:
        pr = pj["programs"][P]
        N = pr["degree"]
        log.w("")
        log.w("== %s: degree %d, layout %s, %s ==" % (P, N, pr["layout"], pr["target"]))
        precs = {}
        fmts = [f for f in ("fp64", "fp128", "fp256") if f in pr["images"]]
        for fmt in fmts:
            prog = get_program(cfg, P, fmt, log)
            rp, ip, spec, init = build_program_runs(prog, T0, 2, 6, rows_sel, "o4d-%s" % prog.stem)
            pre = os.path.join(cfg["work"], "o4d-%s" % prog.stem)
            drive(cfg, prog, rp, ip, len(sel), pre)
            rec, lb = A.read_prog_segs(pre + ".seg.bin", sel, prog.nstate, prog.esz)
            marks = V.read_marks(pre + ".marks.bin", prog.nscr, prog.nstate, prog.esz)
            log.w("program %s %s: image %s, runs %s, init %s, segments %s; marks %d" % (
                P, fmt, i_lib.sha256_file(os.path.join(cfg["img"], prog.stem + ".cftp")), i_lib.sha256_file(rp),
                i_lib.sha256_file(ip), i_lib.sha256_file(pre + ".seg.bin"), len(marks)))
            for (r_, s_, l_, pre_s, post_s) in marks:
                run = spec[r_]
                ref, _fl = interp_lane(prog, pre_s[:prog.nstate], pre_s[prog.nstate:], prog.bank_params(run["values"]),
                                       40)
                eq = same(prog, ref, post_s)
                log.w("  mark run %d seg %d lane %d (index %d): replayed, %s" % (r_ + 1, s_, l_, sel[l_],
                                                                                "equal" if eq else "DIFFERS"))
                if not eq:
                    raise SystemExit("a replay differs: the lane's later states are void; the redo is not built for "
                                     "the desktop test")
            precs[fmt] = rec
        m1recs = {}
        for kind in ("native64", "cft64", "cft128", "cft256"):
            op = os.path.join(cfg["work"], "o4d-m1-%s-%s.txt" % (P, kind))
            m1_traj(cfg, kind, sel, nsteps, op, ["--model", "prog", "--nmax", str(N), "--srp", "1"] + cr_args(kind))
            m1recs[kind], _k = A.read_m1_traj(op)
            log.w("M1 %s%s --model prog --nmax %d --srp 1: output sha256 %s" % (
                kind, " --cr" if cr_args(kind) else "", N, i_lib.sha256_file(op)))
            if kind in ("native64", "cft64"):       # Z-full (DEBRIS-P)
                opf = os.path.join(cfg["work"], "o4d-m1-%s-%s-full.txt" % (P, kind))
                m1_traj(cfg, kind, sel, nsteps, opf, ["--model", "full"] + cr_args(kind))
                la, lb = traj_lines(op), traj_lines(opf)
                log.check(la == lb and len(la) == len(sel) * (nsteps // 40 + 1), "Z-full M1 %s%s: --model prog --nmax "
                          "20 --srp 1 and --model full give the same %d state lines" % (
                              kind, " --cr" if cr_args(kind) else "", len(la)))
        for fmt in fmts:
            for kind in ([A.KIND_OF[fmt]] + (["native64"] if fmt == "fp64" else [])):
                fails, shares, tbad, nanp = A.i3_compare(precs[fmt], fmt, m1recs[kind], A.FMT_OF_KIND[kind], steps, sel,
                                                         A.P_OF[fmt])
                med, big, n = A.stats(shares)
                text = ("O4 desktop %s %s against %s: %d values at %d boundaries x %d objects; share of the tolerance "
                        "median %.3g, largest %.3g; t mismatches %d; NaN pairs %d; over %d" % (
                            P, fmt, kind, n, len(steps), len(sel), med, big, len(tbad), nanp, len(fails)))
                if kind == A.KIND_OF[fmt]:
                    log.check(not fails and not tbad, text)
                else:
                    log.w("(beside) " + text)
        if "fp64" in precs and "fp256" in precs:
            for n in (240, 480):
                d = [A.pos_diff(precs["fp64"][(i, n)][1:4], "fp64", precs["fp256"][(i, n)][1:4], "fp256") for i in sel]
                med, big, _n = A.stats(d)
                log.w("%s binary64 against binary256 at %d h: position difference median %.3e m, largest %.3e m "
                      "(8 objects)" % (P, n // 240, med, big))
    sys.exit(1 if log.close() else 0)


# ------------------------------------------------------------------ the box's run folder: a COPY of tests/o_harness.py's
# STAGE_CRIT and mode_stage (DEBRIS-O's, 2026-12-07), for Z; the changes: the criterion's text; tests/ carries p_o.py and
# p_compile.py; the sample's copy in the ledger is debris-p/o4_sample.tsv (DEBRIS-P, 2026-12-08). Every other line is
# DEBRIS-O's: programs.json (Z alone) drives the O4 and O6 plans, and o4_m1_runs and m1_configs (o_harness.py's) give Z
# its runs: M1 --model prog --nmax 20 --srp 1 at four kinds, C-O4 (--srp 0), C-O5 (--nmax 19), C-O5b (--nmax 7), no O7;
# O6's M1 configurations m1-Z-<kind> and m1-full-cft256 (the latter equal to m1-Z-cft256 by tests/o_m1i.c, kept as
# DEBRIS-O's form had it: --only may leave it out on the box).

STAGE_CRIT = """stage (DEBRIS-P, for Z): the box's run folder in/ (written once: refused if it exists), every file listed in
in/EXPECTED.sha256: tests/ (p_o.py, o_harness.py, i_lib.py, o_vals.py, o_gen.py, o_compile.py, p_compile.py,
i_analyze.py, build_o.sh, i_run.c, o_m1i.c), src/
(the 18 files, checked against src_1646c96.sha256 first), the archive 9e8ff270 (checked against lead.md's SHA-256),
dl/ (EIGEN6-C4.gfc, lnxp1900p2053.421, header.421), frame_h0.bin, DEBRIS-H's seed and test seed, img/ (the images the
desktop compiled and O2 held), o2/ (each O2 case's runs and INIT files and the desktop's segment SHA-256), o4/ (the
sample's 8 batches, Z's 24 hour runs at each format, the M1 runs: O4's and the controls'; no O7: Z is the full
model), o6/ (the
plan: each configuration's runs, workers' INIT files or steps, fixed here from the desktop's functional rates).
ESTIMATEs of the box's wall time, from the desktop's functional rates (calib) times 1.5 to 2.5 (the box's thread
BELIEVED slower, as DEBRIS-I's plan took it), are logged for O4's full run and O6's window."""


def mode_stage(cfg, a):
    import shutil
    out = os.path.abspath(a.root)
    if os.path.exists(out):
        raise SystemExit("%s exists: stage writes a new folder only" % out)
    log = i_lib.Log(cfg["logs"], "stage", SCRIPT, [STAGE_CRIT], keep_dir=cfg["kept"],
                    modules=MODULES + [os.path.join(HERE, "i_analyze.py")])
    pj = programs(cfg)
    log.w("programs.json SHA-256 %s: route %s, programs %s" % (i_lib.sha256_file(cfg["programs"]), pj["route"],
                                                                sorted(pj["programs"])))
    ind = os.path.join(out, "in")
    for d in ("tests", "src", "dl", "img", "o2", "o4", "o6"):
        os.makedirs(os.path.join(ind, d))
    for n in ("p_o.py", "o_harness.py", "i_lib.py", "o_vals.py", "o_gen.py", "o_compile.py", "p_compile.py", "i_analyze.py",
              "build_o.sh", "i_run.c", "o_m1i.c"):
        shutil.copyfile(os.path.join(HERE, n), os.path.join(ind, "tests", n))
        log.w("tests/%s SHA-256 %s" % (n, i_lib.sha256_file(os.path.join(HERE, n))))
    exp = os.path.join(cfg["repo"], "studies", "debris-i", "src_1646c96.sha256")
    want = dict((l.split()[1], l.split()[0]) for l in open(exp, encoding="ascii"))
    for n, h in want.items():
        sp = os.path.join(cfg["repo"], "src", n)
        if i_lib.sha256_file(sp) != h:
            raise SystemExit("src/%s is not commit 1646c96's" % n)
        shutil.copyfile(sp, os.path.join(ind, "src", n))
    shutil.copyfile(exp, os.path.join(ind, "src_1646c96.sha256"))
    for c, sha in ARCHIVES.items():
        tp = os.path.join(cfg["tools"], "cft-fp256-%s.tar" % c)
        if i_lib.sha256_file(tp) != sha:
            raise SystemExit("archive %s is not lead.md's" % c)
        shutil.copyfile(tp, os.path.join(ind, "cft-fp256-%s.tar" % c))
    for n in ("EIGEN6-C4.gfc", "lnxp1900p2053.421", "header.421"):
        os.makedirs(os.path.join(ind, "dl", n))
        shutil.copyfile(os.path.join(cfg["downloads"], n, n), os.path.join(ind, "dl", n, n))
    shutil.copyfile(cfg["frame_table"], os.path.join(ind, "frame_h0.bin"))
    shutil.copyfile(cfg["seed"], os.path.join(ind, "seed1.txt"))
    shutil.copyfile(cfg["test_seed"], os.path.join(ind, "testseed1.txt"))

    def put_img(stem):
        if not os.path.exists(os.path.join(ind, "img", stem + ".cftp")):
            shutil.copyfile(os.path.join(cfg["img"], stem + ".cftp"), os.path.join(ind, "img", stem + ".cftp"))
    # O2's cases
    cases = []
    for fn in sorted(os.listdir(cfg["work"])):
        if fn.endswith(".runs.bin") and (fn.startswith("o2-") or fn.startswith("o2p-")) and "-c4" not in fn:
            case = fn[:-len(".runs.bin")]
            cases.append((case, case.split("-", 1)[1]))
    exp_lines = []
    for case, stem in cases:
        seg = os.path.join(cfg["work"], case + ".seg.bin")
        shutil.copyfile(os.path.join(cfg["work"], case + ".runs.bin"), os.path.join(ind, "o2", case + ".runs.bin"))
        shutil.copyfile(os.path.join(cfg["work"], case + ".init.bin"), os.path.join(ind, "o2", case + ".init.bin"))
        put_img(stem)
        man = json.load(open(os.path.join(cfg["img"], stem + ".manifest.json"), "rb"))
        esz = WIDTH[man["format"]]
        lanes = os.path.getsize(os.path.join(cfg["work"], case + ".init.bin")) // (man["scratch"]["in"] * esz)
        with open(os.path.join(ind, "o2", case + ".json"), "w", encoding="ascii", newline="\n") as f:
            json.dump({"image": stem + ".cftp", "lanes": lanes, "format": man["format"],
                       "depth": man["target"]["scratch_depth"]}, f)
        exp_lines.append("%s %s" % (i_lib.sha256_file(seg), case))
    logged = set()
    for fn in os.listdir(cfg["logs"]):
        if fn.startswith("o2_") and fn.endswith(".log"):
            for ln in open(os.path.join(cfg["logs"], fn), encoding="ascii"):
                if ln.startswith("driver: runs "):
                    logged.add(ln.split()[-1])
    for ln in exp_lines:
        if ln.split()[0] not in logged:
            raise SystemExit("O2 case %s: its segment file's SHA-256 is in no O2 log" % ln.split()[1])
    with open(os.path.join(ind, "o2", "EXPECTED-segs.sha256"), "w", encoding="ascii", newline="\n") as f:
        f.write("\n".join(exp_lines) + "\n")
    log.w("O2 cases staged: %d (%s)" % (len(cases), ", ".join(c for c, _s in cases)))
    # O4
    picks, rows = i3_sample(cfg, log)
    sample = sorted(i for p_ in picks for i in p_)
    T0 = Fraction(rows[0][1])
    batches = [{"n": b, "idx": sample[8 * b:8 * b + 8], "init": {}} for b in range(8)]
    plan4 = {"programs": {}, "batches": batches, "T_s": str(T0), "runs_per_day": 24, "seg_per_run": 6,
             "m1_runs": o4_m1_runs(pj)}
    progs = {}
    for P, pr in sorted(pj["programs"].items()):
        pp = {"degree": pr["degree"], "depth": pr["depth"], "image": {}, "runs": {}, "nscr": {}}
        for fmt in O6_FMTS:
            if fmt not in pr["images"]:
                continue
            prog = get_program(cfg, P, fmt, log)
            progs[(P, fmt)] = prog
            put_img(prog.stem)
            rp, _ip0, _spec, _init = build_program_runs_n(prog, T0, 24, 6, [rows[i] for i in batches[0]["idx"]],
                                                          "o4box-%s" % prog.stem)
            shutil.copyfile(rp, os.path.join(ind, "o4", "runs-%s-%s.bin" % (P, fmt)))
            pp["image"][fmt], pp["runs"][fmt], pp["nscr"][fmt] = prog.stem + ".cftp", "runs-%s-%s.bin" % (P, fmt), prog.nscr
            for b in batches:
                ip = os.path.join(ind, "o4", "init-%s-%s-b%d.bin" % (P, fmt, b["n"]))
                V.write_init(ip, prog.esz, lanes_init(prog, [rows[i] for i in b["idx"]], T0))
                b["init"].setdefault(P, {})[fmt] = os.path.basename(ip)
            log.w("O4 %s %s: image %s, 24 runs of 6 segments, runs file SHA-256 %s" % (P, fmt, prog.stem,
                                                                                    i_lib.sha256_file(rp)))
        plan4["programs"][P] = pp
    with open(os.path.join(ind, "o4", "plan.json"), "w", encoding="ascii", newline="\n") as f:
        json.dump(plan4, f, indent=1)
    log.w("O4 M1 runs (each over the 8 batches): %s" % "; ".join("%s %s %s (serves %s)" % (
        r["name"], r["kind"], " ".join(r["args"]), ",".join(r["serves"])) for r in plan4["m1_runs"]))
    lp = os.path.join(cfg["ledger"], "debris-p", "o4_sample.tsv")
    if not os.path.exists(lp):
        with open(lp, "w", encoding="ascii", newline="\n") as f:
            f.write("# DEBRIS-P P1's O4 sample (DEBRIS-O's I3 draw, unchanged): seed index, perigee band (0 <400, 1 400-600, 2 600-800, "
                    "3 >=800 km), batch\n")
            for b in batches:
                for i in b["idx"]:
                    f.write("%d\t%d\t%d\n" % (i, band_of(perigee_km(rows[i][2])), b["n"]))
    log.w("O4 sample in the ledger (debris-p/o4_sample.tsv), SHA-256 %s; 64 objects, 8 batches of 8" %
          i_lib.sha256_file(lp))
    # O6
    rates = json.load(open(os.path.join(cfg["work"], "calib-rates.json"), "rb"))
    configs = []
    est_total = 0.0
    # Each run aims at O6_TARGET_S at the desktop's rate (the plan's section 10), in whole segments of 40 steps for a
    # program (K segments, in runs of at most 6 from T0) and whole steps for M1, with no floor of one hour: I5's floor
    # (one 6-segment block, 240 M1 steps) made the M1 runs at cft256 12 to 14 times the aim at O's forces and O6's
    # window 284 min at the desktop's rates (stage.001.log, 2026-12-07 10:37), against the plan's about 2 hours.
    # V6 voids a run under 60 s on the box, so each run aims at 70 s times the largest box/desktop speed factor known
    # (the lead's rule, 2026-12-07 10:45, taken for every configuration so that a desktop reading low today for every
    # kind, as it does for the full model, still leaves each box run at 70 s or more).
    speed = dict(I5_SPEED)
    speed["m1-full-cft256 (G4 W=1 against today's calib)"] = G4_FULL_CFT256_W1 / rates["m1-full-cft256"]
    fmax = max(speed.values())
    tgt = O6_TARGET_S * max(1.0, fmax)
    log.w("O6's box/desktop speed factors (box rate / desktop rate): %s; the largest %.3f, so each run aims at %.1f s at "
          "the desktop's rate" % ("; ".join("%s %.3f" % kv for kv in sorted(speed.items())), fmax, tgt))
    for (P, fmt), prog in sorted(progs.items()):
        r = rates["prog-%s-%s" % (P, fmt)]
        K = max(1, int(math.ceil(tgt * r / (64 * 600.0))))
        nruns = int(math.ceil(K / 6.0))
        nseg = int(math.ceil(K / float(nruns)))
        rp, _ip, _spec, _init = build_program_runs_n(prog, T0, nruns, nseg, rows[:64], "o6-%s" % prog.stem)
        shutil.copyfile(rp, os.path.join(ind, "o6", "runs-%s-%s.bin" % (P, fmt)))
        for w in range(36):
            V.write_init(os.path.join(ind, "o6", "init-%s-%s-w%02d.bin" % (P, fmt, w)), prog.esz,
                         lanes_init(prog, rows[64 * w:64 * w + 64], T0))
        est = nruns * nseg * 64 * 600.0 / r
        est_total += est * (1 + 1 + 2)
        configs.append({"name": "prog-%s-%s" % (P, fmt), "driver": "i_run", "image": prog.stem + ".cftp",
                        "runs": "runs-%s-%s.bin" % (P, fmt), "init": "init-%s-%s-w%%02d.bin" % (P, fmt),
                        "depth": prog.depth, "nruns": nruns, "nseg": nseg, "desktop_rate": r,
                        "est_wall_s_desktop": est})
    for c in m1_configs(pj):
        r = rates[c["name"]]
        S = max(1, int(math.ceil(tgt * r / (64 * 15.0))))
        est = S * 64 * 15.0 / r
        est_total += est * (1 + 1 + 2)
        configs.append(dict(c, driver="m1i", steps=S, desktop_rate=r, est_wall_s_desktop=est))
    plan6 = {"configs": configs, "basis": "durations from the desktop's functional rates (calib log), each run about "
             "%.1f s at those rates (70 s x the largest box/desktop speed factor known, %.3f); W = 36 counted twice" % (
                 tgt, fmax), "est_window_min_desktop_rates": est_total / 60.0}
    with open(os.path.join(ind, "o6", "plan.json"), "w", encoding="ascii", newline="\n") as f:
        json.dump(plan6, f, indent=1)
    log.w("O6 plan: %s" % "; ".join("%s %s" % (c["name"], ("%d x %d segments" % (c["nruns"], c["nseg"])) if "nseg" in c
                                              else ("steps %d" % c["steps"])) for c in configs))
    # the box's window, from the records: each configuration's W=1 run at its own speed factor (I5's kind; the full
    # model's from G4), its W=18 and W=36 runs at I5's ratios; and the same with the largest factor for every run
    def own(c):
        nm = c["name"]
        if nm == "m1-full-cft256":
            return speed["m1-full-cft256 (G4 W=1 against today's calib)"]
        if nm.startswith("prog-"):
            return I5_SPEED["I5 prog-%s" % nm.split("-")[2]]
        return I5_SPEED["I5 m1-%s" % nm.split("-")[2]]
    w1_own = sum(c["est_wall_s_desktop"] / own(c) for c in configs)
    w1_max = sum(c["est_wall_s_desktop"] / fmax for c in configs)
    win = lambda w1: w1 * (1 + I5_W18 + I5_W36) / 60.0     # noqa: E731
    log.w("ESTIMATE O6's window on the box: %.0f min of runs at each configuration's own speed factor, %.0f min if the box "
          "runs %.3f times the desktop's rate for every configuration (W=1 runs %.0f and %.0f s in all; W=18 and W=36 at "
          "I5's %.3f and %.3f times W=1), before set-up and any run repeated for foreign load; %.0f min at the desktop's "
          "functional rates with W=36 counted twice (I5's form)" % (win(w1_own), win(w1_max), fmax, w1_own, w1_max, I5_W18,
                                                                     I5_W36, est_total / 60))
    # O4's ESTIMATE: every run's CPU time at the desktop's rates, packed on W workers
    W = 18
    G4_NAT64CR_W1, G4_NAT64CR_W18 = 3702.0, 51579.0 / 18    # M1's full model, native64 --cr, on the box (READ: G4)

    def o4_jobs(box):
        """Each run's seconds (8 objects, a day): at the desktop's functional rates (box False; native64 --cr, never
        calibrated on the desktop, at G4's W=1 box rate), or on the box (box True: cft256 and native64 --cr at G4's W=18
        share of a worker, the full model's, so an upper bound for the programs' forces; the rest at the desktop's rate
        times its I5 speed factor, over I5's W=18 slowing of 1.285)."""
        jobs = []
        for P, pr in plan4["programs"].items():
            for fmt in pr["image"]:
                r = rates["prog-%s-%s" % (P, fmt)]
                if box:
                    r = r * I5_SPEED["I5 prog-%s" % fmt] / I5_W18
                jobs += [8 * 86400.0 / r] * 8
        for run in plan4["m1_runs"]:
            # its desktop rate: the calibrated configuration of its kind at the nearest degree (the full model at cft64
            # at the highest program's degree, a lower bound on its cost: BELIEVED)
            if "full" in run["args"] and run["kind"] == "cft256":
                key = "m1-full-cft256"
            else:
                n = 20 if "full" in run["args"] else int(run["args"][run["args"].index("--nmax") + 1])
                P = min(pj["programs"], key=lambda q: abs(pj["programs"][q]["degree"] - n))
                key = "m1-%s-%s" % (P, run["kind"])
            if run["kind"] == "native64":       # O4's native64 runs carry --cr
                r = G4_NAT64CR_W18 if box else G4_NAT64CR_W1
            elif run["kind"] == "cft256" and box:
                r = G4_FULL_CFT256_W18
            else:
                r = rates[key] * (I5_SPEED["I5 m1-%s" % run["kind"]] / I5_W18 if box else 1.0)
            jobs += [8 * 86400.0 / r] * 8
        jobs.sort(reverse=True)
        lanes_t = [0.0] * W
        for j in jobs:
            k = lanes_t.index(min(lanes_t))
            lanes_t[k] += j
        return jobs, max(lanes_t)
    jobs, tot = o4_jobs(False)
    jobs_b, tot_b = o4_jobs(True)
    log.w("ESTIMATE O4's full run: %d runs on %d workers (longest-first packing); at the desktop's functional rates %.0f "
          "CPU-min in all and %.0f min of wall time; on the box's records (M1 at cft256 at G4's W=18 rate of the full "
          "model, %.0f object-s/s a worker; the rest at I5's speed factors and W=18 slowing) %.0f CPU-min and %.0f min of "
          "wall time; the longest single run %.0f min on the box" % (
              len(jobs), W, sum(jobs) / 60, tot / 60, G4_FULL_CFT256_W18, sum(jobs_b) / 60, tot_b / 60, jobs_b[0] / 60))
    # EXPECTED
    lines = []
    for dp, _dn, fns in os.walk(ind):
        for fn in sorted(fns):
            pth = os.path.join(dp, fn)
            lines.append("%s  %s" % (i_lib.sha256_file(pth), os.path.relpath(pth, ind).replace("\\", "/")))
    lines.sort(key=lambda s: s.split("  ", 1)[1])
    with open(os.path.join(ind, "EXPECTED.sha256"), "w", encoding="ascii", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    tot_b = sum(os.path.getsize(os.path.join(dp, fn)) for dp, _dn, fns in os.walk(out) for fn in fns)
    log.w("staged %d files, %d bytes; EXPECTED.sha256 SHA-256 %s" % (len(lines), tot_b,
                                                                     i_lib.sha256_file(os.path.join(ind, "EXPECTED.sha256"))))
    sys.exit(1 if log.close() else 0)


# ------------------------------------------------------------------ the box's modes (o_harness.py's own functions), with
# their criteria's texts naming Z (their code is plan-driven: in/o4/plan.json and in/o6/plan.json, which stage writes)

O.BOX_O4_CRIT = O.BOX_O4_CRIT.replace(
    "box-o4: O4's full run (a day of I3's 64 objects), the controls' M1 runs and O7's;",
    "box-o4 (DEBRIS-P, for Z): O4's full run (a day of I3's 64 objects) and the controls' M1 runs (no O7: Z is the full "
    "model);").replace(
    " each program (in/o4/plan.json: S, and F where built)", " Z (in/o4/plan.json)").replace(
    " M1 at each program's forces (o_m1i --model prog --nmax N --srp 1)",
    " M1 at Z's forces, M1's full model (o_m1i --model prog --nmax 20 --srp 1)").replace(
    "C-O5 (--nmax N - 1) for each program, and C-O5b (--nmax 7) when a\n    program is above degree 8 (one run serving every "
    "program)", "C-O5 (--nmax 19), and C-O5b (--nmax 7)")
O.BOX_O6_CRIT = O.BOX_O6_CRIT.replace(
    "box-o6: O6, the rates on the box", "box-o6 (DEBRIS-P, for Z): O6, the rates on the box").replace(
    "each program (S, and F where built) at binary64", "Z at binary64").replace(
    "M1 at each program's forces (o_m1i rate --model prog --nmax N --srp 1)",
    "M1 at Z's forces (o_m1i rate --model prog --nmax 20 --srp 1, M1's full model)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode")
    ap.add_argument("--cfg")
    ap.add_argument("--program", default="Z")
    ap.add_argument("--formats", default="fp64")
    ap.add_argument("--nlanes", type=int, default=0)
    ap.add_argument("--nruns", type=int, default=2)
    ap.add_argument("--root")
    ap.add_argument("--width", type=int, default=18)
    ap.add_argument("--only", default="")
    ap.add_argument("--lasser", help="o5c: the downloads folder holding Lasser et al.'s files (held to O's SHA-256)")
    a = ap.parse_args()
    if a.mode.startswith("box-"):
        p = O.box_paths(os.path.abspath(a.root))
        {"box-build": lambda: O.box_build(p), "box-o1": lambda: O.box_o1(p, a.width),
         "box-o4": lambda: O.box_o4(p, a.width), "box-o6": lambda: O.box_o6(p, [x for x in a.only.split(",") if x])
         }[a.mode]()
        return
    if a.program != "Z":
        raise SystemExit("p_o.py runs Z alone")
    cfg = cfg_load(a.cfg)
    cpu = i_lib.Cpu("p_o-%s" % a.mode, cfg.get("cpu_ledger"))
    try:
        fn = {"programs": mode_programs, "o1": mode_o1, "o1p3b": mode_o1p3b, "o2": O.mode_o2, "o3carry": mode_o3carry,
              "o3b": mode_o3b, "o5c": mode_o5c, "o4d": mode_o4d,
              "calib": O.mode_calib, "stage": mode_stage}.get(a.mode)
        if fn is None:
            raise SystemExit("no mode %s" % a.mode)
        fn(cfg, a)
    finally:
        cpu.close()


if __name__ == "__main__":
    main()
