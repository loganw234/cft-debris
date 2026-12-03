# DEBRIS-N: how many objects the RTX 5060 Ti carries in real time (the plan)

The plan of round DEBRIS-N in cft-debris, written by the project's lead. **Draft 3, 2026-11-30.** It answers plan-verifier-N's findings on draft 1 and its scoped re-check of draft 2; the sections "What changed from draft 1" and "What changed from draft 2" give each answer. Logan has not yet seen it.

Labels as in earlier rounds:
- **MEASURED:** a run's own output, with its log.
- **COMPUTED:** arithmetic from labelled inputs.
- **READ:** a named record, with its place.
- **READ (relayed):** a message from cft-fp256's lead, filed verbatim in the ledger's `relayed\`. It is the sender's word, and cft-debris has not checked it.
- **ESTIMATE**, with its basis and its range; **BELIEVED**; **INFERRED.**

## The question, in Logan's words

- **His goal** (2026-11-12): "a simulation capable of realtime (or slightly faster) simulation on a consumer card, so a 24x7 sim could run on a local box here for long run tests, validating itself with the open datasets update intervals, scaling tracked objects as the main scaling parameter presumably. High performance cards like the MI300X could then be used for higher density or faster/concurrent runs"
- **The week's plan** (ledger `plans\week-2026-11-30.md`) names this round: "**2. DEBRIS-N: how many objects the RTX 5060 Ti carries in real time.** Tuesday to Friday. This is Logan's main scaling parameter."
- **Logan approved that plan** with its six defaults on 2026-11-30 at 06:30:07: "Approve defaults". Three of those defaults shape this round:
  - decision 1: "DEBRIS-M's close, then DEBRIS-N", with "N's own plan still comes to Logan before dispatch";
  - decision 2: "the seed's 2,687 real objects, plus copies moved along their orbits. No download";
  - decision 3: "the RTX 5060 Ti in `cft-gpu`, under cft-fp256's lock, as in J and M", with "the lead names the hours a day ahead, and measures and states the desktop's load with each run".

## What DEBRIS-N is for

DEBRIS-D laid out the GPU route as four milestones (`studies\DEBRIS-D-architecture.md`, Q8). DEBRIS-I and DEBRIS-J built M1 and M2: M1's force model as a cft program, and the same program on the RTX 5060 Ti, bit for bit with libcft's software executor. DEBRIS-M was the first try at M3, the 24/7 loop, carrying the catalogue's 2,687 objects for 60 hours. None of them measured the number Logan named as the main scaling parameter: **how many objects the card keeps in real time.** DEBRIS-N answers that, and only that:
1. **Q-N1, capacity:** with each step split into calls under the 1,000-ms rule, what is the largest population the card carries at 1.0 times real time, and at 1.1 times ("or slightly faster"), at binary64 and at binary256?
2. **Q-N2, correctness at scale:** at every population, are the card's lanes still bit for bit with the software executor's, whatever chunk of the step they ran in?
3. **Q-N3, steadiness:** does the card hold its rate for an hour at the population it carries at 1.1 times real time?

It does not run the 24/7 service at the new size, check anything against CelesTrak, add real objects, or change the program, cft-fp256 or the card's backend.

## What DEBRIS-N starts from

### DEBRIS-J's rates on the card (READ, `studies\DEBRIS-J-build.md`, at `19bb107`)

- **J2's X at s = 1,** the median of 3 runs of each format's best batch, in object-seconds a second: 233,407.4 at binary64 (233,236.6 to 233,704.4) and 134,394.9 at binary256 (134,252.7 to 134,434.1). X = B × 15 s × s × the timed calls / the timed wall time.
- **X levels off at 2,048 lanes, the chunk.** "A launch costs about the same at any lane count up to 2,048", and at binary256 the 2,048-lane and 8,192-lane batches tie.
- **The 2,048-lane call** took 138.67 ms at binary64 and 239.68 ms at binary256 in J0c.
- **The three 32,768-lane runs were stopped by the 1,000-ms rule** after one timed call each: 2,163.9, 2,555.0 and 3,667.3 ms, "16 chunks at 135 to 229 ms a chunk".
- **J3 carried the catalogue's day** of 2,687 objects at 57.6 times real time at binary64 and 33.4 times at binary256.
- **What J left open** (its section 10): "The capacities extrapolate past the 8,192 lanes J2 ran validly." A real-time service of about 233,000 objects at binary64 "would make about 114 launches a step. Under the 1,000-ms rule, the driver would have to split a step into calls of at most about 7 chunks, which j_run does not do" (COMPUTED there from J0c's and J2's call times).
- **The card** (J's device line, `studies\DEBRIS-J-build.md` section 4): 36 multiprocessors and 16,283 MiB.

### The chunk rule (READ, `studies\DEBRIS-J-plan.md`, "cft-fp256's `hip:N` at `9e8ff270`", from `host\src\backend_hip.cpp`)

- A program's lanes run in chunks, one launch a chunk. A handle's chunk starts at 2,048 lanes and is capped at `kmax`, 2,728 for this program at both formats (the pool costs 260 bytes a slot a lane whatever the format), so it cannot double past 2,048.
- **After a launch over 250 ms the next chunk is halved,** down to 8 lanes. After one under 62 ms it is doubled, only while twice it is at most `kmax`. The handle keeps its chunk from call to call.
- **So at binary256 the chunk sits close to its edge:** a 2,048-lane launch took 239.68 ms in J0c, 4% under 250 ms (COMPUTED). One launch over 250 ms would halve the chunk to 1,024 lanes. A smaller launch takes nearly as long as a full one. J2's 512-lane batches took 0.97 and 0.96 of a 2,048-lane call's time at binary64 and binary256 (COMPUTED from J2's table). DEBRIS-M's 639-lane launches took about 113 to 131 ms at binary64 and 194 to 205 ms at binary256 (COMPUTED: piece 0's two-launch calls less J0c's 2,048-lane call). So the rate would fall to about half, and a launch of about 230 ms never drops under 62 ms to double it back (INFERRED).
- DEBRIS-M's pieces were each a fresh process, so a halving could have lasted one piece at most. A long-running driver keeps one handle, and with it any halving.

### DEBRIS-M's weekend (READ, the ledger's `debris-m\` and `lead.md`, 2026-11-28 to 2026-11-30)

- **The base:** `debris-m\gpu-base\wk1\`: the 2,687 objects of seed 1 at T_s = 2026-11-28 01:00:00 TDB (3,718,800 s on M1's axis), as `base-fp64.init.bin` and `base-fp256.init.bin`. `lanes.json` gives 210 scratch slots a lane, 8 and 32 bytes a slot.
- **The first piece's records** (`debris-m\gpu\wk\wk\out\`): the 40 steps from T_s, at s = 1, depth 512, `--keep-every 40`, `--warmup-lanes 8`, `--abort-ms 1000`, with no mark. Their images are `program-d7-fp64.cftp` (`b7be3a3dba3068a363bbfbff42370294ddab5cfed38c5d32175732069ce63d23`) and `program-d7-fp256.cftp` (`e0ea920af60138105d10d225a574d5eec4e3e153ba250df613e0f06849413f5d`), by their provenance records:
  - G64's `p0000.a01.seg.bin` (`f2fb0b4284faf6ce61b4aecdea9468e8d018516cde50493f9bcf68c431685fae`, 153,167 bytes);
  - G256's `p0000.a01.seg.bin` (`da0f37a5acb0d2a2ca3b61a15874448b7bae822ddba0a8a56b7920774c3721a3`, 604,583 bytes).
  - Their calls, each two launches of 2,048 and 639 lanes, took 252.0 to 269.4 ms at binary64 and 434.0 to 444.8 ms at binary256.
- **The desktop's use slows the card's calls.** Four spells of aborted calls hit the weekend's G tracks, with calls up to 53,034.8 ms. Before the first, second and fourth, another holder had 13,593 to 13,603 MiB of the card (READ, `studies\DEBRIS-M-report.md`). Logan said of the first two: "*Yes that usage was my doing the other night." How his use slowed them is not measured.

### The desktop and `cft-gpu` (MEASURED by the lead, 2026-11-30 at about 07:05)

- **The desktop:** 63.8 GiB of memory and 12 logical processors (`Win32_ComputerSystem`); 225.5 GB free on C:.
- **WSL:** Logan's `.wslconfig` gives the VM `memory=48GB`, `processors=12` and `swap=8GB`. In `cft-gpu`, MemTotal was 49,335,452 kB and MemAvailable 47,529,404 kB; its root had 888G free.

## The design, and why

**Two phases, as DEBRIS-J's and DEBRIS-M's were,** because no agent touches a GPU or WSL:
- **Phase 1, DEBRIS-N's:** the driver, the copies, the stage, the harness and the analysis, built and tested on the desktop's software executor, with gate N0's desktop half, and a hand-off naming each command the lead runs.
- **The lead's card work:** N0's card half, then N1, N2 and N3, each under its bookings and inside cft-fp256's lock.
- **Phase 2, DEBRIS-N's:** the comparisons, the replays, the analysis and the build report.

**The driver is DEBRIS-J's, with two additions.** `tests\n_run.c` is a copy of `tests\j_run.c` (MIT, cft-debris's own) that adds:
1. **`--chunk C`:** each segment's `cft_program_run_ex` is split into calls of at most C lanes, in lane order. Each call takes its own slice of the scratch, the lane flags and every per-lane buffer. The segment's flags and bus are the OR of its calls'. Every call is timed and held to `--abort-ms`. In run mode each segment's line gives its calls, their summed time and its largest call; in rate mode the calls are kept in memory (below).
2. **`--reopen-slow F`:** after a call that takes more than F times the median of the run's first 16 timed calls, the driver frees the program, closes the device, opens it again (the same artifact, depth and device check), reloads the image and makes the warm-up call again (the first W lanes, discarded) before its next call.
   - No reopen is made before the run's 16th timed call, while the median is not defined. The median stays the first 16's.
   - The reopen's open, load and warm-up times count in the run's wall time. The warm-up after a reopen is held to the 1,000-ms rule, like every call after the process's first.
   - Each open's captured text is kept: `PREFIX.open.txt` for the first, `PREFIX.open.<k>.txt` for reopen k.
   - A test option, `--reopen-every K`, forces a reopen after every K calls.

With neither option it must write j_run's bytes exactly. The lane states live on the host between calls, so neither a split nor a reopen should change a bit (BELIEVED); N0 tests both.

**Rate mode keeps its own log in memory.** j_run's rate mode prints no segment lines, so that no write falls in the timed region. n_run keeps every call's record (its segment, its chunk, its lanes, its wall time, and whether a reopen followed) and every reopen's (its open, load and warm-up times) in memory, and writes them as `PREFIX.calls.tsv` after `TIMED_DONE`. N3's 10-minute rates and every count of slow calls and reopens come from that file.

**Calls of 2,048 lanes, one chunk each** (the week's plan). J2 found multi-chunk calls no faster: 8,192-lane batches tie with 2,048 at both formats. A call of one chunk stays well under 1,000 ms: about 139 ms at binary64 and 240 ms at binary256 (J0c). Every population is a whole number of chunks, from 8,192 (4) to 262,144 (128).

**The reopen guards the chunk.** At binary256 a launch runs 4% under the 250 ms that halves the chunk (above). A halved chunk would roughly double every later call, and the handle would never recover. With `--reopen-slow 1.6`, a call that takes 1.6 times its run's median is followed by a new handle, whose chunk starts again at 2,048. Every call is 2,048 lanes, so the call after a launch over 250 ms is already two launches of 1,024 lanes, about 1.9 times a full call, and the trigger catches it. The call whose launch went over 250 ms is itself well under 1.6 times (INFERRED from the launches above). So a halving costs one call at about 1.9 times, then a reopen. The reopens are counted and reported; more than one in 100 calls flags the run as a reopen storm, which is reported, not voided. Decision 5 is whether to use it.

**The population: the seed's 2,687 objects, then copies moved along their own orbits** (the week's decision 2):
- **Lane L** carries object i = L mod 2,687, copy c = ⌊L / 2,687⌋. Copy 0 is the object itself, from DEBRIS-M's base, bit for bit.
- **Copy c ≥ 1** starts at T_s on the object's osculating two-body orbit, its mean anomaly moved by c × 2π / 98.
  - The osculating elements come from the object's binary64 state, with M1's GM. Kepler's equation is solved by Newton's method to convergence, and the state is rebuilt in binary64.
  - Its lane params, bc among them, are the object's own. Its binary256 state is its binary64 state, widened exactly.
  - An object whose osculating e is below 1e-6 has no well-defined perigee. Its copies are its state rotated about its angular momentum vector by c × 2π / 98, the same move for a circular orbit. DEBRIS-N reports how many objects take this branch.
  - The object and its 97 copies, 98 in all, cover 2,687 × 98 = 263,326 lanes, enough for 262,144 (COMPUTED).
- **The populations are nested:** each size's lanes are the first lanes of every larger size. So any lane run at two sizes must give the same bits at both.
- **The copies are made once, on the desktop,** by `tests\n_copies.py`. They are staged as one file of binary64 states, 97 × 2,687 × 48 bytes = 12,510,672 bytes (COMPUTED), with its SHA-256.
  - The harness builds each size's INIT inside `cft-gpu` from the base and that file, as J2 tiled its batches there, so nothing of hundreds of megabytes is staged.
  - The desktop computes the SHA-256 the same INIT must have, streaming it without storing it. The card's run checks it before loading.
- **The copies are synthetic objects.** They are never compared with the catalogue, and they never leave the ledger.

**What each run holds in memory** (COMPUTED): the driver keeps four lane buffers (INIT, the current state, the state before the segment, and the call's output), each N × 210 × esz bytes.
- At 262,144 lanes that is 1.76 GB at binary64; at 131,072 lanes it is 3.52 GB at binary256.
- Each kept record is N × (7 × esz + 1) bytes. N3's seven at binary256 come to about 190 MB (COMPUTED at its ESTIMATE of 120,832 lanes).
- All of it is well under `cft-gpu`'s 47 GiB.
- In rate mode j_run allocates its record buffer for every segment of the run, not only the kept ones (`tests\j_run.c` line 501). N3's at binary256 is about 7.6 GB of virtual memory (COMPUTED: 280 segments × N × 225 bytes at 120,832 lanes), of which only the kept records are written.
- **The host's copies are in the timed region.** j_run copies the whole population twice a step (`pre` and `cur`): 2 × N × 210 × esz bytes, 1.76 GB a step at 131,072 lanes and binary256 (COMPUTED). At 5 to 20 GB/s (ESTIMATE; this host's copy rate is not measured) that is 0.09 to 0.35 s of a step of about 14.6 s, 0.6 to 2.4%. N1's large runs measure it with everything else, and N2's ladder allows for it.
- The INIT files, kept for the record, total at most about 6.3 GB across the round's runs (ESTIMATE, at the sizes below, each size's INIT kept once), against 888G free.

**Rates are measured on a quiet card and a quiet desktop:**
- `rtx5060ti` and `wsl-cft-gpu` are booked `exclusive`, and the desktop `sensitive` beside them, in windows named to Logan a day ahead (the week's decision 3).
- **The card's own reading:** `nvidia-smi --query-gpu` in `cft-gpu` before and after each run, within J2's thresholds (`--mem-max-mib 64 --util-max 10`), re-read at idle in the first window.
- **The other load is measured and stated with each run,** apart from the run's own:
  - **the card's memory:** `nvidia-smi` in `cft-gpu` reads the card's memory in use every 10 s. After the warm-up the run's own use is fixed, so any more is another holder's;
  - **the card's engines:** Windows' per-process GPU counters (`\GPU Engine(*)\Utilization Percentage`) give each process's use of the 5060 Ti's adapter, so the WSL VM's share, which is the run's, is separated from every other process's.
    - They are read every 10 s by a PowerShell `Get-Counter` call that expands its wildcard again at each sample. `typeperf` expands it once, at its start, and misses any process started later (plan-verifier-N's test).
    - The lead finds the adapter among the counters' instances, and checks that the WSL VM's compute use shows under one process, by its activity during N0's first card run;
  - **the desktop's processors:** the same sampler reads Windows' per-process counters (`\Process(*)\% Processor Time`), separating the WSL VM's process from the rest, and lists the processes at each sample;
  - **a baseline:** 10 minutes of the same samples at the start of each window, before any run;
  - **spikes shorter than 10 s** show only in the run's own calls file, which is their evidence.
  - Each run states, over its timed region, the other processes' GPU use and processor use (median and largest), and the card's memory beyond its own.
- **The 1,000-ms rule:** after the process's first call, any call over 1,000 ms stops the run (exit 6). An N1 or N2 run so stopped is void, and repeats once. A stopped N3 run reports its R over the part it flew, labelled partial, and repeats once in Thursday's reserve window.

**Certificates are built for, not implemented,** as in DEBRIS-J. Each run's provenance record binds the image, the runs, the INIT, the copies file, the build, the device line, the depth, s, C, F and every output's SHA-256.

## The gates

Every criterion below is fixed before the data, and the code asserts it. A control that fails as specified is reported as failed.

**N0, the driver and the stage** (its desktop half is DEBRIS-N's, phase 1, software executor only; its card half is the lead's):
- **(a) No change without the options:** with neither `--chunk` nor `--reopen-slow`, n_run writes j_run's output bytes exactly, on I1's 32 cases at s = 40 and on 64 lanes of DEBRIS-M's base for 40 steps at s = 1.
- **(b) The split changes no bit:** on the desktop, at 4,096 lanes of the population for 40 steps at s = 1, `--chunk` at 2,048, 1,000 and 7 gives the unsplit run's records byte for byte, at binary64 and binary256. On the card, 8,192 lanes at `--chunk 1024` and `--chunk 2048` give the same records.
- **(c) A reopen changes no bit:** `--reopen-every 3` on the desktop at 4,096 lanes, and `--reopen-every 16` on the card at 8,192 lanes, give the same records as no reopen, at both formats.
- **(d) The copies:** `n_copies.py` holds every copy to its definition in code:
  - the rebuilt state's two-body energy equals the object's within 1e-9 relative, and its angular momentum vector differs from the object's by at most 1e-9 of its length;
  - its phase has moved by c × 2π / 98 within 1e-9 rad: the mean anomaly where e ≥ 1e-6, and the angle between the object's and the copy's positions about the angular momentum vector where e < 1e-6, which needs no node;
  - the exact widening is checked by decoding each binary256 state back to the same binary64 value.
- **(e) The stage:** each INIT built in `cft-gpu` has the SHA-256 the desktop computed for it, and lanes 0 to 2,686 equal DEBRIS-M's base byte for byte.
- **(f) The build and the device,** as J0: libcft from the `9e8ff270` archive, every source's SHA-256 printed, the device line naming the RTX 5060 Ti, `cft_caps` giving backend `hip` and `seq_features` 0x7ff1f, and both images loading at depth 512.

**N-anchor, the weekend's first piece:** in each format's first N1 run, lanes 0 to 2,686 at the 40-step boundary equal DEBRIS-M's G64 or G256 `p0000.a01.seg.bin` byte for byte: states and lane bytes. Same image, base, runs, depth and s, so the split and the larger population must change nothing.

**N-nest, the populations agree:** at each format, every lane present in two runs of that format equals itself at every boundary both runs kept, byte for byte. Every run starts at T_s and keeps the 40-step boundary, so every lane of every smaller run is compared there with every larger run.

**N-draw, the card against the software executor:**
- In each run of N1 to N3, 16 lanes drawn with `random.Random(20261202)` before the run, plus lanes 0, 2,047, 2,048 and N − 1, are replayed on the desktop by n_run with no artifact and no split.
- Each must equal the card's lane at every kept boundary, bit for bit.
- **Marks:** each is counted by format, run and lane, and replayed by the interpreter on the desktop, as in DEBRIS-J. A gate's criterion is evaluated only on states that are unmarked or replayed equal.

**Controls, each of which must fail:**
- **C-N1, a planted ulp:** a desktop replay of one copy lane with its x one unit in the last place up at binary256. N-draw must report exactly that lane, from the first boundary on.
  - **The lane, by a rule fixed before the data,** as DEBRIS-M's C-M3: the first copy lane from lane 2,687 up whose plant survives the first 40 steps on the desktop's executor, by one-lane runs planted and not. A plant can be rounded away (DEBRIS-M's `tests\m_stage.py`, `cm3_lane`), so the rule probes until one survives.
- **C-N2, a swap across a chunk edge:** the comparison run against a copy of one card record with lanes 2,047 and 2,048 swapped. It must report both lanes at that boundary.
- **C-N3, the abort:** a card run at 8,192 lanes with `--abort-ms 1` must stop after its first timed call, exit 6, with its provenance ABORTED.
- **C-N4, the device:** `--expect-device` naming another card stops the driver before any image loads (exit 5), as in J0.
- **C-N5, the stage:** an INIT built in `cft-gpu` with one copy's state one unit in the last place off must fail its SHA-256 check before the driver starts.
- **C-N6, the nest:** N-nest run against a copy of a larger run's record with one state byte flipped must report that lane.

## The measurement (fixed before the data)

**The statistic:**
- R = the timed region's steps × 15 s / the timed region's wall time. The timed region runs from the first call after the warm-up to the last call's end, as J2's X.
- X = N × R, in object-seconds a second, comparable with J2's.
- **Real time** is R ≥ 1.0; **"slightly faster"** is R ≥ 1.1.

**N1, the sweep** (one run a configuration):
- **Sizes:** 8,192, 16,384, 32,768, 65,536, 131,072 and 262,144 lanes, at binary64 and binary256, in that order.
- **Flights:** one hour from T_s (240 steps, 6 records), unless its projection exceeds 20 minutes of wall time; then 10 minutes (40 steps, 1 record).
  - The projection is N × the flight / J2's X for the format.
  - So the hour is flown up to 65,536 lanes at binary64 and up to 32,768 at binary256 (COMPUTED).
- **Each run:** s = 1, depth 512, `--chunk 2048`, `--keep-every 40`, `--warmup-lanes 8`, `--abort-ms 1000` and `--reopen-slow 1.6` (decision 5), in rate mode.
- **The stop rule:**
  - a format's sweep stops after its first size with R below 1.0;
  - a size is not started if the R just measured, times that size over this one, is below 0.8.
  - At J2's rates the second rule leaves out 262,144 lanes at binary256: about 0.51 times real time (COMPUTED).

**N2, the bracket** (10 minutes of flight a run):
- **The projection:** R is projected between the two measured N1 sizes around the target, taking 1/R as linear in N, which it is if X is constant (INFERRED). N1's large runs carry the host's copies, so the projection does too, as far as they scale with N.
- **The 1.1 ladder:** at each format, first the largest multiple of 2,048 whose projected R is at least 1.1. If its measured R is below 1.1, the next size down is the largest multiple of 2,048 at most 96% of the size before it, for at most two steps. The ladder stops at the first size measured at R ≥ 1.1.
- **The 1.0 run:** then one run at the largest multiple of 2,048 whose projected R is at least 1.0. If it measures below 1.0, the 1.0 capacity is the largest size measured at R ≥ 1.0 in N1 or N2.
- **At J2's rates** (ESTIMATE): at binary64, 210,944 lanes for 1.1, then 200,704 and 192,512 if needed, and 231,424 for 1.0; at binary256, 120,832, then 114,688 and 108,544, and 133,120.
- So N2 is 4 runs at least and 8 at most.
- **If all three ladder sizes measure below 1.1,** N3 runs at the largest size measured at R ≥ 1.1 in N1 or N2. The report then says that the 1.1 capacity lies below the ladder's last size, unmeasured, and states the gap between N3's size and the ladder's.

**N3, the hour** (one run a format):
- At each format, the largest size measured at R ≥ 1.1 in N1 or N2.
- It flies the fewest whole 10-minute pieces that fill 60 minutes of wall time at its measured R.
- **Its runs file holds two runs:** the first hour's bank for 240 segments, then the second hour's bank and shared values for the rest. The stage carries both hours. Every flight of N1 and N2 fits in the first hour's run.
- **Reported:** R in each 10 minutes of wall time, from the calls file, its least and its trend, the reopens, and the card's temperature and clocks from `nvidia-smi` every 60 s.

**What is reported, for each format:**
- the largest size measured at R ≥ 1.0 and at R ≥ 1.1, each with its run's R and X;
- every run's R, X, calls, reopens and largest call;
- the desktop's and the card's other load over each run;
- X against J2's, a ratio of rates.

A capacity is a size the card was run at, never an interpolation. The bracket's projections only choose N2's sizes. The report says "the loop steps N objects at R", not "a service carries N": R is the stepping loop's own rate, free-running, without a service's pacing, output or checks.

**Validity, for every run:**
- the device line equals N0's;
- the INIT's SHA-256 equals the desktop's;
- `nvidia-smi` is within the thresholds before and after;
- the card's memory beyond the run's own never exceeded 64 MiB in a 10-second sample. The run's own is read again after each handle's warm-up, so a reopen sets a new baseline. A sample taken during a reopen reads less, never more, so it cannot void a run.
- A void run repeats once. A run void twice is reported as void, and its size counts as not carried.

## The cost

**The card's time** (ESTIMATE; COMPUTED from J2's X, each run's flight times N over X):

| part | binary64 | binary256 | in all |
|---|---|---|---|
| N0's card half: the build, the device, (b), (c), C-N3, C-N4 and C-N5 | | | about 25 min (ESTIMATE: the build as J0's, and (b) and (c) at 8,192 lanes for 40 steps) |
| N1: the sweep | 2,906 s | 2,414 s | 88.7 min |
| N2: the bracket, 4 runs (8 at most) | 1,137 s (up to 2,148 s) | 1,134 s (up to 2,130 s) | 37.8 min (up to 71.3) |
| N3: the hour | about 63 min | about 63 min | about 126 min |
| each run's own overhead | | | about 20 min (ESTIMATE: up to a minute a run for its INIT, hash, start and readings, over about 26 to 30 runs) |
| **all** | | | **about 5.0 hours (up to 5.7)** |

- N1's runs, at binary64: 126.4, 252.7, 505.4 and 1,010.8 s for the hour at 8,192 to 65,536 lanes, then 336.9 and 673.9 s for 10 minutes at 131,072 and 262,144.
- At binary256: 219.4, 438.9 and 877.7 s for the hour at 8,192 to 32,768, then 292.6 and 585.2 s for 10 minutes at 65,536 and 131,072.
- **The windows** (decision 3):
  - a day window of 4 hours holds N0's card half, N1 and N2 with their overhead, about 2.9 to 3.5 hours (COMPUTED from the rows above);
  - an evening window of 2½ hours holds N3, about 2.1 hours;
  - Thursday's reserve window of 3 hours holds one repeat of a stopped N3 run, or the card's work after a failed N0 and DEBRIS-N's fix.
- Decision 6 caps the card at 6 hours, with a cut order.

**The desktop:**
- DEBRIS-N's phase 1: ESTIMATE about 30 CPU-minutes, from DEBRIS-J's phase 1 (27.1 CPU-minutes by cycles, plus about 3.6 unmetered);
- phase 2: the replays are 20 lanes over the 17 runs' 2,560 steps, at most 51,200 lane-steps; at about 3.2 ms a lane-step at binary256 (DEBRIS-I's I5 at one worker) that is under 3 CPU-minutes (COMPUTED);
- the analysis is small.

**No download and no CelesTrak request.**

## The timeline

| when | who | what |
|---|---|---|
| Monday 2026-11-30 | the lead | this plan, its checker and plan-verifier-N |
| Tuesday | the lead | the plan to Logan; on his word, Phase 0 and the dispatch; the card's windows named to him for Wednesday |
| Tuesday | DEBRIS-N, phase 1 | the driver, the copies, the stage, the harness, N0's desktop half, the hand-off |
| Wednesday, a day window of about 4 hours | the lead | N0's card half, N1 and N2 |
| Wednesday, from about 17:30, an evening window of about 2½ hours | the lead | N3, as one command started by 18:00 |
| Thursday morning, a reserve window of about 3 hours, only if needed | the lead | a repeat of a stopped N3 run; or, if N0's card half failed on Wednesday, the card's work after DEBRIS-N's fix |
| Thursday | DEBRIS-N, phase 2; verifier-N | the comparisons, the replays, the analysis and the report; the verification |
| Friday | the lead | the merge, merge-check-N and the record; the push on Logan's word; the weekend's question (the week's decision 4) |

## The shape

| who | job | model | when |
|---|---|---|---|
| the lead (this session) | Phase 0; the card's build and every card run, under the bookings and the lock; the samplers; files each message; merges; the round's record | Opus | throughout |
| plan-verifier-N | check this plan before Logan sees it | Sonnet | now |
| DEBRIS-N | phase 1: `n_run.c`, `n_copies.py`, `build_n.sh`, `n_harness.py`, `n_gpu.sh`, N0's desktop half and the hand-off; phase 2: the comparisons, the replays, the analysis and the build report | Opus (decision 1) | after Logan's approval |
| verifier-N | disconfirm the build, its gates and the card's records | Sonnet (decision 1) | when DEBRIS-N reports |
| merge-check-N | check any narrowing the lead makes at the merge | Haiku | after verifier-N, if the lead narrows anything |

## Phase 0: the lead, before dispatch

1. **DEBRIS-M is merged and committed,** so that DEBRIS-N reads `tests\m_*.py` and `studies\debris-m\` as committed.
2. **Ask cft-fp256's lead,** by cross-session message, and file the answer in `relayed\`:
   - (a) whether the chunk's halving after a launch over 250 ms can be held off by any setting, or only by a new handle. The lead reads `backend_hip.cpp` first, so the question is specific;
   - (b) their card windows on Wednesday;
   - (c) whether hour-long runs of the 5060 Ti under their lock suit them.
3. **The archive:** `tools\cft-fp256-9e8ff270.tar` is DEBRIS-J's and is reused, its SHA-256 checked again.
4. **Ledger files:** `DEBRIS-N.md` and `verifier-N.md`, headers only, and the folder `debris-n\`.
5. **The TimeSheet:**
   - a desktop `notice` for phase 1;
   - after the hand-off, `rtx5060ti` and `wsl-cft-gpu` `exclusive` with the desktop `sensitive`, in the windows named to Logan.

## Dispatch

- **The prompt:** a dispatch note and the agent's brief, followed verbatim by three sections of this plan: "Dispatch", "Rules every brief carries" and "READY". A script writes the prompt from this file. After dispatch, `dispatch\check_prompts.py` checks the prompt against the harness's transcript.
- **The test escalation:** each agent sends one as it starts:
  - it writes `test escalation from <name>` in its own ledger file;
  - it sends the same words to the lead (SendMessage to `main`);
  - the lead replies "received" and records the round trip in `lead.md`.
- If no test escalation arrives within ten minutes of a dispatch, the lead reads that agent's ledger file and says so in `lead.md`.
- **DEBRIS-N runs in two phases:**
  - Phase 1's final message is its **hand-off.**
  - The lead files it and runs the card's work in this order: N0's card half, with its controls first; N1; N2; N3.
  - If a card run fails, the lead resumes DEBRIS-N with the failing log. DEBRIS-N fixes it on the desktop and hands off again.
  - When the card's records are in the ledger's `debris-n\gpu\`, the lead resumes DEBRIS-N for phase 2. Phase 2's final message is DEBRIS-N's report.
- **Ending its turn ends an agent's run,** and its final message becomes its report or hand-off. A later message from the lead resumes it.

## Rules every brief carries

These come from three places: Logan's standing rules (carried from cft-fp256 and cft-rebound, 2026-09 to 2026-11), canonical ParcelRound, and the rulings of rounds DEBRIS-B to DEBRIS-M.

- **The ledger** is `C:\Users\logan\source\repos\cft-debris-ledger\`.
  - One file per author, append only: this round adds `DEBRIS-N.md` and `verifier-N.md`. Correct an entry by appending beneath it.
  - Every heading's time comes from `date`, never from memory.
  - Read `lead.md` before starting, before resting anything on another study's number, and before the final report. Verifiers read `lead.md` only, and the files it points them to.
  - **Escalation:** write the entry first, then message the lead (SendMessage to `main`). Never end your turn to wait, except at the end of a phase. No agent messages another session.
  - Write an entry only when it would change another agent's work or the lead's, never for progress.
  - **Scratch:** your own folder, `C:\Users\logan\source\repos\cft-debris-scratch\<name>\`. Read no other agent's scratch.
  - **Data kept out of the repository:** `cft-debris-ledger\debris-n\`, for every output that names an object or holds a state, the copies file among them.
- **Read-only, except your own outputs and scratch.**
  - cft-rebound, cft-fp256 and the TimeSheet are other sessions' live repositories. Read their files; in git, use only `git -C <repo> log` and `git -C <repo> show`. Never write in them, never run `git status` there, and never run a bare `git stash`.
  - In the TimeSheet you may run `timesheet.py check` and `list`, which only read.
  - cft-fp256 is Apache-2.0. Extract and build its archive only in your scratch.
  - In cft-debris, write only where your brief says. Commit nothing: the lead commits after verification.
- **The repository is public and MIT.**
  - Every source file you write carries a header naming cft-debris and the MIT licence.
  - Copy no third-party source or data into the repository: no cft-fp256 code, no image or bank, no gravity, DE421 or Earth-orientation values, no frame table, no GP data.
  - **Per-object data stay out of the repository.** Logs in the repository name objects only by their index in DEBRIS-H's seed or by lane number, never by catalogue number, and carry hashes, counts and aggregates, never a state.
  - **No machine's address, home path or GPU bus** goes in the repository: write a run's root as `<root>`, and keep any log that names one in the ledger, with a copy for the repository that does not.
  - **No other session's paths are fixed in `tests\`:** the lock file, the toolchain's paths and the run folder in `cft-gpu` are parameters, which the lead gives.
  - This project's own earlier code is MIT, and may be reused with a note of where it came from.
- **No downloads, installs or package managers, and no requests to any data service.** CelesTrak in particular: no agent requests it. If another file would settle a question, ask the lead; each file needs Logan's approval.
- **No GPU, WSL, card or box.**
  - **The RTX 5060 Ti and `cft-gpu` are the lead's.** No agent opens a GPU, runs `wsl`, `nvidia-smi`, `typeperf` or `hipcc`, or connects to any machine. Every card run is the lead's, in its bookings and inside cft-fp256's lock, from commands you hand it.
  - Code meant for `cft-gpu` builds and runs on the desktop too, against the software executor, for testing. Scripts that run in `cft-gpu` use Python 3's standard library only.
  - The RTX 4070 is never used by anyone in this round.
- **Keys:** this round uses no keys and signs nothing. Never look in `~/.ssh`.
- **Timings: none on the desktop.** The desktop is shared, and desktop runs are functional tests. The round's timings are the card's, from the lead's runs in N1's, N2's and N3's windows.
- **At most 4 processes at once on the desktop,** counting every child process you start.
- **CPU budget** means the CPU time of the processes you start on the desktop, counted by cycles: `QueryProcessCycleTime` through Python's `ctypes`, divided by 2.5e9 cycles a second (BELIEVED), with `GetProcessTimes` beside it. DEBRIS-I's `tests\i_lib.py` does both, and may be reused.
- **Long jobs:** run them through the Bash tool, in the foreground with a timeout of at most 600000 ms or with run_in_background. Never use nohup, and never end your turn while one of your jobs is running.
- **C on the desktop:** put `C:\msys64\mingw64\bin` first on PATH and check that `gcc -dumpmachine` prints `x86_64-w64-mingw32`. libcft's Windows build line is `make -C host CC=gcc OS=Windows_NT TMP=/tmp TEMP=/tmp <targets>`. Reuse DEBRIS-J's `tests\build_j.sh` pattern.
- **C in `cft-gpu` (the lead's runs):** libcft by `make -C host HIP=1 HIP_PLATFORM=nvidia HIP_ROOT=/opt/rocm-7.2.4 HIP_ARCH=120 HIP_CUDA=<as DEBRIS-J settled it> libcft.a`, and the driver linked with the Makefile's NVIDIA libraries. A build script must refuse to run without those settings, and print them.
- **Python:** on the desktop, `C:\Users\logan\AppData\Local\Programs\Miniconda3\python.exe -I -B`, with numpy and mpmath; cftc and the interpreter run from the archive's `python\` folder in your scratch. Never run `py_compile` or anything else that writes `__pycache__` in the repository or the ledger.
- **Processes and files:** kill only processes you started, and only by PID. Delete only what you made, and never through a computed path.
- **Earlier studies' records are read-only.** Before your report, check all of these:
  - `sha256sum -c SHA256SUMS` run from `studies\` shows 32 OK;
  - `find studies/debris-a -type f | wc -l` gives 29;
  - `sha256sum -c MANIFEST.sha256` shows 54 OK from `studies\debris-b\`, 136 from `debris-c\`, 73 from `debris-d\`, 60 from `debris-e\`, 61 from `debris-f\`, 43 from `debris-g\`, 149 from `debris-h\`, 119 from `debris-i\`, 38 from `debris-j\`, 37 from `debris-k\` and 38 from `debris-l\`, and DEBRIS-M's count as its merge records it;
  - there is no `__pycache__` anywhere under `studies\`.
- **Host traps:**
  - **System32 before PATH:** from Python, a bare `bash` is the WSL launcher and a bare `timeout` is `TIMEOUT.EXE`. Start every program from Python by its full path, or through the Bash tool.
  - **MSYS `.exe` transparency:** writing a file `X` beside an existing `X.exe` writes to `X.exe`.
  - **CRLF:** any text-mode write from Python on Windows turns every newline into CR+LF. Write bytes, or open with `newline="\n"`, wherever a file's bytes matter. `cft-gpu`'s shell will not run a script with CR bytes.
  - **Backslashes:** write any script that contains backslashes with the Write tool, and write Windows paths in commands with forward slashes.
  - **`cd`:** use absolute paths, or `git -C`.
  - **`grep` and CR:** Git Bash's `grep` strips the CR at each line end unless given `-U`. Count CRLF with Python.
  - **Windows paths in `sha256sum`:** pass forward-slashed paths.
  - **Transcripts:** a harness task's `%TEMP%` output file is empty while the agent runs.
  - **Never start a process under `pythonw`,** or detached, on the desktop.
- **No helper agents.**
- **Your final message is your report,** or, for DEBRIS-N's phase 1, its hand-off. Its word limit is in your brief.
- **Before you report,** stop any background work you started. End with what you did not do, and with anything your brief got wrong.

## READY, stated before the first pass

READY applies to DEBRIS-N and to every verifier's verdict. Every load-bearing claim must rest on one of:
- a measurement, with its command and output;
- a fetched source, cited by URL;
- arithmetic from labelled inputs.

Otherwise it is stated as a limit, in terms of the behaviour it concedes. A claim's domain and quantifier are claims, and so is a figure's definition. A number carried over from an earlier study keeps its definition, or it is re-measured.

**From rounds DEBRIS-B to DEBRIS-M:**
- **Every control states its pass and fail criteria before the data, and the code asserts them.** A control that fails as specified is reported as failed, whatever replaces it.
- **Every agreement claim states its tolerance before the data,** with its basis. In this round the tolerance is zero: bit for bit, except gate N0(d)'s stated tolerances for the copies' construction.
- **A measurement with no pass condition states its statistics, its configurations and its sample before the data.** N1, N2 and N3 are such measurements.
- **Every log names the SHA-256 of the script that wrote it,** and the criterion that script asserted. Keep every version of a script that wrote a log, under a name carrying the first 12 hex digits of its hash. Never overwrite a log: number each run's log.
- **Every build prints the SHA-256 of every source it compiles,** and every load of an image prints the image's SHA-256.
- **An ESTIMATE names its basis and its range,** and is never added to a MEASURED figure without saying so.
- **A cause is claimed only when a run isolates it.** Otherwise it is inferred, and labelled so.
- **Every throughput figure names its configuration** (the format, the device and its line, N, C, the depth, s, F, the model) and the load beside it.
- **Every ratio of times says what it divides:** wall times or CPU times, rates or rates.
- **Every card run names its device by its line,** from `CFT_HIP_INFO=1`, and its build by `cft_build_id()`. A run whose line does not name the RTX 5060 Ti is void, whatever its bits.
- **Every mark is counted where it happens,** and replayed on the desktop by the interpreter before its lane is used.
- **No call on the card may run past 1,000 ms,** after its process's warm-up call. A run that does is stopped and reported, not continued.

**New in this round:**
- **A capacity is a size the card was run at,** with that run's R, never an interpolation.
- **Every comparison names both sides exactly:** the image's SHA-256, s, the depth, C, F, the device's line or the software executor, the runs, INIT and copies files' SHA-256, and the boundaries compared.
- **Every reopen is counted where it happens,** with the call that caused it, and its time stays in the run's wall time.

A verifier may reuse a run instead of re-running it only when all three of these hold:
- someone other than the author of the work made the run;
- its inputs are identical, file hashes included;
- the verifier re-runs from clean whatever it doubts.

The card's runs are the lead's, from DEBRIS-N's code. So their logs count as made by someone other than DEBRIS-N, but not as independent of DEBRIS-N's code.

Only a wrong answer sends work back: a false claim, a measurement or check that cannot fail, or code that does not build or does not do what its gate says it does. Everything else is a note the lead records, and a sentence that claims too much is narrowed at the merge.
- **Loop cap (Logan, 2026-10-15, carried through the lead's memory):** after three NOT READYs for narrowing reasons, the next pass blocks only on wrong answers.
- **Threat model (Logan, 2026-10-02):** each verifier's brief states one, and findings outside it do not reopen the loop.

## Logan's decisions (each default stands unless changed)

1. **Models:**
   - (a) **Opus for DEBRIS-N, Sonnet for verifier-N,** and Haiku for a merge-check, as in DEBRIS-J and DEBRIS-M;
   - (b) Sonnet for DEBRIS-N and Haiku for verifier-N.
   - Default: (a).
2. **The formats:**
   - (a) binary64 and binary256, as the week's plan named;
   - (b) binary128 too, which adds about a third to N1 to N3's card time (ESTIMATE, from J2's X at binary128 between the other two).
   - Default: (a).
3. **The card's windows:**
   - Default: on Wednesday 2026-12-02, a day window of about 4 hours for N0's card half, N1 and N2, and an evening window of about 2½ hours for N3, from about 17:30, with a reserve window of about 3 hours on Thursday morning, used only if a run must repeat.
   - N3's two runs are one command, which the lead starts by 18:00 and which goes on after it, as a long run may.
   - The lead names all three to Logan by Tuesday's close, with the desktop `sensitive` and otherwise idle in them, and its load measured and stated with each run (the week's decision 3).
4. **N3, the hour:**
   - (a) 60 minutes of wall time at each format, at its size measured at R ≥ 1.1;
   - (b) 2 hours at each format, which needs the evening window and Thursday's reserve window both;
   - (c) none.
   - Default: (a).
5. **The reopen after a slow call:**
   - (a) `--reopen-slow 1.6` in N1 to N3, with every reopen counted and its time in the wall time;
   - (b) no reopen, so that a halved chunk stays halved and is reported as measured.
   - Default: (a). The capacity is then the card's with a driver that renews its handle when a call slows, which is how a 24/7 driver would run it.
6. **Budgets and cuts:**
   - DEBRIS-N's phase 1: 5 hours of wall time and 40 CPU-minutes on the desktop. Its fixes after a failed card run: 2 hours and 15 CPU-minutes in all. Its phase 2: 2 hours and 15 CPU-minutes;
   - it messages the lead before passing any of these, and before any single desktop run it expects to pass 5 CPU-minutes;
   - **the card:** up to 6 hours of the lead's time for N0 to N3, in windows cft-fp256's lead has named free;
   - verifier-N: 3 hours and 25 CPU-minutes on the desktop, and up to 30 minutes of card time beyond the 6 hours, run by the lead at its request;
   - a merge-check: 25 minutes.
   - **If time runs short,** the lead cuts in this order: N3 at binary64; N2; N1's 262,144 lanes at binary64.
   - Default: these budgets, and this order of cuts.
7. **Several handles at once:**
   - (a) not in this round;
   - (b) a probe of about 15 minutes: 2 and 4 drivers at once on the card, each with its own handle and 8,192 lanes, at binary256.
   - Default: (a). One 2,048-lane launch is about 57 threads for each of the card's 36 multiprocessors (COMPUTED), so the card may have room the chunk rule leaves unused (INFERRED). Whether separate handles run at once on this card is not known.
8. **If the chunk caps the card:**
   - If N finds the capacity set by the 2,048-lane chunk, the lead sends cft-fp256's lead the measurement as a request about the chunk's cap.
   - Default: report it, and ask Logan before sending.

## Not in this round

- The 24/7 service at the new size. A weekend run is the week's decision 4, asked on Friday.
- More real objects from CelesTrak, any request to CelesTrak, and any check against the catalogue. The copies are synthetic.
- Several handles or processes on the card at once, unless decision 7 is (b).
- A degree-8 or degree-20 program, index tables, or any change to DEBRIS-I's program sources.
- The RX 7600, the RTX 4070, the Intel Arc A750 and the MI300X.
- Certificates written or audited (provenance records only).
- Any change to cft-fp256, its backend's chunk rule, its tools, its distro's toolchain, or its lock file.
- binary128, unless decision 2 is (b).

## Brief: DEBRIS-N

You are **DEBRIS-N** in cft-debris. You build the code that measures how many objects the RTX 5060 Ti carries in real time, test it on the desktop's software executor, stage the card's inputs, and hand off the commands the lead runs. Then, in phase 2, you compare and analyse the card's records and write the build report, `studies\DEBRIS-N-build.md`. You never touch a GPU, WSL or any machine but the desktop.

**Phase 1** (5 hours and 40 CPU-minutes, at most 4 processes):
1. **`tests\n_run.c`,** a copy of `tests\j_run.c` with the design's two additions, `--chunk` and `--reopen-slow` (with the test option `--reopen-every`), and rate mode's calls file.
2. **`tests\n_copies.py`:** the copies, as the design defines them, with gate N0(d) in its code; the copies file, its SHA-256, and the SHA-256 each size's INIT must have.
3. **`tests\build_n.sh`:** the `cft-gpu` build, as `build_j.sh` with n_run.c, and the desktop's software build for your tests.
4. **`tests\n_harness.py`,** standard library only where it runs in `cft-gpu`:
   - **stage:** the run folder, with `EXPECTED.sha256`: the two s = 1 images DEBRIS-M's pieces ran (by SHA-256), DEBRIS-M's base, the copies file, the runs files for every flight from T_s, and the controls' inputs;
   - **gpu-n0, gpu-n1, gpu-n2, gpu-n3:** the modes the lead runs, each a numbered log, each building its INIT inside `cft-gpu` and checking its SHA-256 first, taking the lock's path and the run folder as parameters, and running its card work inside `flock` on that lock, with `nvidia-smi` before and after each run and the card's memory every 10 s. N1's and N2's rules, and N3's length, are in the code;
   - **compare and analyze** (desktop, phase 2): N0 to N-draw's comparisons, the marks' replay, and the statistics.
5. **`tests\n_gpu.sh`:** the wrapper on the card's host, as `m_gpu.sh` is.
6. **N0's desktop half,** with C-N1 (its lane by the probe rule), C-N2 and C-N6 shown to fail on the desktop first.
7. **The hand-off,** your final message of phase 1, under 900 words: what you built, N0's desktop result, the staged folder with its `EXPECTED.sha256`, and every command the lead runs in `cft-gpu`, in order, with its ESTIMATE of card time and what it must print.

**Phase 2** (2 hours and 15 CPU-minutes): the lead resumes you when the card's records are in the ledger's `debris-n\gpu\`, with the samplers' logs beside them. Replay every mark first, then evaluate N0's card half, N-anchor, N-nest and N-draw, compute N1 to N3, and write the build report. Your final message then is your report, under 1,200 words: what you built, each gate's result, the measurements, what you did not do, and anything this brief got wrong. Label every figure.

**Start here:**
- this plan, and `lead.md` from its heading dated 2026-11-30 06:27 to its end;
- `studies\DEBRIS-J-build.md` and `DEBRIS-J-plan.md`, and DEBRIS-J's code: `tests\j_run.c`, `tests\j_harness.py`, `tests\build_j.sh`, `tests\j_gpu.sh`;
- DEBRIS-M's `studies\DEBRIS-M-plan.md` and its code `tests\m_gsvc.py`, `tests\m_lib.py`, `tests\m_stage.py` and `tests\m_gpu.sh`;
- the ledger's `debris-m\gpu-base\wk1\` and `debris-m\gpu\wk\wk\out\G64\` and `\G256\` (piece 0);
- cft-fp256 at `9e8ff270`, from the ledger's archive: `docs\HOSTAPI.md`'s GPU section from line 2239, and `host\src\backend_hip.cpp`'s chunk rule.

## Brief: verifier-N (completed when DEBRIS-N reports)

You are **verifier-N** in cft-debris. Your job is to disconfirm DEBRIS-N's build, its gates and the card's records, never to fix them. Edit no file outside your scratch. You never touch a GPU or WSL: any card run you need, the lead runs from your script.

**Threat model.** A wrong answer in DEBRIS-N's work:
- a check that cannot fail;
- a card run that did not run on the RTX 5060 Ti, or ran on a poisoned handle;
- a driver that differs from j_run.c beyond its two additions, or a split or a reopen that changes a bit unnoticed;
- a copy not as defined, or a population whose lanes are not the ones stated;
- a comparison made at different inputs, images, s, depths, chunks or boundaries, or against the wrong reference;
- a rate not as defined, measured outside its window, beside an unstated load, or with a void run counted;
- a capacity that is an interpolation, or a size never run;
- a mark not replayed;
- third-party data, an image, a home path, a GPU bus, a state or a catalogue number in the repository.

Findings outside this model are notes and do not reopen the loop.

**Attack these, in this order:**
1. **The driver:** diff n_run.c against j_run.c, and re-run N0(a) and N0(b) on the desktop at a chunk size of your own choosing.
2. **The copies:** rebuild 5 copies of your own choosing from their definition, independently of `n_copies.py`, and compare their bytes.
3. **The device and the windows:** every card log's device line, the samplers' load over each run, and the stop rules followed.
4. **N-anchor and N-nest:** recompute both for one format from the records.
5. **N-draw:** re-run 2 drawn lanes' replays of your own choosing.
6. **The controls** C-N1, C-N2 and C-N6: re-run them on the desktop.
7. **The measurement:** R and X from each run's own figures, the capacities against the runs, and the reopens.
8. **The repository:** no catalogue number, state, data value, home path, GPU bus or personal string in any file under `studies\` or `tests\`.

**Budget:** 3 hours of wall time and 25 CPU-minutes on the desktop, and up to 30 minutes of card time. Message the lead before passing either.

**Report:** your final message, under 1,200 words. Give each attack's verdict (confirmed, defect, or not determined) with its evidence. For every defect, give the exact passage and what it should say.

## What changed from draft 1 (plan-verifier-N's findings, answered)

plan-verifier-N's report is filed verbatim as `cft-debris-ledger\filed\DEBRIS-N-plan-verifier-N-report.md`. It found no blocker. The lead checked each finding at its source before answering it, and upheld every one but part of D10. The report is 1,683 words, against its prompt's 1,000, which is noted.

| finding | the lead's check | the answer in draft 2 |
|---|---|---|
| **D1:** N2's two projected sizes may measure just under 1.1, sending N3 to an N1 size up to half the capacity; the host's whole-population copies sit in the timed region | READ `tests\j_run.c`: `pre` and `cur` copied whole every segment | the host's copies estimated at 0.6 to 2.4% of a step at 131,072 lanes and binary256; N2's 1.1 ladder steps down by 4% at most twice, so N3 runs within about 8% of the 1.1 capacity, not at half of it |
| **D2:** C-N1's one-ulp plant can be rounded away | READ `tests\m_stage.py`, `cm3_lane` | C-N1's lane by a probe rule fixed before the data, as C-M3's |
| **D3:** the windows have no slack for each run's overhead, a repeat, or a failed N0 | COMPUTED from the cost table | windows of 4 and 2½ hours, a Thursday reserve window of 3 hours, each run's overhead estimated, and what moves if N0 fails |
| **D4:** the samplers read the run's own load, and cannot see second-long spikes | READ `studies\DEBRIS-M-report.md`: another holder had 13,593 to 13,603 MiB of the card in three of the four spells | the card's memory every 10 s in `cft-gpu`; Windows' per-process GPU-engine and processor counters, separating the WSL VM from the rest; a 10-minute baseline; the calls file for spikes under 10 s; a validity rule on another holder's memory |
| **D5:** one slow call voids an hour's run | READ the plan | a stopped N3 run reports a partial R, and repeats once in the reserve window |
| **D6:** rate mode prints no per-call lines; the reopen's first call and the median's first 16 calls are undefined | READ `tests\j_run.c`: segment lines only in run mode | rate mode's calls and reopens kept in memory and written after `TIMED_DONE`; a warm-up call after each reopen; no reopen before the 16th timed call; each open's text kept |
| **D7:** N3 crosses into the second hour's bank | READ DEBRIS-M's piece-0 provenance: one run in the hour's bank | N3's runs file holds two runs, with the second hour's bank staged |
| **D8:** N0(d)'s phase check fails for near-circular orbits | COMPUTED: the eccentricity vector's direction is ill-conditioned as e falls | energy and the angular momentum vector; the phase as the argument of latitude where e < 1e-6, with those copies made by a rotation |
| **D9:** rate mode allocates a record for every segment | READ `tests\j_run.c` line 501 | stated: about 7.6 GB of virtual memory at N3's binary256 size, of which only the kept records are written |
| **D10:** "a 1,024-lane launch takes nearly as long" is not in J2, which "measured only 2,048-lane chunks and multiples" | READ J2's table: it has 512-lane batches, 0.97 and 0.96 of a 2,048-lane call's time (COMPUTED) | upheld in part: J2 did measure 512 lanes, but the citation was loose. It now gives J2's 512-lane batches at both formats and DEBRIS-M's 639-lane launches |

**Its notes, adopted:** the report's wording, "the loop steps N objects at R"; a reopen storm flagged; the halving's first call missed by the trigger and the next caught, stated; `kmax` the same at both formats, stated.

## What changed from draft 2 (plan-verifier-N's re-check, answered)

plan-verifier-N's re-check is filed verbatim as `cft-debris-ledger\filed\DEBRIS-N-plan-verifier-N-recheck-report.md`. It found no blocker. It closed D1 to D3 and D5 to D10, and left D4 open on a new defect. The lead checked each new point against the plan's own text and upheld every one but the last. None changes a decision, the scope, a budget or the card's use.

| finding | the answer in draft 3 |
|---|---|
| **N-D1:** `typeperf` expands its wildcard once, at its start, so a process started mid-run is never sampled (its test with `ping`). This leaves D4 open | the samplers are a PowerShell `Get-Counter` call every 10 s, expanding again each time, with the process list. The lead checks in N0's first card run that the WSL VM's compute use shows under one process |
| **N-D2:** a halving's first slow call is described wrongly. Every call is 2,048 lanes, so the call after the launch over 250 ms is already two 1,024-lane launches, about 1.9 times | the passage now says so; the outcome, one slow call and a reopen, is unchanged |
| **Note:** the run's own memory changes with each handle | the baseline is read again after each handle's warm-up; a sample inside a reopen reads less, never more |
| **Note:** no fallback if all three ladder sizes measure below 1.1 | stated: N3 runs at the largest size measured at R ≥ 1.1, and the report says the 1.1 capacity lies below the ladder, unmeasured |
| **Note:** the argument of latitude is undefined for an equatorial orbit | N0(d) measures the angle between the object's and the copy's positions about the angular momentum vector |
| **Note:** the ladder leaves N3 up to about 8% under the 1.1 capacity | kept, and the report states the gap |
| **Note:** the windows fit between 07:45 and 17:50 only if the evening one starts by about 15:20 | not upheld as a limit: those hours are the box's standing windows, and the card has none. The evening window starts by about 17:30, and N3 runs as one command the lead starts by 18:00, a long run that may go on after it |

## What earlier rounds taught, applied here

- **A card's pace at one format says nothing about another** (the RX 7600 in DEBRIS-M's M2). N measures each format at each size.
- **The desktop's use slows the card** (DEBRIS-M's weekend, by Logan's word). N's windows are named to Logan a day ahead, and the desktop's load is sampled beside every run.
- **The runs worked when made from a staged folder with `EXPECTED.sha256`** (DEBRIS-G to DEBRIS-M). N's do the same, and build their INIT inside `cft-gpu` against a hash the desktop computed.
- **A unit in a plan is checked against the script's own reading** (DEBRIS-M's slip 5). N's flights are counted in steps of 15 s at s = 1, and records at 40 steps.
- **A control's plant can be too small to bite** (DEBRIS-I's C13). Each control here changes a lane's bits outright.

## The lead's slips so far

1. **The first text's own errors,** corrected by the lead on re-reading before its checker ran: the copies file's size (12,511,872 bytes for 12,510,672), "98 copies" for the object and its 97 copies, the replays' count of runs and steps, and a reopen test at every 3 calls on the card, where every 16 costs less.
2. **Two errors the lead's checker found** before plan-verifier-N saw the draft (`dispatch\check_plan_n.001.log`): a quotation of DEBRIS-J's section 10 closed with a full stop its source does not have, and N1's run at 32,768 lanes and binary256 was given as 877.8 s for 877.7.
3. **Draft 1's measurement and windows,** found by plan-verifier-N (D1 to D9):
   - N2 could miss the 1.1 capacity and send N3 to half of it;
   - C-N1 had no rule for a plant rounded away;
   - the windows had no slack;
   - the samplers read the run's own load;
   - one slow call voided an hour;
   - rate mode's per-call log was assumed;
   - N3's second hour was not staged;
   - N0(d)'s phase check failed for near-circular orbits;
   - rate mode's record buffer was left out of the memory account.
   - Draft 1 also cited J2's "0.96 to 0.97" loosely (D10).
4. **Draft 2's day window** was first given as 2.9 to 3.6 hours, for 2.9 to 3.5. The lead's checker found it (`dispatch\check_plan_n.004.log`).
5. **Draft 2's samplers by `typeperf`,** which miss a process started mid-run, and **its account of a halving's first call** (plan-verifier-N's N-D1 and N-D2).
