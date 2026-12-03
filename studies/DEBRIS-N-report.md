# DEBRIS-N: phase 2 report

The agent's final message, which is its report, filed verbatim by cft-debris's lead at 2026-12-03 07:13:59 -0700 with `cft-debris-ledger\dispatch\file_report.py`. Model claude-opus-5-5; final message timestamped 2026-12-03T14:13:20.369Z (UTC). Harness usage: <subagent_tokens>241621</subagent_tokens><tool_uses>109</tool_uses><duration_ms>2085385</duration_ms>. The text below is identical in the agent's own transcript and in the completion notice the lead received (after unescaping the notice's HTML entities); a one-character change was shown to break that comparison. Body SHA-256 `807b153edefb40cba9cf5847e905284ba64579e61b79cdb2abb050b0f71d94e8`.

At the merge the lead wrote this report's full desktop paths as `<root>` (this repository), `<ledger>` (the ledger beside it) and `<scratch>` (the agents' scratch folders). The text as filed is in the ledger's `filed\DEBRIS-N-report.md`. Nothing else is changed.

---

I've finished phase 2, and DEBRIS-N is READY. Every gate passes. C-N1 failed as specified and C-N1b passes. N0(b) and (c)'s desktop half at 8 steps stands as a limit. Nothing is committed and nothing of mine is running.

**The main finding: the driver's clock ran slow.**
- n_run timed its runs on `cft-gpu`'s CLOCK_MONOTONIC, and that clock ran slow against `cft-gpu`'s wall clock. Wall time over monotonic time, per run (MEASURED):

| commands | wall over monotonic |
|---|---|
| n1, binary64 runs | 1.059 to 1.072 |
| n1, binary256 runs | 1.000 to 1.024 |
| n2 | 1.000 to 1.002 |
| n3 | 1.031 and 1.034 |

- The wall clock kept to Windows' clock (MEASURED):
  - the samplers saw the VM's load start and stop within 10 s of each command's ends by the wall clock;
  - `clock.tsv` has the wall clock less than 1.02 s ahead of Windows'.
- The plan defines R by wall time (line 159). So the wall-clock figure is the plan's R; the driver's figure is just its own clock's reading.
- I made the correction in phase 2, after the data (`analyze.002` and `.003`):
  - each call is placed on the wall clock using the nvidia-smi rows (about 10 s apart, whole seconds), interpolated between rows;
  - the error is about (the largest clock step + 1 s) / span: 0.08 % for N3's hours, up to 2.41 % for the shortest run (COMPUTED).
- No capacity size changes between the two clocks, and N1 to N3 have no pass condition, so nothing flips.
- INFERRED: the clock ran slower when the desktop's other load was high, but the link is loose. One n2 run had others at 5.40 processors and no drift. The mechanism is unknown.
- **Open question:** whether DEBRIS-J's and DEBRIS-M's card timings have the same problem. I did not open their records.

**Capacity, Q-N1** (sizes MEASURED; R is the plan's, then the driver's; gaps COMPUTED):

| format | R ≥ 1.0 | R ≥ 1.1 |
|---|---|---|
| binary64 | 223,232 objects (R 1.0373 / 1.0391). Next size up, 245,760, measured 0.9393: an unmeasured gap of 22,528 lanes (10.1 %) | 202,752 (n2 1.1443 / 1.1444; n3 1.1371 / 1.1759). Next size up, 212,992, measured 1.0896: gap 10,240 (5.1 %) |
| binary256 | 131,072 (n1 1.0002, n2 1.0079, the same on both clocks). Nothing larger was run: the plan's skip rule left out 262,144 | 118,784 (n2 1.1098 / 1.1097; n3 1.1149 / 1.1490). Next size up, 131,072: gap 12,288 (10.3 %) |

- binary256's 10.3 % gap is wider than the plan's "about 8 %". Its first ladder size already passed, so the next size measured above it was the 1.0 run's.
- X by the plan's R (COMPUTED):
  - binary64: 230,540 to 234,128 objects stepped per second, 0.988 to 1.003 of J2's;
  - binary256: 131,100 to 133,591, 0.976 to 0.994 of J2's.
- The driver's X: binary64 231,208 to 248,015, binary256 131,100 to 136,728.

**Correctness, Q-N2** (MEASURED; `compare.001`, 111 checks, 0 failed):
- **Marks:** none were recorded. All 26 marks files are empty, and the replay's self-test passes 4 of 4.
- **N0's card half:** chunks 1,024 and 2,048 and the reopen run give one record per format. The card's lanes 0 to 63 at step 40 match the desktop's.
- **N-anchor:** 0 differences at both formats against DEBRIS-M's piece 0.
- **N-nest:** all 83 same-format pairs of runs, 0 differences.
- **N-draw:** all 19 runs, 0 differences.
- **Controls:** C-N1b reports exactly lane 2,689 at all 6 boundaries; C-N2 and C-N6 report exactly their planted lanes.
- **Scope:** this covers the lanes compared, not every lane of every run.

**N3, the hour** (7 pieces at each format; MEASURED windows):

| format, N | R (plan / driver) | length (wall / monotonic) | 10-minute windows, plan's R | least window (plan / driver) |
|---|---|---|---|---|
| binary256, 118,784 | 1.1149 / 1.1490 | 62.8 / 60.9 min | [1.100, 1.125, 1.125, 1.100, 1.125, 1.100] | 1.100 / 1.125 |
| binary64, 202,752 | 1.1371 / 1.1759 | 61.6 / 59.5 min | [1.125, 1.125, 1.150, 1.150, 1.125, 1.125] | 1.125 / 1.150 |

- By the driver's clock, binary64's hour was 59.5 minutes, under the plan's 60. On the wall clock it was 61.6.
- The trend (last whole window over first) is 1.000 at both formats.
- **How each window's factor is taken:**
  - no factor is applied to a window: windows are cut every 600 s of the wall clock, and each segment's end is placed by the nvidia-smi rows around it;
  - each window's factor is then read back as 600 s over the monotonic time between its edges: 1.0256 to 1.0331 at binary256, 1.0309 to 1.0376 at binary64 (COMPUTED);
  - a window's R moves in steps of 0.025, so the 1.100 windows are 44 segments each and cannot tell 1.09 from 1.11.
- **The slow calls** (times MEASURED, causes INFERRED):
  - binary256's two slowest calls (324.4 and 309.0 ms) fell inside the Blender bursts you reported;
  - binary64's slowest call (265.3 ms at 19:26:16) set off the run's one reopen (0.18 s). It was not a Blender burst: other processes had 10.45 processors and the VM 0.69.

**Load** (`load.002`, MEASURED; processors of 12, counted by cycles; median / largest over each timed region):

| interval | other processes |
|---|---|
| baseline w1 | 6.58 / 9.48 |
| baseline w2 | 4.65 / 8.40 |
| n1, binary64 runs | medians 5.51 to 6.39, largest 8.78 |
| n1, binary256 runs | medians 4.36 to 6.41, largest 8.79 |
| n2 | medians 4.44 to 5.40, largest 8.75 |
| n3 | 6.03 / 11.61 and 6.96 / 11.56; the whole desktop busy up to 12.00 |

- The VM's median was 1.01 to 1.02 processors in every run.
- The card was quiet:
  - other processes' median use was 0 in every run;
  - the largest was 1.062 % (System's Copy engine), and other Windows processes took at most 0.005 %;
  - memory beyond the run's own was 0 MiB.
- Your figures agree with mine to within 0.06 in the medians. The VM's largest differs (2.04 against 1.13, and 1.75 against 1.09). Your intervals include each run's start; mine are the timed regions only (INFERRED).

**Your items 1 to 6:**
1. The 8-step desktop half is stated as a limit.
2. C-N1b passes, and C-N1 stays failed as specified.
3. The `W` line failing was my fault.
4. Expecting PROJECTED END on the console was my error. I made no fix; `python3 -u` would serve a later round.
5. The moving X is the clock's (COMPUTED):
   - binary64's X median on the plan's R is 231,816 in n1, 231,788 in n2 and 230,540 in n3: −0.01 % from n1 to n2, against the driver's −6.32 %;
   - binary256 at 118,784 lanes was 0.46 % faster in n3 than n2, not 3.54 %;
   - the records cannot show the mechanism.
6. The gaps are in the capacity table above.

**My errors this phase:**
- **gpucopy.001 and .002** left the card's run-folder path (under `cft-gpu`'s `/root`) in four json copies under `studies\debris-n\gpu\r1\`, from 06:52:57 to 06:58:25.
  - `.002` happened because a failed patch was joined to the re-run with ";" instead of "&&".
  - Both copies were removed by their literal path, and nothing was committed.
  - `gpucopy.003` searches every file for the path and also fails on any `/root/` or `/home/` path or bare PCI address. It passes, and a separate scan is clean.
- **Process count:** some text pipelines ran up to 8 processes for under a second each, past the 4-process rule.
- **DEBRIS-J's report:** I read the section headings of `DEBRIS-J-build.md` for layout. I opened no DEBRIS-J or DEBRIS-M record or timing.

**What the plan, the hand-off or your message got wrong:**
- **The plan:** it defines R by wall time, but its driver times on CLOCK_MONOTONIC, never checked against an outside clock. I didn't check it either until phase 2.
- **The plan:** its "about 8 %" gap note; binary256's gap is 10.3 %.
- **The hand-off:** the `W` line, and PROJECTED END on the console.
- **Your message:** this morning's first note called the driver's figures the plan's, and you corrected it. I found nothing else wrong.

**For your merge scan:**
- The word `/root/` appears as text in `gpucopy.003`'s criterion and in two harness docstrings.
- The generic pattern `C:/Users`, with no user name, appears in two kept phase-1 harness versions.
- The copied `gpu_n0` log contains the toolchain paths `/opt/rocm-7.2.4` and `/usr/local/cuda-12.9`.
- There is no home path, process id, LUID, bus address or catalogue number.

**Not done:**
- no card or desktop rerun (none was needed);
- no console fix;
- no explanation of the clock's mechanism;
- no check of DEBRIS-J or DEBRIS-M;
- the calls files stay in the ledger, since n3's binary64 file is 2.2 MB;
- nothing committed.

**Checks:**
- Earlier records: `studies\SHA256SUMS` gives 32 OK, and debris-b to debris-m's manifests all check OK.
- There is no `__pycache__` in the repository or the ledger.
- `git status` shows only the round's new files.

**Cost (ESTIMATE):** about 2.6 CPU-minutes, 06:39 to 07:13. That is inside the 2 hours and 15 CPU-minutes.

`tests\n_harness.py` is now ac97247a…. The card ran da8456c4…, and the only changes since are in phase 2's desktop modes. The ledger's `DEBRIS-N.md` has three phase-2 entries.

Files are in `<root>` (the full path is for you, not for the repository):
- studies\DEBRIS-N-build.md
- studies\debris-n\MANIFEST.sha256 (89 files, all check OK)
