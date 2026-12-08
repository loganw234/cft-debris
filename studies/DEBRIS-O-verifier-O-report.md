# verifier-O's report on DEBRIS-O

> **The lead's redaction** (2026-12-08): this copy masks the desktop's host name as `<host>`, once, in attack 9. The unredacted filing, from the same two records, had SHA-256 71898efdf2e4961f91b3d63e4a565370c96bd33070a2d542783577fc59e33576 and is not kept in the ledger.

The agent's final message, which is its report, filed verbatim by cft-debris's lead at 2026-12-08 12:31 -0700 with `cft-debris-ledger\dispatch\file_report.py`. Model claude-sonnet-5-5; final message timestamped 2026-12-08T19:30:33.801Z (UTC). Harness usage: <subagent_tokens>251129</subagent_tokens><tool_uses>95</tool_uses><duration_ms>976668</duration_ms>. The text below is identical in the agent's own transcript and in the completion notice the lead received (as sent); a one-character change was shown to break that comparison. Body SHA-256 `6f95dff1dfb68f23228687886d1016cefd00971108b75d092e5b8932b3b5edd7`.

At the merge the lead wrote this report's full desktop paths as `<ledger>` (the ledger beside this repository) and `<scratch>` (the agents' scratch folders). The text as filed is in the ledger's `filed\DEBRIS-O-verifier-O-report.md`, where the host name is already masked as above. Nothing else is changed. Its defect was fixed: see `studies\DEBRIS-O-fix-report.md` and `studies\DEBRIS-O-verifier-O-recheck-report.md`.

---

**verifier-O report, DEBRIS-O**

I found one defect: a false finding in O3 (g)(h) about penumbra inputs. The other attacks are confirmed, except F's O2, which I could not re-run. My entries are in `<ledger>\verifier-O.md`, and my scratch is `<scratch>\verifier-O\`.

**Defect**
- **Where:** the O3 (g)(h) finding in `studies\debris-o\logs\o3gh.001.log` lines 32–34 and 68, and in the report's Limits ("holds for two regions only").
- **What it says:** "no penumbra input is both outside the band and 2^-24 A from an edge", because x/A = 1 − dC·B/(A(A+B)).
- **Why it is false:** it looks at x/A only. The second acos argument, (C−x)/B, reaches its bound much sooner: 1−(C−x)/B ≈ dC·A/(B(A+B)), smaller than 1−x/A by about (A/B)². I built 12 penumbra inputs from 2^-16 to 2^-23 A from an edge, with the object 6,600 to 20,000 km from the Earth's centre.
  - Each has 1−|(C−x)/B| between 3e-12 and 2e-10, under 2^-30 (9.3e-10), so it lies outside the band.
  - Each is at least 2^-24 A from every edge.
  - Cross-check without my mpmath code: 22 of the 36 (radius, offset) combinations I scanned at 100 to 40,000 km altitude gave outside-band penumbra inputs at ≥ 2^-24 A.
- **What it should say:** "A penumbra input outside the band, and at least 2^-24 A from every edge, exists whenever B ≫ A, from 2^-24 A out to roughly 2^-14 A at 100 km altitude. The built inputs have none, so the plan's 'at least 10 of each region' is not met for the penumbra, and the penumbra's outside-band assertions (finite, ν within 2^-4 of mpmath) are untested."
- **Does the gate still bite?** Yes, mostly. In-band penumbra inputs (106) are compared bit for bit with M1, the 7 near-edge ones and the edge inputs are asserted finite with ν bounded, and the invalid flag is asserted on every input.
  - On my 12 inputs the program equals M1 bit for bit, ν is within 6e-63 of mpmath, and the invalid flag stays clear. The missing assertions would have passed.
  - So this is a false claim plus a coverage gap, not a wrong answer.

**Attack verdicts**
1. **O0: confirmed.**
   - I recompiled `program-d8-L2` at fp64. Its image and bank hashes equal `compiles.tsv`'s (8bdf9845…, 400df714…).
   - I also compiled `program-d7-L1` at fp128; it compiled with a bank of 469.
   - The route follows §4:
     - (a) was refused with 2,313 slots against 2,048, after 12,866.7 of 14,400 CPU-s.
     - The bisection ran 14 (not determined), 11 (compiled), 12 (compiled), 13 (not determined), so F = degree 12.
     - (c) compiled degree 8 in L2, degree 9 was refused (539 against 512), and L1 degree 8 was refused (556), so S = degree 8 in L2.
   - The d13 and d14 outcomes are correctly "not determined", not "refused".
2. **O2: confirmed for S, not done for F.**
   - S at fp64 and fp256, on 4 test-seed lanes of my own choosing (37–40), is bit for bit with `lang.run` on states and flags, and t is exact. I rebuilt both images; their hashes equal `programs.json`'s. C3 and C4 bite.
   - F's compile costs 880 to 936 CPU-s per format, which would pass my 30-minute budget, so F is not re-run.
3. **O3 (g)(h):** one defect, above; the rest is confirmed.
   - My own mpmath code at 300 digits covers all four regions.
   - M1 and the program agree bit for bit on all 1,370 inputs.
   - M1 against mpmath is within 1.2 units of 2^-236 for (g), and for (h) within 1.9 units except in-band penumbra, where it reaches 2^24 units against a criterion of 2^46.
   - I recomputed every input's region and place against §6's band: 0 mismatches. The edge, axis and 2^-12 to 2^-10 A counts are right.
4. **O4's configuration: confirmed.**
   - Every M1 call carries `--model prog --nmax N --srp 1`. The default `--srp` is 0, so this matters; N is 12 and 8.
   - Tolerances are 64·n·2^-p·S + T_frame with p = 53, 113, 237 and S = 7e6 m and 8e3 m/s. The 144 boundaries and 64 objects match the plan.
   - At binary128 and binary256 the T_round term is under 1e-21 m, so the tolerance is 1 mm and a 1.79e-4 share is a 1.8e-7 m difference.
   - That the shares are equal at the two formats, which points to a non-rounding term such as the frame fit, stays INFERRED, as the log labels it.
5. **Controls: confirmed for the ones I ran.**
   - I re-ran C-O1, C-O2, C-O3 and C-O6. The plants move the output by 1.2e27, 5.2e26 and 1.3e30 times the tolerance, and the unplanted program differs by 0.
   - C-O6 raises the invalid flag on 870 sunlit, 347 umbra and 40 annular lanes, and on none unplanted. It raises none on penumbra lanes, which is the coverage point above.
   - I recomputed the C-O4 and C-O5 margins from the box's M1 records: 2.023e4 (F and S), and 4.784e5 (F) and 1.681e6 (S) for C-O5.
   - C5 and C9 I checked only by arithmetic on their logged estimates (the 2.43e27 ratio reproduces). I did not run C3 to C12 separately beyond O2's C3 and C4.
6. **Sources carry no data: confirmed.** The `.cftl` files hold only 0, 1 and the step 15 as literals, all params default to 0, and no image, bank or archive is in the repository.
7. **O6's records: confirmed.**
   - All 45 runs are at least 64.45 s, against V6's 60 s. The maximum foreign load is 0.0715% (the report rounds to 0.072%). There are 45 check-D passes.
   - The window B0828 and the 10:28 idle check are in `lead.md`.
   - Every ratio in the report recomputes: 5.35/5.12, 7.02/7.14, 6.47/6.21, 9.10/9.30, 1.63, 1.90.
   - The W=18 to W=36 loss is 2.6% to 8.2% for the six program configurations, so "3 to 8%" is right. M1 gains.
   - Not checked: the 1.11 to 1.43 box-over-desktop figures and "0.97 of G4".
8. **O-C: confirmed.** My own regressions give J-1 = 1.003517 ± 0.002601 and M-1 = 1.031554 ± 0.000421. The J-3 corrections (57.61 to 57.36, 33.44 to 33.28) are correct.
9. **Repository: clean.**
   - No home path, host name, catalogue number or personal string in this round's 106 files, apart from the plan's `C:\Users` paths and one `AppData`. The host name I looked for (<host>) is absent.
   - The old-round checks pass: `SHA256SUMS` 32 OK, `debris-a` 29 files, manifests b to o at 54, 136, 73, 60, 61, 43, 149, 119, 38, 37, 38, 151, 89 and 94, no `__pycache__`.
   - `git status` shows only untracked files.

**What the brief got wrong:** nothing material. O3 says "10 of each of the three regions", and that is achievable for the penumbra, as shown above.

**What I did not do**
- I did not re-run F's O2 (see attack 2) and did not re-run C-O5b.
- I did not run C3 to C12 beyond the arithmetic above, and did not request any box run.
- My CPU use was roughly 10 to 15 minutes by estimate, not measured.
- No processes of mine are running.
