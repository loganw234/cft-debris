# DEBRIS-O: M1's force model as a cft program, as large as fits, on libcft's software executor (build report)

Written by DEBRIS-O, 2026-12-08, for cft-debris (MIT). The plan of record is `studies\DEBRIS-O-plan.md`, draft 6 (SHA-256 `5b24a1c9...9431`), with Logan's 8 decisions at their defaults (2026-12-07 06:48).

**Checked by verifier-O** (Sonnet). It found one defect: O3 (g)(h)'s finding that no penumbra input can lie both outside the band and 2⁻²⁴ A from every edge, which is false. DEBRIS-O fixed it the same day (`tests\o_gh2.py`, `logs\o3gh.002.log`), and verifier-O's re-check found no defect. At the merge the lead added to six passages, one of them a new limit, each marked where it stands and listed in section 10.

**Labels.**
- MEASURED: a log in `studies\debris-o\logs\` or `studies\debris-o\box\logs\`. Every log names the SHA-256 of the script that wrote it and of the modules it imported; each version is kept in `studies\debris-o\scripts\` under the first 12 hex digits of its hash.
- READ, COMPUTED (arithmetic from labelled inputs), ESTIMATE (with its basis), BELIEVED and INFERRED, as in earlier rounds.
- The box's runs are the lead's, made from this round's code and the staged folder r2. Their logs were written by `o_harness.py` `28ecde9f9dc9`.

**The manifest.** `studies\debris-o\MANIFEST.sha256` lists every file under `studies\debris-o\`. Per-object data stay in the ledger's `debris-o\`: O3 (g)(h)'s inputs, O4's sample, the staged folder, the box's `out\`, and phase 2's per-object tables.

## 1. What was built, and how to build and run it

| file | what it is |
|---|---|
| `tests\o_gen.py` | the generator, from DEBRIS-I's `i_gen.py`: the program's cft source for a degree (to 20), format, layout (§2's `bank:` / `lane:` lists), with radiation pressure and the conical shadow as M1 computes them; the part systems, eight a program: I2's six, (g) the shadow's geometry and (h) radiation pressure |
| `tests\o_vals.py` | every value the driver fills, from `i_vals.py`, adding `cram`, radiation pressure's constants and π, each correctly rounded at the run's format from M1's decimal strings |
| `tests\o_compile.py` | one cftc compile in-process under a CPU cap (by cycles), its row in `studies\debris-o\compiles.tsv` |
| `tests\o_probe.py` | O0's (b) and (c) chains |
| `tests\o_harness.py` | every gate's mode on the desktop (route, o1, o2, o2parts, o3, o3gh, o4d, o5, calib, stage) and on the box (box-build, box-o1, box-o4, box-o6) |
| `tests\o_m1i.c` | M1's side, a copy of DEBRIS-I's `m1i.c` with (g) and (h) through `m1_vt`'s `shadow_geom` and `srp`; `src\` unchanged at 1646c96 |
| `tests\build_o.sh` | the build of `o_m1i` and `i_run` (DEBRIS-I's driver, unchanged) against one libcft |
| `tests\o_analyze.py` | phase 2: the marks, O4 and its controls, O7 and O6 from the box's records |
| `tests\o_clock.py` | O-C, from the ledger's DEBRIS-J and DEBRIS-M records |
| `tests\o_gh2.py` | O3 (g)(h) on 24 penumbra inputs outside §6's band, written in the fix of 2026-12-08; it imports `o_harness.py`'s (g)(h) code unchanged *(row added at the merge; see section 10)* |

**How to run it.** On the desktop, cft-fp256's archive at 9e8ff270 is extracted into a scratch folder, where libcft is built. A JSON file names the folders (`repo`, `scratch`, `fp256`, `downloads`, `frame_table`, `seed`, `test_seed`, `bin`, `py`, `bash`):
- `bash tests/build_o.sh build <scratch>/fp256/host <scratch>/bin src tests studies/debris-i/src_1646c96.sha256`
- `python -I -B tests/o_harness.py <mode> --cfg <cfg.json>` for each gate, in the order O1, O2 (`--program S|F --formats ...`), o2parts, O3, o3gh, O5, o4d, calib, stage (`--root <ledger>/debris-o/box-stage/rN`)
- The fix's gate: `python -I -B tests/o_gh2.py --cfg <cfg.json>` *(added at the merge; see section 10)*
- On the box, from the staged folder: `python3 -I -B in/tests/o_harness.py box-build --root .`, then `box-o1 --root . --width 18`, `box-o4 --root . --width 18`, `box-o6 --root .`
- Phase 2: `python -I -B tests/o_analyze.py phase2 --cfg <cfg.json> --stage <r2>/in --out <ledger>/debris-o/box/out --logs studies/debris-o/box/logs`

## 2. O0's compiles and the route

MEASURED (`studies\debris-o\compiles.tsv`, `logs\o0bc.001.log`, `logs\route.004.log`). CPU by cycles (QueryProcessCycleTime / 2.5e9, BELIEVED).

| probe | program | result | CPU-s |
|---|---|---|---|
| (a) | degree 20, LF, binary64, sw:2048 | **refused scratch-capacity**: 2,313 slots a lane (7 state, 1,752 lane params, 554 spills) against 2,048 | 12,866.7 (cap 14,400) |
| (b) | d8 LF | compiled, scratch 677 | 92.8 |
| (b) | d11 LF | compiled, scratch 962 | 451.3 |
| (b) | d12 LF | compiled, scratch 1,075 | 879.3 |
| (b) | d13, d14 LF | not determined at the cap of 1,800 | 1,800.7, 1,800.4 |
| (c) | d7 L1, binary256, sw:512 | compiled, bank 497 | 51.2 |
| (c) | d8 L1 | refused bank-capacity (556) | 1.8 |
| (c) | d8 L2 | compiled, bank 474 | 86.8 |
| (c) | d9 L2 | refused bank-capacity (539) | 1.8 |

**The route** (§4's rule): (a) was refused, so route B.
- **F** = degree 12, layout LF (`bank: bands, scal, srpc; lane: grav, de, frame`), sw:2048, at binary64, binary128 and binary256.
- **S** = degree 8, layout L2 (`bank: grav, scal, srpc; lane: bands, de, frame`), sw:512, at binary32, binary64, binary128 and binary256.
- d13 and d14 were not determined, so they are not shown not to fit.

**What the full model would need.**
- In LF: MEASURED, 2,313 scratch slots a lane at sw:2048's spill count. A deeper target may spill differently (INFERRED).
- With the field in the bank (L2): about 1,740 bank slots at degree 20, against 512. This is COMPUTED, not compiled. The field's params grow by 7N + 4 a degree: (b)'s lane params 708, 796, 891, 993 at d11 to d14, and 993 plus the sum from 15 to 20 gives d20's 1,752 exactly. (c)'s L2 bank grows 67 from d8 to d9 (7 × 9 + 4). The routine words are held at 172 (INFERRED).

**Compile time against format at sw:2048** (COMPUTED from the d12 rows): binary256 / binary64 = 936.4 / 879.3 = 1.065; binary128 / binary64 = 877.2 / 879.3 = 0.998.

## 3. The programs' manifests

MEASURED (compiles.tsv). Instructions are per call (one step). Routine calls are the same in all seven: acos 12, asin 8, div 79, exp 4, sqrt 34.

| image | instructions (alu / loads / stores) | bank: params + consts + words | scratch: state + lane + spills | depth | compile CPU-s |
|---|---|---|---|---|---|
| S fp32 `3e835dfa` | 32,130 (28,639 / 2,161 / 1,016) | 447 = 292 + 8 + 147 | 493 = 7 + 288 + 198 | 512 | 229.3 |
| S fp64 `8bdf9845` | 32,258 (29,086 / 1,987 / 804) | 428 = 292 + 8 + 128 | 478 = 7 + 288 + 183 | 512 | 56.2 |
| S fp128 `324f6d7f` | 31,126 (27,942 / 1,987 / 837) | 446 = 292 + 8 + 146 | 478 | 512 | 85.4 |
| S fp256 `98576670` | 31,808 (28,624 / 1,987 / 837) | 474 = 292 + 8 + 174 | 478 | 512 | 86.8 |
| F fp64 `c5a35f45` | 32,255 (23,742 / 6,638 / 1,589) | 239 = 94 + 8 + 137 | 1,075 = 7 + 796 + 272 | 2,048 | 879.3 |
| F fp128 `eccb4a44` | 32,606 (24,093 / 6,638 / 1,589) | 256 = 94 + 8 + 154 | 1,075 | 2,048 | 877.2 |
| F fp256 `4377ccb9` | 32,537 (24,013 / 6,642 / 1,597) | 284 = 94 + 8 + 182 | 1,075 | 2,048 | 936.4 |

Every program has 28 drag bands, frame degrees 7 and 3, and 40 steps a segment. The sources: S `c0afd70f...`, F `c3694ed5...` (`studies\debris-o\systems\`). The sources hold no data value; every value is a `param` or `lane param`.

## 4. The gates

All MEASURED. Every criterion was written into its script before its data. 0 failed and 0 marks everywhere.

- **O1** (`o1_desktop.001.log`, 16/0):
  - the archive's SHA-256 and its 2,660 members are checked;
  - `src\` equals 1646c96;
  - `o_m1i` reproduces DEBRIS-I's I0 at all 8 kinds;
  - C1 fails naming `m1_consts.h`; C2 fails in object 3 alone.
  - On the box: box-build 5/0 and box-o1 54/0. R1's 43 cases' segments equal the desktop's, so the box's executor ran every O2 case bit for bit.
  - The changed `build_o.sh` (`6ed06837`) ran its source check alone on the desktop, with its diff against the version that built here (`logs\build_desktop.001.txt`). Its first full build was the box's.
- **O2** (I1's criterion; `o2_S.001`-`004`, `o2_F.001`-`003`, `o2_parts.002`):
  - every lane equals cftc's reference interpreter bit for bit (states and lane flags), and t is exact at every boundary;
  - S: 17 checks at 4 formats × 16 lanes; F: 13 checks at 3 formats × 8 lanes; the parts: 36;
  - C3 and C4 fail as specified.
- **O3** (a)-(f) (`o3.001.log`, 33/0): every part at binary128 and binary256 equals M1 within 2⁻⁸⁰ / 2⁻²⁰⁰ of each component's largest value, with 0 values differing. The frame (e) is within 1e-12 for its matrix and 1e-14 rad/s for Ω of M1's frame, at all 1,962 stage times (binary256). C5 to C11 fail, each with its margin met.
- **O3 (g)(h)** (`o3gh.001.log`, 32/0):
  - 1,370 inputs (ledger `debris-o\o3gh_inputs.001.tsv`) in every region and on the edges and the axis;
  - (g) and (h) equal M1 with 0 values differing at binary128 and binary256 inside §6's band;
  - outside the band, sunlit ν is exactly 1 and umbra exactly 0; the invalid flag is never raised;
  - C-O1 to C-O3 fail; C-O6 (x/A's clamp removed) raises the flag on the sunlit and the umbra inputs, as specified.
- **O3 (g)(h), the fix** (`o3gh.002.log`, 14/0, by `tests\o_gh2.py`) *(added at the merge; see section 10)*:
  - 24 penumbra inputs (ledger `debris-o\o3gh_inputs.002.tsv`), 12 inside each edge, 437 to 19,816 km up, all outside §6's band and 1.25e-7 to 1.54e-5 A from the nearest edge;
  - on every input, the first-order distances of x/A and (C − x)/B from ±1 equal the 100-digit values within a relative 7.6e-6;
  - at binary64, binary128 and binary256: (g) equals M1 with 0 values differing; (h) is finite on every side, with ν within 2⁻⁴ of mpmath (largest gaps 9.8e-8, 3.2e-25 and 1.8e-62) and 0 inputs where the program and M1 differ; the invalid flag is clear;
  - C-O3 fails on these inputs, as it must (its margin 1.27e30).
- **O5** (`o5.001.log`, 11/0):
  - testpo at 3.16e-16 AU (binary64) and 2.17e-16 AU (binary256), against 1e-13;
  - the tides against Lasser et al.: Sun 1.2e-17, Moon 3.9e-16 m/s²;
  - truncation (reported): d8 1.55e-4, d12 1.15e-4 m/s².
- **O4** (I3's criterion; `logs\phase2.001.log`, 16/0, from the box's run of 64 objects for a day, `box_o4.001.log` 2/0):

| program, format | against | share of the tolerance: median, largest | over |
|---|---|---|---|
| F fp64 | cft64 (native64 --cr beside: the same) | 2.85e-4, 1.03e-2 | 0 |
| F fp128 | cft128 | 4.53e-6, 1.79e-4 | 0 |
| F fp256 | cft256 | 4.53e-6, 1.79e-4 | 0 |
| S fp64 | cft64 (native64 --cr: the same) | 2.61e-4, 1.02e-2 | 0 |
| S fp128 | cft128 | 4.50e-6, 1.77e-4 | 0 |
| S fp256 | cft256 | 4.50e-6, 1.77e-4 | 0 |

  - Each row is 55,296 values (144 boundaries × 64 objects × 6), with 0 t mismatches and 0 NaN pairs.
  - At binary128 and binary256 the tolerance is T_frame alone (1 mm, 1e-6 m/s; its format term is under 1e-21 m, COMPUTED). So the equal shares there show a difference that does not come from the format's rounding (INFERRED).
  - **Controls at binary256.** Each margin was asserted from M1 alone first:
    - C-O4 (srp 0): 2.02e4 times the tolerance for both programs;
    - C-O5 (degree N − 1): F 4.78e5, S 1.68e6;
    - each then fails against the program (F 55,146 and 55,291 values over; S 55,145 and 55,295).
    - C-O5b was run, and was not judged, because C-O5 was met.
  - **Marks.** Every marks file the box wrote is empty: 43 in o1, 48 in o4, 330 in o6. So there was nothing to replay.
  - **binary64 against binary256** (position): F 2.2e-8 / 3.6e-7 / 2.5e-6 m median at 1 / 6 / 24 h, largest 8.6e-6 m; S median 2.2e-6 m and largest 1.78e-5 m at 24 h.

## 5. The measurements

**O6, the rates on the box** (`box_o6.001.log`, 46/0; one run a configuration and W).
- Conditions: 10:29 to 12:01 on 12-08, a `sensitive` window, nice 19, 64 lanes a worker, worker w on CPU w.
- Validity: all 45 runs valid on their first try, with foreign load at most 0.072%. Check D held at each W.
- X is object-seconds a second (MEASURED).

| configuration | W=1 | W=18 | W=36 |
|---|---|---|---|
| F program fp64 / fp128 / fp256 | 2,988.6 / 2,486.0 / 1,879.3 | 41,198 / 33,227 / 25,041 | 38,472 / 31,761 / 24,388 |
| M1 at F's forces cft64 / cft128 / cft256 | 1,830.2 / 949.9 / 351.5 | 25,699 / 13,307 / 4,888 | 25,651 / 13,784 / 5,239 |
| S program fp64 / fp128 / fp256 | 4,351.2 / 3,574.8 / 2,642.9 | 59,968 / 49,991 / 37,508 | 55,899 / 45,957 / 34,421 |
| M1 at S's forces cft64 / cft128 / cft256 | 2,290.0 / 1,092.2 / 376.6 | 32,073 / 15,332 / 5,254 | 33,129 / 16,183 / 5,682 |
| M1 native64 at F's / S's forces | 2.853e6 / 4.776e6 | 4.00e7 / 6.68e7 | 4.14e7 / 7.02e7 |
| M1's full model cft256 | 290.5 | 4,033.2 | 4,238.8 |

- **Ratios** (rates against rates, COMPUTED by `o_analyze.py`):
  - the program against M1 at its forces, at the same format: F 1.63 / 2.62 / 5.35 at W=1, 1.60 / 2.50 / 5.12 at W=18; S 1.90 / 3.27 / 7.02 at W=1, 1.87 / 3.26 / 7.14 at W=18;
  - the program at binary256 against M1's full model at cft256: F 6.47 (W=1), 6.21 (W=18); S 9.10, 9.30;
  - the program at binary64 against native64: F 1.05e-3, S 9.1e-4 (W=1).
- **Scaling.**
  - X(18) / (18 X(1)): 0.74 to 0.79.
  - X(36) / X(18): M1 1.00 to 1.08, but the programs 0.92 to 0.97. With 36 workers the programs lost rate; the cause is not isolated (INFERRED: two threads a core sharing the core).
- **Against DEBRIS-G's G4** (READ: 299 / 4,176 / 4,332): M1's full model at cft256 ran 0.972 / 0.966 / 0.978 of it at W = 1 / 18 / 36 (COMPUTED).
- **Against real time** (COMPUTED, for scale only): F at binary256 on 18 workers runs 25,041 / 2,686 = 9.3 times DEBRIS-G's catalogue of 2,686 objects, against 1.50 for M1's full model at cft256. F is not the full model.
- **The window:** 91.8 min of run wall time (COMPUTED from the jsonl), against the ESTIMATE of 91 to 127.

**O7, the gap to the full model** (M1 alone, native64 --cr; cft64 gave identical figures). A difference between two models, not an error. Position difference, median / largest over 64 objects:

| | 1 h | 6 h | 24 h | 24 h by perigee band (medians: <400, 400-600, 600-800, ≥800 km) |
|---|---|---|---|---|
| F (degree 12) | 14.5 / 79.6 m | 60.8 / 249 m | 253 / 1,540 m | 335, 184, 116, 269 m |
| S (degree 8) | 40.9 / 179 m | 129 / 1,005 m | 372 / 3,379 m | 446, 362, 168, 568 m |

At 24 h F's gap is mostly along-track (median 253 m; radial 17.5, cross-track 11.4).

**O-C, the cards' clocks** (`o_c.001.log`, COMPUTED from the ledger's records; f = the wall span / the monotonic span):
- J-1: 1.00351 ± 0.00260 (95%, 15 processes). J2's X is corrected by 1/f: binary64 at B8192 233,237 → 232,420 obj-s/s.
- J-2: 1.00407 ± 0.00041.
- J-3: binary64 1.00439 (57.61 → 57.36 times real time); binary256 1.00495 (33.44 → 33.28).
- M-1: G256 1.03155 ± 0.00042 over 208,488 s and 360 pieces. Its residual sd is 245 s, so the interval understates the spread.
- M-2: hour windows from 0.99993 to 1.07101, median 1.0372; 335 of 354 lie beyond their u.
- M-calls: G256's 45 calls of 1 s or more stay 45 after correction; its longest call is 53.0 s before and 54.0 s after.

## 6. What DEBRIS-P inherits

- **Two programs held bit for bit:** F (degree 12) and S (degree 8). Their images, generator, values, drivers and box modes are listed above.
- **The full model does not fit at 2,048.**
  - LF needs 2,313 scratch slots a lane (MEASURED).
  - The field in the bank would need about 1,740 slots against 512 (COMPUTED).
  - Either a deeper target or a larger bank is the request to cft-fp256.
- **Rates.** F at binary256 runs 5.1 to 5.3 times M1 at its forces and 6.2 to 6.5 times M1's full model, both at cft256, on the box's CPUs (W = 1, 18). The cost of degree 12 against 20 is O7's gap.
- **Box against desktop.** The box ran 1.11 to 1.43 times the desktop's functional rate today (COMPUTED from r2's plan and the jsonl) *(added at the merge: the desktop's rates are `calib.001.log`'s, 2026-12-07; see section 10)*. I5's records had given 0.81 to 1.05.

## 7. Not done, and deviations

- **Not done:**
  - the changed `build_o.sh`'s full build on the desktop (the lead's ruling: the box built it first);
  - any wide compile of the full model (route B needs none);
  - C-O5b's judgement (C-O5 was met).
- **Deviations:**
  - grav d12's part compiled at sw:2048, because it needs 782 slots. It also ran at binary32 and at 16 lanes, beyond the plan.
  - F's wide formats were compiled as single compiles.
  - O6 is sized at 88.3 s a run at the desktop's rate (70 s × 1.261), without I5's floor. Its order is every W=1 run, then W=18, then W=36, with a jsonl line a run.
  - `build_o.sh`'s source check lost its pipelines.
  - cfg's bash is Git's `usr\bin\bash.exe`.
  - A box-o1 rehearsal ran on the desktop (`logs\box_o1_rehearsal.001.log`, 54/0), beyond the plan, on the lead's yes.
  - The desktop build at 09:01 beside (a) reached 6 or 7 processes for under a minute, because MSYS keeps a waiting fork under each command.

## 8. Limits

- O6 is one run a configuration and W, in one window: no spread is measured. S at binary128 on the box ran 1.43 times its desktop rate, past the 1.261 the sizing assumed; its W=1 run lasted 64.5 s, against V6's 60.
- O4 is one day of 64 objects from DEBRIS-H's T_s. Its box run was `shared`, under another session's load at nice 19. O4 is not a rate gate.
- The (g)(h) inputs of `o3gh.001.log` hold no penumbra input both outside the band and 2⁻²⁴ A from every edge, so that log meets the plan's "at least 10 of each region" for sunlit and umbra only. Its finding that no such input can exist is false (verifier-O): it looked at x/A alone. `o3gh.002.log` (`tests\o_gh2.py`) holds 24 such inputs, so the plan's count is met for the penumbra too, and they pass at every format (section 4) *(added at the merge; see section 10)*.
- The bank figure for degree 20 and the deeper target's spills are not compiled.
- The cause of the programs' loss at W=36 is not isolated.
- **What verifier-O did not check** *(added at the merge; see section 10)*: it did not re-run F's O2 (a compile costs 877 to 936 CPU-s a format, past its budget) or C-O5b. It re-ran S's O2 at binary64 and binary256 on 4 test-seed lanes of its own, with C3 and C4; of the other controls from C5 to C12 it checked only C5 and C9, by arithmetic on their logged estimates. C-O4's and C-O5's margins it recomputed from the box's M1 records, without re-running them. It did not check the box-over-desktop factors or the ratios to G4; the lead recomputed both at the merge.

## 9. What the brief got wrong

- §10's "about 2 hours" for O6: I5's floor, copied, made the window 284 min at the desktop's rates.
- §4's INFERRED compile-time ratio of 1.31 to 1.40 at sw:2048: it measured 1.065 (binary256) and 0.998 (binary128).
- The rule of 4 processes, counting MSYS's waiting forks, cannot be met by any bash build on the desktop.

## 10. Corrected and added at the merge (the lead, 2026-12-08)

verifier-O (Sonnet) checked this round. It found one defect: `o3gh.001.log`'s finding, repeated in section 8 as reported, that no penumbra input can lie both outside §6's band and 2⁻²⁴ A from every edge. The finding looked at x/A alone. The second acos argument, (C − x)/B, lies (A/B)² times closer to its bound than x/A does, so it comes within 2⁻³⁰ of it, outside the band, while x/A is still far from its own. Such inputs exist wherever B ≫ A. The lead sent the finding back. DEBRIS-O fixed it the same day: `tests\o_gh2.py` built 24 such inputs, and `o3gh.002.log` passes on them at every format (14 checks, 0 failed). verifier-O's re-check found no defect:
- it derived the formulas itself;
- it placed the 24 inputs with its own code;
- it showed, by a plant of its own, that the placement check fails when inputs fall inside the band;
- it re-ran `o_gh2.py` from clean, with the same result and the same inputs.

The reports are `studies\DEBRIS-O-verifier-O-report.md`, `studies\DEBRIS-O-fix-report.md` and `studies\DEBRIS-O-verifier-O-recheck-report.md`. The text above is DEBRIS-O's as reported after its fix, kept in the ledger as `filed\DEBRIS-O-build.as-reported.md`, except at the passages marked "at the merge", which are these:

1. **The fix's script and log** (sections 1, 4 and 8). The fix report left `tests\o_gh2.py`'s place in the file table to the lead; it and the re-check call that table "§2's", and it is section 1's. The script now has its row there and its command among the runs. `o3gh.002.log`'s results stand under O3 in section 4, as the log gives them, and section 8's bullet on the regions says that the 24 inputs meet the plan's count for the penumbra (`o3gh.002.log`'s third PASS line) and pass.
2. **The box against the desktop** (section 6). The box's rates are O6's, 2026-12-08. The desktop's are `calib.001.log`'s, 2026-12-07 10:24 to 10:36, one 40-step segment of 64 lanes each. The lead recomputed the 15 factors from the two logs: 1.110 (F at binary128) to 1.431 (S at binary128), as reported (COMPUTED).
3. **What verifier-O did not check** (section 8), from its report's "What I did not do" and its attacks 2, 5 and 7.

**Checked by the lead at the merge, and unchanged:**
- **The ratios to DEBRIS-G's G4** (section 5). G4's cft256 row in `studies\DEBRIS-G-build.md` reads 299, 4,176 and 4,332 at W = 1, 18 and 36. So 290.5 / 299, 4,033.2 / 4,176 and 4,238.8 / 4,332 are 0.972, 0.966 and 0.978 (COMPUTED).
- **The plan's SHA-256** in the byline, 5b24a1c9…9431, is that of `studies\DEBRIS-O-plan.md`.

**DEBRIS-O's own report**, `studies\DEBRIS-O-report.md`, is copied as filed. It was written before verifier-O's check, so its limit that (g)(h)'s "10 of each region" holds "for two regions only" is superseded by the fix, by section 4 and by section 8 above.
