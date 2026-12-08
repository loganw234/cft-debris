# DEBRIS-O's report (phase 2's final message)

The agent's final message, which is its report, filed verbatim by cft-debris's lead at 2026-12-08 12:10 -0700 with `cft-debris-ledger\dispatch\file_report.py`. Model claude-opus-5-5; final message timestamped 2026-12-08T19:10:22.720Z (UTC). Harness usage: <subagent_tokens>326219</subagent_tokens><tool_uses>29</tool_uses><duration_ms>416512</duration_ms>. The text below is identical in the agent's own transcript and in the completion notice the lead received (as sent); a one-character change was shown to break that comparison. Body SHA-256 `5cfde03c7eb2560bf84f710e6079ea276593411f88266f7ed403b8d7c4907d98`.

This is DEBRIS-O's phase 2 report, copied at the merge as filed in the ledger's `filed\DEBRIS-O-report.md` (it names no desktop path), with this paragraph added. It was written before verifier-O's check: its limit that (g)(h)'s "10 of each region" holds for two regions only is superseded by the fix (`studies\DEBRIS-O-fix-report.md`) and by the build report's sections 4, 8 and 10.

---

DEBRIS-O is finished: every gate passed with 0 failed and 0 marks, and the build report is written. Nothing is committed and nothing of mine is running.

**What was built.** M1's force model as cft programs, compiled by cftc at 9e8ff270, run on libcft's software executor, and held bit for bit to cftc's interpreter and to M1 set to the same forces.
- Code in `tests\`: o_gen, o_vals, o_compile, o_probe, o_harness, o_m1i.c, build_o.sh, o_analyze, o_clock.
- Records in `studies\debris-o\`: its MANIFEST lists 94 files, all OK (9e183874…8970).
- The build report is `studies\DEBRIS-O-build.md` (e3f38b98…8c79).

**O0 and the route** (MEASURED, compiles.tsv, CPU by cycles)
- (a), degree 20, LF, sw:2048: cftc refused it for scratch capacity. It needs 2,313 slots a lane (7 state + 1,752 lane params + 554 spills) against 2,048; it used 12,866.7 CPU-s, under its cap of 14,400. So the route is B.
- **F** = degree 12, LF, sw:2048, at binary64/128/256. Scratch 1,075 = 7 + 796 + 272; bank 239 to 284.
  - d11 compiled (962 slots); d13 and d14 were not determined at 1,800 CPU-s.
- **S** = degree 8, L2, sw:512, at binary32/64/128/256. Scratch 478 = 7 + 288 + 183; bank 474 = 292 + 8 + 174, of 512.
  - d9 was refused (bank 539); L1 stops at d7.
- **What the full model would need** (for the request to cft-fp256):
  - LF: 2,313 scratch slots a lane (MEASURED).
  - Field in the bank: about 1,740 bank slots (COMPUTED, not compiled). The field's params grow 7N + 4 a degree, which reproduces d20's 1,752 exactly; the words are held fixed (INFERRED).
- **Compile time at sw:2048** (COMPUTED): binary256/binary64 = 1.065, binary128 = 0.998.

**Gates** (MEASURED; each criterion in its script before its data)
- **O1:** desktop 16/0. On the box: box-build 5/0, box-o1 54/0; R1's 43 cases equal the desktop's segments.
- **O2:** S 17 checks (4 formats × 16 lanes), F 13 (3 × 8), parts 36, all bit for bit with the interpreter; C3 and C4 fail as specified.
- **O3:**
  - (a) to (f): 33/0, with 0 values differing at binary128 and binary256; C5 to C11 fail with their margins met.
  - (g)(h): 32/0 on 1,370 inputs, with 0 differing inside the band and the invalid flag never raised; C-O1 to C-O3 and C-O6 fail as specified.
- **O5:** 11/0. testpo 3.2e-16 AU; the Sun's and Moon's direct tides 1.2e-17 and 3.9e-16 m/s².
- **Marks:** every marks file the box wrote is empty (o1 43, o4 48, o6 330), so nothing was replayed and no lane is void. This is read from the records.
- **O4:** `phase2.001.log`, 16/0, from the box's day of 64 objects.

| program | format | largest share of the tolerance |
|---|---|---|
| F | binary64 | 1.03e-2 |
| S | binary64 | 1.02e-2 |
| F | binary128 and binary256 | 1.79e-4 |
| S | binary128 and binary256 | 1.77e-4 |

  - Every row has 0 values over, 0 time mismatches and 0 NaN pairs; native64 --cr gives the same as cft64.
  - At binary128 and binary256 the tolerance is the 1 mm frame term alone, so the equal shares show a difference that does not come from rounding (INFERRED).
  - Controls at binary256: C-O4's margin is 2.0e4 for both programs, and C-O5's is 4.8e5 (F) and 1.7e6 (S). Both fail against the programs as specified. C-O5b was run but not judged, because C-O5 was met.
  - binary64 against binary256 at 24 h: largest position difference 8.6e-6 m (F) and 1.8e-5 m (S).

**Measurements**
- **O6**, rates on the box (MEASURED, `box_o6.001.log`, 46/0): all 45 runs valid on their first try, foreign load at most 0.072%, 91.8 min of runs. Rates are object-seconds a second:
  - F binary256: 1,879 / 25,041 / 24,388 at W = 1 / 18 / 36.
  - M1 at F's forces, cft256: 351.5 / 4,888 / 5,239.
  - M1's full model, cft256: 290.5 / 4,033 / 4,239, which is 0.97 of DEBRIS-G's G4 (COMPUTED).
- **Ratios** (rate against rate):

| | F | S |
|---|---|---|
| binary256 program / M1 at its forces, cft256 (W=1 / W=18) | 5.35 / 5.12 | 7.02 / 7.14 |
| binary256 program / M1's full model at cft256 (W=1 / W=18) | 6.47 / 6.21 | 9.10 / 9.30 |
| binary64 program / M1 at its forces, cft64 (W=1) | 1.63 | 1.90 |

  - From W=18 to W=36 the programs lose 3 to 8% while M1 does not. The cause was not isolated (INFERRED: two threads sharing a core).
- **O7**, the gap to the full model (a difference between two models, not an error), position at 24 h:

| | median | largest |
|---|---|---|
| F (degree 12) | 253 m | 1,540 m |
| S (degree 8) | 372 m | 3,379 m |

  The gap is mostly along-track.
- **O-C** (COMPUTED from the ledger's records):
  - J-1 1.00351 ± 0.00260, so J2's rates are corrected by 1/f;
  - J-2 1.00407 ± 0.00041;
  - J-3: binary64 57.61 → 57.36 times real time, binary256 33.44 → 33.28;
  - M-1 1.03155 ± 0.00042 (residual sd 245 s, so the interval understates the spread);
  - M-2: hour windows from 0.99993 to 1.07101, median 1.0372.

**Not done**
- The changed build_o.sh's full build on the desktop: by your ruling, the box built it first.
- Any wide compile of the full model: route B needs none.
- C-O5b's judgement.

**Deviations**
- grav d12's part compiled at sw:2048, and also ran at binary32 and 16 lanes, beyond the plan.
- O6 runs were sized at 88.3 s each without I5's floor, run in the order W=1, 18, 36, with a jsonl line a run.
- The box-o1 rehearsal (54/0) was beyond the plan, on your yes.
- The 09:01 build beside (a) reached 6 or 7 processes for under a minute, because of MSYS's waiting forks.
- Two of my ledger slips are corrected beneath their entries.

**Limits**
- O6 is one run a configuration in one window, so no spread is measured.
- Today the box ran 1.11 to 1.43 times the desktop's rate, against I5's 0.81 to 1.05. S at binary128 went past the 1.261 assumed, and its W=1 run lasted 64.5 s, still above V6's 60 s.
- O4's box run was shared with Undertone's load; O4 is not a rate gate.
- The plan's "10 of each region" for (g)(h) holds for two regions only (recorded in o3gh.001).
- The degree-20 bank figure is not compiled.

**What the brief got wrong**
- §10's "about 2 hours" for O6: I5's floor would have made it 284 min.
- §4's INFERRED compile ratio of 1.31 to 1.40: it measured 1.065.
- The 4-process rule, counting MSYS forks, cannot be met by any bash build on the desktop.

**Checks and cost**
- Earlier records: SHA256SUMS 32; debris-a 29 files; manifests b 54, c 136, d 73, e 60, f 61, g 43, h 149, i 119, j 38, k 37, l 38, m 151, n 89, o 94, all OK.
- No `__pycache__`, and the privacy scan is clean.
- Per-object tables are in the ledger's `debris-o\phase2\`.
- Phase 2 used about 2 CPU-min (ESTIMATE) and 0.4 h of wall time. Phase 1 used about 205 CPU-min beside (a)'s 214.4.
