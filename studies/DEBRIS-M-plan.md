# DEBRIS-M: the weekend's 24/7 run, with GPU tracks beside the CPU tracks (the plan)

The plan of round DEBRIS-M in cft-debris, written by the project's lead. **Draft 3, 2026-11-24.** Logan asked for it at 06:46:11, "Draft it", in answer to the lead's question "Draft the plan for the weekend 24/7 run with a GPU track?".
- plan-verifier-M checked draft 1, and found one blocker and a dozen defects. Draft 2 answers them in "What changed from draft 1".
- Its re-check of draft 2 found no new blocker, and five points. Draft 3 answers them in "What changed from draft 2".

Nothing is dispatched, booked or run before Logan's word.

Labels as in earlier rounds: MEASURED (a run's own output, with its log), COMPUTED, READ (a named record, with its place), ESTIMATE (with its basis and range), BELIEVED, INFERRED.

## The question, in Logan's words

- **His goal** (2026-11-12): "a simulation capable of realtime (or slightly faster) simulation on a consumer card, so a 24x7 sim could run on a local box here for long run tests, validating itself with the open datasets update intervals, scaling tracked objects as the main scaling parameter presumably. High performance cards like the MI300X could then be used for higher density or faster/concurrent runs"
- **The week's plan, item 3** (READ, the ledger's `plans\week-2026-11-23.md`, approved 2026-11-23 06:31): "**3. A long run over the weekend, only if DEBRIS-J passes** (decision 3). The 24/7 service with a GPU track beside the CPU tracks, from Friday evening to Monday morning, checked against CelesTrak as DEBRIS-H was."
- **DEBRIS-J passed** and was pushed on 2026-11-23 (`19bb107`). The week's plan has the lead ask about the weekend on Friday. The lead asked on Tuesday, to leave time for this plan to be checked, approved and built before Friday evening.

## What DEBRIS-M is for

DEBRIS-D laid the GPU route out as milestones (READ, `studies\DEBRIS-D-architecture.md`, Q8): M1 a CPU reference in cft's language, M2 the GPU, **M3 the 24/7 loop**, M4 the MI300X. DEBRIS-I and DEBRIS-J did M1 and M2. DEBRIS-M is the first try at M3 on a consumer card. It asks:

1. **Q1, real time on the card:** does the RTX 5060 Ti carry the tracked catalogue, about 2,700 objects, paced to the wall clock for 60 hours, never behind, inside the 1,000-ms rule, the shared lock and the device check, and does it keep giving the CPU executor's bits throughout?
2. **Q2, the check against the catalogue:** how far do the GPU tracks' states drift from CelesTrak's new element sets, by horizon, beside M1's CPU tracks and SGP4's own prediction (DEBRIS-H's (B))?
3. **Q3, the model gap:** how far does the program (degree 7, the Sun, the Moon and drag; no radiation pressure) drift from M1's full model over 60 hours, for the whole catalogue?
4. **Q4, the weekend itself:** what stops or slows an unattended run on two machines, and does each service restart cleanly?

It answers no question of accuracy beyond what Q2 measures, and it changes no earlier record.

## What DEBRIS-M starts from

- **DEBRIS-H's service on amd-arc-box** (READ, `studies\DEBRIS-H-build.md`): a supervisor, workers at nice 19, checkpoints every 40 steps, a fetcher every 3 hours and a check after each fetch. It ran 72 hours from 2026-11-18 15:48:50 with tracks A256 (cft256, 18 workers), A64 and A64f (native64, one worker each).
  - No pause and no restart. 7,361 rewrite comparisons, none with a difference.
  - The fetcher stopped twice: at the second slot in a row without a response, and at an HTTP 500. The first stop was resumed on Logan's word.
  - A256 ended 454 s late, and ran 37 to 45 minutes behind beside cft-fp256's nights (READ, the week's plan).
  - 6,469 checks. In the 6-to-24-hour cell the median miss was 1.240 km for (A256) and 0.123 km for (B), SGP4 from the seed's set (READ, `DEBRIS-H-build.md`, section 6).
  - Its driver `tests\m1h.c` marks an object decayed when its radius is not above `RMIN`, 6,498,137 m, checked at every step (READ, `m1h.c`).
- **DEBRIS-H's frame table** `frame_h0.bin`, in the ledger's `debris-h\` (SHA-256 `dd69fe0b…`):
  - It covers TDB 2026-10-17 00:00 to 2026-12-28 00:00 (READ, `tests\h0_gate.py`, which passed on it). It was built from DEBRIS-F's `finals2000A.daily`, whose 181 rows run from MJD 61270 to 61450 (MEASURED by the lead, 2026-11-24), with UT1 predicted from MJD 61360 (2026-11-16) on (READ, `DEBRIS-H-plan.md`).
  - The weekend, MJD 61371 (2026-11-27) to 61375 (2026-12-01) (COMPUTED), is inside it. So no new table is built, and nothing is downloaded (decision 5).
- **The program and its GPU driver** (READ, `studies\DEBRIS-I-build.md` and `studies\DEBRIS-J-build.md`):
  - DEBRIS-I's program at degree 7, compiled at s = 1 for binary64 and binary256 (`studies\debris-j\compiles.tsv`).
  - **Its runs are hours:** "One hour (240 steps, 6 segments of 40)" (READ, `DEBRIS-I-build.md`, section 3). A run's block holds one fit of the frame and one DE421 sub-interval.
  - `tests\j_run.c` is `i_run.c` with four additions. It runs run by run and segment by segment, and rewrites every lane parameter at each run's start; a run's segment count and start time are its own. It keeps a record every N segments and at each run's end (`--keep-every`), stops on `--abort-ms`, refuses a wrong `--expect-device`, and writes a provenance file and a marks file.
  - **A record keeps only the state.** So the next INIT is the base INIT with its state replaced by the record's, bit for bit (READ by plan-verifier-M in `j_run.c`).
  - **The staging route** is DEBRIS-I's `tests\i_harness.py` (`Program`, `program_runs_spec`, `lanes_init`, `m1_frames`, and `build_program_runs_n` for blocks of n segments), with `i_vals.py` and `m1i`, as DEBRIS-J's `tests\j_harness.py` staged it for the card.
- **What the card did in J3** (MEASURED, `studies\debris-j\gpu\r1\logs\gpu_j3.001.log`; the prov file says `nruns 24`, `records 144`): 2,687 lanes for 24 hours at s = 1, records every 40 segments, 0 marks.
  - binary64: 1,499.8 s of wall time; binary256: 2,583.5 s.
  - So 40 steps took about 10.4 s at binary64 and 17.9 s at binary256 (COMPUTED, over the 144 records). Both tracks together use about 4.7% of each 10 minutes.
  - The largest call was 275.6 ms at binary64 and 465.7 ms at binary256.
  - J1 held the card to the box's CPU bit for bit over a day of 64 objects at three formats.
- **The machines and their time:**
  - **The box:** cft-fp256's S004 holds it `shared` from Friday 18:00 to Monday 07:45 (READ, the week's plan). Our workers share it at nice 19, using none of cft-fp256's guard names, as in DEBRIS-H. It had 13 GB free on its root on 2026-11-23, and DEBRIS-H's run grew by about 23 MB an hour (both READ, `lead.md`).
  - **The card:** cft-fp256's G3C holds `rtx5060ti` and `wsl-cft-gpu` exclusive on Wednesday from 06:30 to 14:00 (B0283 and B0284).
    - cft-fp256's lead says the weekend is free of its plans, and prefers the card shared under the lock to an exclusive hold (READ, relayed 2026-11-24).
    - **Thursday 13:00 to 15:00 looks free** for M2, to be confirmed by Wednesday evening (READ, the same).
  - **`cft-gpu`:**
    - once its last `wsl.exe` ends, WSL stops the distro after a short idle, so a process inside does not outlive it. cft-fp256 keeps a `wsl.exe` attached from a background process on the Windows side for a run's length, and changes no WSL or Windows setting;
    - `/root` has 898G free (READ, relayed 2026-11-24).
  - **The desktop:** shared, as other sessions run there. All MEASURED by the lead, read-only, 2026-11-24:
    - "Sleep after" and "Hibernate after" are 0, never, on mains power;
    - no Windows Update restart is pending, but a `PendingFileRenameOperations` value is set, the kind installers leave for the next restart;
    - the last boot was 2026-11-13 15:58;
    - the lead's shells run inside a Windows job whose limit flags are 0: no kill-on-close, and no breakaway. A process created through WMI is outside it.
- **CelesTrak:** DEBRIS-F's four groups as DEBRIS-H fetched them, every 3 hours, with the fetcher's rules and its stops. Only the lead's service requests it.

## The design, and why

### Two services on two machines, from one seed

- **The box** runs DEBRIS-H's service as it ran for 72 hours, from H's own files: `h_service.py`, `h_fetch.py`, `h_check.py`, `h_seed.py`, `h_lib.py` and `m1h.c`, staged by `h_stage.py` with `frame_h0.bin` (decision 11).
  - Its tracks are **A256** (cft256, 18 workers) and **A64** (native64, one worker), both from seed 1 (decision 2).
  - The fetcher and the live checks are the box's, as in DEBRIS-H.
- **The desktop** runs a new GPU service in WSL's `cft-gpu`, carrying **G64** and **G256**: the program at binary64 and binary256 on the RTX 5060 Ti (decision 3). It starts from the same seed 1 at the same T_s.
- **They share** T_s, the seed and the frame table, and nothing at run time. A failure on one machine does not stop the other.
- **The G tracks are checked after the run,** on the desktop, against the box's fetched files.

### Time, blocks and pieces

- **The grid** is DEBRIS-H's: t_k = T_s + 15k s in TDB. Each machine maps it to its own UTC clock, as H's supervisor did.
- **T_s is a whole TDB hour,** 2026-11-28 01:00:00 TDB, which is Friday 2026-11-27 at about 17:58:51 local time (COMPUTED: TDB − UTC is about 69.18 s). So every hourly block begins on a whole TDB hour.
  - **A DE421 Moon sub-interval ends inside the window,** at 2026-11-28 00:00 TDB: (2,461,372.5 − 2,414,864.5) / 4 days is a whole number (COMPUTED). That is one hour before T_s, so no block of the run holds that boundary.
  - The next Moon boundary is at 2026-12-02 00:00 TDB, after the run. M6 tests the case anyway: `DEBRIS-I-build.md` section 7 says a block ending exactly on a boundary uses the earlier sub-interval for its last stage, and that is untested.
- **The box's steps** are paced as in DEBRIS-H: computed at most 60 s before they are due.
- **The GPU keeps DEBRIS-I's hourly blocks,** as J3 ran them. It cuts each block into **six pieces of 40 steps**, one `j_run` process a piece. A piece's runs file holds one run: the hour's block, the piece's start time, and 40 segments. `j_run` allows this, since a run's segment count and start time are its own.
  - **Why hours:** a 10-minute block would fit its own frame polynomial and give different bits, and DEBRIS-I's I2(e) bounded the frame's accuracy on hour blocks only.
  - **Why pieces:** each piece's end is a record, a checkpoint and the one restart point, with DEBRIS-J's driver unchanged.
  - **How the pieces are staged** (new code in `tests\m_*`): each hour's spec is made by `program_runs_spec` with 240 segments. Each piece then takes that hour's bank and shared values, with its own start time, `t_enc = enc(prog, T0 + 600p)`, and 40 segments. `build_program_runs_n` alone would not do: it fits each block over `T0` to `T0 + 15 × nseg` seconds, so 40 segments would give a 10-minute fit (READ, `i_harness.py`, `program_runs_spec`).
  - **The spill slots** are reset from the INIT at each piece's start, where J3 carried them through the hour (READ by plan-verifier-M in `j_run.c`). So the pieces equal J3 only if every spill is written before it is read in a step. M2(a) tests that.
- **The pacing** (decision 10):
  - piece p starts when its first step is due, less 60 s; its last step is then computed up to about 9 minutes before it is due;
  - **a piece is behind** if it starts after its first step is due, and its lag is the difference;
  - **a piece is late** if it finishes after its last step is due;
  - after a delay, pieces run one after another until the track is back on time.
- **ESTIMATE:** a G64 piece costs about 11 s, and a G256 piece about 18 s, plus a process start of about a second. Basis: J3; range ±30%.

### The GPU service (new: `tests\m_gsvc.py`, cft-gpu, Python's standard library only)

- **Modes:** `init`, `start` and `stop`, as `h_service.py`'s.
- **Starting:** `start` is run by a background process on the Windows side that keeps `wsl.exe -d cft-gpu` attached for the run's whole length, as cft-fp256 runs its long work.
  - That process is created through WMI (`Invoke-CimMethod -ClassName Win32_Process -MethodName Create`), so it belongs to no shell of the lead's session, and outlives a restart of the session. It does not outlive a logoff or a restart of the desktop (decisions 6 and 12).
  - Its PID is recorded, and it is stopped only by `stop` or by that PID.
  - Nothing in WSL's or Windows' settings is changed.
- **For each piece of each track:**
  1. build the piece's INIT: the base INIT with its state replaced by the previous piece's end record, in one working file per track, overwritten each piece;
  2. take `flock` on `/root/lead-gpu5060.lock`, polled without blocking once a second for up to 8 minutes, with the pause and stop files read between polls;
  3. read nvidia-smi for index 1;
  4. run `j_run` on the INIT and the piece's one-run file, with `--artifact hip:0 --expect-device <the 5060 Ti's name> --keep-every 40 --abort-ms 1000 --warmup-lanes 8`, and `CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=1 CFT_HIP_INFO=1`;
  5. read nvidia-smi again, and release the lock;
  6. append the record's SHA-256, and its marks file's size and count of marked lane-segments, to the track's manifest.
- **What is kept:** every piece's record, marks file, provenance and stdout. INITs are not kept: each can be rebuilt from the base INIT and the record before it. A binary256 INIT is 18,063,360 bytes (MEASURED, J's `base-fp256.init.bin`), so keeping 360 of them would take about 6.5 GB (COMPUTED).
- **Its log** gives each piece's start, finish, due times, lag, largest call, lock wait, device line, nvidia-smi readings and marks.
- **Restarts:**
  - a stopped or crashed track resumes from its latest record that matches the manifest;
  - a rerun never overwrites a record: it writes under a new name, and the service compares the two bit for bit, stopping the track on a difference.
- **Failures:**
  - an abort (exit 6), a refused device (exit 5), any other non-zero exit, or a lock not won in 8 minutes ends that attempt, and the piece is tried again 60 s later;
  - a track stops when 6 attempts in a row have failed and at least an hour has passed since the first of them, whichever comes later; the other track goes on;
  - after a stall, the track's pieces run one after another, flat out, until it is back on time.
- **Marks:** the service counts and logs them, and goes on. Phase 2 replays every marked lane-segment on the desktop, and the criteria use a marked state only once it is replayed equal.
- **Pause and stop files** as H's: a pause takes hold before the next piece starts. A `status.json` is written each minute.

### Objects that decay

- The program has no decay rule. Its forces differ from M1's full model by 343 m median and 2,312 m largest at 24 hours, over 64 objects (READ, `DEBRIS-I-build.md`, section 5). So a lane can pass below 120 km in the program while M1 keeps it (plan-verifier-M).
- **The screen,** before T_s, on the box: a copy of `m1h.c` under a new name, `tests\m_screen.c`, with `RMIN` raised to `RMIN` + 25 km, 6,523,137 m, and nothing else changed. At native64, unpaced, with a clock map in the past (as H1 smoked `m1h`), it carries every seed object through the whole window.
  - It checks the radius at every step, as `m1h` does, and logs a `D` line for any object that comes within 25 km of `RMIN` (READ, `m1h.c`: it tests `r > RMIN` at each step and logs `D k idx r`, keeping no smallest radius).
  - Each object it logs leaves the G tracks, and is counted.
  - The 25 km margin is an ESTIMATE: about ten times the program's largest gap at 24 hours, 2,312 m. The gap at 60 hours for low perigees is unmeasured, and drag amplifies it.
  - Such objects stay in A256 and A64, which carry M1's decay rule. DEBRIS-H had two decays in 72 hours (READ).
- **Its cost** is an ESTIMATE of about 8 CPU-minutes on one core, and seconds on the box's 36. Basis: about 2,700 objects for 216,000 s at G4's 1,291,561 object-seconds a second at native64 on one worker.

### The checks

- **The box,** live, as in DEBRIS-H: after each slot, A256 and A64 against each eligible new set at its epoch e, with (B) and T1 and T3.
- **The G tracks,** in phase 2, on the desktop, for the same eligible sets:
  - the G state at the piece boundary b nearest e, with |b − e| at most 300 s;
  - against the reference: SGP4 from the new set at b, by Orekit through Nashorn on the desktop, as DEBRIS-F and DEBRIS-H decoded;
  - the miss and its radial, along-track and cross-track parts, as F6 defines them, by horizon;
  - a state that is marked and not yet replayed equal, or not finite, is left out and counted.
- **Why b and not e:** the program's step is fixed at 15 s (h is in the image), so it cannot land on e. SGP4 from the new set, within 5 minutes of its own epoch, stands in for it there. The G checks and the box's checks are made up to 5 minutes apart.
- **The tracks compared at each 10-minute boundary:**
  - G64 against G256: their binary64 roundings' distance, median and largest;
  - G64 against A64, the model gap (Q3): A64's checkpoints fall on the same boundaries.

### The audit

- **The box:** H's `h_audit.py`, as in DEBRIS-H.
- **The G tracks:**
  - 36 pieces a track, a tenth, drawn with `random.Random(20261128)`, and 64 lanes a piece, drawn the same way. Each is replayed on the desktop's software executor from the card's previous record, and every end record must equal the card's, bit for bit;
  - every marked lane-segment, replayed the same way;
  - every restart's comparison.

### What a weekend can lose, and what then

- **The desktop restarts or sleeps:** the G tracks stop. On Monday the lead restarts them from their latest records, and the gap is recorded (decision 6). The pending file renames make a restart more likely if one is asked for.
- **The `wsl.exe` holding `cft-gpu` exits:** the distro stops and the G tracks with it. M2 tests that the Windows-side process outlives the command that started it.
- **The box's supervisor dies:** as in DEBRIS-H, the run waits for the lead, and the gap is recorded.
- **The fetcher stops:** as in DEBRIS-H. The checks stop, and both services' propagation goes on. Fetching resumes only on Logan's word.
- **cft-fp256's load under S004:** A256 may run behind, as in DEBRIS-H. Its lag is measured, not judged.
- **cft-fp256 needs the card:** under the shared lock (decision 8), its work and ours take turns. A piece waits up to 8 minutes for the lock before the attempt counts as failed.
- **The clocks drift:** the lead logs the offsets of the box's, the desktop's and `cft-gpu`'s clocks at the launch and at the end.

## The gates

Every criterion and control is fixed here, before the data, and the code asserts it.

- **M0, the frame table:** `frame_h0.bin`'s SHA-256 equals the one DEBRIS-H recorded, and its span covers T_s − 1 hour to T_s + 61 hours.
- **M1, the GPU service on the desktop's software executor** (no artifact): 64 objects of DEBRIS-H's seed, DEBRIS-H's hourly blocks for its first 4 hours, and a clock map shifted so that a piece falls due every 30 s.
  - (a) each piece's bank bytes equal its hour's; each piece's INIT equals the base INIT with the previous record's state; and its end record equals the same 40 steps of one uninterrupted 4-hour `j_run`, bit for bit, at all 24 boundaries;
  - (b) the service, killed by PID mid-piece and restarted, gives records equal to (a)'s;
  - (c) a pause file stops the next piece from starting, and a stop file ends the service, within 60 s;
  - (d) an abort set at 1 ms is retried every 60 s, and stops the track after 6 failed attempts. Here the shifted clock compresses the hour's rule to 6 minutes;
  - (e) `status.json` and the log name every piece.
  - **Control C-M1:** a planted one-ulp change in a record must be caught by the restart's comparison.
- **M2, the GPU service on the card** (the lead's run, Thursday 13:00 to 15:00 if cft-fp256 confirms it). It runs for one hour at the real clock, with J3's inputs (DEBRIS-H's seed, its window and its hourly block for J3's first hour) and the clock map shifted to now.
  - (a) each piece's bank bytes equal J3's first hour's bank, and its 6 records equal J3's first 6 records, bit for bit: the pieces chained by the service equal J3's single process;
  - (b) every piece's device line is J0's, every call is under 1,000 ms, and no piece is late;
  - (c) it is started through WMI, as the design says, from a command that then ends. Its process is not in the lead's process tree, and it runs on for at least 20 minutes;
  - (d) a restart mid-hour gives equal records.
  - **Controls:** C-M2, a wrong `--expect-device` refused before any image loads (exit 5); C-M3, a planted one-ulp change in the start INIT makes exactly that lane differ at the next boundary.
- **M3, the G check,** on DEBRIS-H's first day, with J3's records standing in as a G track and H's slot files:
  - (a) for 20 of those sets, its reference evaluated at b equals `h_check.py`'s own `decode` called at the same b. Both use the same decoder, so (a) tests the wiring only;
  - (b) the sets it finds eligible equal H's for that day, less seed index 1595, which J3 left out;
  - **Control C-M4:** a planted kilometre in one G state appears as that check's miss.
- **M4, the box's stage:** `h_stage.py` with `frame_h0.bin`, under `EXPECTED.sha256`. The lead runs H1 on the box in a new run folder on Thursday: sources by hash, builds, smoke runs.
- **M5, the decay screen,** tested on DEBRIS-H's seed over H's window.
  - **Control C-M5:** it must find seed indices 1595 and 1178, the run's real decays.
  - **Control C-M5b:** a planted object whose perigee lies between `RMIN` and the margin must be logged by `m_screen` and not by `m1h`.
- **M6, the Moon's boundary:** the program on the desktop's executor over the two blocks either side of 2026-12-02 00:00 TDB, for 64 objects, against M1 at the program's forces within DEBRIS-I's I3 tolerance. **Control C-M6:** a block given the Moon's sub-interval 4 days off must exceed it.

## The long run's criteria (fixed before the data)

- **L1, the G tracks carried in real time:**
  - every piece of the window completes;
  - no piece is late;
  - every call is under 1,000 ms;
  - every piece's device line is J0's;
  - pieces that start behind are counted, with their lags.
- **L2, the G tracks' bits:**
  - the audit's replays equal the card's records;
  - every marked lane-segment, replayed, is equal;
  - every restart's comparison is equal.
- **L3, the box's run:** DEBRIS-H's H7 (a), (c), (d) and (f), as H7 states them.
  - H7 (b) and (e) are measured, not judged, since S004 shares the box all weekend.
  - In DEBRIS-H, (b) and (e) failed by their letter, on Logan's rulings.
- **L4, the checks:** the medians and 90th percentiles of the miss by horizon, for G64, G256, A256, A64 and (B). MEASURED, with no pass condition.
- **L5, the model gap and the kinds:** G64 against A64, and G64 against G256, at each boundary. MEASURED, with no pass condition.
- **L6, the weekend:** every stop, restart, pause, behind piece, mark and fetch stop is logged with its time and cause, and the clocks' offsets at the launch and at the end.

## The cost

- **The card:** about 4.7% of each 10 minutes for both G tracks (COMPUTED from J3), plus process starts.
- **The box:** as in DEBRIS-H. A256 is about 11.6 workers' worth at cft256 (READ, H's plan), and A64 one worker.
- **Disk:** about 0.25 GB of G records in `cft-gpu` (ESTIMATE: 360 records a track, of about 0.52 MB at binary256 and 0.13 MB at binary64). The box needs about 1.4 GB, at DEBRIS-H's 23 MB an hour for 60 hours (COMPUTED).
- **CelesTrak:** S_M0's four requests, then four a slot every 3 hours: about 80 over 60 hours.
- **The desktop:**
  - the G service's host side is small;
  - phase 2's checks and audit: ESTIMATE under 30 CPU-minutes. Basis: about 6,000 checks of Orekit's SGP4, and 4,608 lane-pieces replayed (36 × 64 × 2) at about 3.2 ms a lane-step at binary256 (DEBRIS-I's I5).

## The timeline

| when | who | what |
|---|---|---|
| Tuesday | the lead | this plan, its checker, plan-verifier-M, Logan's word; Phase 0 |
| Wednesday | DEBRIS-M, phase 1 | the GPU service, the stage, the G check, the screen; M0, M1, M3, M5 and M6 on the desktop |
| Thursday 13:00 to 15:00 | the lead | M2 on the card; M4's H1 on the box |
| Thursday after M2 | verifier-M, first pass | the GPU service, the stage, the screen and their gates, before the launch |
| Friday from about 15:00 | the lead | S_M0 (slot 0); seed 1 fitted on the box; H5's checks and the screen; the G tracks' base INIT staged |
| Friday about 17:30 | the lead | both services started; T_s 17:58:51, 2026-11-28 01:00:00 TDB |
| Saturday and Sunday | nobody | the run, unattended (decision 4) |
| Monday about 05:59 | the services | the run ends, 60 hours after T_s |
| Monday from 06:33 | the lead | the stop and the copy back; the box's audit and the G tracks' records; DEBRIS-M resumed for phase 2 |
| Monday and Tuesday | DEBRIS-M, verifier-M | phase 2, the second verification, the merge; the push on Logan's word |

## The shape

| who | job | model | when |
|---|---|---|---|
| the lead (this session) | the plan, Phase 0, every box and card run, the launch, Monday's visit, the merge, the record | Opus | throughout |
| plan-verifier-M | check this plan | Sonnet | done, on draft 1, and a re-check of draft 2 |
| DEBRIS-M | phase 1: the GPU service, the stage, the G check, the screen and their gates; phase 2: the analysis and the report | Opus (decision 1) | Wednesday, then Monday |
| verifier-M | first pass: the build before the launch; second pass: the run's records after phase 2 | Sonnet (decision 1) | Thursday, then Monday |
| merge-check-M | check the lead's merge | Haiku (decision 1) | at the merge |

## Phase 0: the lead, before dispatch

1. **cft-fp256's lead** (asked and answered on 2026-11-24): the weekend's card shared under the lock; Thursday 13:00 to 15:00, to be confirmed by Wednesday evening; `wsl.exe` kept attached; `/root`'s space.
2. **The desktop:** sleep, hibernation and restarts read, read-only, and whether the lead's shells run inside a Windows job. The lead changes no setting.
3. **The TimeSheet:**
   - a `notice` for DEBRIS-M's phase 1;
   - the lead's bookings for Thursday's M2;
   - for the weekend: `rtx5060ti` and `wsl-cft-gpu` `shared`, the desktop `shared`, and the box `shared` under S004.
4. **Ledger files:** `DEBRIS-M.md` and `verifier-M.md`, with headers only, and `debris-m\`.
5. **The frame table:** `frame_h0.bin`'s SHA-256 against DEBRIS-H's record.

## Dispatch

- **The prompt:** a dispatch note and the agent's brief, followed verbatim by three sections of this plan: "Dispatch", "Rules every brief carries" and "READY". A script writes it from this file. After dispatch, `dispatch\check_prompts.py` checks the prompt against the harness's transcript.
- **The test escalation:** each agent writes `test escalation from <name>` in its own ledger file, `DEBRIS-M.md` or `verifier-M.md`, and sends the same words to the lead (SendMessage to `main`). The lead replies "received".
- **DEBRIS-M runs in two phases:**
  - Phase 1's final message is its hand-off, with the exact commands the lead runs on the card and the box.
  - The lead runs M2 and M4. verifier-M's first pass follows, and a wrong answer it finds stops Friday's launch. Then come the launch, and Monday's stop and copy back.
  - The lead resumes DEBRIS-M for phase 2 when the records are in the ledger. Phase 2's final message is its report.
- **Ending its turn ends an agent's run,** and its final message becomes its hand-off or report.

## Rules every brief carries

- **Read-only, except your own outputs and scratch,** `C:\Users\logan\source\repos\cft-debris-scratch\<name>\`. Read no other agent's scratch.
  - In cft-debris, write only `tests\m_*` and `studies\debris-m\`.
  - In the ledger, write only `debris-m\` and your own ledger file.
  - Commit nothing: the lead commits after verification.
- **The repository is public and MIT.** What you write there:
  - every source file carries a header naming cft-debris and the MIT licence;
  - no third-party code or data: no image or bank, no runs file or INIT (they carry DE421's and EIGEN-6C4's values), no frame table, no Earth orientation values, no GP data;
  - **no per-object data:** logs name objects only by seed index, never by catalogue number, and hold counts, hashes and aggregates, never a state;
  - **no machine's address, home path or GPU bus:** write `<root>` and the like, and redact the device line's bus, as DEBRIS-J's `gpucopy` did.
- **No downloads, installs or package managers,** and no requests to any data service. **CelesTrak in particular is never requested by an agent**: the lead's service alone fetches it.
- **No GPU, WSL, card or box.**
  - The RTX 5060 Ti, `cft-gpu` and amd-arc-box are the lead's. No agent opens a GPU, runs `wsl`, `nvidia-smi`, `hipcc` or `ssh`, or connects to any machine.
  - Code meant for `cft-gpu` or the box runs on the desktop too, against the software executor or a local server, for testing. Scripts that run in `cft-gpu` or on the box use Python 3's standard library only.
  - The RTX 4070 is never used.
- **Timings: none on the desktop.** Desktop runs are functional tests.
- **At most 4 processes at once on the desktop,** counting every child.
- **CPU budget** is the CPU time of the processes you start, counted by cycles: `QueryProcessCycleTime` through `ctypes`, divided by 2.5e9, with `GetProcessTimes` beside it. DEBRIS-I's `tests\i_lib.py` does both.
- **Python:** `C:\Users\logan\AppData\Local\Programs\Miniconda3\python.exe -I -B`, with numpy and mpmath. **C:** put `C:\msys64\mingw64\bin` first on PATH, and check that `gcc -dumpmachine` prints `x86_64-w64-mingw32`. **Java:** the desktop's Java 8 runtime, with Orekit through Nashorn, as DEBRIS-F ran it.
- **Host traps:**
  - from Python, start every program by its full path: a bare `bash` is WSL's launcher, and a bare `timeout` is `TIMEOUT.EXE`;
  - write files as bytes, or with `newline="\n"`: text mode adds CR on Windows, and `cft-gpu`'s shell will not run a script with CR;
  - in the Bash tool a doubled backslash reaches the shell as one, inside a heredoc and in `printf` too, so write any script with backslashes with the Write tool;
  - a Bash `cd` can move your working directory for later calls, so use absolute paths;
  - wsl.exe's stdout and stderr, sent to one file, overwrite each other: send them to separate files.
- **Processes and files:** kill only processes you started, and only by PID. Delete only what you made, never through a computed path.
- **No helper agents.** Message no one but the lead.
- **Your final message is your report,** or phase 1's hand-off. Before it, stop any background work you started, and end with what you did not do and anything your brief got wrong.

## READY, stated before the first pass

Every load-bearing claim rests on a measurement with its command and output, a named record, or arithmetic from labelled inputs; otherwise it is stated as a limit. A claim's domain and quantifier are claims, and so is a figure's definition.
- Every gate's criterion and every control are fixed before the data, and the code asserts them. A control that fails as specified is reported as failed.
- Every agreement claim states its tolerance before the data. Between the card and the executor, across pieces and across restarts, it is zero: bit for bit.
- Every log names the SHA-256 of the script that wrote it. Keep every version of a script that wrote a log, under a name carrying the first 12 hex digits of its hash. Never overwrite a log.
- Every GPU run names its device by its line, and a run whose line does not name the RTX 5060 Ti is void, whatever its bits.
- No call on the card may run past 1,000 ms after its process's warm-up call.
- Every mark is counted where it happens, and a marked state is used only once it is replayed equal.
- Every throughput or lag figure names its configuration and the load beside it.
- A count in a report is checked against its log before it is written.
- Only a wrong answer sends work back; a sentence that claims too much is narrowed at the merge.

## Logan's decisions (each default stands unless changed)

1. **Models:**
   - Opus for DEBRIS-M;
   - Sonnet for verifier-M, which checks twice, before the launch and after phase 2;
   - Haiku for a merge-check.

   Default: these.
2. **The box's tracks:**
   - (a) A256 (cft256, 18 workers) and A64 (native64), as in DEBRIS-H;
   - (b) A64 alone, lighter beside S004.

   Default: (a).
3. **The GPU's tracks:**
   - (a) G64 and G256;
   - (b) G256 alone.

   Default: (a).
4. **The weekend:**
   - (a) unattended from the launch to Monday's 06:33 wake-up, with the services' own rules only;
   - (b) the lead's visits on Saturday and Sunday at about 09:00 and 18:00, by one-shot wake-ups. This is outside the lead's weekday hours.

   Default: (a).
5. **The Earth orientation:**
   - (a) `frame_h0.bin` as it is: DEBRIS-F's `finals2000A.daily`, with UT1 predicted from data to 2026-11-15, and no download;
   - (b) a fresh `finals2000A.daily` (one download, on Logan's yes) and a new table with H0's checks, a day's more work.

   Default: (a).
6. **The desktop over the weekend:**
   - Logan keeps it on, and the lead changes no power, update or WSL setting.
   - If it restarts, the G tracks stop, and the lead restarts them on Monday from their latest records, with the gap recorded.
   - The pending file renames would take effect at a restart.

   Default: this.
7. **The span:**
   - (a) 60 hours from T_s, Friday 17:58:51 to Monday 05:58:51;
   - (b) to S004's end, Monday 07:45.

   Default: (a).
8. **The card over the weekend:**
   - (a) `rtx5060ti` and `wsl-cft-gpu` exclusive;
   - (b) shared with cft-fp256 under the lock, as its lead prefers. Our pieces take about 30 s of each 10 minutes.

   Default: (b).
9. **Budgets and cuts:**
   - DEBRIS-M: phase 1, one day and 60 CPU-minutes on the desktop; phase 2, 4 hours and 30 CPU-minutes;
   - the lead's card time: M2's two hours on Thursday, and the weekend;
   - verifier-M: 2 hours and 15 CPU-minutes a pass; merge-check-M: 25 minutes.
   - **If the GPU service is not ready, or verifier-M's first pass finds a wrong answer that is not fixed, by Friday 15:00,** the whole run moves to the next weekend. If time runs short before then, the lead cuts G64 first, then A256.

   Default: these.
10. **The GPU's pacing:**
    - (a) pieces of 40 steps: the first step up to 60 s early, and the last up to about 9 minutes early;
    - (b) pieces of 4 steps, DEBRIS-H's one-minute rule: ten times the processes, with the state chained through a working file and a record kept every 40 steps.

    Default: (a).
11. **The box's service code:**
    - (a) DEBRIS-H's own files, as they ran for 72 hours;
    - (b) DEBRIS-I's part B (`i_service.py`, `i_fetch.py`), copied under H's names, as `i_partb.py` did: two logging changes, gated on the desktop, never run live.

    Default: (a).
12. **What keeps the GPU service's `wsl.exe` alive:**
    - (a) a process created through WMI, outside the lead's session: it outlives a restart of the session, but not a logoff or a restart of the desktop;
    - (b) a Windows scheduled task, which would outlive a logoff. It is a change to the desktop's configuration, made only on Logan's word.

    Default: (a).

## Not in this round

- M1's full model on the GPU (degree 20 through index tables, radiation pressure).
- Certificates.
- A larger population, for scaling.
- The RX 7600, the MI300X, or any card but the RTX 5060 Ti.
- Live checks of the G tracks.
- A driver that splits a step into calls under 1,000 ms.
- Any change to M1, to DEBRIS-J's driver, to DEBRIS-H's service, or to an earlier record.

## Brief: DEBRIS-M

You are **DEBRIS-M** in cft-debris. You build the GPU side of the weekend's 24/7 run and its checks, as "The design, and why" says. You never touch a GPU, WSL, the box or any machine but the desktop: the lead runs everything on the card and the box from your commands.

**Phase 1** (one day, 60 CPU-minutes, at most 4 processes):
1. **The GPU service, `tests\m_gsvc.py`** (standard library only), as the design says, with M0 and M1 on the desktop's software executor.
2. **The stage for the card:**
   - the G tracks' base INIT from a seed file, at binary64 and binary256, by DEBRIS-I's `i_harness.py` route (`lanes_init`);
  - the Windows-side start through WMI, as the design says, with M2(c)'s check of the process tree;
   - every hourly block of the window from `frame_h0.bin` (`program_runs_spec` at 240 segments, with `m1_frames`), cut into one-run files of 40 segments as the design says. This is new code: `build_program_runs_n` alone fits 10-minute blocks;
   - everything held to an `EXPECTED.sha256`, like J's.
3. **The decay screen** for the box, `tests\m_screen.c` as the design says, and M5.
4. **The G check** for phase 2, with M3, and the Moon's boundary, M6.
5. **The box's stage** by `h_stage.py`, for M4.
6. **Your hand-off,** under 1,200 words:
   - the exact commands for M2 and M4;
   - Friday's commands: the screen, the base INIT's staging from the box's seed, and both services' `init` and `start`;
   - Monday's stop and copy back;
   - what you did not do, and anything this brief got wrong.

**Phase 2** (when the lead resumes you, 4 hours, 30 CPU-minutes):
- L1 to L6 from the run's records;
- the G tracks' audit, the replay of every marked lane-segment, and the checks;
- your report, under 1,200 words.

**Start here:**
- this plan;
- `studies\DEBRIS-H-plan.md` and `DEBRIS-H-build.md`, and `tests\h_service.py`, `h_check.py`, `h_seed.py`, `h_stage.py` and `m1h.c`;
- DEBRIS-I's `tests\i_harness.py` and `i_vals.py`, and `studies\DEBRIS-I-build.md`, sections 3 and 7;
- DEBRIS-J's `tests\j_run.c`, `j_harness.py` and `j_gpu.sh`, and `studies\DEBRIS-J-build.md`;
- the ledger's `debris-j\gpu\r1\` (J3's records), `debris-j\gpu-stage\r1\in\` (its inputs), and `debris-h\` (`frame_h0.bin` and the seed).

## Brief: verifier-M (completed when DEBRIS-M hands off, and again when it reports)

You are **verifier-M** in cft-debris. Disconfirm DEBRIS-M's build before the launch, and the weekend run's records after phase 2. Fix nothing.
- **Threat model:**
  - a G piece that did not run on the RTX 5060 Ti, or whose bits differ from the executor's;
  - a chained INIT that is not the base INIT with the previous record's state;
  - a failure rule that stops a track on one transient, or never stops it;
  - a check made at a different time, set or reference than it says;
  - a lag or count not as defined;
  - a gate or control that cannot fail;
  - per-object data, third-party data or a personal path in the repository.
- **First pass (Thursday):** attack the GPU service's chain, restart, failure and mark handling, the stage, the screen and M1 to M6's records.
- **Second pass (Monday):**
  - re-run the G audit for pieces and lanes of your own choosing;
  - recompute checks for objects of your own choosing;
  - recount L1's pieces and lags from the logs;
  - scan the repository's new files.
- **Report:** under 1,000 words a pass, each attack's verdict with its evidence.

## What changed from draft 1 (plan-verifier-M's findings, answered)

plan-verifier-M's report is filed verbatim as `cft-debris-ledger\filed\DEBRIS-M-plan-verifier-M-report.md`. The lead checked each finding against its source and upheld every one. Its INIT size was the one figure off: 32.5 MB, where J's `base-fp256.init.bin` is 18,063,360 bytes. The finding stands either way.

| finding | the answer in draft 2 |
|---|---|
| **B1:** a run is an hour in DEBRIS-I and DEBRIS-J (`nruns 24`, 144 records in J3), so 10-minute blocks give other bits and M2(a) cannot pass | hourly blocks as J3 ran them, each cut into six one-run pieces of 40 segments; M2 uses J3's hourly block |
| **D1:** `m1f prop` has no decay test; `RMIN` is in `m1h.c` | the screen runs `m1h` unpaced, checking the radius at every step, with a 25 km margin for the program |
| **D2:** `i_service.py` and `i_fetch.py` must be staged under H's names, and have never run live | the box runs H's own files; part B is decision 11's alternative |
| **D3:** M3(a) is vacuous, since few epochs fall on a boundary | M3(a) calls both references at the same b for 20 sets |
| **D4:** a new frame table is redundant: `frame_h0.bin` covers 2026-10-17 to 12-28 | `frame_h0.bin` is used; M0 checks its hash and span |
| **D5:** marks are unhandled | the service counts them; phase 2 replays every marked lane-segment; L2 and the checks use a marked state only once replayed equal |
| **D6:** disk: keeping every INIT would take gigabytes | INITs are rebuilt from the base and the record before, and not kept; records are about 0.25 GB |
| **D7:** two failures stop a track; a 60-s lock wait conflicts with a shared card | a failed piece is retried every 60 s; a track stops only after 6 failed attempts in a row over at least an hour; the lock wait is 8 minutes |
| **D8:** the pacing is not put to Logan, and "late" at a piece's last step is nearly unfailable | decision 10; "behind" (start after the first step is due) is counted beside "late" |
| **D9:** a DE421 Moon boundary falls in the window | T_s is a whole TDB hour after the boundary of 2026-11-28 00:00 TDB, so no block holds it; M6 tests a block on the next boundary anyway |
| **D10:** the staging code is in `i_harness.py`, not `i_vals.py` | named in the design and the brief |
| **D11:** M1(c) has no threshold; M3(b) must leave out index 1595; 12 audit runs are 3% | 60 s; 1595 left out; 36 pieces a track |
| **D12:** runs files carry third-party data; the device line carries the bus; the plan's own paths | runs files and INITs stay out of the repository; the bus is redacted; the plan's paths are the lead's, as in every earlier plan, and the rule binds what agents write |
| **Notes:** no review of `m_gsvc.py` before the launch; clock offsets | verifier-M's first pass on Thursday can stop the launch; the clocks' offsets are logged at the launch and the end |

Two answers came from cft-fp256's lead (relayed 2026-11-24): `wsl.exe` is kept attached from the Windows side, since `cft-gpu` stops once its last `wsl.exe` ends; and decision 8's default is the shared card it prefers.

## What changed from draft 2 (plan-verifier-M's re-check, answered)

The re-check is filed verbatim as `cft-debris-ledger\filed\DEBRIS-M-plan-verifier-M-recheck-report.md`. It found no new blocker. The lead checked each point against its source and upheld every one.

| point | the answer in draft 3 |
|---|---|
| **1:** `j_run` accepts a piece's start inside its hour, and the chained state passes its start check; but `build_program_runs_n` fits each block over its own 40 segments, so the route named makes 10-minute fits; and the spill slots, reset at each piece, equal J3 only if written before read | each hour's spec is made at 240 segments, and its pieces take its bank with their own start; M1(a) and M2(a) assert the banks; the spill question is M2(a)'s to settle |
| **2:** `m1h` tests only `r > RMIN` and keeps no smallest radius, so the 25 km margin is not implemented; M5's control tests real decays only | a copy, `tests\m_screen.c`, with `RMIN` raised 25 km; a second control, C-M5b, for the margin; the margin kept as an ESTIMATE |
| **3:** T_s and the blocks | answered; nothing to change |
| **4:** M3(a)'s two references use one decoder | said: (a) tests the wiring only |
| **5:** an 8-minute blocking lock wait cannot honour a 60-s stop; "6 attempts over an hour" is ambiguous; what follows a stall is unstated | the lock polled once a second, with pause and stop read between; 6 failed attempts and an hour, whichever later; pieces flat out after a stall |
| **6:** the `wsl.exe` held for 60 hours has no named owner, and M2(c) does not test one | a process created through WMI, outside the lead's session; Phase 0 reads whether the lead's shells run in a Windows job; M2(c) checks the process tree; decision 12 offers a scheduled task |

## The lead's slips so far

1. **Draft 1 called a run of 40 steps "the span of `i_run`'s per-run blocks"**, and built the GPU's design on it. DEBRIS-I's runs are hours, and J3's records are six an hour. The lead had read J3's records as one a run. plan-verifier-M found it (B1).
2. **Draft 1 planned a new frame table, and a decay screen with `m1f prop`,** without checking `frame_h0.bin`'s span or where `RMIN` is tested (D1, D4).
3. **The checker's first version** looked for Logan's goal in `lead.md`, which does not hold it verbatim. Every plan since DEBRIS-D's does. The check was wrong, not the plan; version 1 is kept.
4. **Draft 2 named `build_program_runs_n` as the staging route without reading it,** and planned the screen's margin without checking that `m1h` could report one. The re-check found both.
