# DEBRIS-N: how many objects the RTX 5060 Ti carries in real time (build report)

**By DEBRIS-N** (cft-debris), phase 1 on 2026-11-30 and phase 2 on 2026-12-03. The plan is `studies\DEBRIS-N-plan.md` (850aa5ea…).

**Checked by verifier-N** (Sonnet), with no wrong answer found. At the merge the lead narrowed or added to eight passages and added two limits, each marked where it stands and listed in section 15.

**Labels:**
- **MEASURED:** read from a run's own record or log, named.
- **COMPUTED:** arithmetic on measured figures.
- **READ:** from another record, named.
- **ESTIMATE:** with its basis and range.
- **INFERRED:** not isolated by a run.

Objects are named only by lane. This report and `studies\debris-n\` hold no state, catalogue number, home path, GPU bus, LUID or process id.

## The answers

**R, the plan's and the driver's** (the correction was made in phase 2, after the data):
- The plan defines R as the timed region's steps × 15 s over the timed region's **wall time** (plan, "The statistic").
- n_run timed that region on CLOCK_MONOTONIC in `cft-gpu`, and that clock ran slow against `cft-gpu`'s wall clock, which kept to Windows' (section 3). Wall time over monotonic time was:
  - 1.059 to 1.072 in n1's binary64 runs;
  - 1.000 to 1.024 in n1's binary256 runs;
  - 1.000 to 1.002 in n2;
  - 1.031 and 1.034 in n3.
- So **the plan's R is the wall-clock figure**, and the driver's R is its monotonic clock's reading. Both are given below.
- Every capacity size is the same on both clocks, and N1 to N3 have no pass condition, so nothing flips. *(Narrowed at the merge: the sizes run are the same on both clocks, but N2's ladder chose them from N1's driver R, which ran 6 to 7 % high at binary64, so binary64's 1.1 capacity is probably about 3 % below the size a ladder on the wall clock would have found; see section 15.)*

**Q-N1, the capacity** (MEASURED sizes, each a size the card was run at; R is the plan's, with the driver's after it):

| format | R ≥ 1.0 | R ≥ 1.1 |
|---|---|---|
| binary64 | **223,232 objects**, R 1.0373 (driver 1.0391). Next size measured above: 245,760 at 0.9393. Unmeasured between: 22,528 lanes (10.1 %) | **202,752 objects**, R 1.1443 in n2 and 1.1371 in n3 (driver 1.1444 and 1.1759). Next size measured above: 212,992 at 1.0896. Gap: 10,240 lanes (5.1 %). The ladder that chose these sizes ran on N1's slow clock *(added at the merge; see section 15)* |
| binary256 | **131,072 objects**, R 1.0002 in n1 and 1.0079 in n2 (driver the same to 4 places). n1's 1.0002 is within its error, so n2's 1.0079 carries the claim *(added at the merge; see section 15)*. No larger size was measured: the plan's skip rule left out 262,144 | **118,784 objects**, R 1.1098 in n2 and 1.1149 in n3 (driver 1.1097 and 1.1490). Next size measured above: 131,072 at 1.0002 and 1.0079. Unmeasured between: 12,288 lanes (10.3 %), though at the measured X the next multiple of 2,048, 120,832, would run at about R 1.09 *(narrowed at the merge; see section 15)* |

**Q-N2, correctness:** bit for bit on every lane compared (MEASURED):
- `compare.001`: 111 checks, 0 failed.
- `gpu_n0.001`: 18 checks, 0 failed.
- `replay.001`: the card marked no lane. Its 26 marks files are all empty, so there were 0 marks to replay, and the replay's self-test passes 4 of 4.

**Q-N3, an hour at the 1.1 size:** 7 pieces at each format (section 6).

| format, N | R over the run (plan / driver) | length (wall / monotonic) | 10-minute windows, plan's R | least (plan / driver) |
|---|---|---|---|---|
| binary256, 118,784 | 1.1149 / 1.1490 | 62.8 / 60.9 min | [1.100, 1.125, 1.125, 1.100, 1.125, 1.100] | 1.100 / 1.125 |
| binary64, 202,752 | 1.1371 / 1.1759 | 61.6 / 59.5 min | [1.125, 1.125, 1.150, 1.150, 1.125, 1.125] | 1.125 / 1.150 |

- The trend (the last whole window over the first) is 1.000 at both formats, on both clocks.
- There was 1 reopen (binary64, 0.18 s). No call reached 1,000 ms, and the guard stopped nothing.

**X, by the plan's R** (COMPUTED from the records): steady.
- **binary64:** 230,540 to 234,128 obj-s/s over 11 runs. Without the shortest run (126 s), it is 230,540 to 232,081, a spread of 0.67 %.
- **binary256:** 131,100 to 133,591 over 8 runs.
- **The driver's X:** binary64 231,208 to 248,015, binary256 131,100 to 136,728.
- **J2** (DEBRIS-J's figures, from the plan): 233k and 134k.
- So the "moving X" of the lead's item 5 comes from the monotonic clock. Section 10 gives the detail.

## 1. What was built (phase 1, 2026-11-30)

| file | SHA-256 | what |
|---|---|---|
| `tests\n_run.c` | 36950f85… | DEBRIS-J's j_run.c plus `--chunk` (a loop over 2,048-lane slices), `--reopen-slow F` and `--reopen-every K`, the calls file, partial segments, a stop at a reopen, and the median guard `--median-ref-ms` (exit 7). The desktop build is 17f28af8… and the card's acd3000f… (MEASURED, `n0a.002`, `gpu_n0.001`) |
| `tests\n_copies.py` | 5dc77bef… | the copies: lane L is object L mod 2,687, copy L div 2,687, on the object's osculating orbit with the mean anomaly moved by c × 2π/98. Also gate N0(d), and the INIT SHA-256 tables |
| `tests\build_n.sh` | 798a9de4… | the gpu and desktop builds, and G0's refusals |
| `tests\n_gpu.sh` | 28b651a7… | the card's commands, n0 to n3 and back |
| `tests\n_harness.py` | ac97247a… now; the card ran da8456c4… | the stage, the desktop gates and controls, the card's modes, and phase 2's compare, replay, analyze, load and gpucopy |

- Every change since da8456c4 lies at or after `COMPARE_CRIT` (MEASURED, by diff against `scripts\n_harness.da8456c41b0b.py`):
  - phase 2's desktop modes: compare, replay, analyze, the new load, and gpucopy's fix;
  - in `main`: load's mode and its `--samplers` argument.
- The functions the card's modes ran are unchanged.
- Every version that wrote a log is kept in `studies\debris-n\scripts\`.
- `tests\n_winsampler.ps1` (43c4ee30…, untracked) is the lead's, not mine.

## 2. The gates and the controls (MEASURED; logs in `studies\debris-n\logs\`, the card's in `gpu\r1\logs\`)

| log | checks / failed | what |
|---|---|---|
| buildgate.001 | 4 / 0 | build_n.sh's refusals |
| copies.001 | 12 / 0 | N0(d), the copies' construction, within its stated tolerances |
| n0a.001, n0a.002 | 40 / 0 each | N0(a), the desktop executor's records (n0a.002 is the reference for the card's lanes 0 to 63) |
| n0bc.001 | 12 / 0 | N0(b) and (c), the desktop half, at **8 steps** (see item 1 in section 10) |
| guard.001 | 4 / 0 | the median guard's stop (exit 7) |
| controls.001 | 3 / **1** | **C-N1 failed as specified:** the plant at lane 2,687 was reported at steps 40 and 80 only, then rounded away. C-N2 and C-N6 passed |
| cn1probe.001, cn1b.001 | 1 / 0, 2 / 0 | C-N1b's probe (the lead's ruling, 2026-11-30 09:56:37) |
| stage.001, stage.002 | 21 / 0 each | the card's run folder and its EXPECTED.sha256 |
| gpu_n0.001 (card) | 18 / 0 | B0 and B1, N0(e) (both INITs equal the desktop's), N0(f) (build, images, device line, caps, nvidia-smi), C-N3 (abort, exit 6), C-N4 (wrong device, exit 5), C-N5 (one-ulp INIT refused), N0(b) and (c) on the card at 40 steps, and an early N-anchor |
| gpu_n1.001, gpu_n2.001, gpu_n3.001 (card) | 40 / 0, 49 / 0, 21 / 0 | every run VALID |
| replay.001 | 4 / 0 | 0 marks; the interpreter's self-test |
| compare.001 | 111 / 0 | the checks below |
| analyze.003, load.002 | figures only | the measurements (no pass condition) |
| gpucopy.003 | 1 / 0 | the repository's copies of the card's aggregate records (section 12) |

**compare.001's checks:**
- **N0 on the card** (2 + 2):
  - `--chunk 1024`, `--chunk 2048` and the `--reopen-every 16` run give one record per format: binary64 ced2db3b…, binary256 5afc67b5….
  - The card's lanes 0 to 63 at step 40 equal the desktop's 64-lane run (the software executor, no split): 0 differences at each format.
- **N-anchor** (2): lanes 0 to 2,686 of the first 8,192-lane run at step 40, against DEBRIS-M's piece 0, have 0 differences at binary64 (G64) and at binary256 (G256).
- **N-nest** (83): every pair of runs at the same format, 55 at binary64 and 28 at binary256, at every common record: 0 differences.
- **N-draw** (19): every run, against the desktop's replay (the software executor, no split, no reopen), has 0 differences.
  - Each run's lanes are 16 drawn by `random.Random(20261202)`, plus lanes 0, 2,047, 2,048 and N−1.
- **C-N1b:** N-draw reports exactly lane 2,689 at all 6 boundaries, steps 40 to 240, and no other lane. This is the first binary256 N1 run with lane 2,689's x one ulp up.
- **C-N2:** with lanes 2,047 and 2,048 swapped, N-draw reports exactly [(40, 2047), (40, 2048)].
- **C-N6:** with one state byte flipped, N-nest reports exactly [(40, 17, 'state')].

**The domain:** these show the card's records equal to the desktop executor's:
- on the lanes compared: 20 drawn lanes of every run, the anchor's 2,687, and the common lanes of every pair;
- at populations of 8,192 to 262,144 lanes;
- at chunks 1,024 and 2,048, across reopens, at both formats.

They do not compare every lane of every run with the desktop.

## 3. The clock (MEASURED unless marked; the correction is post hoc, made in phase 2)

**What was seen:**
- load.001 put each run on Windows' clock by one offset, and its interval ends did not agree. I then compared, run by run, the two clocks that each `smi.tsv` row carries:
  - `ta_ns`, the reading's end on CLOCK_MONOTONIC;
  - `local`, `cft-gpu`'s wall clock, in whole seconds.

**Wall span over monotonic span:**
- **Each command,** from its first call to its last:
  - n1: 5,427.4 s against 5,224.9 s, factor 1.0388. The monotonic clock lost 202.5 s.
  - n2: 3,470.6 against 3,468.3 (1.0007).
  - n3: 7,473.6 against 7,237.5 (1.0326). It lost 236.1 s.
- **Each run** (analyze.003's CLOCK lines):
  - n1 binary64: 1.0590, 1.0716, 1.0672, 1.0682, 1.0693, 1.0692. The wall clock was stepped forward 2 to 3 s at a time, about every 30 s.
  - n1 binary256: 1.0235, 1.0138, 1.0011, 1.0035, 1.0000.
  - n2: 1.0000 to 1.0017.
  - n3: 1.0306 (binary256) and 1.0342 (binary64).
- The lead's own read-only check agrees, at 1.064 to 1.074, 1.000 to 1.024, 1.000 to 1.002, 1.0307 and 1.0342 (READ, the lead's message of 2026-12-03).

**The wall clock is the one that kept real time:**
- Windows' samplers see the VM's processor use rise and fall at each command's ends within 10 s of the wall clock's times (`vmedges`, scratch):
  - n1 rises in the interval ending 08:16:44 and falls between 09:47:15 and 09:47:25, against the wall clock's 08:16:40 to 09:47:16;
  - n3 rises by 17:40:33 and falls between 19:45:23 and 19:45:33, against 17:40:34 to 19:45:21.
- Had the monotonic clock been right, the VM's load would have fallen about 200 s before 09:47:16 by Windows' clock. It fell at 09:47:15 to 09:47:25.
- `clock.tsv` has `cft-gpu`'s clock less than 1.02 s ahead of Windows' at each window's ends (READ from the lead's message, and the same in my reading):
  - w1: 0.99 to 1.02 s at its start, 0.02 to 0.03 s at its end;
  - w2: 0.39 s at its start, 0.19 to 0.21 s at its end.

**The correction** (`wall_fn` in n_harness.py; analyze.002 and .003):
- **The map:** each row's `local` + 0.5 s is set against its `ta_ns`, linear between rows (about 10 s apart) and at the monotonic rate beyond them. This puts each call on the wall clock.
- **The figures:**
  - R on the wall clock = the timed segments × 15 s / the wall-clock span of the timed region. This is the plan's R.
  - X = N × that R.
  - A median call on the wall clock = the driver's median × the run's factor.
- **Its error:** about (the largest step between rows + 1 s) / the span. That is 0.08 % for N3's hours, 0.17 to 0.89 % for most runs, and 1.34 to 2.41 % for the three shortest runs (126 to 255 s).

**INFERRED, not isolated:**
- The factor was large when the desktop's other load was high: n1's binary64 runs had the others' medians at 5.5 to 6.4 processors, and n3 at 6.0 and 7.0.
- But the association is loose. n2's last run had 5.40 and a factor of 1.0000, while n1's 16,384-lane binary256 run had 4.55 and 1.0138.
- The mechanism is not known. It is a matter of the host and WSL.

**Open question** (out of scope, on the lead's word): whether DEBRIS-J's and DEBRIS-M's card timings, which were also taken in `cft-gpu`, carry the same effect. Their records were not opened.

## 4. Every run (MEASURED: the driver's R and largest call; COMPUTED: the rest)

R by the plan / R by the driver; X by the plan's R; the median call on the wall clock. Each format and size had one valid run in its command; none was void and none was repeated.

| run | format | N | segments | R plan / driver | factor | X (obj-s/s) | median call | largest call | reopens |
|---|---|---|---|---|---|---|---|---|---|
| n1 | 64 | 8,192 | 240 | 28.5800 / 30.2662 | 1.0590 | 234,128 | 131.1 ms | 131.2 ms | 0 |
| n1 | 64 | 16,384 | 240 | 14.1075 / 15.1174 | 1.0716 | 231,137 | 132.7 | 131.2 | 0 |
| n1 | 64 | 32,768 | 240 | 7.0763 / 7.5520 | 1.0672 | 231,877 | 132.1 | 135.6 | 0 |
| n1 | 64 | 65,536 | 240 | 3.5363 / 3.7774 | 1.0682 | 231,754 | 132.2 | 133.2 | 0 |
| n1 | 64 | 131,072 | 40 | 1.7696 / 1.8922 | 1.0693 | 231,947 | 132.3 | 130.5 | 0 |
| n1 | 64 | 262,144 | 40 | 0.8834 / 0.9445 | 1.0692 | 231,576 | 132.4 | 136.3 | 0 |
| n1 | 256 | 8,192 | 240 | 16.3075 / 16.6904 | 1.0235 | 133,591 | 224.7 | 240.0 | 0 |
| n1 | 256 | 16,384 | 240 | 8.1515 / 8.2640 | 1.0138 | 133,554 | 227.2 | 243.5 | 0 |
| n1 | 256 | 32,768 | 240 | 4.0753 / 4.0800 | 1.0011 | 133,540 | 227.3 | 242.0 | 0 |
| n1 | 256 | 65,536 | 40 | 2.0142 / 2.0212 | 1.0035 | 132,001 | 228.5 | 254.3 | 0 |
| n1 | 256 | 131,072 | 40 | 1.0002 / 1.0002 | 1.0000 | 131,100 | 228.0 | 271.6 | 0 |
| n2 | 64 | 223,232 | 40 | 1.0373 / 1.0391 | 1.0017 | 231,557 | 132.0 | 141.4 | 0 |
| n2 | 64 | 212,992 | 40 | 1.0896 / 1.0896 | 1.0000 | 232,081 | 131.7 | 141.8 | 0 |
| n2 | 64 | 202,752 | 40 | 1.1443 / 1.1444 | 1.0000 | 232,018 | 131.8 | 137.9 | 0 |
| n2 | 64 | 245,760 | 40 | 0.9393 / 0.9408 | 1.0015 | 230,855 | 132.0 | 141.8 | 0 |
| n2 | 256 | 118,784 | 40 | 1.1098 / 1.1097 | 1.0000 | 131,822 | 227.8 | 244.7 | 0 |
| n2 | 256 | 131,072 | 40 | 1.0079 / 1.0079 | 1.0000 | 132,103 | 227.6 | 260.9 | 0 |
| n3 | 256 | 118,784 | 280 | 1.1149 / 1.1490 | 1.0306 | 132,430 | 228.1 | 324.4 | 0 |
| n3 | 64 | 202,752 | 280 | 1.1371 / 1.1759 | 1.0342 | 230,540 | 132.1 | 265.3 | 1 |

**Notes on the table:**
- The largest call is the driver's reading, uncorrected. "64" and "256" are binary64 and binary256.
- The configuration of every run:
  - the RTX 5060 Ti in WSL `cft-gpu` (`hip:0`, sm_120; the device line is in each run's provenance);
  - s = 1, depth 512, `--chunk 2048`, `--keep-every 40`, `--warmup-lanes 8`, `--abort-ms 1000`, `--reopen-slow 1.6`, `--median-ref-ms` at J0c's medians;
  - M1's model as DEBRIS-J's image, in rate mode.
- **The driver's X over J2's** (rates over rates, analyze.003's FIG lines): 0.976 to 1.063.
- **The plan's X over J2's** (COMPUTED: J2's X from the same lines is 233,400 and 134,390):
  - binary64: 0.988 to 1.003;
  - binary256: 0.976 to 0.994.
- **The guard:** the first 16 calls' median stayed under its limits, 180.3 and 311.6 ms, in every run.

**The calls** (MEASURED, analyze.003's CALLS lines):
- The host took 0.00 ms (median) between calls inside a segment.
- Between segments, its median gap grew with N: 2.35 ms at 8,192 lanes (binary64) to 188 ms at 131,072 (binary256).
- 0.979 to 0.996 of each timed region was spent inside calls.

**The card,** from each run's `smi.tsv` rows at 50 % use or more (MEASURED medians): the same in every run.
- SM clock 2,865 MHz; memory clock 13,806 MHz.
- 43 to 45 °C; 46.2 to 47.4 W.
- Use 98 to 99 %; 1,233 MiB used.

**The residual slope:**
- binary256's plan X falls 1.8 % from 32,768 to 131,072 lanes, from 133,540 to 131,100 (COMPUTED). Those runs' factors are good to under 0.7 %.
- Over the same sizes (MEASURED):
  - the share of the timed region inside calls falls from 0.989 to 0.979, since the host's median time between segments grows from 36 to 188 ms;
  - the calls' 90th percentile rises from 228.6 to 235.4 ms.
- Together these are about the size of the fall (INFERRED).
- At 131,072 lanes, n1 and n2 gave 131,100 and 132,103, 0.8 % apart.
- binary64's plan X does not fall with N: 231,877 at 32,768 lanes and 231,576 at 262,144.

## 5. The capacities and their gaps

- **The rule:** a capacity is the largest size measured at R ≥ 1.0 or ≥ 1.1 in a valid run, from the runs actually made (MEASURED sizes; the table under "The answers").
- **Both clocks give the same sizes:** the n2 runs that bound them had factors of 1.0000 to 1.0017.
- **N3 ran at the 1.1 sizes,** and the 1.1 capacity lies above them, unmeasured:
  - binary64: up to 10,240 lanes (5.1 %), below 212,992 (R 1.0896);
  - binary256: up to 12,288 lanes (10.3 %), below 131,072 (R 1.0002 and 1.0079). That is the unmeasured span; by the ESTIMATE below, the 1.1 limit lies within about 1,000 lanes above 118,784 *(narrowed at the merge; see section 15)*.
- **Why binary256's unmeasured span passes the plan's "about 8 %"** *(narrowed at the merge: the span, not the distance to the 1.1 limit, which the ESTIMATE below puts near 1 %; see section 15)*:
  - binary256's first ladder size, 118,784, measured 1.1098 ≥ 1.1, so the ladder stopped there;
  - the next size measured above is the 1.0 run's, not a 96 % step.
- **ESTIMATE, not a capacity:**
  - The basis: X constant across sizes, as measured within 0.67 % at binary64 and 1.9 % at binary256.
  - At that X, R = 1.1 falls near 210,900 objects at binary64, which is below 212,992 as measured, and near 119,800 at binary256.
  - The range is ±1 %.

## 6. N3, the hour (MEASURED windows; the per-window factors COMPUTED)

**The pieces:** each format flew P = ceil(6R) = 7 pieces of 10 minutes of flight, at n2's R.

**The hour by each clock:**
- On the wall clock, the hours took 62.8 minutes (binary256) and 61.6 (binary64).
- By the driver's clock, binary64's took 59.5 minutes: under the plan's 60. That is only because the clock ran 3.4 % slow.

**How each window's factor is taken** (analyze.003):
- **The plan's windows (wall clock):**
  - Each is 600 s of `cft-gpu`'s wall clock from the timed region's start.
  - Each segment's end (its last call's end) is put on that clock by the two `smi.tsv` rows around it, and counts in the window that holds it.
  - So no factor is applied to a window. Each window's factor is read back from the same rows, as its 600 s over the monotonic time between its edges.
- **The driver's windows:** each is 600 s of CLOCK_MONOTONIC, and its factor is the wall clock's span over those 600 s.
- **The resolution:** a window's R is its segments × 15 / 600, so it moves in steps of 0.025.

| run | the plan's windows: segments | their factors | the driver's windows: segments | their factors |
|---|---|---|---|---|
| binary256, 118,784 | 44, 45, 45, 44, 45, 44 (+13 in a part window of 167.2 s) | 1.0274, 1.0256, 1.0326, 1.0327, 1.0331, 1.0324 | 45, 46, 46, 46, 47, 45 (+5 in 55.2 s) | 1.0266 to 1.0354 |
| binary64, 202,752 | 45, 45, 46, 46, 45, 45 (+8 in 93.8 s) | 1.0309, 1.0332, 1.0341, 1.0326, 1.0368, 1.0376 | 47, 46, 48, 47, 47 (+45 in 571.7 s) | 1.0317 to 1.0368 |

- binary256's three windows at 1.100 hold 44 segments each. At this resolution they cannot tell 1.09 from 1.11.
- The factor stayed between 1.026 and 1.038 through both hours. It was a little higher in the second hour, binary64's.

**The slow calls** (call times MEASURED; the associations INFERRED):
- binary256's two largest calls, 324.4 ms and 309.0 ms, came at 18:37:25 and 18:39:47 on the wall clock.
  - These fall inside the desktop's Blender bursts that the lead reported at 18:37:03 and 18:39:43, each lasting 20 to 50 s with all 12 processors busy (READ, lead.md 2026-12-02 19:49).
- binary64's largest call, 265.3 ms at 19:26:16, set off the run's one reopen (trigger "slow", 19:26:17). It was not a Blender burst. In Windows' sample ending 19:26:23 (local):
  - the others took 10.45 processors of 12;
  - the VM got 0.69, against its usual 1.0 (MEASURED, w2's samples.tsv).
- No window shows these at the 10-minute resolution.

## 7. The load beside each run (MEASURED, load.002; processors of 12 by cycles; median / largest over each run's timed region)

**How the load is counted:**
- "Others" is busy minus the VM (vmmem* and vmwp) minus the sampler; "user + kernel" is the same set by process times.
- "The card's others" is the other processes' engine use on the 5060 Ti, in %: System's Copy engine, plus any other Windows process.
- Each timed region was put on Windows' clock by `cft-gpu`'s wall clock, whose lead over Windows' was 0.08 to 0.85 s.

| interval | others | user + kernel | the VM | busy | the card's others (%) |
|---|---|---|---|---|---|
| baseline w1, 08:00 to 08:10 | 6.58 / 9.48 | 1.76 / 3.47 | 0.03 / 0.06 | 6.62 / 9.52 | 0.000 / 0.026 |
| n1 64, 8,192 | 5.54 / 6.27 | 1.47 / 1.72 | 1.02 / 1.02 | 6.57 / 7.30 | 0.000 / 0.000 |
| n1 64, 16,384 | 5.51 / 7.13 | 1.34 / 1.81 | 1.02 / 1.03 | 6.54 / 8.15 | 0.000 / 0.324 |
| n1 64, 32,768 | 6.39 / 8.18 | 1.69 / 3.31 | 1.01 / 1.03 | 7.41 / 9.13 | 0.000 / 0.014 |
| n1 64, 65,536 | 6.34 / 8.78 | 1.98 / 3.37 | 1.01 / 1.06 | 7.36 / 9.74 | 0.000 / 0.015 |
| n1 64, 131,072 | 6.04 / 7.21 | 1.97 / 3.16 | 1.02 / 1.07 | 7.07 / 8.24 | 0.000 / 0.013 |
| n1 64, 262,144 | 6.07 / 8.71 | 1.90 / 4.08 | 1.02 / 1.03 | 7.09 / 9.71 | 0.000 / 0.015 |
| n1 256, 8,192 | 6.41 / 7.65 | 1.59 / 3.17 | 1.01 / 1.03 | 7.43 / 8.64 | 0.000 / 0.000 |
| n1 256, 16,384 | 4.55 / 7.92 | 1.31 / 1.96 | 1.02 / 1.02 | 5.58 / 8.92 | 0.000 / 0.013 |
| n1 256, 32,768 | 4.36 / 8.32 | 1.36 / 4.33 | 1.02 / 1.06 | 5.39 / 9.19 | 0.000 / 0.013 |
| n1 256, 65,536 | 4.81 / 6.28 | 1.35 / 2.02 | 1.02 / 1.03 | 5.84 / 7.30 | 0.000 / 0.015 |
| n1 256, 131,072 | 4.96 / 8.79 | 1.43 / 3.34 | 1.02 / 1.04 | 5.97 / 9.75 | 0.000 / 0.014 |
| n2 64, 223,232 | 5.21 / 7.31 | 1.42 / 2.38 | 1.02 / 1.13 | 6.28 / 8.30 | 0.000 / 0.120 |
| n2 64, 212,992 | 4.66 / 6.10 | 1.29 / 1.81 | 1.02 / 1.03 | 5.68 / 7.12 | 0.000 / 0.014 |
| n2 64, 202,752 | 4.80 / 6.50 | 1.26 / 1.74 | 1.02 / 1.03 | 5.83 / 7.51 | 0.000 / 0.014 |
| n2 64, 245,760 | 4.56 / 6.06 | 1.26 / 1.82 | 1.02 / 1.07 | 5.58 / 7.08 | 0.000 / 0.015 |
| n2 256, 118,784 | 4.44 / 8.75 | 1.24 / 4.07 | 1.02 / 1.03 | 5.46 / 9.68 | 0.000 / 0.014 |
| n2 256, 131,072 | 5.40 / 7.29 | 1.47 / 2.41 | 1.02 / 1.04 | 6.42 / 8.31 | 0.000 / 0.023 |
| baseline w2, 17:30 to 17:40 | 4.65 / 8.40 | 1.64 / 2.63 | 0.03 / 0.04 | 4.68 / 8.44 | 0.000 / 0.026 |
| n3 256, 118,784 | 6.03 / 11.61 | 1.89 / 11.66 | 1.01 / 1.09 | 7.03 / 12.00 | 0.000 / 1.062 |
| n3 64, 202,752 | 6.96 / 11.56 | 2.10 / 11.62 | 1.01 / 1.08 | 7.98 / 12.00 | 0.000 / 0.071 |

**The card** was quiet beside every run:
- The others' median was 0.
- The largest was System's Copy engine, at 1.062 %.
- Any other Windows process took at most 0.005 %.
- Memory beyond the run's own was 0 MiB in every 10-s sample of every run (rule (b), recomputed here; the harness found the same).

**The desktop** was not idle:
- The others' median was 4.4 to 7.0 processors of 12, with bursts to all 12 in n3.
- The heaviest others were svchost (about 1 processor in every run), python and WmiPrvSE, and in n3 a runaway `find`.

**Where the lead's figures differ** (READ, lead.md 2026-12-02 10:50 and 19:49):

| figure | the lead's | mine |
|---|---|---|
| day baseline, busy | 6.62 / 9.52 | the same |
| others' medians, n1 and n2 | 4.36 to 6.43 (at most 8.79) | 4.36 to 6.41 (at most 8.79) |
| n1 binary64 | 5.49 to 6.38 | 5.51 to 6.39 |
| n2 binary64 | 4.56 to 5.23 | 4.56 to 5.21 |
| the VM in n2's first run | at most 2.04 | at most 1.13 |
| n3, the VM's largest | 1.75 | 1.09 |
| evening baseline, others' median | 4.71 | 4.65 |
| n3, the others | the same | the same |
| the card | the same | the same |

- **Why they differ:**
  - The lead's intervals are each run's lock or process interval; mine are its timed region. So the lead's include each run's start, where the VM's use was higher (INFERRED).
  - The evening baseline's 0.06 comes from which rows each count at the interval's edges (INFERRED).

## 8. The marks

There were 0 marks. Each run's marks figure is 0 (MEASURED: every console, READ from the lead; and the marks files, 26, all empty). There was nothing to replay before a lane was used.

## 9. The stage and the card's commands

- The lead ran each command once, by `debris-n\lead\wednesday-commands.md` (READ, lead.md):
  - n0 08:10:26 to 08:16:06;
  - n1 08:16:40 to 09:47:16;
  - n2 09:47:45 to 10:45:47;
  - n3 17:40:34 to 19:45:21;
  - back 19:45:46 to 19:46:00, 211 files verified.
- The hand-off's `W` line failed as written, and the lead ran it another way (item 3 in section 10).

## 10. The lead's items 1 to 6

1. **N0(b) and (c)'s desktop half stayed at 8 steps** (`n0bc.001`, 12 / 0; the lead's decision, lead.md 2026-11-30 11:27). This is narrower than the plan, and a limit: a split or reopen fault that shows only after step 8, at the chunks the card does not run (1,000 and 7), is not caught on the desktop.
   - On the card, N0(b) and (c) ran all 40 steps at chunks 1,024 and 2,048, and with 9 reopens, and gave one record per format (MEASURED).
2. **C-N1b passes:** exactly lane 2,689, at each of the 6 boundaries, and no other lane (`compare.001`). C-N1 stays failed as specified (`controls.001`).
3. **The hand-off's `W` line fails as written in Git Bash.** `MSYS_NO_PATHCONV=1` inside the variable is taken as a command name. The fault is mine; the lead exported it once instead.
4. **The console is block-buffered,** so it showed no PROJECTED END during n3. The hand-off expected it there; that was my error.
   - INFERRED with the lead: `python3 -I -B`'s output goes to a file, so it is block-buffered.
   - No fix was made, since no card run remains in this round. `python3 -u`, or a flush after each line, would serve a later round.
5. **The moving X is the monotonic clock's** (section 3). What the records show and what they cannot:
   - **They show it:** on the plan's R, binary64's X has a median of 231,816 in n1, 231,788 in n2 and 230,540 in n3. That is −0.01 % from n1 to n2, against the driver's −6.32 %.
   - At 118,784 lanes, binary256 ran 0.46 % faster in n3 than in n2, not the driver's 3.54 %.
   - At 202,752, binary64 ran 0.64 % slower in n3, not 2.76 % faster.
   - The card's clocks, temperature, power and use were the same in every run.
   - **They cannot show** why `cft-gpu`'s monotonic clock ran slow, or whether it ran evenly within a sample's 10 s.
   - The wall clock is read in whole seconds and was stepped, so the correction is only as good as section 3's error.
   - The samplers cannot give the runs' own card use as a rate.
6. **The capacity follows the plan's definitions,** from the runs made. N3 ran at the 1.1 sizes; the unmeasured spans above them are 10,240 lanes (5.1 %) at binary64 and 12,288 (10.3 %) at binary256 (section 5) *(narrowed at the merge; see section 15)*.

## 11. Limits

- **R by the plan is a phase-2 correction,** made after the data. It rests on `cft-gpu`'s wall clock: whole seconds, stepped forward, and checked against Windows' clock to within 1 s at the windows' ends and within 10 s at each command's ends.
- **The driver's own R is not the plan's** wherever its factor exceeds 1.
- **The binary256 1.0 capacity has no size measured above it.**
- **The 1.1 ladder ran on N1's slow clock** *(added at the merge; see section 15)*: binary64's 1.1 capacity, 202,752, is probably about 3 % below the size a ladder on the wall clock would have found (INFERRED).
- **The chunk halving the plan expects was not seen** *(added at the merge; see section 15)*: at binary256, 7 or 8 calls in each large run passed 250 ms and none was followed by a slow call (verifier-N's reading of the calls files), so the reopen guard ran only once, at binary64, after a slow call under the desktop's load.
- **The 1.1 capacities lie above N3's sizes, unmeasured** (section 5).
- **N0(b) and (c)'s desktop half ran 8 steps** (item 1).
- **N3's windows resolve R to 0.025.**
- **R is the stepping loop's own, free-running rate.** The plan's words: "the loop steps N objects at R", not "a service carries N".
- **The desktop carried 4 to 7 processors of others' load, with bursts to 12 in n3.** The card itself was quiet.
- **The bit-for-bit claims cover the lanes compared** (section 2), not every lane of every run.

## 12. What went wrong, and where I departed (mine unless marked)

- **The plan's R and its driver did not match.** The plan defines R by wall time, but the driver it specifies (j_run's, as in J2) times on CLOCK_MONOTONIC in `cft-gpu`, taken to be wall time. Nothing in the plan checked that clock against an outside one. I built it so, and did not check it either until phase 2.
- **The plan's note that the ladder leaves N3 "up to about 8 %" under the 1.1 capacity:** at binary256 the unmeasured gap is 10.3 % (section 5). *(Narrowed at the merge: that is the unmeasured span. By section 5's ESTIMATE, N3's size is about 1 % under the 1.1 limit, inside the plan's "about 8 %", so the note is not shown wrong; see section 15.)*
- **The hand-off:** the `W` line (item 3) and PROJECTED END on the console (item 4).
- **The lead's 2026-12-03 note** named the driver's figures as the plan's, and the lead corrected it. I found nothing wrong in the phase 2 message's figures that I could check.
- **A departure (phase 1):** the plan asks for nvidia-smi every 60 s in N3, and the harness samples every 10 s for every run, for rule (b).
- **gpucopy.001 and gpucopy.002 copied the card's records into `studies\debris-n\gpu\r1\` with the card's run-folder path left in the four json files.**
  - The code looked for that path in `logs/` alone, and its final check tested only for what it had found.
  - .002 repeated .001 because my patch step failed and I had joined the re-run with ";", not "&&".
  - Each copy was removed by the folder's literal path.
  - gpucopy.003 (n_harness.py 096c9335…) finds the path in every file and also fails on any `/root/` or `/home/` path, on a PCI address with or without the word "bus", and on the json-escaped home path.
  - Its 55 files pass, and a separate scan finds no home path, PCI address, LUID or process id.
  - The logs of .001 and .002 stand as written (logs are never overwritten). They are not the record.
- **load.001 and analyze.001 are superseded:**
  - load.001 mapped each run to Windows' clock by one offset, and that mismatch exposed the clock;
  - analyze.002 adds the CLOCK section;
  - analyze.003, written at the lead's request, adds each window's factor and names the driver's windows by its clock. No figure of .002 changed (MEASURED, by diff).
- **The 4-process rule:** several of my text pipelines (grep, cut, sort, uniq and head together) ran up to 8 processes at once, each for well under a second. That is past the rule's letter.
- **I read the section headings of DEBRIS-J's build report** for this report's layout. I opened no DEBRIS-J or DEBRIS-M record or timing.

## 13. Not done

- No run on the card or the desktop was repeated, and none was needed.
- I made no fix to the block-buffered console (item 4).
- I found no mechanism for the clock, and did not check DEBRIS-J's or DEBRIS-M's timings (out of scope; the open question in section 3).
- The calls files are not in the repository: n3's binary64 calls file is 2.2 MB, past the 2-MB line. They stay in the ledger's `debris-n\gpu\r1\`, and analyze.003 carries their aggregates.
- Nothing is committed: the lead commits after verification.

## 14. Files

- `studies\DEBRIS-N-build.md`: this report.
- `studies\debris-n\logs\`: every numbered log of both phases.
- `studies\debris-n\scripts\`: every script version that wrote a log.
- `studies\debris-n\gpu\r1\`: 55 files from gpucopy.003.
  - Each card log, and each command's json results, provenance and nvidia-smi samples.
  - The run folder is written as `<root>`, the bus as "bus <redacted>", and the lock as `<lock>`.
- `studies\debris-n\MANIFEST.sha256`: every file under `studies\debris-n\`.
- The ledger (`DEBRIS-N.md`, `debris-n\`) keeps the full card records and my phase 2 entries.
- **Phase 2's cost:** about 2.6 CPU-minutes (ESTIMATE: compare's 142.8 s and replay's 1.3 s, measured, and a few seconds for each analyze, load and gpucopy run and each scan). It ran from 06:39 to about 07:20 on 2026-12-03, inside its 2 hours and 15 CPU-minutes.

## 15. Corrected and added at the merge (the lead, 2026-12-03)

verifier-N (Sonnet) checked this round and found no wrong answer. Its report is `studies\DEBRIS-N-verifier-N-report.md`. The lead checked each of its notes at its source before using it. The text above is DEBRIS-N's as reported, kept in the ledger as `filed\DEBRIS-N-build.as-reported.md`, except at the passages marked "at the merge", which are these:

1. **The ladder ran on N1's slow clock** (verifier-N's note; "The answers", the binary64 1.1 cell and section 11):
   - N2's 1.1 ladder chose its sizes from N1's driver R, which ran 5.9 to 7.2 % high at binary64 (section 3).
   - Projected from N1's wall-clock R instead, binary64's first ladder size would have been 208,896 (COMPUTED by verifier-N). The lead's own projection takes 1/R as linear in N between n1's 131,072- and 262,144-lane runs on the wall clock. With the lead's factors from each run's first and last smi rows (1.0710 and 1.0698, `lead.md` 2026-12-03 06:54) it gives 210,430 lanes, and with section 4's (1.0693 and 1.0692) 210,601: the same multiple of 2,048 either way (COMPUTED). By the driver's R alone it gives 225,149 lanes, so 223,232, the size N2 ran first.
   - At the measured X of about 232,000, 208,896 lanes would run at about R 1.11 (INFERRED).
   - So binary64's 1.1 capacity, 202,752, is probably about 3 % below the size a ladder on the wall clock would have found. The sizes run and the decisions as made stand, and a capacity is still a size run.
2. **binary256's "gap"** (verifier-N's note; the binary256 1.1 cell, sections 5, 10 and 12):
   - The 12,288 lanes (10.3 %) are the unmeasured span between 118,784 and 131,072, not the distance to the 1.1 limit.
   - Section 5's ESTIMATE puts R = 1.1 near 119,800 lanes at binary256. At X of about 132,000, the next multiple of 2,048 above 118,784, 120,832, would run at about R 1.09 (COMPUTED from the measured X; not a run).
   - So 118,784 is probably the largest multiple of 2,048 at R ≥ 1.1, and the plan's "about 8 %" is not shown wrong.
3. **binary256's 1.0 capacity** (verifier-N's note; the binary256 1.0 cell): n1's 1.0002 at 131,072 lanes is within its error of about 0.17 % (section 3), so n2's 1.0079 carries the claim.
4. **The chunk halving** (verifier-N's note; section 11): at binary256, 7 or 8 calls in each large run passed 250 ms and none was followed by a slow call. So the halving the plan expects was not seen, and the reopen guard ran only once, at binary64.

**Notes of verifier-N's not upheld** (checked by the lead):
- "The sampler's `card_vm` column is 0 in every row": MEASURED by the lead, w1 has 33 rows and w2 25 with `card_vm` above 0, each where vmwp tops the card. The column reads as its header says.
- "The brief counts the n_run hashes 17f28af8… and acd3000f… as sources": the lead found no such passage. Section 1 of this report names them as the desktop's and the card's builds.

**Another change at the merge:** `tests\n_winsampler.ps1`, the lead's, gains one line in its opening comment naming cft-debris and the MIT licence (verifier-N's note). It is otherwise as run. The version the samplers ran, `43c4ee30…`, is kept in the ledger's `debris-n\lead\`.
