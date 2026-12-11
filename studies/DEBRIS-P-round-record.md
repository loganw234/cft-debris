# Round DEBRIS-P: the record

The lead's record of round DEBRIS-P in cft-debris, 2026-12-08 to 2026-12-11. It was drafted by record-P (Sonnet) from the sources named in it, on 2026-12-11 between about 08:00 and 08:30. At that point the merge's copies and the README were done (`lead.md`, 2026-12-11 07:59), and merge-check-P and the local commit were still to come. Times are local (-0700), and carry the date where it changes.
- **Logan's requests,** in chat (his words as `lead.md` gives them are in the section on rulings and events):
  - 2026-12-01 at 15:03, the plan to v1.0, approved "with its defaults". It puts this round after DEBRIS-O: M1's full model on the card, which decides v1.0's size and formats;
  - 2026-12-08 at 17:25:58, "Draft DEBRIS-P's plan with degree 20 at 4,096";
  - 2026-12-08 at 17:41:30, the plan's approval, "Plan is approved with defaults given";
  - 2026-12-09, about 13:5x, that the card's functional runs go into that day's gap if there is one ("Any time for it today? Otherwise Thursday works");
  - 2026-12-09, about 19:30, more CPU time as needed and an earlier start on Thursday if the window is open;
  - 2026-12-11, about 06:21, "Yes, rerun it", for Z at binary256.
- **The plan of record:** `DEBRIS-P-plan.md`, draft 1 (SHA-256 `eb7c8cd82c521167584f5c9ae3d634db5100b294c9f4fc2258daa92e09f80249`, 465 lines, 8,997 words; READ, `sha256sum` and `wc` at drafting).
  - It has ten decisions, each approved at its default. Its design is Z (M1's full model, degree 20 in layout LF at `sw:4096`), then the card's pin, P0 to P5 and the gates, as `lead.md` summarises it at 2026-12-08 17:38.
  - **No plan-verifier ran.** Logan approved draft 1 before the check that the plan had put on Wednesday morning. The plan's head says so. No plan checker of round O's form ran either: the lead's own script for the draft printed "checked" (`lead.md`, 17:38).
  - It was written on the day of DEBRIS-O's push, on Logan's word of 17:25:58, and carries two requests that the lead made to cft-fp256 in the same hour (the chunk hold and the 1 GiB pool, parcel G3G).
- **The ledger:** `<ledger>`, a folder beside this repository and outside it (`lead.md`, `DEBRIS-P.md` and `verifier-P.md`).

## What ran

| who | model | job | when | CPU | output |
|---|---|---|---|---|---|
| DEBRIS-P, phase 1 | Opus 5.5 | the plan's phase 1: Z's source, its compiles, P0's check at the first pin, the CPU gates, the box and card stages, the card harness | 2026-12-08, 17:46:57 to 23:15 (328.7 min by the harness) | about 147 of 240 CPU-min at the hand-off, Z's compiles apart (ESTIMATE; tonight's 75.6 MEASURED in `cpu.tsv`) | `tests\p_*`, `tests\build_p.sh`, `studies\debris-p\`; hand-off 1 in the ledger's `filed\` |
| Z's three compiles | the compiler, cftc at `9e8ff270` | Z at binary64, binary128 and binary256, at below-normal priority, by the holders' leave | 2026-12-08, 19:30:08 to 22:01:58 (9,072.8 to 9,109.2 s wall each) | 8,488.1, 8,499.2 and 8,525.0 CPU-s by cycles (25,512.3 together, COMPUTED; 425.2 CPU-min) | `studies\debris-p\compiles.tsv`, `logs\zlaunch.001.log` |
| DEBRIS-P, desktop work beside the holders' runs | Opus 5.5 | O1 to O5 for Z, the stage, controls, P2's desktop half | 2026-12-08, 22:10:05 to 23:12:45, on the holders' answer | 75.6 CPU-min (MEASURED) | `studies\debris-p\logs\` |
| DEBRIS-P, resumed for tasks A and B | Opus 5.5 | A: the degree-20 gravity part's compile on a second machine (`--cycles-hz`, calibration, stage, merge); B: P5's clock on the wall clock; then O3 (b) and O5 (c) | 2026-12-09, about 04:45 to 05:16 (31.7 min by the harness) | about 4.0 CPU-min for B and about 1 for A (ESTIMATE); O3 (b) and O5 (c) 158 CPU-s together; phase 1 about 150 of 240 | `tests\p_compile.py`, `p_z.py`, `p_harness.py`; hand-off 2 |
| the lead, the second machine | Opus 5.5 | Z's gravity part at degree 20 at binary256 | 2026-12-09, 04:58:08 to 04:58:49 | 40.7 CPU-s by cycles at 3.693e9 cycles a second | `logs\zlaunch.002.log` and the merge's log beside it (`logs\merge_*.001.log`); the ledger's `debris-p\`, in the folder for the second machine |
| the lead, the box | Opus 5.5 | the box build, box-o1, then box-o4, then O6 | 2026-12-09: build 04:46:38 to 04:46:58, box-o1 04:47:12 to 04:51:53, box-o4 04:51:53 to 07:53:38, O6 09:30:10 to 10:45:15 (4 h 21 min 51 s of runs together, COMPUTED) | the box's, at nice 19 (O6 in a `sensitive` window) | `studies\debris-p\box\logs\`; the ledger's `debris-p\box\` (753 files under `MANIFEST.box-002.sha256`) |
| the lead, P0's image check at the pin | Opus 5.5 | DEBRIS-P's `p_p0.py` against cft-fp256's G3G pin | 2026-12-09, 13:38:25 to 13:51:45 | F at binary64 alone 491.1 CPU-s (MEASURED); the whole check 13 min 20 s wall against an ESTIMATE of 21 | `logs\p0.002.log`, `compiles.tsv` |
| the lead, the card, Wednesday | Opus 5.5 | P0's card half, P3 (as a functional record), P2-day, P2-tier, then their reruns from stage r4 | 2026-12-09, 14:21:45 to 15:45:46 (about 52 min of runs, COMPUTED) | the card's and one desktop thread's | `studies\debris-p\gpu\logs\`; the ledger's `debris-p\gpu\back.001` to `back.003` |
| DEBRIS-P, resumed for kmax | Opus 5.5 | `--kmax` per program and format, P0(k), stage r3 | 2026-12-09, 14:34 to 14:57 (23.6 min by the harness) | 557.8 CPU-s by cycles | hand-off 3 |
| DEBRIS-P, resumed for the tier check | Opus 5.5 | the device-line check under `--tier generic`, stage r4 | 2026-12-09, about 15:27 to 15:29 (3.5 min by the harness) | under the fixes allowance (see below) | hand-off 4 |
| the lead, the timed chain | Opus 5.5 | P3 again, P4 Z, P5, P4 F, P4 S, then the copy-back; sampler w1 beside it | 2026-12-10, 14:40:15 to 2026-12-11, 00:16:44 (9 h 36 min 29 s, COMPUTED); w1 from 14:30:06 to 00:16:46 | the card's, beside the desktop's other load | the ledger's `debris-p\gpu\back.004` and `gpu\samplers\w1` |
| DEBRIS-P, phase 2 | Opus 5.5 | the replays, P1's phase 2, the load reading, the build report | 2026-12-11, 00:20 to 00:49 (28.3 min by the harness) | 16.6 CPU-min of 40 (MEASURED by cycles, DEBRIS-P's figure) | `DEBRIS-P-build.md`, `DEBRIS-P-report.md`, `logs\phase2.001.log`, `logs\replay.001` to `.005`, `logs\load.005.log` |
| verifier-P | Sonnet 5.5 | disconfirm the build, its gates and its records | 2026-12-11, 00:53 to 01:11 (17.2 min by the harness) | about 6 CPU-min, its ESTIMATE, not metered | `DEBRIS-P-verifier-P-report.md` |
| the lead, the rerun | Opus 5.5 | P4 Z at binary256 again, on a clean card; sampler w2 beside it | 2026-12-11, 06:40:06 to 07:42:04 (1 h 1 min 58 s, COMPUTED); w2 from about 06:22 to 07:42:19 | the card's | `logs\gpu_p4_Z.002.log`; the ledger's `debris-p\gpu\back.005` |
| DEBRIS-P, the fold-in | Opus 5.5 | the rerun's replay and load reading, the build report's narrowing | 2026-12-11, 07:44:53 to 07:54 (9.3 min by the harness) | 2.4 CPU-min by cycles, plus under 0.5 (ESTIMATE); the allowance was 20 | `logs\replay.006.log`, `logs\load.006.log`, `DEBRIS-P-rerun-report.md` |
| the lead, the merge | Opus 5.5 | the build report kept as reported, the three reports copied, the README; after merge-check-P, the corrections | 2026-12-11, by 07:56 (`merge_p.001.log`'s file time), and `merge_p2.001.log` at about 08:21 | runs of seconds, not measured | `tools\merge-p\` in the ledger; `README.md` |
| merge-check-P | Haiku 5.5 | check the merge, this record, the README and the rerun's additions | 2026-12-11, about 08:12 to 08:19 (7.9 min by the harness) | reading only, not measured | `filed\merge-check-P-report.md` in the ledger |
| record-P | Sonnet 5.5 | draft this record | 2026-12-11, about 07:58 to 08:09 (10.5 min by the harness) | reading and `cost.py` only | this file; `filed\record-P-report.md` in the ledger |

- **The fixes allowance** (plan: 2 hours and 15 CPU-min after phase 1): the lead counted about 14.4 of 15 CPU-min by 15:29 on 2026-12-09. Logan's word of about 19:30 that day let the allowance be raised as needed, each raise recorded with its reason. No later task needed one: phase 2 and the fold-in each ran inside their own limits.
- **Phase 1's other work, in DEBRIS-P's own ledger file:**
  - the s = 1 images (`s1.001`, 5/0), O1 at 60 checks with 1 failed on its own guard and 3/0 on re-check, O2 13/0, O3 carried by hash (36/0), O4's desktop half 5/0, and `p2desk` Z 10/0;
  - P0's image check at `9e8ff270` (`p0.001`, 8/0, 1,076.9 CPU-s), run before the compiles;
  - the card modes tested on the desktop on a copy of Z's real stage at kmax 16.
- **Delivery:** DEBRIS-P's prompt (4,704 words, SHA-256 `dffc5c4660a34721128d6eb323fa91c81648b800f616d98b02f2c27e30a07715`) and verifier-P's (4,439 words, `b268d477886bc396e269cb887a70c969cd5811d518f7edee10c94fe1906cb716`) arrived identical to their filed copies by `dispatch\check_prompts.py`, each with a one-character control that differed (`lead.md`, 2026-12-08 17:48 and 2026-12-11 00:54).
  - Each of the seven filed reports (four hand-offs, the phase 2 report, verifier-P's and the fold-in's) is identical in the agent's own transcript and in the lead's completion notice, by `file_report.py`. The first four hand-offs' notices had their HTML entities unescaped first.
  - Five of them ran over their word limits, a note only: hand-off 1 at 1,168 against under 1,000, hand-off 2 at 985 against 900, the phase 2 report at 1,351 against 1,200, verifier-P's at 1,265 against 1,200, and the fold-in's at 788 against 600.
  - The phase 2 message, the fold-in message and verifier-P's brief are filed in the ledger's `dispatch\` as sent.
  - Each agent ran on the model the plan named (`dispatch\cost.py`'s model column).
- **TimeSheet,** the round's bookings (READ from `data\log.jsonl`, entries whose `who` begins `cft-debris/`, and `lead.md`):
  - B0879, the desktop `notice` for DEBRIS-P's phase 1, booked 2026-12-08 at 17:42:49 to 2026-12-09 at 18:00, released at 11:37:04 on 2026-12-09;
  - B0896, the box `shared` for the build, box-o1 and box-o4, released at 07:54:10 on 2026-12-09; B0897, the box `sensitive` 09:30 to 11:30 for O6, released at 10:45:42;
  - B0898, the second machine's `notice` for the gravity part's compile, released at 04:59:51;
  - B0914, the desktop `shared` for P0's check at the pin, released at 13:51:54;
  - B0915 and B0916 (the card and its WSL distro, `exclusive`) and B0917 (the desktop, `shared`), 14:21 to 16:45 on 2026-12-09, released at 15:46:17 and 15:46:18, with B0921 and B0922 (Thursday's overflow, `exclusive`, 11:30 to 16:30), released at 15:46:18 and 15:46:19;
  - B0937 to B0939 (the card, its WSL distro and the desktop, `sensitive`, Thursday 14:30 to 16:30), which ended by their own times, with no release entry (READ);
  - B0918 to B0920 (the same three, `sensitive`, Thursday 16:30 to Friday 06:00) and B0940 and B0941 (the second WSL distro and Docker's, `sensitive`, Thursday 14:30 to Friday 06:00), released at 00:17:28 and 00:17:29 on 2026-12-11;
  - B1242, DEBRIS-P's phase 2 desktop `notice`, released at 00:49:50;
  - B1253, verifier-P's desktop `notice`, released at 01:11:25;
  - B1364 to B1368 (the card, its WSL distro, the desktop, the second WSL distro and Docker's, `sensitive`, 06:25 to 09:00), released at 07:42:27 and 07:42:28;
  - B1386, the desktop `notice` for the fold-in, released at 07:54:18;
  - B1391, the desktop `notice` for record-P, released at 08:09:16 (record-P began about 07:58, before the notice's start of 08:20); B1393, the desktop `notice` for merge-check-P, 08:10 to 09:15, released at 08:19:49.
  - B1095 (the box, 2026-12-10, the lead's check and removal of six closed rounds' folders) is not this round's.

## What it found, after verification and the merge

DEBRIS-P's build report is `DEBRIS-P-build.md` (SHA-256 `687e5f70b8e45e5791e5b4508b957f796ffbcd49036fac552e8f786390fd95f9`, 6,599 words), unchanged at the merge and kept as reported in the ledger. Its reports are `DEBRIS-P-report.md` (phase 2) and `DEBRIS-P-rerun-report.md` (the fold-in), and verifier-P's is `DEBRIS-P-verifier-P-report.md`, each with any desktop path written as a placeholder and the desktop's application names written as pseudonyms. Figures below are the build report's, by its labels and sections, except where marked. No verifier checked the rerun's additions to it (its own head says so); merge-check-P recomputed them from the two `p4.json` records and the logs and found them right, but for two figures of its section 9.

**The build report's figures that are wrong,** kept as reported there and corrected here (merge-check-P's findings, each READ again by the lead from the log named):
- §3, Z over M1 at binary128, "1.77-1.91": 1.77 to 1.90 (1.7666 to 1.9046 from `box_o6.001`'s X);
- §3, the scaling from 1 worker to 18, "0.747-0.781": for Z, 0.747 to 0.758; M1's rows give 0.775 to 0.781;
- §9, "the VM's own 0.98 included": the VM's process averaged 1.01 processors during the rerun's card work, and 0.98 was its rise over the 18 minutes before (`load.006`);
- §9, the rerun's mean call "600-602 ms": 599.4 to 601.8 ms (`load.006`).

1. **Z compiled at all three formats** (MEASURED, `compiles.tsv`, `zlaunch.001` 6/0):
   - Z is M1's full model as one cft program: degree 20, 28 drag bands, radiation pressure with the shadow, the Sun and Moon, `frame` = 1, layout LF at `sw:4096`. Its source is DEBRIS-O's refused compile (a);
   - each compile used scratch 2,313 of 4,096 slots (7 state, 1,752 lane, 554 spills); instructions 58,289, 58,509 and 58,814; bank slots 248, 265 and 293. Images `af96733f`, `4a9f15c6` and `ac640410`, with s = 1 images `9d701e5e`, `9aca786d` and `bd8c673d` (one byte each, the step loop's REPEAT count 40 to 1);
   - the three ran at about 0.936 CPU-s a wall second (COMPUTED), against the 0.75 of round O's compile (a);
   - the plan's ESTIMATE was about 3.6 CPU-hours a compile. Each took 2.36 to 2.37 (COMPUTED);
   - the degree-20 gravity part compiled on a second machine in 40.7 CPU-s (image `42ee1f61`, 11,945 instructions, scratch 2,027), against an ESTIMATE of about 3.6 CPU-hours (the lead's slip 11).
2. **P1, Z's gates on the CPU.**
   - **The bits and the parts** (MEASURED): O1 60 checks with 1 failed (the guard's slip, 3/0 on re-check), O2 13/0, O3's seven degree-free parts equal F's by hash (36/0), O4's desktop half 5/0.
     - O3 (b), Z's degree-20 gravity part against M1's cft256 kernel at nmax 20 on I2's 1,000 lanes: 0 of 3,000 values differ, 0 marks (`o3b.001`). Controls C5 and C10 fail, as they must;
     - O5 (c), reported both ways (`o5c.002`): against Lasser et al.'s degree-180 field the largest |da| is 6.906e-05 m/s², beside DEBRIS-O's 1.549e-04 at degree 8 and 1.145e-04 at degree 12; against M1 at degree 20, all 864 values are equal.
   - **The box:** `box_build.001` 5/0, `box_o1.001` 14/0 (R1's segments equal the desktop's), `box_o4.001` 2/0 (160 runs, all exit 0, 0 marks), `box_o6.001` 25/0 (24 runs, all valid on the first try, foreign load under 0.09 %).
   - **O4, a day of 64 objects** (`phase2.001`, 8/0), 55,296 values a format, 0 over at every format:

     | Z at | against M1's | share of the tolerance, median and largest |
     |---|---|---|
     | binary64 | cft64 | 2.82e-4, 1.12e-2 |
     | binary128 | cft128 | 4.6e-6, 1.79e-4 |
     | binary256 | cft256 | 4.6e-6, 1.79e-4 |

     The controls that drop radiation pressure (C-O4) or a degree (C-O5) fail, with 55,147 and 55,279 values over, as they must. Z at binary64 against binary256 differs in position by a median of 2.66e-6 m and at most 9.49e-6 m after 24 hours.
   - **O6, the box's rates** (MEASURED, object-seconds a second): Z at binary64 runs 1,531.9 on one worker and 20,843.9 on 18; at binary128 1,283.7 and 17,253.6; at binary256 989.6 and 13,501.1. Over M1 at the same width that is 1.30 to 1.35 at binary64, 1.77 to 1.90 at binary128 and 3.02 to 3.40 at binary256 (COMPUTED). From one worker to 18 Z's scaling is 0.747 to 0.758 (COMPUTED; both corrected above).
3. **P0, the card's pin and its kmax.**
   - **The pin** is cft-fp256's G3G merge, `d364fa3845054450f47f50a7ec59d88b7137754c`; its archive (SHA-256 `6c56d178034345e405d252b92ab670324dce9980455265f83c23e8c34492a072`) equals its extracted tree in 3,129 members (`p0.002`, 8/0). S at four formats and F at binary64, compiled again by the pin's cftc, equal DEBRIS-O's images and banks by SHA-256. Z was not compiled twice: its equality at the pin is INFERRED from this check, as the plan says.
   - **A limit on that check:** each manifest differs from DEBRIS-O's in 10 lines, where the relay said only the `version` line moves. Whether the named text file differs beyond its name was not checked (the build report's section 13).
   - **P0 on the card** (`gpu_p0.001`, 54/0, from stage r4): the build, the device line, every program's three s = 1 images loaded at its depth (512, 2,048 and 4,096), the nine kmax read from libcft's own refusal, and each program's chunk against half its chunk giving the same records. Controls C-K, C-N3, C-N4 and C-N5 behave as they must.
   - **kmax at the pin** (READ, P0(k), pool 1 GiB):

     | program (depth) | binary64 | binary128 | binary256 |
     |---|---|---|---|
     | S (512) | 8,064 | 7,048 | 3,520 |
     | F (2,048) | 2,016 | 2,016 | 1,296 |
     | Z (4,096) | 1,008 | 1,008 | 584 |
   - **DEBRIS-P's prediction was wrong** at binary64 and for F and Z at binary128 (S=8632/7048/3520, F=3840/2592/1296, Z=1784/1176/584, ESTIMATE). libcft takes the whole depth, depth times 260 bytes a lane, as the pool's reach. No card run used the prediction.
4. **P2, correctness on the card** (MEASURED; 0 marks in every card run):
   - **P2-day,** I3's 64 objects for 240 steps at 6 boundaries: S and F at all three formats equal DEBRIS-O's box records (r3's `gpu_p2day.001`, 22/0, kept in the ledger's `back.002` and not in the study); Z at all three formats equals P1's O4 box records, 0 differences (`replay.001`). C-P1, Z's records against F's, gives 384 differences at each format, the first at step 40, as it must;
   - **P2-tier,** S at binary256 under `CFT_HIP_TIER=generic`, gives the fixed tier's bits (r4's `gpu_p2day.001`, the fixed tier's day, 4/0, and `gpu_p2day.002`, the generic tier's, 5/0; both in the study). The generic tier's 64-lane calls took 243.70 ms against 62.90 ms, 3.87 times slower (COMPUTED);
   - **P2-nest** is 0 differences in every pair the P4 and P5 logs compare, the rerun's 15 among them;
   - **P2-draw** replayed 64 valid runs and 1,274 lanes on the desktop's executor (16 drawn lanes and 4 edge lanes a run), 0 differences (`replay.002` to `.006`). Three S runs had 18 lanes, because their size fits one call;
   - the controls C-N1 (a planted ulp at lane 2,687), C-N2 (lanes 1,007 and 1,008 swapped) and C-N6 (the nest) fail as they must, for Z at binary256 on the desktop.
5. **P3, the launch** (MEASURED, Thursday's run, `gpu_p3.001`, 34/0): the kmax call's median in ms, and the projection of the objects a second it would give, in object-seconds a second (COMPUTED by the harness):

   | program, format | kmax call | projection |
   |---|---|---|
   | S binary64, binary128, binary256 | 238.85, 115.90, 138.34 | 506,433, 912,138, 381,679 |
   | F binary64, binary128, binary256 | 455.92, 263.97, 313.93 | 66,327, 114,559, 61,925 |
   | Z binary64, binary128, binary256 | 879.88, 516.83, 608.26 | 17,184, 29,255, 14,402 |

   Wednesday's P3 (34/0) is kept beside it as a functional record only (the lead's slip 12).
6. **P4, capacity** (MEASURED; case H, fixed tier, at the pin; R and X on the wall clock; every run valid, 0 reopens, 0 marks; `gpu_p4_Z.001` 81/0, `gpu_p4_F.001` 74/0, `gpu_p4_S.001` 112/0, and the rerun `gpu_p4_Z.002` 23/0). The 1.1 size and the 1.0 run, in lanes, with R:

   | program, format | chunk | the 1.1 size | the 1.0 run |
   |---|---|---|---|
   | Z binary64 | 1,008 | 14,336, 1.1369 | 14,336, 1.1332 |
   | Z binary128 | 1,008 | 24,576, 1.1753 | 26,624, 1.0838 |
   | **Z binary256, the rerun** | 584 | **12,288, 1.1624** | **12,288, 1.1666** |
   | Z binary256, Thursday: beside another user, a lower bound | 584 | 10,240, 1.2908 | 12,288, 1.0848 |
   | F binary64 | 2,016 | 59,392, 1.1199 | 65,536, 1.0174 |
   | F binary256 | 1,296 | 51,200, 1.1557 | 57,344, 1.0209 |
   | S binary64 | 8,064 | 262,144 (the harness's cap), 1.8801 | 262,144, 1.8863 |
   | S binary256 | 3,520 | 262,144 (the cap), 1.3573 | 262,144, 1.3660 |

   - **The edges** lie above the 1.0 runs, between each run and the next N1 size (verifier-P's note A, taken in): about 16,200 lanes for Z at binary64, 28,900 at binary128, 14,300 at binary256 and 66,700 for F at binary64, 58,500 at binary256, with the 1.1 edges at about 14,800, 26,200, 13,000, 60,600 and 53,200 (ESTIMATE, from X, assuming X flat between the two sizes).
   - **S's rows are the largest sizes run, not capacities.** The harness's `init_cap` stopped N1 at 262,144 lanes (R 1.89 and 1.34). If X stays flat, S's 1.1 sizes would be about 450,000 at binary64 and 326,000 at binary256 (ESTIMATE). F at binary64 was not capped: the stop rule ended its sweep, since 131,072 lanes project R 0.509.
   - **Z at binary128 runs 1.77 times binary64's rate** at the 1.1 sizes (COMPUTED). The generic tier serves binary64 and the fixed tier serves binary128 and binary256 (READ, `HOSTAPI.md`), and the generic tier measured 3.87 times slower, so binary64's slowness is INFERRED to be the generic path. On the box Z at binary64 is the fastest of the three.
   - **Z at binary128's first tries at 2,048 and 4,096 lanes were void** (`smi_after`: the card's idle use read 12 % and 11 %, over `--util-max 10`) and were repeated; each repeat's R is within 0.33 % of its void try's (12.3499 against 12.3463 at 2,048 lanes, 6.3585 against 6.3792 at 4,096; READ, `gpu_p4_Z.001`).
   - **Against the catalogue** the 1.1 sizes are 5.3, 9.1 and 4.6 times the seed's 2,687 objects (COMPUTED).
7. **P5, Z's hour** (MEASURED, `gpu_p5.001`, 17/0, 2026-12-10): at binary64, 14,336 lanes at R 1.1327 over 3,707.89 s (280 steps), every 10-minute window at 1.125 or more; at binary256, 10,240 lanes at R 1.3734 over 3,495.06 s (320 steps), every window at 1.35 or more. The binary256 run lasted 58.25 minutes, not an hour, because its steps were set from P4's R of 1.29 at that size and it ran at 1.37. A window's R moves in steps of 0.025 (COMPUTED). The monotonic clock read 3.5 to 3.9 % above the wall clock in both hours.
8. **The card's other user, and the other load** (MEASURED, `load.005` for Thursday and `load.006` for the rerun, `tests\p_load.py`, a measurement with no pass condition):
   - **other-app-7,** an application of the desktop's own user, ran on the card from 16:22:46 to 17:46:06 on 2026-12-10 (its first and last samples at 1 % or more; the log's event window runs one sample period further, to 17:46:16). It was inside our `sensitive` bookings. It used the card's Copy engine at a mean of 6.2 % and 3D at 1.4 %, and a second process of the same application, other-app-5, used 3D at 27 % on another adapter. The desktop's other load rose from about 5.5 to 9.7 processors.
   - **Its effect** was about 6 % on the calls: Z at binary256 N1 at 16,384 lanes, 639.0 against 604.0 ms (ratio 1.058), and Z at binary128 N1 at 16,384, 521.4 against 494.1 ms (1.055). It covered all three of Z at binary256's N2 runs and Z at binary128's N1 to 16,384, including the two void runs (that it caused the voids is INFERRED). Z at binary64, Z at binary128's N2 and P5, F and S were clear of it.
   - **The rerun** on 2026-12-11 (06:40:06 to 07:42:04), with the application closed, measured Z at binary256's N2 at 12,288 lanes at R 1.1624 and the 1.0 run at 1.1666, 7.1 to 7.5 % above Thursday's runs at that size (COMPUTED from the two records). Before the other user began, the two days agree within 0.7 % in R at 2,048 to 8,192 lanes. On the card, nothing but the VM reached 1 % in the rerun's sampler.
   - **Other loads, judged call by call within each run** (inside over outside, MEASURED unless marked): the desk's collection 1.003; another project's first slip, a busy-wait on one core, 1.004 (P5 binary256's first window is one 0.025 step under the others); another project's second slip, 1.001; Windows' Disk Cleanup 1.000 and 0.999. cft-REBOUND's launcher and the short commands of the others are not separable at the sampler's 10 s, and none was seen (INFERRED). A run's first calls are slower (257.5 against 228.9 ms for S at binary64 at 65,536), which a ratio at a run's start mixes with any load.
   - **The WSL monotonic clock** ran above the wall clock by 0.4 to 0.5 % for Z at binary64 early on Thursday, growing through the evening to 4.2 to 5.7 % for S; in the rerun it read 6.2 to 7.0 % high. R uses the wall clock, so none of it enters R.
9. **What v1.0 can claim from this round** (the build report's section 11, MEASURED unless marked):
   - M1's full model runs on the card as one cft program at binary64, binary128 and binary256, equal to libcft's software executor bit for bit (P2-day, 1,274 replayed lanes, every nest pair), and within I3's tolerance of M1 on the box;
   - real time for an hour at binary64 (14,336 objects, R 1.1327) and for 58.25 minutes at binary256 (10,240, R 1.3734); capacity without an hour at binary128 (24,576, R 1.1753) and at binary256 (12,288, R 1.1624);
   - it cannot claim an hour at binary128, an hour at 12,288 lanes at binary256, S beyond 262,144, any figure on another card or with another user on this one, a run longer than an hour, or certificates (built for, not implemented).

**verifier-P's verdicts:** no defect in the build, the gates or the records. Attacks 1 to 7 are confirmed, each by its own re-run or recomputation:
- **Confirmed:** Z's compile (images, manifests, source hash, depth, scratch, bank slots, instruction counts equal `compiles.tsv`; 46 of 47 rows compiled and none was refused); P0's image check on S at binary128 and F at binary64; O2 on Z at binary256, lanes 5, 23, 41 and 62, with the bank rebuilt (its SHA-256 equals the compile's); P2 on F at binary256 at 57,344 lanes and Z at binary64 at 14,336 lanes, 0 differences, plus its own 4 lanes each; "no marks" read from 60 rows of records, not assumed (223 records, 5,429,248 lane bytes, none with bits 5 to 7 set); the controls (C-N1, C-N2 and C-N6 re-ran 7/0, and C-P1 recomputed gives 384 differences each); R, R_mono and X recomputed for all 60 runs; and the repository's state (`MANIFEST.sha256` 113 OK at the time).
- **The four hard points:**
  - Z at binary256's 10,240 and 12,288 were size runs but not clean capacities. The other user's effect follows from the records (calls step +6.2 % at its onset and -5.0 % at its end), but card and host contention cannot be separated, since the same application raised the desktop's load. The 1.1 size is a lower bound (INFERRED);
  - S at 262,144 lanes is the largest size run, not a capacity, and Q-P4 is unanswered for S;
  - F at binary64's 65,536 is right by the rule (67,584 lanes project 0.987);
  - P5 at binary256 meets N3's rule but ran 58.25 minutes (97 % of an hour).
- **Its notes, each answered:**
  - **A,** narrowing: Z at binary256's rows say "measured beside another user; a lower bound"; the 1.0 runs are not near 1.0 and the edge lies between the run and the next N1 size; an hour at binary256 is 58.25 minutes. Taken into the build report, where the rerun then replaced Thursday's rows as the capacity of record;
  - **B,** the `--util-max 10` gate passed runs while the other user held the card at 9 to 10 % idle use and voided only the two that read 11 and 12 %. Taken in (the build report's section 9);
  - **C,** `tests\p_load.py` and its kept copies carry an allowlist of Windows, WSL, Docker and tooling process names. The lead ruled that they are tooling names, not personal applications, and they stay;
  - **D,** the other user's last sample is 17:46:06, not the 17:46:16 of DEBRIS-P's report and verifier-P's own brief. Taken in.
- **What it did not do:** re-run O4 or O6 against M1, read `box_o6`, replay Z at binary256's P4 runs or any S run, re-run the marks replay (there were no marks), or ask for card or box time. It estimated its own CPU at about 6 CPU-min and did not run the cycle counter.

## Rulings and events

- **2026-12-08:**
  - 17:25:58 to 17:41:30: **Logan's words.** "Draft DEBRIS-P's plan with degree 20 at 4,096". Then, to two questions the lead asked while drafting, "Ask them now (Recommended)" for a setting that holds the chunk and "Ask for 1 GiB too (Recommended)" for the pool. cft-fp256 reports that he approved both at about 17:35 as "Both in a followup", parcel G3G (relayed, not his words to the lead). At 17:41:30: "Plan is approved with defaults given". The lead read it as draft 1 with all ten decisions at their defaults.
  - 17:43 to 17:49: the lead asked the desk whether three CPU-bound compiles from 19:30 suit the holders' bookings. The desk's answer: cft-fp256 yes for that night beside its `shared` B0853 and no for Wednesday from 07:00 (B0858), with three requests (tell them when all end, a stop by PID if one runs at 03:00, each start and end in our record); cft-REBOUND no objection. The lead agreed to all three, and corrected that Z's gravity part was not in the request.
  - 17:52: cft-fp256 asked that DEBRIS-P pause or not start tests during its timed 5060 Ti runs on Wednesday. The lead agreed.
  - 17:58: **ruling,** within the plan: the s = 1 images are the 40-step images with the step loop's REPEAT count changed from 40 to 1 (one byte, the bank unchanged), asserted by a patch script with a control (slip 4). The gravity part's letter in the plan is wrong (slip 5).
  - 18:10 and 18:11: **rulings:** two desktop runs over 5 CPU-min go ahead; the limit of 4 processes counts sleeping parents and Z's launcher; short commands that only read or write a file run outside the count.
  - 19:01: another project asked to share the desktop 19:45 to 20:30 for a gate run of about 25 minutes. The lead had no objection; it ran 19:45:37 to 20:04:21, and the stop's rehearsal fell inside it.
  - 19:30:08 to 19:30:09: **Z's three compiles started,** at below-normal priority, each capped at 21,600 CPU-s. At 19:38 DEBRIS-P read 0.834 CPU-s per wall second, so the cap would fall about 02:20 to 03:30, not 01:30 (slip 6).
  - 19:42 and 19:43: cft-fp256 refined its answer: no stop before 03:30, and any compile still running then is stopped by PID. The lead agreed and ordered DEBRIS-P to stop it by itself at 03:30. The stop was armed and rehearsed on dummies only, with a control that must refuse a dummy whose log start was an hour wrong (19:54:28 to 19:54:42, passed; slip 7). It was never used.
  - 22:01:21 to 22:01:58: **all three compiled.** The "all ended" notice went to the desk at about 22:05.
  - 22:08 and 22:09: cft-fp256 offered DEBRIS-P the desktop before its own block; cft-REBOUND had no objection, asking only that DEBRIS-P keep to 4 below-normal processes. **The lead's choice:** run now, with a GO at 22:09:40. DEBRIS-P's desktop work ran 22:10:05 to 23:12:45, all passing. Logan's word was not needed: it was a scheduling choice inside B0879's terms.
  - 22:15 to 01:46: cft-REBOUND's full make check ran beside it (`shared`, started 22:15:04, ended 01:46:36). cft-fp256's timed block then ran 01:51:26 to 03:05:36 and released the desktop.
  - 23:15: **hand-off 1,** early (planned for about 05:50). **Ruling:** P5's window clock is a defect by the plan's letter ("R in each 10 minutes of wall time", R from the wall clock), so it is fixed before any card run, from the fixes allowance.
- **2026-12-09:**
  - 04:42:09: **Logan's words:** "Go ahead and start now, you could also utilize one of the other free machines for the compiling if available, I believe '[name omitted]' is free today". The lead booked the second machine (B0898), staged and compiled the gravity part there in 40.7 CPU-s, and released it at 04:59:51.
  - 04:46 to 07:53: the box stage, build, box-o1 and box-o4 started. cft-fp256 agreed that O4 may run on at nice 19 into its preflight until 08:30, on three conditions (nice 19 and at most 18 workers; a stop by PID at 08:30; an end line); the lead armed the stop (slip 10), and O4 ended at 07:53:38.
  - 05:09: GO for O3 (b) and O5 (c). **O5 (c) was reported both ways.** The lead suspected a slip in the plan's wording, and withdrew it at 05:17: the plan's "it should be 0 at degree 20" can only mean M1 at degree 20, and that is exactly 0 (see the plan's errors below for DEBRIS-P's reading).
  - 05:40 to 12:48: cft-fp256's timed blocks and quiet parts on the card and desktop were announced through the desk, each at least 10 minutes ahead. The lead held its ledger scripts through the first block and through the 12:11 to 12:48 part, which was booked `sensitive`; single appends were allowed otherwise. O6 started at 09:30:10 inside one of them, with only an ssh launch and minute checks on the desktop, which cft-fp256 agreed. O6 ended at 10:45:15, and its records were copied back at 10:45:32, before the 10:50 quiet part.
  - 09:26 and 13:34: cft-fp256 reported route 1 on its main (`hip:N` opens up to 8,192 scratch slots) and then G3G on its main at `d364fa38`, with ERRFIX. The card's work became case H.
  - 11:49: the TimeSheet's rule 66a7c7b, on Logan's word through the desk ("Yes, tell them", his Q24 and Q25 as the desk quotes them): a run whose result is a time is booked `sensitive` on its resource and on its machine's CPUs. P2-day, P4 and P5 are booked so.
  - 13:38 to 13:51: P0's image check at the pin on the desktop under B0914: 8/0.
  - 13:5x: **Logan's words:** "Any time for it today? Otherwise Thursday works". The lead read it as today's gap on the card, 14:21 to 16:45, for the functional runs, with the timings on Thursday from 16:30. Booked at 14:21.
  - 14:21:45 to 14:31:49: **P0's card half failed,** 31 checks passed and 4 failed: every binary256 call was refused at the warm-up, because kmax depends on the format and the hand-off's K gave one per program. The design's slip, not the card's. DEBRIS-P was resumed.
  - 14:25: the desk relayed that cft-fp256's scheduled day recap, one Python process of about 25 seconds at 23:30, would fall inside Thursday's `sensitive` window. **Ruling:** no skip of that recap is asked. The records name Thursday 23:30:00 to 23:30:30 as a known blip.
  - 14:57:55 to 15:13:20: P0 passed from r3, 53/0, with `--kmax probe` reading libcft's nine values. **Ruling:** `--kmax probe` meets the plan's "the pin's kmax" better than a hand-computed line.
  - 15:13 to 15:17: P3 passed 34/0 in 2 min 21 s, against an ESTIMATE of 30 to 60 min. **The lead's slip 12:** P3's figures are times, and the card plan had called it untimed and booked the desktop `shared`. Wednesday's P3 is kept as a functional record only, and P3 is repeated under Thursday's `sensitive` booking.
  - 15:16:47 to 15:24:33: P2-day passed 22/0; P2-tier failed 1 of 5 on its device-line check, which required "tier fixed" under the generic tier (a defect of the harness's check, not of the card; its records were equal). It was fixed in r4 (15:29), and P0 (54/0), P2-day at S binary256 (4/0) and P2-tier (5/0) passed from r4 by 15:45:44. The first P2-tier failure stays in the record.
  - 15:46: B0915 to B0917, B0921 and B0922 released, an hour early.
  - 19:30: **Logan's words:** "You may allocate more CPU time as needed, and you may begin earlier on Thursday if the window is open". The lead asked the desk about 11:30; cft-REBOUND moved its release make check earlier and answered 14:30. The lead booked B0937 to B0941 from 14:30, with the second WSL distro and Docker's for the desktop's load, as cft-REBOUND advised (not in rule 66a7c7b). cft-fp256 answered that nothing of its runs would be on the desktop from 14:30 to 06:00 except its 23:30 recap, a Python process of about 25 seconds.
- **2026-12-10:**
  - 08:16, 09:58, 11:53 and 13:23: **rulings, on terms,** for other projects' light use of the desktop in our `sensitive` window: another project's runs on the second machine may finish in the window, starts at most one a minute with copies up to about 15 MB; a further project's five-minute ssh poll and the desk's own one-second commands; cft-REBOUND's launcher and watcher (14:07 to 14:12) and its night driving of the RX 7600's timings. Anything needing more than a few seconds of desktop CPU waits until 06:00 or the lead's release line. w1 would show anything sustained.
  - 13:25:49: **Logan's word,** Q32, "Let it run": the desk's night plan runs at about 16:04 and its morning brief at about 05:21, inside P4 Z. At 15:11:41 his Q33 ("Yes, do it here") came with the desk's correction that both collections already run at below-normal priority. Both are marked in w1.
  - 14:05:24: cft-REBOUND's release make check stopped by its own limit, and its desktop bookings were cancelled at 14:06:46. 14:30:06: sampler w1 started. 14:40:15: the chain started. 14:42:41: P4 Z started. 
  - 18:18:28: P4 Z passed (81/0). 20:18:52: P5 passed (17/0). 22:33:51: P4 F passed (74/0). Each was inside its ESTIMATE.
  - 19:21:08 to 19:24:13 and 22:50 to 00:10:04: another project's two slips, below.
- **2026-12-11:**
  - 00:16:29 to 00:20: **P4 S passed** (112/0) at 00:16:29; the chain ended at 00:16:44, the copy-back verified (785 files), the five bookings released, the desk told. DEBRIS-P was resumed for phase 2 at 00:20 under B1242.
  - 00:22: **two corrections from DEBRIS-P to the lead,** below (the card's PCI bus in the logs the lead placed, and the P3 "overwrite").
  - 00:49: **phase 2 reported:** every gate passes, with the finding that another application used the card during Thursday's runs. The lead did not tell the desk, since it is the desktop's own user's application and not a project's, and kept its name out of everything outside the ledger.
  - 00:53 to 01:11: **verifier-P** (B1253): no defect, notes A to D.
  - 06:20 to 06:47: **Logan's word,** "Yes, rerun it", about 06:21, in answer to the lead's question at 01:1x and 06:20. The lead ran P4 Z at binary256 in full: the harness builds N2's sizes from N1's points in the same attempt and has no option to skip N1, so "about 30 minutes of N2" became the whole sweep. It ran under B1364 to B1368 with the desk's and the peers' leave: cft-REBOUND's release make check had ended (at 05:14:36), cft-fp256 moved a waiter out, and the others kept to short commands. It started at 06:40:06, with w2 from about 06:22.
  - 07:42:04: **the rerun passed** (23/0). Z at binary256 carries 12,288 objects at R 1.1624. The bookings were released at 07:42:27, the release line sent to the desk and cft-fp256.
  - 07:44:53 to 07:54: **the fold-in** (DEBRIS-P, with its tasks and 20 CPU-min). It found a phase 2 error of its own: the 1.0 run's size is the harness's projection between N1 sizes, not from X (14,336 lanes project 0.9949 for Z at binary256 and 67,584 project 0.988 for F at binary64). It fixed two sentences.
  - About 07:47 (the entry's heading, 07:47:40; its text's "about 07:5x" was the lead's guess): **Logan's words:** "Path is fine to leave in, no need to set more wakeups, I'll message you on Monday morning. Anything else to wrap up or is that the week wrapped up?" He was asked about the plan's Python path, "as the N and O plans already committed do". **The plan keeps its 4 lines naming the desktop's user folder** (lines 240, 246, 271 and 385, READ by grep), the Python path among them, as the committed N and O plans keep theirs. All four are generic paths of the kind Logan cleared on 2026-11-12 at 19:04, when the repository was made public ("Anything generic or non-specific is fine … my name is acceptable"); merge-check-P, whose brief named only line 271, flagged the other three, and that clearance answers it. **No wake-ups for the week of 12-14:** the start and close wake-ups lapse about 17:48 today, today's close being their last firing.
  - About 09:00: **Logan's words,** "Keep the name, commit and push", in answer to the lead's question whether one other project's name, which DEBRIS-P's build report, the phase 2 report's copy, two load logs and the load script give for its two slips in our window, should stay in the repository or be written "another project". The name stays in those files; this record keeps "another project", as its brief set. The round was committed and pushed on that word.
- **The windows and their arrangement with other projects:**
  - **Z's compiles** went beside cft-fp256's `shared` hold on the desktop by its leave, with its three requests and its 03:30 stop, never needed. Another project's gate run, cft-REBOUND's make check and the desk's relays shared the desktop with them. The compiles' caps are CPU time, so sharing only lengthens wall time.
  - **Wednesday's gap:** cft-fp256's timed 5060 Ti blocks (06:30 to 07:15 and quiet parts to 12:48) held the card and the desktop until about 13:27, when it released its bookings early. Our card work took the card from 14:21 to cft-REBOUND's 16:45.
  - **Thursday:** the card and the desktop from 14:30, with `sensitive` bookings, until 00:17. cft-REBOUND's release make check started on the desktop at 00:19:47, after the chain and w1 ended.
  - **Friday's rerun:** booked `sensitive` 06:25 to 09:00 (B1364 to B1368) when the TimeSheet showed none of the five held that day, then cleared with the desk and the peers by about 06:30. The desktop application that used the card on Thursday was not running (READ, process list at 06:22).
- **Other projects' slips in our windows, and what they changed** (`lead.md`):
  - **Another project's first slip,** 19:21:08 to 19:24:13 on 2026-12-10, a Git Bash wait loop that busy-read and held one desktop core. It fell in P5 binary256's first window. That project's agent stopped it, and its briefs were changed. Effect on the calls: 1.004 (MEASURED), and the first window's R is one 0.025 step under the others.
  - **Its second slip,** 22:50 to 00:10:04: 916 `sleep 2; date` commands from one agent and, as the desk added, 71 more and timed waits from a second, over a window of about 80 minutes. Its replacement brief forbids any `sleep`, loop or repeated `date` on the desktop until 06:00. The lead's first reading of w1 (00:13) saw no step at the slip's edges. The re-check at 00:16 over the corrected window shows about 0.2 processors more on the desktop (INFERRED), which went through the agents' own processes and Defender's scans, not the shells. No effect was seen in S's calls (S at binary64 at 65,536 lanes 1.001; S at binary256's last run 1.017 over its first 57 seconds). The lead's reply asked nothing of that project.
  - **Windows' own Disk Cleanup,** 23:58:46 to 00:05:36, at about 0.50 to 0.62 processors, no effect (1.000 and 0.999). Left alone.
  - **The desk's collection** at 16:04:00 to 16:06:04 ran at below-normal priority, against the desk's first claim of normal (corrected 15:15); ratio 1.003.
  - **The recap task of cft-fp256** at 23:30 was known beforehand and not skipped. `load.005` gives no row for it, only a ten-minute bin beginning 23:30 at others' median 4.00 (READ).
  - **cft-REBOUND's** launcher and watcher and its night driving of the RX 7600's timings fit the terms, with its large copy-backs moved past 06:00; no effect seen (INFERRED).
  - **The RX 7600's machine** throttles its CPU thermally (cft-fp256's MEASURED figures, relayed 12-09): a host-side CPU figure from it is not a rate. The round did not use it.
  - **On Friday morning** the others' touches before the rerun were short commands in the baseline, and two greps near 07:00 that show no effect (1.0004, INFERRED from "near 07:00").
- **Corrections to `lead.md`,** each by a later entry (it is append-only): 2026-12-08 19:51 (a statement about another project's gate run), 19:55 (five message times, slip 8); 2026-12-09 04:49 (the chain's PID), 05:09 (the GO's time 05:09:08, not "05:2x"), 14:42 (DEBRIS-P resumed about 14:34), 17:48 (the close's line on the card's Thursday); 2026-12-10 15:15 (the desk's "normal priority"), 18:24 (the monotonic gaps, twice) and 22:35 (F's gap, 3.7 to 4.7 %); 2026-12-11 00:16 (a reply time), 00:23 (the PCI bus, the P3 "overwrite", the wake-up time). Each is among the slips below where it was the lead's.
- **The merge** (`tools\merge-p\` in the ledger; so far):
  - `merge_p.py` (SHA-256 `4314d367b16531742ca2ecb9118687e7b0fccab53b28550c606875e6d9693364`, RESULT PASS in `merge_p.001.log`): the build report kept as reported and not changed, because DEBRIS-P took verifier-P's notes A, B and D in itself at the lead's request; the three reports copied into `studies\` with their bodies equal to their filings by SHA-256, desktop paths written `<root>` and `<ledger>`, the two application names written as `other-app-7` and `other-app-5`, and a paragraph added before each `---`;
  - the README (kept first as `README.before-p.md`): an opening sentence, the table's date and a DEBRIS-P row, a build bullet for `tests\p_*`, `studies\debris-p\` among the manifests, the GPU build and systems in the licence, per-object data in "What is not here" (7 lines added, 5 removed);
  - the lead's slip before the run: a heredoc edit turned `\b` into a backspace byte in the host pattern, caught by the script's own control and mended with `chr(92)`;
  - **merge-check-P (Haiku),** 08:12 to 08:19 under B1393, checked the hashes, the fold-in's figures, verifier-P's notes, the copies, this record (its draft), the README and the untracked files' privacy. It confirmed:
    - every hash, `MANIFEST.sha256` (117 OK), the 28 bookings and their release times, the agents' durations, the cost table and its known answers, and Logan's quoted words;
    - the rerun's figures, recomputed from the two `p4.json` records.
    - It found, each READ again by the lead and acted on:
      - **privacy:** the card's adapter LUID in `load.005.log` and `load.006.log`, and two desktop application names, given as examples, in the phase 2 report's copy. The lead's own scan after the merge had no pattern for the names beyond the two it mapped, and had not been run over the load logs for the LUID;
      - **the plan's three other user-folder lines** (above): cleared by Logan on 2026-11-12, so no change;
      - **wrong figures:** four in the build report (listed under "What it found"), and in this record's draft, the binary128 ratio, Z's scaling, S's 450,000, the repeats' 0.33 % and the two logs named `gpu_p2day.001`; in the README, S at binary256 "no less than 1.36" (the lowest R at 262,144 lanes is 1.344, N1's) and "its four notes … taken in" (three were; note C was ruled).
    - It could not determine "about 52 min" of Wednesday's runs. The lead summed the card logs' and console's spans: 51 min 42 s (COMPUTED).
  - **`merge_p2.py`** (`merge_p2.001.log`, RESULT PASS), the lead's corrections after it:
    - the phase 2 report's copy regenerated from the filing, with the two names written as the ledger map's other-app-3 and other-app-55 and its paragraph saying so (SHA-256 `f3c506062bce6cdfe14f4a6425e9fe64a5ee7db19dc11d80d69de08808c040b7`). The script checked that merge_p's copy, with only those changes, equals it;
    - the LUID written `<luid>` in the two load logs, and their manifest lines updated: `load.005.log` `d0faf5a7…` to `a1a53c8a…`, `load.006.log` `98e622a8…` (the hash the rerun report gives) to `3da5c777…`; every manifest line checks;
    - a scan of all 134 untracked files and the README for user paths, the PCI bus, LUIDs, the host, the tailnet and all 122 application names in the ledger's map but one ordinary word: nothing but the plan's 4 cleared lines.
  - **`tests\p_load.py` prints the card's adapter LUID** in its header line. Any later load log needs the same redaction; the lead's scan now covers LUIDs.
  - The figure fixes in this record and the README were made by hand. The push is on Logan's word.

## What the plan got wrong

The plan's wrong passages that DEBRIS-P and verifier-P named, and the lead's errors in it that `lead.md` records:
- **No s = 1 image is named** (DEBRIS-P and slip 4): every card call carries s = 1, as DEBRIS-N's did, but the plan's images are 40-step images and `--steps 1` would have been three more multi-hour compiles. The one-byte patch took its place.
- **The gravity part's letter** (slip 5): the plan calls the gravity part (a) and the degree-free parts (b) to (h). In DEBRIS-O's letters, which the logs use, gravity is (b) and the central term is (a).
- **O5 (c), "it should be 0 at degree 20":** DEBRIS-P's report and the build report say this can hold only against M1 at degree 20, not against a degree-180 field, and report both. The lead, reading the plan's line at 05:17, found that the line can only mean M1 at degree 20, which is exactly 0, and withdrew its suspicion of a slip. The two readings are given as `lead.md` and the build report have them.
- **"To the stop rule":** DEBRIS-N's harness also caps N1 at 262,144 lanes, so S was stopped by the cap at R 1.89 and 1.34 and its capacity is not measured.
- **P5's length** is set in steps from P4's R, so a format that runs faster than P4 measured ends early (P5 at binary256: 58.25 minutes).
- **P0's image check placed in phase 1** (slip 2): it needs the card's pin, G3G's merge, which came on 2026-12-09 at 13:34. DEBRIS-P wrote the check and its control in phase 1 and tested them at `9e8ff270`.
- **The card's windows,** decision 8's "Friday 16:30 at the earliest": true when written, from the bookings then, and overtaken by G3G's push and cft-fp256's early releases on 2026-12-09.
- **P3 as "functional, untimed"** (slip 12): P3's figures are times.
- **The ESTIMATEs,** against what ran:
  - Z's compile, 3.6 CPU-hours each, took 2.36 to 2.37; the gravity part, about 3.6 CPU-hours, took 40.7 CPU-s;
  - P3, 30 to 60 min, took 2 min 21 s on Wednesday and 2 min 26 s on Thursday (14:40:15 to 14:42:41);
  - P2-day and P2-tier, 30 to 40 min, took 7 min 46 s (15:16:47 to 15:24:33);
  - O6's runs, 41 to 59 min, took 75 min with its set-up;
  - P4 Z at 300 min took 3 h 35 min 47 s; P4 F at 180 min took 2 h 14 min 58 s; P4 S at 180 min took 1 h 42 min 38 s (all COMPUTED from the console times);
  - P5's projected end of 20:28:17 came at 20:18:51;
  - the plan's card ESTIMATE of 10 to 14 hours in case H held: the card's runs total about 11 h 30 min (COMPUTED from the console times, runs only, no gaps), against 9 h 36 min for Thursday's chain alone.
- **The hand-off's K line,** with one kmax per program, held at binary64 only (the lead used it as written; the card's kmax depends on the format).

verifier-P's "What the brief got wrong" is its notes A to D above; its brief's 17:46:16 was DEBRIS-P's report's figure.

## The lead's slips

Slip 1 is in the plan (the `ldx` counts sent to cft-fp256 at 17:15:19, which counted a comment line in each image; the conclusion held, and a correction went at once). In this round, after it:
- **2:** P0's image check placed in phase 1 (above).
- **3:** the request to the desk named three processes, but the dispatch note let a fourth (Z's gravity part) follow. Caught before 19:30.
- **4 and 5,** above.
- **6:** "the cap at 01:30", one full processor's wall time, ignoring round O's compile (a) at 0.75 CPU-s per wall second. The request had warned that below-normal priority could stretch it.
- **7:** the lead first asked for the stop's control to run the PID check against a live compile's PID. Had the check failed, it would have stopped a compile. Corrected before any dry run: the control runs on a dummy that does not match the log.
- **8:** five of the lead's entries gave DEBRIS-P's message times as "about 20:1x" and "20:2x"; they were about 19:31, 19:38, 19:46 and 19:51. The headings stand.
- **9:** the lead ran a `grep -c` on the user's `.ssh` configuration file to find how to reach the box, which breaks the standing rule never to look there. It printed nothing, and the file's contents were not read into the session.
- **10:** the first arming of O4's stop named the setsid parent's session, not the chain's. It would have found nothing at 08:30. Caught at once by `ps`, stopped by PID, and re-armed.
- **11:** the gravity part's estimate of about 3.6 CPU-hours, cap 6, carried since 2026-12-08, was wrong by a factor of about 320. It shaped the desk request (slip 3) and the morning's plan, at no cost to another project. DEBRIS-P's own figures (4.5 CPU-s at degree 8, 11.7 at degree 12) pointed to minutes, and the lead did not check.
- **12:** P3 called untimed (above).
- **Unnumbered, each corrected by a later entry:**
  - **The PCI bus left in the placed card logs:** the nine card logs the lead placed in the repository at 00:19 on 2026-12-11 carried the card's PCI bus in their device lines. The lead's scan list had no pattern for it, although the lead had flagged on 12-09 that the bus was to be redacted. DEBRIS-P found it by grep and left the files alone. The lead replaced it by `bus <bus>` (26 replacements; none left) and now scans any card log for a 4-hex-digit bus domain. Nothing was committed.
  - **The withdrawn P3 "overwrite":** the lead's 12-10 14:43 entry said P3 had overwritten Wednesday's record in the run folder, and made it item 8 of the command sheet. DEBRIS-P read the run folders: Wednesday's P3 ran in r3, Thursday's in r4, and the harness never reused a folder. "p3.002" is the console's count. The entry, item 8 and the 00:20 entry's same-name claim were the lead's mistake.
  - **The wrong fallback wake-up time:** the 00:20 entry gave the start wake-up as about 06:03; `CronList` reads 06:19.
  - **The booking id first guessed:** record-P's brief first named the booking B1388, before the booking returned B1391. Corrected before dispatch.
  - **The close's Thursday line,** 12-09 17:47, written from memory: G3G's card work did not hold the card to Thursday 16:30; cft-REBOUND's bookings did, to 11:30, and then nothing until ours (corrected 17:48).
  - **The 12-09 05:09 GO** written as "05:2x" (05:09:08), and DEBRIS-P's resumption as "about 14:36" (14:34).
  - **The 12-10 18:24 and 22:35 clock gaps** first stated wider than the RUN lines give (the corrections: binary128 1.3 to 3.3 %, binary64 and binary256 together 0.4 to 0.7 %; F 3.7 to 4.7 %).
  - **The 00:13 entry's** "answered at 00:2x" (the reply was filed at 00:12:44), and the heredoc `\b` in `merge_p.py`.
  - **The Q32 entry's "normal priority,"** from the desk's own claim, superseded by the desk's correction at 15:15.
- **Stale bookings:** none this round, and the lead's close now reads `list --all`, as round O's closes do. B0937 to B0939 ended by their own times.

## Cost

Tokens processed per agent, from the harness's transcripts, by `dispatch\cost.py` (MEASURED at 08:00 on 2026-12-11; the lead's transcript is live):

| agent | model | calls | tokens processed |
|---|---|---|---|
| DEBRIS-P, all its phases | Opus 5.5 | 1,021 | 236,816,037 |
| verifier-P | Sonnet 5.5 | 106 | 20,462,467 |
| merge-check-P | Haiku 5.5 | 49 | 8,029,904 |
| record-P | Sonnet 5.5 | 46 | 10,645,105 |
| the agents' total | | 1,222 | 275,953,513 |
| the lead, from 2026-12-08 17:38 on | Opus 5.5 | 1,028 | 212,366,988 |

- **merge-check-P's and record-P's rows and the lead's** were measured again at 08:23 (the lead's transcript is live; record-P's draft had 988 and 202,003,747 at 08:00).
- **The lead's figure is shared** with everything else the lead did in those days: the wake-ups, the desk's relays, the hardware survey and the box clean-up among them. It is not split. It counts calls since 2026-12-09 at 00:38 UTC (12-08 at 17:38 local).
- **The known-answer check,** the last call's context against the harness's own `subagent_tokens` in each filed report's header: DEBRIS-P exact (142,187, the fold-in's header), verifier-P exact (293,120), merge-check-P exact (264,882) and record-P exact (322,618). DEBRIS-P's five earlier headers (246,798, 250,864, 160,286, 200,154 and 296,390 for hand-offs 1 to 4 and phase 2) belong to earlier last calls and cannot be compared now.
- Nearly all of every agent's tokens are cache reads.

## Where things are

**In this repository** (nothing committed yet; `git status` lists 133 untracked files, this record among them, and the README as modified, READ at about 08:30):
- `studies\DEBRIS-P-plan.md` (draft 1). Like the committed plans of DEBRIS-H to DEBRIS-O, it keeps the 4 lines naming the desktop's user folder that its briefs gave the agents, the Python path among them. They are generic paths, which Logan cleared on 2026-11-12, and on 2026-12-11 he ruled again that the Python path stays;
- `studies\DEBRIS-P-build.md`, as DEBRIS-P left it after the fold-in;
- `studies\debris-p\`, under its `MANIFEST.sha256` (117 files, SHA-256 `ddc170aa232b9b0a0b5ab27fa63a9b7ceb76757e7351e5ff66ce34c89cd8a46d` after the merge's LUID fix; `d9a9f754…` before, as the rerun report gives it):
  - `logs\`, every desktop gate's log (44 files), including `load.005.log` and `load.006.log`, whose pseudonyms are the ledger's map and whose adapter LUID is written `<luid>`;
  - `box\logs\`, the box's four logs and O6's runs file, with the run folder written `<root>` in one;
  - `gpu\logs\`, the card's ten logs (Thursday's, Wednesday's P3, and the rerun's), with the card's PCI bus written `bus <bus>`;
  - `scripts\`, every kept version of a script that wrote a log (38 files);
  - `systems\`, the degree-20 programs' and parts' sources in cft-fp256's language (18 files), with no data value in them;
  - `compiles.tsv` (every compile's record) and `programs.json`;
- `studies\DEBRIS-P-report.md`, `studies\DEBRIS-P-verifier-P-report.md` and `studies\DEBRIS-P-rerun-report.md`;
- `tests\p_z.py`, `p_compile.py`, `p_o.py`, `p_p0.py`, `p_harness.py`, `p_gpu.sh`, `build_p.sh`, `p_analyze.py` and `p_load.py`;
- `README.md` (modified at the merge);
- this record.

**In the ledger:**
- `lead.md`, `DEBRIS-P.md` and `verifier-P.md`;
- `filed\`: the four hand-offs, the phase 2 report, verifier-P's report, the fold-in's report, and the build report as reported;
- `dispatch\`: the plan's draft 1, the prompts, verifier-P's brief, the phase 2 and fold-in messages, the desk requests, replies and notices (the files named for the desk), and record-P's brief;
- `debris-p\`: `lead\` (the command sheet `thursday-commands.md`, `thu_chain.sh` and `fri_rerun.sh`), the stages (`box-stage\r1`, `gpu-stage\r1` to `r4`, and the second machine's stage), `box\` (the box's records, 753 files), the second machine's records, `gpu\` (`console\`, `back.001` to `back.005`, and the samplers `w1` and `w2`), `replay\` (the replays' records, 406 and 42 files), `phase2\` (the named load logs and `load-names.tsv`, kept out of the repository), the manifests before phase 2 and before the rerun, and O4's sample;
- `relayed\`: the desk's and the peers' answers, each by its file SHA-256 in `lead.md`;
- `tools\cft-fp256-9e8ff270.tar` and `cft-fp256-d364fa38.tar`, the two pins, and `tools\merge-p\`, the merge's script and log.

**Kept out of the repository:** every per-object input, state and table; the compiled images and banks (they carry cft-fp256's routines); the box's and the card's run folders; the samplers' raw files; and the named load logs.

## Open, for Logan

- **Pushing this round:** done on Logan's word of about 09:00 on 2026-12-11, after merge-check-P and the local commit.
- **v1.0's size and formats** (`plans\v1.0.md`, decision 5), from this round's numbers: the lead's default proposal is the largest population each format holds at 1.1 times real time. The build report's 1.1 sizes are Z at 14,336 (binary64), 24,576 (binary128) and 12,288 (binary256), with F and S as the table above gives. His word of 2026-11-12 keeps a wide format beside binary64. Decisions 6 (objects beyond the 2,687, each new file on his yes) and 7 (the card and its hours) follow from the size.
- **S's capacity** is not measured: the harness's cap stopped it at 262,144 lanes. Measuring it needs a raise of that cap. `lead.md` has not put this to him; the build report and verifier-P state it.
- **The card's other user:** the desktop application that used the card on Thursday must stay closed for any further card timing; that is Logan's to keep (the lead's entry, 2026-12-11 06:20).
- **Carried from earlier rounds:** DEBRIS-K's W0 decisions and the SATCAT request for seed index 1178 (`lead.md`, 12-08 and 12-09 closes). The desktop's host name in 19 files of rounds D, F and G is not open: Logan answered "Leave it" on 2026-12-08 at 13:07, just before this round's span (`lead.md`).
- **Housekeeping, the lead's:**
  - the round's folders on the box (about 416 MB), the card's WSL distro (3.1 GB) and the second machine's run folder stay until the round merges (`lead.md`, 12-10 and 12-09); their removal needs the same check against the ledger that Q30 had, and Logan's word (INFERRED);
  - r3's full P2-day log (22/0) is only in the ledger's `back.002`, with the card's bus unredacted; a redacted copy could be placed in the study (the build report's section 12).
- **Next week:** no wake-ups were set. Logan opens Monday himself.
