"""m_card.py - cft-debris DEBRIS-M: gate M2's controls and comparisons on the card (the lead's runs). Standard library
only: it runs in WSL's cft-gpu or on nvidia-box, from the run root that tests/m_gpu.sh prepared, and on the desktop
(--desktop-test: no artifact, no lock, no card; a functional test only).

cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-M, 2026-11-24, from DEBRIS-J's
tests/j_harness.py (its J0 controls and its J1/J3 comparisons, cft-debris's own, MIT).

usage (from the root):
  python3 -I -B in/tests/m_card.py controls . --out m2ctl --jrun build/j_run --artifact hip:0 --expect-device NAME
          --other-device NAME2 [--env K=V ...] [--lock FILE] [--smi nvidia|amd --smi-index N]
  python3 -I -B in/tests/m_card.py check . --svc m2svc --ctl m2ctl
In an option's value a '+' stands for a space.

CRITERIA (DEBRIS-M's plan, gate M2; fixed before any card run, asserted below):
 controls (each inside the lock, the card read before and after):
  D0  j_run load of both s = 1 images at depth 512 with --expect-device NAME: exit 0, both CFT_OK with the staged
      SHA-256, and a device line naming NAME; that line is kept (ctl/device.txt) as the reference of M2(b);
  C-M2 j_run run with --expect-device NAME2 (another card's name) on M2's piece 0 at binary64: exit 5 after a device
      line, with no image line (refused before any image loads);
  C-M3 M2's piece 0 at binary256 from C-M3's INIT (J3's lanes, one lane's x one ulp up: plan.json's cm3 lane, the first
      from 21 up whose plant survives the piece on the desktop's executor; lane 21's is rounded away): its record
      against J3's first record (states and lane bytes): exactly that lane differs (its state among what differs), and
      every other lane is equal, state and lane byte.
 check (after the service's hour, from its run folder):
  (a) each format's 6 pieces: the record the manifest names for piece k equals J3's record k + 1 in every lane's state
      and lane byte (J3's records are (0, 40 (k + 1)); a piece's is (0, 40): the headers are not compared); the 6
      pieces' runs files are the staged ones (their SHA-256), and so carry J3's run 0's bank and shared values;
  (b) every attempt's device line equals D0's line; every good piece's largest call is under 1,000 ms, and no attempt
      was stopped by j_run's 1,000-ms abort (exit 6); no good piece is LATE;
  (d) every restart's rerun (rewrites.tsv) compared equal, record and marks; after a restart the records still equal
      J3's ((a) covers every piece, before and after).
  (c) is the process tree's (tests/m_wincheck.py on Windows; ps on Linux), outside this script.
"""
import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i_lib  # noqa: E402
import m_lib as L  # noqa: E402
import m_gsvc as G  # noqa: E402

SCRIPT = os.path.abspath(__file__)
MODULES = [os.path.join(HERE, m) for m in ("m_lib.py", "m_gsvc.py", "i_lib.py", "h_lib.py")]
CRIT = __doc__.split("CRITERIA", 1)[1]


def run_j(argv, prefix, env):
    with open(prefix + ".stdout.txt", "xb") as fo, open(prefix + ".stderr.txt", "xb") as fe:
        p = subprocess.run([str(x) for x in argv], stdout=fo, stderr=fe, env=env, timeout=1800)
    out = L.read(prefix + ".stdout.txt").decode("utf-8", "replace").splitlines()
    err = L.read(prefix + ".stderr.txt").decode("utf-8", "replace").splitlines()
    dev = [ln[7:] for ln in out if ln.startswith("device ")]
    return p.returncode, out, err, dev[0] if dev else None


def lock_take(path, wait):
    if not path:
        return None
    import fcntl
    if not os.path.isfile(path):
        raise SystemExit("the lock file %s does not exist (never created here)" % path)
    fd = os.open(path, os.O_RDONLY)
    t0 = time.time()
    while True:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return fd
        except OSError:
            if time.time() - t0 > wait:
                raise SystemExit("the lock was not won in %g s" % wait)
            time.sleep(1.0)


def lock_drop(fd):
    if fd is None:
        return
    import fcntl
    fcntl.flock(fd, fcntl.LOCK_UN)
    os.close(fd)


def cmd_controls(a):
    os.chdir(a.root)
    plan = json.load(open("in/plan.json", encoding="ascii"))
    if os.path.exists(a.out):
        raise SystemExit("%s exists: a new folder each time" % a.out)
    os.makedirs(a.out)
    log = i_lib.Log(a.out, "m2_controls", SCRIPT, [CRIT], keep_dir=None, modules=MODULES)
    n, bad, unl = L.expected_check("in")
    log.check(n > 0 and not bad and not unl, "B0 the %d staged files carry their SHA-256 (%d differ, %d unlisted)" % (
        n, len(bad), len(unl)))
    test = a.desktop_test
    env = dict(os.environ)
    env.update(dict(x.split("=", 1) for x in a.env))
    jrun = a.jrun
    log.w("j_run %s sha256 %s; artifact %s; expect %r; other %r; env %s; lock %s; smi %s %s; desktop test %s" % (
        jrun, L.sha256_file(jrun + (".exe" if G.WIN and not jrun.endswith(".exe") else "")), a.artifact,
        a.expect_device, a.other_device, " ".join(a.env), a.lock, a.smi, a.smi_index, test))
    dev_args = [] if test else ["--artifact", a.artifact]
    fd = None if test else lock_take(a.lock, 480)
    try:
        b = G.smi_read(a.smi, a.smi_index)
        log.w("card before: %s" % b["line"])
        # D0
        argv = [jrun, "load", "--depth", 512, "--out", os.path.join(a.out, "d0")] + dev_args
        if not test:
            argv += ["--expect-device", a.expect_device]
        for fmt in ("fp64", "fp256"):
            argv += ["--image", "in/" + plan["formats"][fmt]["image"]]
        rc, out, err, dev = run_j(argv, os.path.join(a.out, "d0"), env)
        exp = L.expected_read("in/EXPECTED.sha256")
        loads = [ln[5:] for ln in out if ln.startswith("load ")]
        good = [x for x in loads if " status CFT_OK " in x and x.split()[2] == exp.get(x.split()[0][3:])]
        name_ok = test or (dev is not None and dev.startswith("cft hip: %s = %s (" % (a.artifact, a.expect_device)))
        log.check(rc == 0 and len(good) == 2 and name_ok, "D0 load: exit %s, %d of 2 images CFT_OK with the staged "
                  "SHA-256, device line %s" % (rc, len(good), "names the expected card" if name_ok else repr(dev)))
        with open(os.path.join(a.out, "device.txt"), "x", encoding="utf-8", newline="\n") as f:
            f.write((dev or "none") + "\n")
        # C-M2
        m2 = plan["m2"]["formats"]["fp64"]
        if test:
            log.w("C-M2: the card's control, not run in a desktop test")
        else:
            argv = [jrun, "run", "--artifact", a.artifact, "--expect-device", a.other_device, "--depth", 512, "--out",
                    os.path.join(a.out, "cm2"), "--image", "in/" + plan["formats"]["fp64"]["image"], "--runs",
                    "in/" + m2["runs"] % 0, "--init", "in/" + m2["init"], "--lanes", m2["lanes"]]
            rc, out, err, dev = run_j(argv, os.path.join(a.out, "cm2"), env)
            img = [ln for ln in out if ln.startswith("image ")]
            log.check(rc == 5 and dev is not None and not img, "C-M2 (control) --expect-device %r: exit %s, device line "
                      "%s, image line %s (must be exit 5, a line, no image)" % (a.other_device, rc,
                                                                                 "present" if dev else "absent", bool(img)))
        # C-M3
        m2b = plan["m2"]["formats"]["fp256"]
        n_l, esz = m2b["lanes"], 32
        cm3_init = "in/" + m2b["cm3"]["init"]
        if a.test_lanes:
            # a desktop test: the planted INIT's first N lanes (lane 21 among them)
            n_l = a.test_lanes
            cm3_init = os.path.join(a.out, "cm3-test.init.bin")
            L.write_new(cm3_init, L.read("in/" + m2b["cm3"]["init"])[:n_l * plan["formats"]["fp256"]["nscr"] * esz])
        argv = [jrun, "run", "--depth", 512, "--out", os.path.join(a.out, "cm3"), "--image",
                "in/" + plan["formats"]["fp256"]["image"], "--runs", "in/" + m2b["runs"] % 0, "--init",
                cm3_init, "--lanes", n_l, "--seg-steps", 1, "--keep-every", 40,
                "--warmup-lanes", 8, "--abort-ms", 1000] + dev_args
        if not test:
            argv += ["--expect-device", a.expect_device]
        rc, out, err, dev = run_j(argv, os.path.join(a.out, "cm3"), env)
        if rc == 0:
            got = L.read(os.path.join(a.out, "cm3.seg.bin"))
            ref = L.rec_slice(L.read("in/" + m2b["j3ref"]), m2b["lanes"], esz, n_l, 0)
            # the headers differ by design ((0, 40) here, (0, 40) in J3's first record too, but zeroed on both sides so
            # that only states and lane bytes are compared)
            d = L.lanes_differ(b"\0" * 8 + got[8:], b"\0" * 8 + ref[8:], n_l, esz)
            lanes = sorted({x[1] for x in d})
            kinds = sorted({x[2] for x in d})
            log.check(lanes == [m2b["cm3"]["lane"]] and "state" in kinds,
                      "C-M3 (control) lane %d's x one ulp up: lanes differing from J3's record 1: %s (%s); must be exactly "
                      "lane %d, its state among what differs" % (m2b["cm3"]["lane"], lanes[:10], kinds, m2b["cm3"]["lane"]))
        else:
            log.check(False, "C-M3 (control): j_run exit %s: %s" % (rc, " | ".join(err[-3:])))
        aft = G.smi_read(a.smi, a.smi_index)
        log.w("card after: %s" % aft["line"])
    finally:
        lock_drop(fd)
    sys.exit(1 if log.close() else 0)


def cmd_check(a):
    os.chdir(a.root)
    plan = json.load(open("in/plan.json", encoding="ascii"))
    svc = a.svc
    cfg = json.load(open(os.path.join(svc, "service.json"), encoding="ascii"))
    log = i_lib.Log(os.path.join(svc, "logs"), "m2_check", SCRIPT, [CRIT], keep_dir=None, modules=MODULES)
    ref_dev = L.read(os.path.join(a.ctl, "device.txt")).decode("utf-8").strip() if a.ctl else None
    rows = [ln.rstrip("\n").split("\t") for ln in open(os.path.join(svc, "manifest.tsv"), encoding="ascii")
            if ln.strip() and not ln.startswith("#")]
    for t in cfg["tracks"]:
        fmt = t["fmt"]
        M = plan["m2"]["formats"][fmt]
        esz, n = L.ESZ[fmt], t["lanes"]
        j3 = L.read("in/" + M["j3ref"])
        ref = b"".join(L.rec_slice(j3, M["lanes"], esz, n, k) for k in range(6))   # all lanes but in a test
        rs = L.rec_size(n, esz)
        bad, seen = [], 0
        for k in range(6):
            r = [q for q in rows if q[1] == t["name"] and int(q[2]) == k and q[13] == "run"]
            if not r:
                bad.append((k, "no record"))
                continue
            seen += 1
            got = L.read(r[0][4])
            if L.sha256_bytes(got) != r[0][5]:
                bad.append((k, "the record does not match the manifest"))
                continue
            if L.sha256_file(t["runs"] % k) != M["piece_sha256"][k]:
                bad.append((k, "the runs file is not the staged one"))
            if got[8:] != ref[k * rs + 8:(k + 1) * rs]:
                d = L.lanes_differ(b"\0" * 8 + got[8:], b"\0" * 8 + ref[k * rs + 8:(k + 1) * rs], n, esz)
                bad.append((k, "%d lane-differences, lanes %s" % (len(d), sorted({x[1] for x in d})[:8])))
        log.check(not bad and seen == 6, "M2(a) %s %s: %d of 6 pieces' records against J3's records 1 to 6 (%d lanes): "
                  "%s" % (t["name"], fmt, seen, n, "all equal, every state and lane byte" if not bad else bad))
    # (b) from the service's logs
    lines = []
    for fn in sorted(os.listdir(os.path.join(svc, "logs"))):
        if fn.startswith("gsvc.") and fn.endswith(".log"):
            lines += [ln.rstrip("\n") for ln in open(os.path.join(svc, "logs", fn), encoding="utf-8")]
    pieces = [ln for ln in lines if " PIECE " in ln]
    refl = [ln.split("reference line (the first good attempt's): ", 1)[1] for ln in lines if "DEVICE reference line" in ln]
    devs_ok = all(x == ref_dev for x in refl) if ref_dev is not None else bool(refl)
    differs = [ln for ln in pieces if "DIFFERS from the reference" in ln]
    oks = [ln for ln in pieces if ": OK;" in ln]
    late = [ln for ln in oks if "; LATE by " in ln]
    cmax = []
    for ln in oks:
        try:
            cmax.append(float(ln.split("call max ", 1)[1].split(" ms", 1)[0]))
        except (IndexError, ValueError):
            cmax.append(float("inf"))
    aborts = [ln for ln in pieces if "j_run exit 6" in ln]
    log.check(devs_ok and not differs and oks and max(cmax) < 1000.0 and not late and not aborts,
              "M2(b) %d good attempts: the reference line of each service start equals D0's (%s), no attempt's line "
              "differs (%d); the largest call %.1f ms (under 1,000), and attempts stopped by the 1,000-ms abort %d; LATE "
              "pieces %d" % (len(oks), devs_ok, len(differs), max(cmax) if cmax else -1, len(aborts), len(late)))
    rw = os.path.join(svc, "rewrites.tsv")
    rwl = [ln.rstrip("\n").split("\t") for ln in open(rw, encoding="ascii")] if os.path.exists(rw) else []
    log.check(len(rwl) >= 1 and all(q[5] == "equal" and q[6] == "equal" for q in rwl),
              "M2(d) restarts' reruns: %d, %s (at least one, every one equal)" % (
                  len(rwl), ["%s p%s %s/%s" % (q[1], q[2], q[5], q[6]) for q in rwl]))
    sys.exit(1 if log.close() else 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["controls", "check"])
    ap.add_argument("root")
    ap.add_argument("--out", default="m2ctl")
    ap.add_argument("--svc", default="m2svc")
    ap.add_argument("--ctl", default="m2ctl")
    ap.add_argument("--jrun", default="build/j_run")
    ap.add_argument("--artifact", default="hip:0")
    ap.add_argument("--expect-device")
    ap.add_argument("--other-device")
    ap.add_argument("--env", action="append", default=[])
    ap.add_argument("--lock", default=None)
    ap.add_argument("--smi", default="none", choices=["none", "nvidia", "amd"])
    ap.add_argument("--smi-index", type=int, default=0)
    ap.add_argument("--desktop-test", action="store_true")
    ap.add_argument("--test-lanes", type=int, default=0, help="desktop tests: C-M3 on the first N lanes")
    a = ap.parse_args()
    a.expect_device = G.plus(a.expect_device)
    a.other_device = G.plus(a.other_device)
    if a.cmd == "controls":
        if not a.desktop_test and not (a.expect_device and a.other_device and a.lock):
            raise SystemExit("controls on the card need --expect-device, --other-device and --lock")
        return cmd_controls(a)
    return cmd_check(a)


if __name__ == "__main__":
    main()
