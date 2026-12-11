"""p_p0.py - cft-debris DEBRIS-P: P0's image check at the card's pin, and the card's s = 1 images.

cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-P, 2026-12-08. New; it imports
tests/i_lib.py (DEBRIS-I's, unchanged) and starts tests/p_compile.py (a copy of tests/o_compile.py) once a compile.

Modes:
  check   P0's image check ("The design" section 3): S (degree 8, L2, sw:512) at binary32, binary64, binary128 and
          binary256, and F (degree 12, LF, sw:2048) at binary64, each compiled again from DEBRIS-O's source by the cftc of
          the archive named (the card's pin), one compile at a time; each image (.cftp) and bank (.bank) must equal
          DEBRIS-O's by SHA-256 (DEBRIS-O's rows in studies/debris-o/compiles.tsv). The manifests are compared line by
          line and their differing lines reported (cftc 9 moves the manifest's "version" line: relayed 2026-12-01); no
          criterion on them. C-P0 (control, first, on the first image compiled): the same comparison on a copy of that
          image with one byte changed must FAIL.
          In phase 1 it is tested against 9e8ff270's archive (DEBRIS-O's own pin), where it must pass and C-P0 fail.
  s1      the card's s = 1 images (the lead's ruling, 2026-12-08): each is its 40-step image with the step loop (its
          first REPEAT, count 40) set to 1, nothing else. Held, for S at binary64, binary128 and binary256 and F at
          binary64, to the image cftc writes from the same source with --steps 1 (9e8ff270's cftc): byte for byte, and
          the banks equal. C-S1 (control): the patch on the first inner REPEAT must give an unequal image.
          (DEBRIS-J found its 41 s = 1 / s = 40 pairs to differ in that byte alone: studies/DEBRIS-J-build.md:89.)

usage:
  python -I -B p_p0.py check --repo R --scratch S --py PY --tar <pin archive .tar> --tar-sha SHA --label COMMIT
                              --oimg <DEBRIS-O's images, copied> [--logname p0]
  python -I -B p_p0.py s1 --repo R --scratch S --py PY --oimg DIR
The archive is extracted into <scratch>/pin-<label>/ (a new folder; an existing one is held to the archive member by
member and reused). Images go to <scratch>/p0-<label>/ (check) and <scratch>/s1/ (s1). No path is written here.
"""
import argparse
import csv
import os
import struct
import subprocess
import sys
import tarfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i_lib  # noqa: E402  (DEBRIS-I's, reused unchanged)

SCRIPT = os.path.abspath(__file__)
MODULES = [os.path.join(HERE, m) for m in ("i_lib.py", "p_compile.py")]
BELOW_NORMAL = 0x4000
PREC = {0: "fp32", 1: "fp64", 2: "fp128", 3: "fp256"}
ESZ = {"fp32": 4, "fp64": 8, "fp128": 16, "fp256": 32}
# P0's five images: (program, DEBRIS-O's stem, source, format, target)
P0_SET = [("S", "o0c-d8-L2-fp32-sw512", "studies/debris-o/systems/program-d8-L2.cftl", "fp32", "sw:512"),
          ("S", "o0c-d8-L2-fp64-sw512", "studies/debris-o/systems/program-d8-L2.cftl", "fp64", "sw:512"),
          ("S", "o0c-d8-L2-fp128-sw512", "studies/debris-o/systems/program-d8-L2.cftl", "fp128", "sw:512"),
          ("S", "o0c-d8-L2-fp256-sw512", "studies/debris-o/systems/program-d8-L2.cftl", "fp256", "sw:512"),
          ("F", "o0b-d12-LF-fp64-sw2048", "studies/debris-o/systems/program-d12-LF.cftl", "fp64", "sw:2048")]
S1_SET = [("S", "o0c-d8-L2-fp64-sw512", "studies/debris-o/systems/program-d8-L2.cftl", "fp64", "sw:512"),
          ("S", "o0c-d8-L2-fp128-sw512", "studies/debris-o/systems/program-d8-L2.cftl", "fp128", "sw:512"),
          ("S", "o0c-d8-L2-fp256-sw512", "studies/debris-o/systems/program-d8-L2.cftl", "fp256", "sw:512"),
          ("F", "o0b-d12-LF-fp64-sw2048", "studies/debris-o/systems/program-d12-LF.cftl", "fp64", "sw:2048")]


# ------------------------------------------------------------------ images (n_harness.py's image_parse, copied)

def image_parse(b):
    """A CFTP image's header words and its REPEATs (instruction, count, offset of the count). Copied from
    tests/n_harness.py's image_parse (DEBRIS-N's, itself DEBRIS-J's j_harness.py's; cft-debris's own, MIT)."""
    if len(b) < 32:
        raise ValueError("not an image: %d bytes" % len(b))
    magic, ver, ni, nc, md, prec, flags, sio = struct.unpack_from("<4s7I", b, 0)
    if magic != b"CFTP":
        raise ValueError("not an image: magic %r" % magic)
    fmt = PREC.get(prec)
    cb = 0 if flags & 1 else nc * ESZ[fmt]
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


def step_loop(b):
    """The step loop, by the lead's ruling of 2026-12-08 (18:0x): the image's FIRST REPEAT, whose count must be 40, the
    count's word at the offset read from the image's format holding 40 in its low byte and 0 above it."""
    reps = image_parse(b)["repeats"]
    if not reps:
        raise ValueError("the image has no REPEAT")
    k, cnt, off = reps[0]
    if cnt != 40:
        raise ValueError("the image's first REPEAT (instruction %d) has count %d, not 40" % (k, cnt))
    if b[off] != 40 or b[off + 1:off + 4] != b"\0\0\0":
        raise ValueError("the bytes at the count's offset %d are not 40, 0, 0, 0" % off)
    return k, cnt, off, reps


def patch_count(b, which=0, to=1):
    """The image with REPEAT number `which` (0: the first, the step loop) set to count `to`, every other byte as it was.
    which = 1 is C-S1's plant (the first inner REPEAT). Returns (bytes, instruction, offset, old count)."""
    reps = image_parse(b)["repeats"]
    k, cnt, off = reps[which]
    out = bytearray(b)
    struct.pack_into("<I", out, off, to)
    return bytes(out), k, off, cnt


def patch_s1(b):
    """The s = 1 image of a 40-step image (the lead's conditions, 2026-12-08): asserts before it returns that the step
    loop is the first REPEAT with count 40, its count's low byte at the offset is 40, and exactly one byte differs
    after the patch. Returns (bytes, instruction, offset)."""
    k, _cnt, off, _reps = step_loop(b)
    out, k2, off2, _c = patch_count(b, 0, 1)
    nd = sum(1 for x, y in zip(b, out) if x != y)
    if (k2, off2) != (k, off) or nd != 1 or len(out) != len(b) or out[off] != 1:
        raise ValueError("the patch changed %d bytes" % nd)
    return out, k, off


def write_s1(parent_img, parent_stem, out_dir, out_stem):
    """Write the s = 1 image <out_stem>.cftp beside its record <out_stem>.s1.json (the parent's SHA-256, the step loop's
    instruction and offset, 40 -> 1, the patched image's SHA-256, the parent's bank's SHA-256, untouched). The parent's
    files are read only; nothing is written over an existing file. Returns the record."""
    import json
    pb = open(os.path.join(parent_img, parent_stem + ".cftp"), "rb").read()
    bank = os.path.join(parent_img, parent_stem + ".bank")
    bank_sha0 = i_lib.sha256_file(bank)
    nb, k, off = patch_s1(pb)
    rec = {"parent": parent_stem + ".cftp", "parent_sha256": i_lib.sha256_bytes(pb), "instruction": k, "offset": off,
           "count": [40, 1], "s1": out_stem + ".cftp", "s1_sha256": i_lib.sha256_bytes(nb),
           "bytes_differing": sum(1 for x, y in zip(pb, nb) if x != y), "parent_bank_sha256": bank_sha0,
           "rule": "tests/p_p0.py patch_s1: the first REPEAT, count 40 -> 1 (the lead's ruling, 2026-12-08)"}
    with open(os.path.join(out_dir, out_stem + ".cftp"), "xb") as f:
        f.write(nb)
    if i_lib.sha256_file(bank) != bank_sha0:
        raise SystemExit("the parent's bank changed")
    with open(os.path.join(out_dir, out_stem + ".s1.json"), "x", encoding="ascii", newline="\n") as f:
        json.dump(rec, f, indent=1, sort_keys=True)
        f.write("\n")
    return rec


# ------------------------------------------------------------------ the archive and the compiles

def tar_tree(log, tar, sha_want, dest):
    """The archive's SHA-256, then its tree: extracted into dest (new), or an existing dest held to it member by member."""
    h = i_lib.sha256_file(tar)
    ok = log.check(h == sha_want, "the archive's SHA-256 %s equals the one given (%s)" % (h, sha_want))
    if not ok:
        return False
    n, bad = 0, []
    if not os.path.exists(dest):
        os.makedirs(dest)
        with tarfile.open(tar) as t:
            for m in t.getmembers():
                if m.name.startswith("/") or ".." in m.name.split("/"):
                    raise SystemExit("a member outside the folder: %s" % m.name)
                if m.isfile() or m.isdir():
                    t.extract(m, dest)
        log.w("extracted into <scratch>/%s" % os.path.basename(dest))
    with tarfile.open(tar) as t:
        for m in t:
            if not m.isfile():
                continue
            n += 1
            p = os.path.join(dest, m.name)
            if not os.path.isfile(p) or open(p, "rb").read() != t.extractfile(m).read():
                bad.append(m.name)
    return log.check(not bad and n > 2000, "the tree equals the archive: %d members, %d differ or are missing" % (
        n, len(bad)))


def o_rows(repo):
    rows = list(csv.DictReader(open(os.path.join(repo, "studies", "debris-o", "compiles.tsv"), newline="",
                                    encoding="ascii"), delimiter="\t"))
    out = {}
    for r in rows:
        if r["result"] == "compiled":
            out[r["stem"]] = r
    return out


def compile_one(a, log, fp_python, src_rel, fmt, target, stem, img, cap, probe, steps, label):
    cmd = [a.py, "-I", "-B", os.path.join(HERE, "p_compile.py"), "--fp256", fp_python, "--repo", a.repo, "--src",
           os.path.join(a.repo, src_rel), "--fmt", fmt, "--target", target, "--stem", stem, "--img", img, "--cap",
           "%.0f" % cap, "--probe", probe, "--steps", str(steps), "--archive", label]
    t0 = time.time()
    r = subprocess.run(cmd, capture_output=True, text=True, creationflags=BELOW_NORMAL if sys.platform == "win32" else 0)
    for ln in (r.stdout + r.stderr).strip().splitlines():
        log.w("  " + ln.replace(a.repo.replace("\\", "/"), "<repo>").replace(a.repo, "<repo>")
              .replace(a.scratch.replace("\\", "/"), "<scratch>").replace(a.scratch, "<scratch>"))
    log.w("  compile %s: exit %d (0 compiled, 3 refused, 9 not determined), %.0f s wall" % (stem, r.returncode,
                                                                                            time.time() - t0))
    return r.returncode


def same_files(log, what, img_a, stem_a, want_cftp, want_bank):
    ca = i_lib.sha256_file(os.path.join(img_a, stem_a + ".cftp"))
    ba = i_lib.sha256_file(os.path.join(img_a, stem_a + ".bank"))
    return ca == want_cftp and ba == want_bank, ca, ba


def manifest_diff(pa, pb):
    la = open(pa, "rb").read().decode("utf-8").splitlines()
    lb = open(pb, "rb").read().decode("utf-8").splitlines()
    if len(la) != len(lb):
        return ["line counts %d and %d" % (len(la), len(lb))]
    return ["line %d: %s | %s" % (k + 1, x.strip()[:90], y.strip()[:90]) for k, (x, y) in enumerate(zip(la, lb)) if x != y]


CHECK_CRIT = """P0's image check (the plan's "The design" section 3), fixed before any compile:
 (1) the archive named carries the SHA-256 given (the lead's, from lead.md), and the extracted tree equals it member by
     member;
 (2) for each of S at binary32, binary64, binary128 and binary256 (studies/debris-o/systems/program-d8-L2.cftl, sw:512,
     --steps 40) and F at binary64 (program-d12-LF.cftl, sw:2048, --steps 40): the archive's cftc compiles DEBRIS-O's
     source (its SHA-256 DEBRIS-O's row's) through tests/p_compile.py, one compile at a time, at below-normal priority,
     each capped at twice DEBRIS-O's compile CPU time and at least 600 CPU-s, recorded in studies/debris-p/compiles.tsv;
     the image's and the bank's SHA-256 equal DEBRIS-O's row's (cftp_sha256, bank_sha256): compiled and equal = PASS;
     compiled and different, refused, or not determined = FAIL (a compile not determined is reported so, never as
     refused);
 (3) reported, no criterion: each manifest's lines that differ from DEBRIS-O's;
 C-P0 (control, on the first image compiled, before any comparison is reported): a copy of it with its middle byte
     changed must FAIL (2)'s comparison; equal = control FAILED.
 Z is not compiled again (decision 2 and section 3): its equality at the pin is INFERRED from this check."""


def mode_check(a):
    repo = a.repo
    log = i_lib.Log(os.path.join(repo, "studies", "debris-p", "logs"), a.logname, SCRIPT, [CHECK_CRIT],
                    keep_dir=os.path.join(repo, "studies", "debris-p", "scripts"), modules=MODULES)
    log.w("pin %s: archive %s" % (a.label, os.path.basename(a.tar)))
    tree = os.path.join(a.scratch, "pin-%s" % a.label)
    if not tar_tree(log, a.tar, a.tar_sha, tree):
        sys.exit(log.close() or 1)
    img = os.path.join(a.scratch, "p0-%s" % a.label)
    os.makedirs(img, exist_ok=True)
    orow = o_rows(repo)
    first = True
    for P, ostem, src, fmt, target in P0_SET:
        r = orow[ostem]
        if i_lib.sha256_file(os.path.join(repo, src)) != r["source_sha256"]:
            raise SystemExit("%s is not DEBRIS-O's source" % src)
        cap = max(600.0, 2.0 * float(r["cpu_cycles_s"]))
        stem = "p0-%s-%s" % (a.label, ostem)
        log.w("")
        log.w("%s %s: DEBRIS-O's %s (image %s, bank %s, %s CPU-s); cap %.0f CPU-s" % (
            P, fmt, ostem, r["cftp_sha256"], r["bank_sha256"], r["cpu_cycles_s"], cap))
        rc = compile_one(a, log, os.path.join(tree, "python"), src, fmt, target, stem, img, cap, "P0 %s" % a.label, 40,
                         a.label)
        if rc != 0:
            log.check(False, "(2) %s %s: %s" % (P, fmt, "refused" if rc == 3 else "not determined at its cap" if rc == 9
                                                 else "exit %d" % rc))
            continue
        if first:
            cp = os.path.join(img, stem + ".c-p0.cftp")
            b = bytearray(open(os.path.join(img, stem + ".cftp"), "rb").read())
            k = len(b) // 2
            b[k] ^= 0x01
            with open(cp, "xb") as f:
                f.write(bytes(b))
            c_sha = i_lib.sha256_file(cp)
            log.check(c_sha != r["cftp_sha256"], "C-P0 (control) %s with byte %d changed: image SHA-256 %s, DEBRIS-O's "
                      "%s: the comparison FAILS" % (stem, k, c_sha, r["cftp_sha256"]))
            first = False
        ok, ca, ba = same_files(log, P, img, stem, r["cftp_sha256"], r["bank_sha256"])
        log.check(ok, "(2) %s %s at %s: image %s, bank %s; DEBRIS-O's image %s, bank %s" % (
            P, fmt, a.label, ca, ba, r["cftp_sha256"], r["bank_sha256"]))
        d = manifest_diff(os.path.join(img, stem + ".manifest.json"), os.path.join(a.oimg, ostem + ".manifest.json"))
        log.w("(3) %s %s: the manifest differs from DEBRIS-O's in %d line(s)%s" % (P, fmt, len(d), (": " + "; ".join(
            d[:4])) if d else ""))
    sys.exit(1 if log.close() else 0)


S1_CRIT = """s1: the card's s = 1 images (the lead's ruling of 2026-12-08 on DEBRIS-P's proposal), fixed before any compile:
 the patch (tests/p_p0.py patch_s1) asserts before it writes: the step loop is the image's first REPEAT and its count
     is 40; the count's bytes at the offset read from the image's format are 40, 0, 0, 0; after the patch exactly one
     byte differs from the parent; the parent's bank is untouched (its SHA-256 the same before and after); it writes
     the s = 1 image and a record beside it (<stem>.s1.json: the parent's SHA-256, the instruction, the offset,
     40 -> 1, the s = 1 image's SHA-256); the parent's files and manifest are never written;
 (1) for S at binary64, binary128 and binary256 (program-d8-L2.cftl, sw:512) and F at binary64 (program-d12-LF.cftl,
     sw:2048): 9e8ff270's cftc compiles DEBRIS-O's source with --steps 1 (tests/p_compile.py, one at a time,
     below-normal priority, capped at twice DEBRIS-O's 40-step compile CPU time for that image); DEBRIS-O's
     40-step image (checked first against DEBRIS-O's row), patched, equals that image byte for byte, and the --steps 1
     compile's bank equals the parent's bank byte for byte;
 (2) reported: each patch's record;
 C-S1 (control, on the first program): the same patch applied to the first inner REPEAT (the image's second REPEAT)
     instead of the step loop must give an image unequal to the --steps 1 compile, and the check must report it;
     equal = control FAILED."""


def mode_s1(a):
    repo = a.repo
    log = i_lib.Log(os.path.join(repo, "studies", "debris-p", "logs"), "s1", SCRIPT, [S1_CRIT],
                    keep_dir=os.path.join(repo, "studies", "debris-p", "scripts"), modules=MODULES)
    img = os.path.join(a.scratch, "s1")
    os.makedirs(img, exist_ok=True)
    orow = o_rows(repo)
    first = True
    for P, ostem, src, fmt, target in S1_SET:
        r = orow[ostem]
        ob = open(os.path.join(a.oimg, ostem + ".cftp"), "rb").read()
        if i_lib.sha256_bytes(ob) != r["cftp_sha256"]:
            raise SystemExit("%s is not DEBRIS-O's image" % ostem)
        stem = "s1-%s" % ostem
        cap = 2.0 * float(r["cpu_cycles_s"])       # the lead's cap: twice O's compile time for that image
        log.w("")
        log.w("%s %s: DEBRIS-O's %s (image %s); --steps 1 compile capped at %.0f CPU-s" % (P, fmt, ostem,
                                                                                         r["cftp_sha256"], cap))
        rc = compile_one(a, log, os.path.join(a.scratch, "fp256", "python"), src, fmt, target, stem, img, cap,
                         "s1 9e8ff270", 1, "9e8ff270")
        if rc != 0:
            log.check(False, "(1) %s %s: the --steps 1 compile did not compile (exit %d)" % (P, fmt, rc))
            continue
        cb = open(os.path.join(img, stem + ".cftp"), "rb").read()
        pstem = "s1p-%s" % ostem
        rec = write_s1(a.oimg, ostem, img, pstem)
        pb = open(os.path.join(img, pstem + ".cftp"), "rb").read()
        same_bank = open(os.path.join(img, stem + ".bank"), "rb").read() == open(os.path.join(a.oimg, ostem + ".bank"),
                                                                                  "rb").read()
        nd = sum(1 for x, y in zip(ob, cb) if x != y) if len(ob) == len(cb) else -1
        log.w("(2) %s %s: the patch's record %s.s1.json: parent %s, instruction %d, offset %d, 40 -> 1, s = 1 image %s, "
              "%d byte differing, the parent's bank %s untouched" % (P, fmt, pstem, rec["parent_sha256"],
                                                                      rec["instruction"], rec["offset"],
                                                                      rec["s1_sha256"], rec["bytes_differing"],
                                                                      rec["parent_bank_sha256"]))
        log.check(pb == cb and same_bank, "(1) %s %s: the patched 40-step image (step loop at instruction %d, count's "
                  "offset %d) equals the --steps 1 compile byte for byte (sha256 %s); its bank equals the parent's: %s; "
                  "the 40-step and --steps 1 images differ in %d byte(s)" % (P, fmt, rec["instruction"], rec["offset"],
                                                                             i_lib.sha256_bytes(cb), same_bank, nd))
        if first:
            c2, k2, off2, cnt2 = patch_count(ob, 1, 1)
            log.check(c2 != cb, "C-S1 (control) %s %s: the same patch on the first inner REPEAT (instruction %d, count %d "
                      "-> 1, offset %d) gives %s, unequal to the --steps 1 compile: the check FAILS it" % (
                          P, fmt, k2, cnt2, off2, i_lib.sha256_bytes(c2)))
            first = False
    sys.exit(1 if log.close() else 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("check", "s1"))
    ap.add_argument("--repo", required=True)
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--py", required=True)
    ap.add_argument("--oimg", required=True)
    ap.add_argument("--tar")
    ap.add_argument("--tar-sha")
    ap.add_argument("--label")
    ap.add_argument("--logname", default="p0")
    a = ap.parse_args()
    a.repo, a.scratch = os.path.abspath(a.repo), os.path.abspath(a.scratch)
    if a.mode == "check":
        if not (a.tar and a.tar_sha and a.label):
            raise SystemExit("check needs --tar, --tar-sha and --label")
        mode_check(a)
    else:
        mode_s1(a)


if __name__ == "__main__":
    main()
