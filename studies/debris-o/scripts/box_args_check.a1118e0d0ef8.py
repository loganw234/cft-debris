# box_args_check.py - cft-debris DEBRIS-O (MIT): a desktop check of a staged box folder, run nothing: every input file
# that box-o1, box-o4 and box-o6 would name in a worker's argv exists under <root>/in, and every plan key they read is
# present. Usage: python -I -B box_args_check.py <root>
import json
import os
import sys

root = sys.argv[1]
ind = os.path.join(root, "in")
bad, n = [], 0


def need(rel):
    global n
    n += 1
    if not os.path.isfile(os.path.join(ind, rel)):
        bad.append(rel)


for rel in ("seed1.txt", "testseed1.txt", "frame_h0.bin", "EXPECTED.sha256", "src_1646c96.sha256",
            "cft-fp256-9e8ff270.tar", "tests/build_o.sh", "tests/o_harness.py", "tests/i_lib.py", "tests/o_vals.py",
            "tests/o_gen.py", "tests/o_compile.py", "dl/EIGEN6-C4.gfc/EIGEN6-C4.gfc",
            "dl/lnxp1900p2053.421/lnxp1900p2053.421", "dl/header.421/header.421"):
    need(rel)
# box-o1's R1
cases = [ln.split() for ln in open(os.path.join(ind, "o2", "EXPECTED-segs.sha256"), encoding="ascii") if ln.strip()]
for h, case in cases:
    meta = json.load(open(os.path.join(ind, "o2", case + ".json"), "rb"))
    for k in ("image", "lanes", "depth"):
        assert k in meta, (case, k)
    need("img/" + meta["image"])
    need("o2/%s.runs.bin" % case)
    need("o2/%s.init.bin" % case)
# box-o4
p4 = json.load(open(os.path.join(ind, "o4", "plan.json"), "rb"))
njobs = 0
for b in p4["batches"]:
    assert len(b["idx"]) == 8
    for r in p4["m1_runs"]:
        assert r["kind"] in ("native64", "cft64", "cft128", "cft256") and isinstance(r["args"], list)
        njobs += 1
    for P, pr in sorted(p4["programs"].items()):
        for fmt in ("fp256", "fp128", "fp64"):
            if fmt not in pr["image"]:
                continue
            need("img/" + pr["image"][fmt])
            need("o4/" + pr["runs"][fmt])
            need("o4/" + b["init"][P][fmt])
            assert isinstance(pr["nscr"][fmt], int) and isinstance(pr["depth"], int)
            njobs += 1
# box-o6
p6 = json.load(open(os.path.join(ind, "o6", "plan.json"), "rb"))
for c in p6["configs"]:
    if c["driver"] == "m1i":
        assert isinstance(c["steps"], int) and c["steps"] >= 1 and isinstance(c["args"], list), c["name"]
    else:
        need("img/" + c["image"])
        need("o6/" + c["runs"])
        for w in range(36):
            need("o6/" + c["init"] % w)
# every staged file is in EXPECTED, and every EXPECTED line names a file
exp = set(ln.split(None, 1)[1].strip().lstrip("*") for ln in open(os.path.join(ind, "EXPECTED.sha256"), encoding="ascii")
          if ln.strip())
have = set(os.path.relpath(os.path.join(dp, f), ind).replace(os.sep, "/") for dp, _d, fs in os.walk(ind) for f in fs)
extra = sorted(have - exp - {"EXPECTED.sha256"})
missing = sorted(exp - have)
print("R1 cases %d; O4 jobs %d (%d M1 runs x 8 batches + programs); O6 configs %d (%s)" % (
    len(cases), njobs, len(p4["m1_runs"]), len(p6["configs"]), ", ".join(c["name"] for c in p6["configs"])))
print("input files named %d, absent %d %s; staged files not in EXPECTED %d %s; EXPECTED lines without a file %d %s" % (
    n, len(bad), bad[:5], len(extra), extra[:5], len(missing), missing[:5]))
sys.exit(1 if bad or extra or missing else 0)
