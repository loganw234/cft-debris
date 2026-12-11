# DEBRIS-P: M1's full force model on the RTX 5060 Ti, bit for bit, and how many objects each program carries in real time (build report)

Written by DEBRIS-P, 2026-12-11, for cft-debris (MIT). The plan of record is `studies\DEBRIS-P-plan.md` (SHA-256 `eb7c8cd82c521167...`), approved by Logan with his decisions at their defaults (2026-12-08 17:41). verifier-P checked the phase 2 report. Its notes A, B and D are taken in here (§7, §9), and its note C was ruled by the lead: the tooling names stay. It has not checked the rerun's additions of 12-11.

**Labels.**
- MEASURED: a log in `studies\debris-p\logs\`, `studies\debris-p\box\logs\` or `studies\debris-p\gpu\logs\`. Every log names the SHA-256 of the script that wrote it and of the modules it imported. Each version is kept in `studies\debris-p\scripts\` under the first 12 hex digits of its hash.
- READ, COMPUTED (arithmetic from labelled inputs), ESTIMATE (with its basis), BELIEVED and INFERRED are used as in earlier rounds.
- The box's and the card's runs are the lead's, made from this round's code:
  - the box ran from the staged folder `box-stage\r1` (EXPECTED.sha256 `cb5e6a70...`);
  - the card ran from `gpu-stage\r4` (EXPECTED.sha256 `3d6153f1...`), so the card's logs were written by `p_harness.py` `39b1804071a4`.
- **The rerun.** On Logan's word ("Yes, rerun it", 12-11 about 06:21), the lead ran P4 Z at binary256 again on 12-11 from 06:40:06 to 07:42:04, from the same stage, run folder, lock, device, case and thresholds (`gpu_p4_Z.002`, 23/0; records `out\p4-Z.002\p4.json`, SHA-256 `15d56e22...`, in the ledger's `debris-p\gpu\back.005`). The desktop sampler w2 ran beside it. Its figures are Z binary256's capacity in this report (§7).
- The lead redacted the card's PCI bus in the card logs before they entered the study (26 replacements in Thursday's nine; the rerun's log carries 2 redacted lines). No device line is quoted here.
- **R is on the wall clock throughout:** the harness reads `time.time()` at the release byte and at TIMED_DONE. A call's time is put on the wall clock through the run's (monotonic, wall) pairs, which are taken at the release byte, at every 10-s sample and at TIMED_DONE.

**The manifest.** `studies\debris-p\MANIFEST.sha256` lists every file under `studies\debris-p\`. Per-object data stay in the ledger's `debris-p\`, in these folders:
- the stages;
- O4's sample and per-object tables;
- the box's and the card's `out\`;
- the desktop samplers w1's and w2's files;
- phase 2's replay records, and the rerun's.

## 1. What was built, and how to build and run it

| file | what it does |
|---|---|
| `tests\p_z.py` | Z's source (`o_gen.py` at degree 20, layout LF, radiation pressure and the shadow) and its three compiles. The modes cycles-calib, stage-aibox, prep, seal and merge-aibox cover the degree-20 gravity part compiled on aibox. |
| `tests\p_compile.py` | One cftc compile, capped and below normal, with a row in `compiles.tsv` |
| `tests\p_o.py` | DEBRIS-O's gates O1 to O6 for Z: desktop modes, and the box modes box-build, box-o1, box-o4 and box-o6 |
| `tests\p_p0.py` | P0's image check at the card's pin (the archive, its tree, the images compiled again) |
| `tests\p_harness.py` | The card harness. It has the stage, and the card modes p0, p3, p2day, p4, p5 and back (through `p_gpu.sh` in cft-gpu). It also has the desktop half: s = 1 images, controls, desktop tests, and phase 2's `replay`. |
| `tests\p_gpu.sh`, `tests\build_p.sh` | The cft-gpu wrapper, and n_run's build against the pin |
| `tests\p_analyze.py` | Phase 2's O4 and O6 for Z, a noted copy of `o_analyze.py` |
| `tests\p_load.py` | Phase 2's reading of the desktop's and the card's other load beside each timed run. It is a measurement written after the data, with no pass condition. |

**Z** is M1's full model as one cft program:
- degree 20, with 28 drag bands, radiation pressure with the shadow, the Sun and Moon, and `frame` = 1;
- the source is that of DEBRIS-O's compile (a), which was refused at `sw:2048` (2,313 slots), with 1,752 lane params;
- compiled by DEBRIS-O's cftc at `9e8ff270` for `sw:4096` at binary64, binary128 and binary256.

The card runs **s = 1 images**. Each is the 40-step image with the step loop's REPEAT count changed from 40 to 1: one byte, with the bank unchanged. This is DEBRIS-J's finding, applied on the lead's word in phase 1 (`s1.001`, 5/0).

**How to run** (`MSYS_NO_PATHCONV=1`; `<stage>` is the staged `in\`, `<root>` a run folder):
- **Desktop:** `p_z.py` (Z's compiles), `p_o.py <mode>` (P1's desktop gates), and `p_p0.py check --repo --scratch --py --oimg --tar --tar-sha --label` (P0's image check).
- **Box:** from `<root>`, `python3 -I -B in/tests/p_o.py box-build|box-o1|box-o4|box-o6 --root .`, at `--width 18` for O1 and O4. O6 needs a `sensitive` window.
- **Card,** from Thursday's chain:
  ```
  G="wsl.exe -d cft-gpu --exec bash <stage>/tests/p_gpu.sh"
  D="--expect-device <name> --smi-index <i> --cuda-visible <c>"
  H="--case H --hold-env CFT_HIP_PROG_CHUNK={kmax}"
  I="--mem-max-mib 64 --util-max 10 --host-mem-max-gib 16"
  $G p0 <stage> <root> <lock> $D $H --kmax probe --pin-tar ... ; then p3, p2day, p2day --tier generic --programs S --formats fp256, p4 --program Z|F|S, p5, back
  ```
- **Phase 2, desktop:**
  - `p_harness.py replay --gpu <copy-back> --only <folder> [--p2day-dir <P2-day's folder>]`. For P2-day, the copy-back is r3's `back.002`. For the draws, it is `back.004`, one folder a process.
  - `p_analyze.py phase2 --stage <box stage>\in --out <box out> --logs studies\debris-p\box\logs`
  - `p_load.py --w1 <sampler> --gpu <copy-back>`

## 2. Z's compiles and manifest (MEASURED; `compiles.tsv`, `zlaunch.001` 6/0, `programs.001` 4/0)

The three compiles ran at once, below normal, each capped at 21,600 CPU-s:

| format | start to end (2026-12-08) | CPU-s | image | manifest | s = 1 image |
|---|---|---|---|---|---|
| binary64 | 19:30:08 to 22:01:21 | 8,488.1 | `af96733f0672fe5e` | `b838dd33` | `9d701e5e` |
| binary128 | 19:30:08 to 22:01:31 | 8,499.2 | `4a9f15c69472f594` | `11c7f7c1` | `9aca786d` |
| binary256 | 19:30:09 to 22:01:58 | 8,525.0 | `ac6404100cb0d2a7` | `b94bbe0c` | `bd8c673d` |

- **Scratch:** each uses 2,313 of 4,096 slots: 7 state, 1,752 lane and 554 spills. `programs.json` is `7e56f712`.
- **The plan's ESTIMATE:** about 3.6 CPU-hours a compile. Each took 2.36-2.37 (COMPUTED).
- **The degree-20 gravity part** was compiled on aibox (`stage_aibox.001`, `prep_aibox.001`, `merge_aibox.001`). Its image is `42ee1f61` and its source `0d708aab`.

## 3. P1: Z's gates on the CPU

**Desktop (phase 1):**
- **O1** (`o1_desktop.001`): 60 checks, 1 failed. The failure was my guard's slip, and `o1p3b_desktop.001` re-checked it 3/0.
- **O2** (`o2_Z.001`): 13/0.
- **O3:** the parts that do not depend on the degree, (a) and (c) to (h) in DEBRIS-O's letters, were generated again for Z. Each equals F's source apart from its first line, a comment. Each was compiled again at the four formats and its image and bank equal F's (28 comparisons). So F's results carry by hash (`o3carry.001`, 36/0).
  - **O3 (b):** Z's degree-20 gravity part against M1's cft256 kernel at nmax 20, on I2's 1,000 lanes: 0 of 3,000 values differ, with 0 marks (`o3b.001`). C5 and C10 fail, as they must.
- **O4, desktop half** (`o4_desktop.001`): 5/0.
- **O5:** (a), testpo through part (d), and (b), the tides through part (c), carry by hash (`o3carry.001`). O5 (c) is reported both ways (`o5c.002`):
  - against Lasser et al.'s degree-180 field, the largest |da| is 6.906e-05 m/s²;
  - against M1 at degree 20, all 864 values are equal.

**Box** (the lead's runs; `studies\debris-p\box\logs\`):
- `box_build.001` 5/0, and `box_o1.001` 14/0 (R1's segments equal the desktop's).
- `box_o4.001` 2/0: 160 runs, every one exit 0, with 0 marks.
- `box_o6.001` 25/0.

**Phase 2** (`phase2.001`, 8/0, `p_analyze.py`): the staged images equal the desktop's, and every margin and criterion holds.

O4 is I3's criterion: 144 boundaries × 64 objects × 6 components = 55,296 values a format (MEASURED).

| Z at | against M1's | share of the tolerance: median, largest | over | t mismatches |
|---|---|---|---|---|
| binary64 | cft64 (native64 `--cr` beside: the same) | 2.82e-4, 1.12e-2 | 0 | 0 |
| binary128 | cft128 | 4.6e-6, 1.79e-4 | 0 | 0 |
| binary256 | cft256 | 4.6e-6, 1.79e-4 | 0 | 0 |

- **The controls' margins,** from M1 alone, are met: C-O4 (radiation pressure off) 2.023e4 and C-O5 (degree 19) 1.322e5.
- **The controls themselves fail, as they must:** C-O4 has 55,147 values over and C-O5 55,279.
- **binary64 against binary256,** position (MEASURED):

  | after | median | largest |
  |---|---|---|
  | 1 h | 2.47e-8 m | 8.5e-8 m |
  | 6 h | 3.91e-7 m | 1.31e-6 m |
  | 24 h | 2.66e-6 m | 9.49e-6 m |

**O6, the box's rates** (object-seconds a second; 24 runs, all valid, foreign load under 0.09 %; MEASURED):

| run | W = 1 | W = 18 | W = 36 |
|---|---|---|---|
| Z binary64 | 1,531.9 | 20,843.9 | 19,774.3 |
| Z binary128 | 1,283.7 | 17,253.6 | 16,698.8 |
| Z binary256 | 989.6 | 13,501.1 | 12,791.7 |
| M1 at Z's forces, cft64 / cft128 / cft256 | 1,131.3 / 674.0 / 290.9 | 15,865.4 / 9,467.6 / 4,060.3 | 15,258.3 / 9,452.7 / 4,232.6 |
| M1 native64 | 1,274,374 | 17,925,564 | 18,380,114 |

- **Z over M1 at the same width:** 1.30-1.35 at binary64, 1.77-1.91 at binary128, and 3.02-3.40 at binary256 (COMPUTED).
- **Scaling from 1 worker to 18:** X(18) / (18 X(1)) is 0.747-0.781 (COMPUTED).

## 4. P0: the card's pin, its image check and kmax

**The pin** is libcft at G3G's merge, `d364fa3845054450f47f50a7ec59d88b7137754c`. Its archive's SHA-256 is `6c56d178...a072`, and the tree equals the archive in 3,129 members (`p0.002`, the lead's run of `p_p0.py`).

**P0's image check** (`p0.002`, 8/0):
- The pin's cftc compiled S at binary32, binary64, binary128 and binary256, and F at binary64, again. Each image and bank equals DEBRIS-O's by SHA-256.
- C-P0 (one byte changed) fails, as it must.
- Each manifest differs from O's in 10 lines (READ): the `version` line (9 against 8), the output files' names, and the SHA-256 of a named text file (`.cfta`). See §13.
- Z was not compiled twice. That Z's images are equal at the pin is INFERRED from this check, as the plan says.

**P0 on the card** (`gpu_p0.001`, 54/0):
- **P0(f):** the build and the device line, and each program's three s = 1 images loaded at its depth (S 512, F 2,048, Z 4,096).
- **P0(k):** libcft's own refusal gives each kmax, held to its arithmetic. **C-K**, with one kmax changed, fails as it must.
- **P0(b):** each program's chunk and half its chunk give the same records.
- **The controls** C-N3, C-N4 and C-N5 each report exactly what they must.

**kmax at the pin** (READ, P0(k), with 1 GiB pool):

| program (depth) | binary64 | binary128 | binary256 |
|---|---|---|---|
| S (512) | 8,064 (pool) | 7,048 (stage) | 3,520 (stage) |
| F (2,048) | 2,016 (pool) | 2,016 (pool) | 1,296 (stage) |
| Z (4,096) | 1,008 (pool) | 1,008 (pool) | 584 (stage) |

**Corrected inference** (the lead's note 5): in hand-off 3 I predicted S=8632/7048/3520, F=3840/2592/1296 and Z=1784/1176/584 (ESTIMATE).
- I took the pool's bytes a lane from the highest static slot + 1. libcft takes the whole depth: depth × 260 bytes a lane (READ, P0(k): 133,120, 532,480 and 1,064,960).
- So my binary64 values for all three programs were wrong, and so were F's and Z's binary128. S's binary128 and every binary256 value were right.
- The harness never used the prediction: P0(k) read the nine values, and every card run used them.

## 5. P2: correctness on the card

Every criterion is bit for bit. **0 marks in every card run** (READ, each run's record and log).

**P2-day.** I3's 64 objects for 240 steps, at 6 boundaries. The states, t and the lane flags are compared.
- **S and F at all three formats,** against DEBRIS-O's box records (the software executor): 0 differences (MEASURED, r3's `gpu_p2day.001`, 22/0, 2026-12-09). That log is in the ledger's `debris-p\gpu\back.002\logs\`, not in the study (§12).
- **Z at all three formats,** against P1's O4 box records (8 batches merged): 6 boundaries, 0 differences, 0 box marks (MEASURED, `replay.001`, phase 2).
- **C-P1:** Z's P2-day records against F's software records give 384 differences at each format, the first at the first boundary (step 40), so the comparison fails, as it must (MEASURED, r3's log).

**P2-tier.** S at binary256, P2-day's hour under `CFT_HIP_TIER=generic`, equals the fixed tier's (MEASURED, `gpu_p2day.001` 4/0 and `gpu_p2day.002` 5/0, on r4).
- In the same runs, the median call of 64 lanes took 62.90 ms on the fixed tier and 243.70 ms on the generic tier, 240 calls each, both on the monotonic clock (MEASURED, the runs' calls files). The generic tier was 3.87 times slower (COMPUTED). See §10, note 1.

**P2-nest.** 0 differences in every pair the P4 and P5 logs compare, the rerun's 15 among them (MEASURED, `gpu_p4_{Z,F,S}.001`, `gpu_p4_Z.002`, `gpu_p5.001`).

**P2-draw.** Each valid P4 and P5 run had 20 lanes: 16 drawn with `random.Random(20261210)` before the run, plus lanes 0, kmax − 1, kmax and N − 1. Each was replayed alone on the desktop's n_run and compared with the card at every kept boundary (MEASURED):

| folder | runs | lanes | differences | log |
|---|---|---|---|---|
| p4-F.001 | 16 | 320 | 0 | `replay.002` (17/0) |
| p4-S.001 | 20 | 394 | 0 | `replay.003` (21/0) |
| p4-Z.001 | 20 | 400 | 0 | `replay.004` (21/0) |
| p5.001 | 2 | 40 | 0 | `replay.005` (3/0) |
| p4-Z.002 (the rerun) | 6 | 120 | 0 | `replay.006` (7/0) |

- That is 64 runs and 1,274 lanes; 58 runs and 1,154 lanes before the rerun. Three S runs had 18 lanes, not 20: at 2,048 and 4,096 lanes at binary64, and 2,048 at binary256, N is within one call, so the edge lanes kmax − 1 and kmax do not exist.
- The two void Z binary128 runs were not replayed; their repeats were.
- No lane needed redoing.

**Controls,** each of which fails as it must (MEASURED):
- C-N1 (a planted ulp at lane 2,687), C-N2 (lanes 1,007 and 1,008 swapped) and C-N6 (the nest), for Z at binary256 on the desktop (`controls_Z.001`);
- C-N3 (the abort at 1 ms), C-N4 (the device) and C-N5 (the stage) on the card (`gpu_p0.001`);
- C-P1 on the card (above).

## 6. P3: the launch (MEASURED, `gpu_p3.001`, 34/0, 2026-12-10 14:40-14:42)

Case H, fixed tier, one process a point: a warm-up of 8 lanes, then 5 timed calls of L lanes at s = 1. The table gives the medians in ms. X_proj = kmax × 15 s / the kmax call's median (COMPUTED by the harness). The spread of the 5 calls was 1.007-1.208.

| program, format | L = 8 | 64 | 2,048 | kmax (lanes) | X_proj | P4's X at the 1.1 size / X_proj |
|---|---|---|---|---|---|---|
| S binary64 | 124.52 | 142.05 | 213.32 | 238.85 (8,064) | 506,433 | 0.973 (at 262,144) |
| S binary128 | 34.15 | 42.12 | 95.01 | 115.90 (7,048) | 912,138 | not run |
| S binary256 | 53.70 | 63.48 | 130.99 | 138.34 (3,520) | 381,679 | 0.932 (at 262,144) |
| F binary64 | 184.82 | 234.11 | – | 455.92 (2,016) | 66,327 | 1.003 |
| F binary128 | 50.41 | 81.05 | – | 263.97 (2,016) | 114,559 | not run |
| F binary256 | 75.53 | 110.51 | – | 313.93 (1,296) | 61,925 | 0.956 |
| Z binary64 | 383.92 | 487.67 | – | 879.88 (1,008) | 17,184 | 0.948 |
| Z binary128 | 83.79 | 149.88 | – | 516.83 (1,008) | 29,255 | 0.987 |
| Z binary256 | 130.66 | 206.23 | – | 608.26 (584) | 14,402 | 0.992 (the rerun; Thursday's 0.918) |

- **S's chunk:** kmax had the most lanes a second at both formats (33,762 against 9,600 lanes/s at binary64, and 25,445 against 15,635 at binary256; COMPUTED). So P4's S calls were kmax lanes, as the plan's rule gives.
- **Wednesday's P3** (`gpu_p3.001.wed-2026-12-09`, 34/0) is kept beside Thursday's. Thursday's is the one of record.

## 7. P4: capacity (MEASURED; `gpu_p4_Z.001` 81/0, `gpu_p4_Z.002` 23/0 (the rerun), `gpu_p4_F.001` 74/0, `gpu_p4_S.001` 112/0)

Every run is case H, fixed tier, at the pin `d364fa38`. Each call is the format's kmax lanes (the last call partial), with 0 reopens and 0 marks. The method and validity are DEBRIS-N's. R and X are on the wall clock.

"Other load" in the tables has two parts, both from the desktop sampler, w1 for Thursday (`load.005`) and w2 for the rerun (`load.006`):
- the desktop's others, in processors out of 12 (median over the run);
- the card's named users other than the VM (the busiest engine's use in %, median over the run).

**N1** (2,048 lanes, doubling, to the stop rule or the harness's cap):

| program, format | R at 2,048 / 4,096 / 8,192 / 16,384 / 32,768 / 65,536 / 131,072 / 262,144 | where it stopped |
|---|---|---|
| Z binary64 | 6.694 / 3.705 / 1.948 / 0.996 | under 1.0 at 16,384 |
| Z binary256, the rerun (12-11 06:40-07:24) | 6.507 / 3.420 / 1.734 / 0.871 | under 1.0 at 16,384 |
| Z binary256, Thursday: measured beside another user (16:22:46-17:46:06) from 16,384's last 3 minutes on; a lower bound there | 6.467 / 3.397 / 1.726 / 0.844 | under 1.0 at 16,384 |
| Z binary128 | 12.350 / 6.359 / 3.246 / 1.687 / 0.880 | under 1.0 at 32,768. The first tries at 2,048 and 4,096 were void (smi_after; §9) and were repeated. |
| F binary64 | 22.374 / 13.210 / 7.249 / 3.799 / 1.976 / 1.018 | 131,072 not started: projected 0.509, under 0.8 |
| F binary256 | 23.552 / 12.728 / 6.759 / 3.568 / 1.750 / 0.899 | under 1.0 at 65,536 |
| S binary64 | 70.14 / 68.24 / 38.18 / 22.55 / 12.83 / 7.010 / 3.690 / 1.888 | **the cap, 262,144** |
| S binary256 | 111.23 / 55.85 / 35.55 / 21.04 / 10.50 / 5.507 / 2.627 / 1.344 | **the cap, 262,144** |

**N2: the sizes measured** (the 1.1 ladder, then the 1.0 run). Each is the size the rule chose, which lies below the edge; the edges follow the table. S's rows are the largest sizes run (the harness's `init_cap`), not capacities.

| program, format | chunk | the 1.1 size: lanes, R, X | the 1.0 run: lanes, R, X | other load at the capacity runs |
|---|---|---|---|---|
| Z binary64 | 1,008 | 14,336, 1.1369, 16,298 | 14,336, 1.1332, 16,246 | others 3.9 and 5.7; card 0 |
| Z binary128 | 1,008 | 24,576, 1.1753, 28,884 | 26,624, 1.0838, 28,855 | others 5.9 and 6.6; card 0 |
| Z binary256, the rerun | 584 | **12,288, 1.1624, 14,284** (the ladder's first step) | **12,288, 1.1666, 14,336** | others 2.3; card 0 (no other user at 1 % or more; §9) |
| Z binary256, Thursday: measured beside another user (16:22:46-17:46:06); a lower bound | 584 | 10,240, 1.2908, 13,218 (12,288 first gave 1.0851) | 12,288, 1.0848, 13,330 | others 9.4-9.8; card 6.4-6.5 (the other user; §9) |
| F binary64 | 2,016 | 59,392, 1.1199, 66,514 | 65,536, 1.0174, 66,678 | others 2.6; card 0 |
| F binary256 | 1,296 | 51,200, 1.1557, 59,171 | 57,344, 1.0209, 58,542 | others 3.0; card 0 |
| S binary64 | 8,064 | 262,144 (cap), 1.8801, 492,845 | 262,144 (cap), 1.8863, 494,487 | others 3.6; card 0 |
| S binary256 | 3,520 | 262,144 (cap), 1.3573, 355,808 | 262,144 (cap), 1.3660, 358,085 | others 3.7 and 3.2; card 0 |

**The rerun against Thursday** (COMPUTED from the two records, `load.006`'s COMPARE lines; the rerun's value over Thursday's):

| run | R | full-call mean wall ms, Thursday's over the rerun's |
|---|---|---|
| N1 2,048 | 6.5074 / 6.4665 = 1.0063 | 1.0058 |
| N1 4,096 | 3.4196 / 3.3967 = 1.0068 | 1.0054 |
| N1 8,192 | 1.7338 / 1.7261 = 1.0044 | 1.0056 |
| N1 16,384 (Thursday's last 3 minutes beside the other user) | 0.8711 / 0.8441 = 1.0321 | 1.0271 |
| N2 12,288 (Thursday's all beside it) | 1.1624 / 1.0851 = 1.0713 | 1.0624 |
| the 1.0 run at 12,288 (Thursday's all beside it) | 1.1666 / 1.0848 = 1.0754 | 1.0656 |

- Before the other user began, the two days agree within 0.7 % in R. Where Thursday's runs were wholly beside it, the rerun's R is 7.1-7.5 % above Thursday's. Thursday's N2 10,240 (R 1.2908) has no rerun counterpart: the rerun's ladder stopped at its first step.
- The rerun's calls were spread wider (median 564-566 ms, mean 600-602 ms, 90th percentile 676-679 ms; MEASURED, `load.006`) than Thursday's before the other user (median 601-603 ms, mean 603-604 ms). The comparison uses the means.

**Where each edge lies** (verifier-P's note A). Z's and F's 1.0 runs aren't at the edge: each measured R above 1.0, and the next N1 size measured R below 1.0 (or, for F binary64, was not run), so each edge lies between the two (MEASURED). The X-based figures assume X flat between them (ESTIMATE, X of the 1.0 run / 1.0 and / 1.1):

| program, format | 1.0 run (R) | next N1 size (R) | the 1.0 edge, ESTIMATE | the 1.1 edge, ESTIMATE |
|---|---|---|---|---|
| Z binary64 | 14,336 (1.1332) | 16,384 (0.9957) | about 16,200 | about 14,800 |
| Z binary128 | 26,624 (1.0838) | 32,768 (0.8795) | about 28,900 | about 26,200 |
| Z binary256 (the rerun) | 12,288 (1.1666) | 16,384 (0.8711) | about 14,300 | about 13,000 |
| F binary64 | 65,536 (1.0174) | 131,072 (not run; projected 0.509) | about 66,700 | about 60,600 |
| F binary256 | 57,344 (1.0209) | 65,536 (0.8986) | about 58,500 | about 53,200 |
| S binary64, binary256 | 262,144 is the largest size run | none (the cap) | about 494,000; about 358,000 | about 450,000; about 326,000 |

- The 1.0 run's size is projected from N1's sizes (1/R linear in N between them; READ, `p_harness.py`). For Z binary256 in the rerun, 14,336 lanes project R 0.9949, under 1.0, so the 1.0 run stayed at 12,288 (COMPUTED by that rule; the log gives 12,288 at 1.1596).

- **S was capped by the harness, not by the stop rule** (READ, `p_harness.py`, DEBRIS-N's `init_cap` = min(262,144, 4 GiB / (depth × element size)), rounded down to 256).
  - S's sizes at 1.0 and 1.1 are beyond what was measured. If X stays at its 262,144 value, they would be about 494,000 and 450,000 lanes at binary64, and about 358,000 and 326,000 at binary256 (ESTIMATE, X / 1.0 and X / 1.1). X rose 2.3 % from 131,072 to 262,144 at binary64, so flat X is a mild assumption.
- **F binary64's 1.0 run at 65,536 was not capped.**
  - The stop rule ended N1 there: 131,072 projected R 0.509, under 0.8.
  - The 1.0 run's rule (the largest multiple of 2,048 projected ≥ 1.0) gave 65,536, since 67,584 projects R 0.988 along N1's last two sizes (COMPUTED by the harness's rule; the log gives 65,536 at 1.0178).
  - Its real-time edge is about 66,700 lanes (ESTIMATE, from X).

## 8. P5: Z's hour (MEASURED, `gpu_p5.001`, 17/0)

Each format ran at its 1.1 size from Thursday's P4, in case H on the fixed tier. binary256's run lasted 58.25 minutes, not an hour (below), at 10,240 lanes: Thursday's 1.1 size, below the rerun's 12,288 (§7).

| | binary64 | binary256 |
|---|---|---|
| lanes, chunk | 14,336, 1,008 | 10,240, 584 |
| local time (2026-12-10) | 18:18:35 to 19:20:23 | 19:20:34 to 20:18:49 |
| steps, wall seconds | 280, 3,707.89 | 320, 3,495.06 |
| R (monotonic beside) | **1.1327** (1.1727) | **1.3734** (1.4263) |
| X | 16,239 | 14,063 |
| R in each 600 s of wall time | 1.125, 1.125, 1.125, 1.15, 1.125, 1.125, 1.2515 (the last 108 s) | 1.35, 1.375, 1.375, 1.375, 1.375, 1.3939 (the last 495 s) |
| largest call | 937.9 ms | 665.2 ms |
| reopens, marks | 0, 0 | 0, 0 |
| other load (others median; card) | 6.6; card 0 | 6.1; card 0 |

- **A window's R moves in steps of 0.025:** one 15-s step in 600 s (COMPUTED). binary64's windows hold 45 or 46 steps, and binary256's 54 or 55.
- **binary256's run lasted 58.25 minutes, not 60.** Its 320 steps were set from P4's R of 1.29 at that size, and it ran at 1.37 (§10, note 3).

## 9. The other load beside the runs (`load.005` for Thursday, `load.006` for the rerun; `p_load.py`; MEASURED unless labelled)

w1 sampled the desktop every 10 s from 14:30:10 to 00:16:46: 3,518 rows, 0 late over 1 s. For each run, `p_load.py` put every timed call on the wall clock. It then compared the full calls that ended inside each listed load with those that ended outside it, within the same run. Medians are given, with the ratio inside / outside.

| load (local time) | runs it overlaps | calls inside / outside | judged |
|---|---|---|---|
| **Another user of the card: an application on the desktop, other-app-7 in the log** (16:22:46 to 17:46:06, its first and last samples at 1 % or more; the log's event window runs one sample period further, to 17:46:16; Copy engine mean 6.2 %, 3D 1.4 %). It is not on the lead's list; this reading found it in w1's `gpu.tsv`. On the desktop, a second process of the same application (other-app-5, 3D 27 % on another adapter), explorer and dwm rose with it: others 9.7 against 5.5 before. | Z binary256's N1 16,384 (its end), all three N2 runs; Z binary128's N1 to 16,384 | Z binary256 N1 16,384: 639.0 / 604.0 ms (**1.058**). Z binary128 N1 16,384: 521.4 / 494.1 ms (**1.055**). | **An effect of about 6 % on the calls.** Thursday's Z binary256 N2 runs read low; the rerun replaces them (§7; §10, note 3). Z binary128's two void runs (the card's idle use read 12 % and 11 % after them, over `--util-max 10`) fall inside it; that it caused them is INFERRED. |
| The Overseer's desktop collection (16:04:00 to 16:06:04, below normal; others 7.9) | Z binary256 N1 4,096 | 604.3 / 602.4 ms (1.003) | none seen |
| cft-REBOUND's G2 launcher (to about 17:31) | P3, all of Z binary64 and binary256, Z binary128 to 8,192 | there is no outside within these runs; Z binary64's median sat at 885-890 ms through all six of its runs | none seen (INFERRED) |
| OpenPHY's first slip, a busy-wait on one core (19:21:08 to 19:24:13; others 7.0 against 6.1) | P5 binary256 | 585.5 / 583.2 ms (1.004) | +0.4 % on the calls. Window 1's R of 1.35 is one step under the others, within the 0.025 step. |
| cft-REBOUND's G4 timings by ssh (22:45 to 02:45) | every S run from 65,536 at binary64 | only S binary64 65,536's first 10 s fall outside: 257.5 / 228.9 ms, which is the run's start, not the load (below) | none seen |
| OpenPHY's second slip: `sleep 2; date` loops and `tail --pid` waits (22:50:00 to 00:10:04) | S binary64 65,536 to the end of S | S binary64 65,536: 229.1 / 228.9 ms (1.001). S binary256's last run: 135.5 / 133.3 ms (1.017), its first 57 s only. | none seen. The others' 10-minute medians were 3.0-3.5 from 22:00 to 22:50 and 3.3-4.0 from 22:50 to 00:10. By process name in the window, grep averaged 0.05 processors. |
| Disk Cleanup, cleanmgr (23:58:46 to 00:05:36; cleanmgr 0.50 processors) | S binary256 N1 and N2 at 262,144 | 134.6 / 134.6 (1.000) and 134.1 / 134.3 (0.999) | none |
| Undertone's 5-minute ssh poll, the desk's and the lead's short commands, OpenPHY's aibox starts | all | not separable at w1's 10 s | none seen (INFERRED). Away from a run's start, no inside / outside ratio passed 1.004 except beside the card's other user. |

- **The idle-use gate** (verifier-P's note B). `--util-max 10` passed every run whose idle readings were 8 to 10 % while the other user held the card, with its memory at 52 MiB against 12 (within `--mem-max-mib 64`), and voided only the two that read 11 and 12 % (READ, the records' nvidia-smi lines and the lead's commands).
- **The rerun's morning** (`load.006`, sampler w2, 06:23:09 to 07:42:09, 475 rows):
  - On the card's adapter, no process but the VM reached 1 %: a python process at 0.007 % 3D at most (17 samples) and System's Copy engine at 0.497 % at most. The Thursday application does not appear.
  - The desktop's others had a median of 2.29 to 3.82 processors over each run (largest 6.23). By process name, every process together averaged 4.10 processors from 06:22 to 06:40 and 4.00 during the card work, the VM's own 0.98 included.
  - Of the desk's relayed touches, all but OpenPHY's two greps fell before the card work began at 06:40:06. Taking the greps as 06:59-07:01 (ESTIMATE, from "near 07:00"), N1 4,096's calls inside against outside were 566.6 / 566.4 ms (1.0004): no effect.
  - R_mono / R was 1.0624 to 1.0698 (READ, the records): the WSL monotonic clock ran slower that morning than on Thursday evening. R uses the wall clock.
- **A run's first calls are slower.** The first 32 calls of S binary64 65,536 had a median of 257.5 ms against 228.9 after them. So an inside / outside ratio at a run's start mixes the start with the load. S binary256's last run shows this too.
- **The card's share of each run** (every call's wall time over the run's wall time) was 0.940-0.997. It was lowest for S binary256 at 131,072 to 262,144 lanes (0.940-0.952), whose calls are the shortest (134 ms). So the time between calls is up to 6 % of a run.
- **The WSL monotonic clock against the wall clock** (READ, each run's R_mono / R in its record): 1.0040-1.0046 for Z binary64 (14:42-15:41), growing through the evening:
  - Z binary256: 1.0045-1.0073;
  - Z binary128: 1.0127-1.0329;
  - P5: 1.0353 and 1.0386;
  - F: 1.0374-1.0465;
  - S: 1.0421-1.0573.

  R uses the wall clock, so none of this enters R.

## 10. The lead's phase-2 notes, answered

1. **binary128 runs about twice binary64's rate.** At Z's 1.1 sizes X is 28,884 against 16,298 (1.77, COMPUTED). In P3's projections it is 1.70 for Z, 1.73 for F and 1.80 for S.
   - At the pin, the fixed tier's kernels serve binary128 and binary256 only. HOSTAPI.md (READ): "What stays generic: fp32 and fp64 programs, every program with an augmented half, and every program on a generic-tier handle, which run `k_seq` as before".
   - The generic tier ran S binary256's 64-lane calls 3.87 times slower than the fixed tier (§5, MEASURED).
   - So binary64 runs on the generic path and is slower than binary128 for that reason (INFERRED).
   - On the box, Z binary64 is the fastest of the three (O6).
2. **The WSL monotonic clock read slow:** see §9's last point, from the runs' records, which agree with the lead's figures. R and every window's R are on the wall clock.
3. **P5's binary256 R of 1.37 at 10,240 lanes, against P4's 1.29.**
   - P4's N2 runs at binary256 (16:26-16:52) all ran while another application used the card, from 16:22:46 to 17:46:06 (its first and last samples).
   - Their full calls' mean wall time was 639.1-640.4 ms. P5's was 604.4 ms, and P4's own N1 8,192 at 16:08 was 603.6 ms. That is 5.7-6.0 % longer (COMPUTED), against P5's R / P4's R = 1.064 (COMPUTED).
   - Within one run, Z binary256 N1 16,384's calls took 5.8 % longer once the other user began.
   - So the cause is the card's other user, with the desktop's CPU rise beside it (INFERRED). The calls themselves lengthened while the card's share of each run moved little (0.982-0.983 against 0.987-0.989), which points to the card more than the host.
   - **Effect on the capacity:** at P5's rate I estimated 12,288 lanes at about 1.14 (ESTIMATE, 14,063 / 12,288). The rerun of 12-11, on Logan's word, measured 1.1624 and 1.1666 there, 7.1-7.5 % above Thursday's runs at that size (MEASURED and COMPUTED, §7). The rerun's figures are Z binary256's capacity.
   - **Z binary128's capacity runs (18:00-18:18) and all of Z binary64 were clear of the other user.**
4. **The caps:** S was capped by the harness's `init_cap` at 262,144 (READ). F binary64 was not capped: the stop rule and the 1.0 rule placed it at 65,536 (§7).
5. **The kmax correction:** §4.
6. **Z against P1's O4 box records:** done in phase 2, with 0 differences at three formats (§5, `replay.001`).

## 11. What v1.0 can claim from this round

- **Correctness (MEASURED):** M1's full force model runs on the RTX 5060 Ti as one cft program (Z) at binary64, binary128 and binary256. It equals libcft's software executor bit for bit:
  - in P2-day's hour of I3's 64 objects, at every format of Z, F and S;
  - in 1,274 lanes replayed from 64 valid timed runs;
  - in every nest pair;
  - with 0 marks.
- **Accuracy (MEASURED):** on the box, Z is within I3's tolerance of M1, the C++ reference at the same forces, for a day of 64 objects at every format (0 over).
- **Real time on the card, for an hour at binary64 and 58.25 minutes at binary256** (MEASURED, P5):
  - Z binary64: **14,336 objects at R 1.1327**, every 10-minute window at 1.125 or more.
  - Z binary256: **10,240 objects at R 1.3734**, every window at 1.35 or more, over 58.25 minutes.
- **Capacity without an hour** (MEASURED, P4): Z binary128 holds 24,576 objects at R 1.1753.
- **Z binary256's capacity** (the statement of record): Z binary256's capacity is the rerun's of 12-11 (MEASURED, `gpu_p4_Z.002`): the 1.1 size is 12,288 lanes at R 1.1624 (X 14,284), and the 1.0 run is 12,288 lanes at R 1.1666 (X 14,336). The edge lies between 12,288 and 16,384 lanes (N1 16,384: R 0.8711), at about 14,300 lanes for 1.0 and about 13,000 for 1.1 (ESTIMATE, from X). Thursday's runs at that format (`p4-Z.001`) were measured beside another user (16:22:46-17:46:06) and are a lower bound: at 12,288 lanes the rerun's R is 7.1-7.5 % above theirs (COMPUTED from the two records).
- **Against the catalogue:** the 1.1 sizes are 5.3 (binary64), 9.1 (binary128) and 4.6 (binary256) times the seed's 2,687 objects, and P5's binary256 hour 3.8 times (COMPUTED). At 2,048 lanes, N1 ran Z at R 6.69 (binary64), 12.35 (binary128) and 6.51 (binary256, the rerun).
- **What it cannot claim:**
  - an hour at binary128;
  - an hour at Z binary256's 12,288 lanes (P5 ran Thursday's 10,240);
  - S beyond 262,144;
  - any figure on another card, or with another user on this one;
  - a run longer than an hour;
  - certificates (built for, not implemented).

The lead's proposal (the plan's §10) would read the 1.1 sizes above.

## 12. Not done, and deviations

- **The replay's selftest** (the marks' interpreter path held to the executor) was not run in phase 2. There were no marks to replay. It ran 20/0 in phase 1's desktop tests (`replay_test.*`).
- **r3's full P2-day log** (`gpu_p2day.001`, 22/0) is in the ledger's `debris-p\gpu\back.002\logs\`, not in the study, and its device lines are not redacted. The lead may wish to place it, redacted.
- **P5's binary256 run lasted 58.25 minutes,** not an hour (§8). A run of 330 steps would have filled the hour at its measured R (COMPUTED).
- **The rerun** (12-11, on Logan's word) was the lead's card run. Its P2-draw replay (`replay.006`, 7/0) and its load reading (`load.006`) are mine. Its replay records are in the ledger's `debris-p\replay\replay-20261211-074536\` (`debris-p\replay.006.SHA256SUMS`).
- **`p_load.py` was written in phase 2 and changed five times (six versions).** Each change is noted in its criteria text, and every version is kept in `scripts\`. `load.005` is Thursday's of record and `load.006` the rerun's. It was written after the data and has no pass condition.
  - load.001 to load.004 named the desktop's own applications, so they are kept in the ledger's `debris-p\phase2\load-logs-named\`, not in this public study. load.005 gives the same figures, and names a process that is not Windows', the shell's, WSL's, Docker's or this round's only as other-app-N. The map from pseudonym to name is in the ledger (`debris-p\phase2\load-names.tsv`). load.006 carried it forward and added one name (other-app-123); load.005's map is kept as `load-names.005.tsv`.
  - load.006 was written in a scratch folder holding load.001 to load.005, so that it takes the number 006, and then copied into the study. A first try was numbered 001 in the study and removed.
- **`p_harness.py` gained `--p2day-dir`** (9971705b), so that phase 2's P2-day replay takes the fixed tier's full run by name, not the latest folder (P2-tier's). The card never ran this version.

## 13. Limits

- **One card, one desktop, one evening and one morning,** with others' work beside the runs (§9).
- **Thursday's Z binary256 N2 runs ran beside another user of the card.** The rerun replaces them, but P5's binary256 hour stands at Thursday's 10,240 lanes.
- **S's sizes stop at the harness's cap.**
- **A window's R is quantised** to 0.025.
- **Per-call wall times are interpolated** between pairs about 10 s apart. Run-level R uses exact readings at the release byte and at TIMED_DONE.
- **w1's process and engine figures are Windows' counters at 10 s.** Short commands (ssh polls, `date`) fall below its resolution.
- **The build line:** every card log prints n_run's `build_id` as "unknown" (READ). The build was made from an archive, not a git tree, so cft_build_id has nothing to name (INFERRED). The build is held instead by the archive's SHA-256 and by n_run's SHA-256 (P0(f), and B0 in every log).
- **The cftc version claim:** the relay said that only the manifest's `version` line moves between cftc 8 and 9. The manifests show 10 lines differ, including a named text file's SHA-256 (READ). The images and banks, which the check judges, are equal. Whether the text differs beyond its own name was not checked.
- **The population** is the seed's 2,687 objects and synthetic copies, as in DEBRIS-N.

## 14. What the brief got wrong

- **O5 (c), "it should be 0 at degree 20"** can hold only against M1 at degree 20, not against a degree-180 field. Both readings are reported (§3).
- **The plan names no s = 1 image.** Z's compiles are 40-step images; the one-byte s = 1 images came from DEBRIS-J's finding, on the lead's word (phase 1).
- **The plan's N1 runs "to the stop rule", but DEBRIS-N's harness caps N at 262,144.** S reached the cap at R 1.89 and 1.34, so its capacity is not measured (§7).
- **P5 sets its length in steps from P4's R,** so a format that runs faster than P4 measured ends early (§8).
- **The gravity part's letter.** The plan calls the gravity part (a) and the degree-free parts (b) to (h). In DEBRIS-O's letters, which the logs use, gravity is (b) and the central term is (a).
