# verifier-O's re-check of DEBRIS-O's fix

The agent's final message, which is its report, filed verbatim by cft-debris's lead at 2026-12-08 12:43 -0700 with `cft-debris-ledger\dispatch\file_report.py`. Model claude-sonnet-5-5; final message timestamped 2026-12-08T19:43:15.447Z (UTC). Harness usage: <subagent_tokens>265510</subagent_tokens><tool_uses>8</tool_uses><duration_ms>65432</duration_ms>. The text below is identical in the agent's own transcript and in the completion notice the lead received (after unescaping the notice's HTML entities); a one-character change was shown to break that comparison. Body SHA-256 `1631bfc426ec1bddaa2a11c923a192b8e9a6d195d481208b8f3c29bda49fa924`.

This is verifier-O's re-check of DEBRIS-O's fix, copied at the merge as filed in the ledger's `filed\DEBRIS-O-verifier-O-recheck-report.md` (it names no desktop path), with this paragraph added.

---

**verifier-O re-check of DEBRIS-O's O3 (g)(h) fix: no defect found.**

1. **The derivation: confirmed.**
   - I differentiated both acos arguments myself, and my results equal the fix report's.
     - Inside C = A+B: 1−x/A = dB/(A(A+B)) and 1−(C−x)/B = dA/(B(A+B)).
     - Inside C = B−A: 1+x/A = dB/(A(B−A)) and 1−(C−x)/B = dA/(B(B−A)).
   - So the second argument's slack is (A/B)² times the first's, and the band's limit d < 2^-30·B(B±A)/A holds.
   - This agrees with my first-pass construction. There, penumbra inputs at 2^-16 to 2^-23 A from the edge had 1−|(C−x)/B| of 3e-12 to 2e-10, under 2^-30.
   - On DEBRIS-O's 24 inputs, the first-order values match the 300-digit values within a relative 7.6e-6.

2. **The inputs: confirmed.**
   - I recomputed all 24 from `debris-o\o3gh_inputs.002.tsv` with my own mpmath code. Its SHA-256 is 99c12b6e…, as reported.
   - All 24 are in the penumbra, outside §6's band, and at least 2^-24 A from every edge. Their distances run from 1.25e-7 to 1.54e-5 A, which is 2^-22.9 to 2^-16.0.
   - Altitudes run from 437 to 19,816 km, so all are at least 100 km up.
   - Placement mismatches: 0.

3. **The assertions bite: confirmed.**
   - In a scratch copy of `o_gh2.py`, I raised the distance range to 2^-11 A so that inputs land inside the band.
   - The assertion "every one in the penumbra, outside the band and at least 2^-24 A from every edge" then failed, with 11 of 24 passing and the run exiting 1.
   - The criteria are written in the log header, "CRITERIA (fixed before the data, asserted in code)". The first PASS line is at line 37, after them.
   - The kept script is 771dda36…, as reported.

4. **The results: confirmed.**
   - I re-ran `o_gh2.py` from clean in my scratch, with my own compiles and my own M1 build. It gave 14 checks and 0 failed, and regenerated an inputs file with the same SHA-256 (99c12b6e…). `o3gh.002.log` also hashes to aebb069d… as reported.
   - **Finite on every side:** yes, at fp64, fp128 and fp256.
   - **ν against mpmath:** the largest |ν − ν_mp| is 9.8e-8 at fp64, 3.2e-25 at fp128 and 1.8e-62 at fp256, all inside 2^-4.
   - **Program against M1:** 0 values differ of 72, at fp128 and fp256.
   - **Invalid flag:** clear on all 24 inputs at every format.
   - **C-O3:** its margin is 1.27e30 times the tolerance, and it fails as it must.
   - These match the log.

5. **The narrowing: confirmed.**
   - I had no copy of the earlier build report, so I read §8's (g)(h) bullet at `studies\DEBRIS-O-build.md` line 194 against the log. It says three things:
     - `o3gh.001.log` meets the plan's count for sunlit and umbra only;
     - its finding is false because it looked at x/A alone;
     - `o3gh.002.log` holds 24 such inputs.
   - Each of these is true, and it claims nothing more.
   - A search of the build report finds no other "none can" or "two regions" wording.
   - Notes, not defects:
     - Line 194 gives the plan's "at least 10 of each region" only for sunlit and umbra, so it never says the penumbra is now met.
     - The §2 file table lacks `o_gh2.py`, as the fix report itself says.

**Budget and cleanup:** about 1 CPU-minute by estimate, at most 2 processes at once, nothing running, no host name written here. I removed my planted script copy from scratch, and nothing outside my scratch and `verifier-O.md` was touched.
