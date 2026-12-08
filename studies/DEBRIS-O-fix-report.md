# DEBRIS-O's fix report (verifier-O's O3 (g)(h) defect)

The agent's final message, which is its report, filed verbatim by cft-debris's lead at 2026-12-08 12:41 -0700 with `cft-debris-ledger\dispatch\file_report.py`. Model claude-opus-5-5; final message timestamped 2026-12-08T19:41:15.545Z (UTC). Harness usage: <subagent_tokens>150730</subagent_tokens><tool_uses>44</tool_uses><duration_ms>539931</duration_ms>. The text below is identical in the agent's own transcript and in the completion notice the lead received (after unescaping the notice's HTML entities); a one-character change was shown to break that comparison. Body SHA-256 `7bc667a3813d8a243033826664ca058e15a53de39658151b646b832bdc87315a`.

This is DEBRIS-O's report of its fix, copied at the merge as filed in the ledger's `filed\DEBRIS-O-fix-1.md` (it names no desktop path), with this paragraph added. The file table it calls "§2's" is the build report's section 1, where the lead added `tests\o_gh2.py`'s row at the merge.

---

**DEBRIS-O fix report (verifier-O's O3 (g)(h) defect)**

verifier-O is right. My finding in `o3gh.001.log` and the build report was false. The 24 penumbra inputs I built pass every assertion the plan gives that region outside the band: 14 checks, 0 failed.

**What I found (COMPUTED, step 1)**
- I wrote x = (C² + A² − B²)/(2C). Its slope dx/dC is B/(A+B) at C = A+B and B/(B−A) at C = B−A.
- Inside the edge C = A+B, at a distance d:
  - 1 − x/A = dB/(A(A+B))
  - 1 − (C−x)/B = dA/(B(A+B))
- Inside the edge C = B−A, at a distance d:
  - 1 + x/A = dB/(A(B−A))
  - 1 − (C−x)/B = dA/(B(B−A))
- So (C−x)/B's distance from 1 is (A/B)² times x/A's. A penumbra input is outside the band for every d < 2⁻³⁰·B(B±A)/A.
  - At 6,600 km that is 3.45e-7 rad, or 2^-13.7 A.
  - At 26,378 km it is 2^-18.5 A.
  - Both are far above 2⁻²⁴ A. My claim looked at x/A alone.
- In the new log the first-order formulas agree with mpmath's 100-digit values within a relative 7.6e-6 on every input.

**What I ran (MEASURED)**
- `tests\o_gh2.py` is new. It has the cft-debris and MIT header and its own seed, and reuses `o_harness.py`'s (g)(h) code unchanged by import. It is kept by hash as `studies\debris-o\scripts\o_gh2.771dda36b238.py`, and the log also names the SHA-256 of `o_harness.py` (28ecde9f…).
- Its criteria are written in the log before the data and asserted.
- A dry run of the input builder alone came first. It ran nothing else and wrote no log.
- **The new log:** `studies\debris-o\logs\o3gh.002.log`, SHA-256 `aebb069d3cb55e5b30da7f09451c2a5261949807f38247b9c2bfbf42aade426a`, 14 checks, 0 failed.
- **The new inputs:** ledger `debris-o\o3gh_inputs.002.tsv`, SHA-256 `99c12b6ef0f9df920fca35484ad68ab4ad63d74395ccaeae0263c9ebd495546e`, 24 lanes.
  - 12 lie inside each edge, 437 to 19,816 km up.
  - Their distance from the edge runs from 2^-22.9 A to 2^-16.0 A.
  - 1 − |(C−x)/B| runs from 4.0e-12 to 3.5e-10, against the band's 9.3e-10.
  - The script asserts before the data that every input is in the penumbra, outside the band, at least 2⁻²⁴ A from every edge, and at least 100 km up.
- **(h) outside the band, at fp64, fp128 and fp256:** every output is finite on every side (the program, M1 at the matching kind, and native64 `--cr` at fp64). ν is within 2⁻⁴ of mpmath on every side; the largest gaps are 9.8e-8, 3.2e-25 and 1.8e-62.
- **The comparison with M1:** the plan gives no criterion outside the band, only a report of each difference. The program and M1 differ on 0 of 24 inputs at every format, and by 0 ulps at fp64 against both cft64 and native64 `--cr`.
- **(g):** 0 values differ at fp128 and fp256, so the criterion is met. At fp64 the difference is 0 ulps.
- **The invalid flag** is clear on all 24 inputs, in (g) and (h), at every format.
- **C-O3:** its margin is 1.27e30 times the tolerance, and the control fails as it must.
- **Left as they were:**
  - `o3gh.001.log` (cf4183a1) and `o3gh_inputs.001.tsv` (a7c74c08);
  - the plan and its draft-6 copy (5b24a1c9…9431).

**What changed, in which files**
- **`studies\DEBRIS-O-build.md`:** §8's (g)(h) bullet is narrowed, and nothing else changed. It now says three things:
  - `o3gh.001.log`'s inputs hold no such penumbra input, so that log meets the plan's count for sunlit and umbra only;
  - its finding that none can exist is false (verifier-O), because it looked at x/A alone;
  - `o3gh.002.log` (`tests\o_gh2.py`) holds 24 such inputs.
  - The file's SHA-256 is now afd19261…ac75.
- **`studies\debris-o\MANIFEST.sha256`:** 96 files, all OK (0641709f…1b4a). It adds `logs/o3gh.002.log` and `scripts/o_gh2.771dda36b238.py`.
- **New files:** `tests\o_gh2.py`, plus the log, kept script and input set above.
- **The correction to my phase 2 report's Limits:** strike the bullet saying no penumbra input can lie both outside the band and 2⁻²⁴ A from an edge, and with it "holds for sunlit and umbra only". Such inputs exist whenever B ≫ A. `o3gh.002.log` tests 24 of them, 14/0.
- **One thing I left alone:** §2's file table in the build report does not list `tests\o_gh2.py`. You asked me to add nothing else, so the corrected bullet names it instead. Whether the table gets a row is yours to decide.
- **The ledger:** two entries in DEBRIS-O.md, at the fix's start and its end, with heading times taken from `date`.

**The checks**
- The earlier records all pass:
  - `SHA256SUMS` 32 OK; debris-a 29 files;
  - manifests b 54, c 136, d 73, e 60, f 61, g 43, h 149, i 119, j 38, k 37, l 38, m 151, n 89, o 96.
- There is no `__pycache__` in the repository or the ledger.
- The privacy scan of 108 files found 0 home paths, host names, user names or addresses.
- **A stray file:** one of my grep runs crashed and left `grep.exe.stackdump` in the repository root, written at 12:40:00. I deleted it by its literal path and ran the scan again in Python.
- `git status` shows only untracked files: the 12 from before plus `tests\o_gh2.py`.

**CPU used**
- `o_gh2.py`: 3.2 CPU-s by cycles, from the CPU ledger.
- The dry run, hashing and scans: about 0.3 CPU-min (ESTIMATE).
- In all, under 1 of the 15 CPU-min, and about 10 minutes of the 2 hours. Neither budget was approached.
- At most 2 of my processes ran at once (Python and one exe).

No GPU, WSL, card or box was used. Nothing is committed, and nothing of mine is running.
