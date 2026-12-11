# DEBRIS-P: M1's full force model on the card, and how many objects each program carries in real time (the plan)

The plan of round DEBRIS-P in cft-debris, written by the project's lead. **Draft 1, 2026-12-08 evening,** written on Logan's word of 17:25:58: "Draft DEBRIS-P's plan with degree 20 at 4,096". No checker has run on it, and plan-verifier-P has not seen it.

Labels as in earlier rounds:
- **MEASURED:** a run's own output, with its log.
- **COMPUTED:** arithmetic from labelled inputs.
- **READ:** a named record, with its place.
- **READ (relayed):** a message from cft-fp256's lead, filed verbatim in the ledger's `relayed\`. It is the sender's word, and cft-debris has not checked it.
- **ESTIMATE**, with its basis and its range; **BELIEVED**; **INFERRED.**

**Names.**
- "M1" is the C propagator in `src\`.
- **Z** is M1's full force model as a cft program: degree 20, the 28 bands and radiation pressure with the conical shadow, in DEBRIS-O's layout LF, compiled for `sw:4096`. It is new in this round.
- **F** (degree 12, LF, `sw:2048`) and **S** (degree 8, L2, `sw:512`) are DEBRIS-O's programs, unchanged.
- "kmax" is `hip:N`'s largest chunk for a program: the pool's cap over (reach × 260 bytes), rounded down to a multiple of 8. "A launch" is one chunk's kernel; "a call" is one `cft_program_run_ex` from the driver.

## The question, in Logan's words

- **His goal** (2026-11-12): "a simulation capable of realtime (or slightly faster) simulation on a consumer card, so a 24x7 sim could run on a local box here for long run tests, validating itself with the open datasets update intervals, scaling tracked objects as the main scaling parameter presumably".
- **v1.0** (2026-12-01, 14:51:04): "Draft it, aim for the full M1 model on the card, the results of that can dictate how many objects and which formats." The plan to v1.0 (ledger `plans\v1.0.md`, approved 15:03:11, "Approve defaults") names this round: "DEBRIS-P: the full model on the card. This decides v1.0's size and formats."
- **Route 1** (2026-12-08): Logan sent the route B request at 17:09 ("Send as drafted"), and chose "Option 1 at 8,192" in cft-fp256's session at about 17:15 (READ (relayed), `relayed\2026-12-08-cft-fp256-lead-route-1-chosen-8192.md`).
- **This plan** (17:25:58): "Draft DEBRIS-P's plan with degree 20 at 4,096".
- **At 17:30** he said yes to asking cft-fp256 for a chunk that holds and a 1 GiB pool. They put both to him as one follow-up parcel after route 1's (READ (relayed), `relayed\2026-12-08-cft-fp256-lead-chunk-pool-not-tonight.md`). At about 17:35 he approved it: "Both in a followup", parcel G3G (READ (relayed), `relayed\2026-12-08-cft-fp256-lead-g3g-approved.md`).

## What DEBRIS-P is for

DEBRIS-O built F and S, bit for bit on libcft's software executor, but the full model did not fit `hip:N`'s 2,048 slots a lane. Route 1 raises that cap to 8,192 tonight. DEBRIS-P answers five questions:
1. **Q-P1, Z on the CPU:** does M1's full model compile at `sw:4096`, and does it pass DEBRIS-O's gates, O1 to O5, and O6's rates on the box?
2. **Q-P2, correctness on the card:** are Z, F and S on the RTX 5060 Ti bit for bit with the software executor, at binary64, binary128 and binary256?
3. **Q-P3, the launch:** how long does one launch of each program take on the card, at each format, and how does it grow with the lanes?
4. **Q-P4, capacity:** what is the largest population each program carries at 1.0 and 1.1 times real time, at each format the round runs, by DEBRIS-N's method?
5. **Q-P5, steadiness:** does Z hold its rate for an hour at its 1.1 size?

Its numbers are what Logan fixes v1.0's model, size and formats from (v1.0's decision 5). It does not run the service, check anything against CelesTrak, add real objects, or change cft-fp256.

## What DEBRIS-P starts from

### DEBRIS-O (READ, `studies\DEBRIS-O-build.md`, as committed at `e1df1aa`)

- **(a), the full model at `sw:2048`** (LF, binary64): refused `scratch-capacity` after 12,866.7 CPU-s, at 2,313 slots a lane (7 state, 1,752 lane params, 554 spills).
- **F's and S's images** (§3): F at binary64 / binary128 / binary256 `c5a35f45` / `eccb4a44` / `4377ccb9`, scratch 1,075, compiled in 879.3 / 877.2 / 936.4 CPU-s; S at four formats, scratch 493 (binary32) and 478, bank 428 to 474.
  - Every program has 28 drag bands, frame degrees 7 and 3, 40 steps a segment, rk4 at h = 15 s.
  - The images and banks are in DEBRIS-O's scratch, not the repository.
- **Its gates** O1 to O5 passed with 0 failed and 0 marks. O4 held each program's day of I3's 64 objects to M1 at its forces: 144 boundaries × 64 objects × 6 components, and the box's boundary states are in the ledger's `debris-o\box\`.
- **O6** (the box, W = 1): F 2,988.6 / 2,486.0 / 1,879.3 and S 4,351.2 / 3,574.8 / 2,642.9 object-seconds a second, at binary64 / binary128 / binary256; M1's full model at cft256 290.5.
- **Its code,** MIT: `tests\o_gen.py`, `o_vals.py`, `o_compile.py`, `o_probe.py`, `o_harness.py`, `o_gh2.py`, `o_analyze.py`, `o_m1i.c` and `build_o.sh`. `o_gen.py` writes a program to degree 20 in any layout.
- **Its compiled images index.** Their only `ldx` instructions are cftc's call loops: 19 in F's binary256 image and 4 in S's (MEASURED by the lead, 2026-12-08, `grep -E '^\s+ldx\s'`). So each program's reach is the whole depth its handle is opened at (READ (relayed), below).

### DEBRIS-N (READ, `studies\DEBRIS-N-plan.md` and `studies\DEBRIS-N-build.md`, at `a46a932`)

- **The driver** `tests\n_run.c` (DEBRIS-J's `j_run.c` with `--chunk C` and `--reopen-slow F`), the copies `tests\n_copies.py` (each object and its 97 copies, moved along its own orbit, 263,326 lanes), the harness `tests\n_harness.py` and `n_gpu.sh`, and the samplers `tests\n_winsampler.ps1`.
- **Its method:** N1, a sweep of sizes; N2, a bracket at 1.1 and 1.0; N3, an hour at the 1.1 size. R = the timed region's steps × 15 s / its wall time; a capacity is a size run, never an interpolation.
- **Its result,** degree 7 at depth 512: 223,232 objects at R 1.0373 and 202,752 at R 1.1443 at binary64; 131,072 at R 1.0079 at binary256 (`studies\DEBRIS-N-build.md`:32 and 33).
- **Its calls:** 2,048 lanes, one launch. N1's median calls were 131.1 to 132.7 ms at binary64, and 228.0 ms at binary256 at 131,072 lanes (its table, lines 158 to 171).

### cft-fp256 (READ (relayed), 2026-11-18 to 2026-12-08, and READ at their main `e383f71b`)

- **Route 1, parcel G3F,** runs tonight on both GPUs: `hip:N`'s cap goes from 2,048 to 8,192. Its verifier and merge gates are booked on Wednesday 07:00 to 16:30 (B0856 to B0860).
- **kmax** = the pool's cap / (reach × 260 bytes), rounded down to a multiple of 8. The pool's cap is min(free memory at open / 8, 256 MiB). An indexing program's reach is the depth its handle was opened at, not the cap. The first chunk is min(2,048, kmax).
  - So at 256 MiB: S 2,016 lanes a launch at 512, F 504 at 2,048, and Z 248 at 4,096 (COMPUTED by that rule; confirmed by cft-fp256 for S and F).
  - At G3G's 1 GiB: Z 1,008, F 2,016 and S 8,064, with the first chunk min(2,048, kmax) unless G3G's setting fixes it (COMPUTED).
- **The halving:** after a launch over 250 ms, the next chunk is halved, down to 8 lanes; after one under 62 ms it doubles, while twice it fits kmax. The handle keeps it. A normal build has no override: CFT_HIP_CHUNK is honoured only in a plants build. The reason: "so that no launch runs for seconds on a GPU whose driver resets one that does" (`backend_hip.cpp`:157-159). "A chunk changes speed, never answers" (:155-156).
- **Parcel G3G,** approved by Logan at about 17:35 ("Both in a followup"): a normal-build way to hold a program's chunk, and the pool to 1 GiB, still bounded by free memory / 8.
  - Its form is cft-fp256's to fix after G3F merges. cft-debris asked at 17:36:45 for a chunk setting in lanes.
  - It runs on the 5060 Ti Thursday 12:00 to 20:00 (B0869) and on the RX 7600 Friday 03:00 to 06:45 (B0872), with its verifier and merge gates Friday 07:00 to 16:30 (B0874 to B0878): "it could be on main Friday afternoon if all pass".
- **The GPU timeout:** this desktop's registry sets TdrDelay = 60 and TdrDdiDelay = 60 seconds, against Windows' default of 2 s. WSL2's CUDA goes through the WDDM driver, so the 5060 Ti in `cft-gpu` is held to that 60 s (BELIEVED by cft-fp256, not measured).
- **The tier:** since G3E (2026-12-08 16:21), `hip:N` opens the fixed tier by default; `CFT_HIP_TIER=generic` keeps the earlier one.
- **The 5060 Ti's fall at depth** in G2B's 64-iteration bench (86,249 to 2,822 lanes a second, depth 256 to 2,048) is not isolated. It is believed to be a memset of reach × 260 bytes a lane, once a call (`seq_exec.h`:865-868). G3F's cost table runs the isolating test (REPEAT 1 against 64) at 4,096 and 8,192.

### The launch (READ, ours, and ESTIMATE)

- **A launch costs about the same at any lane count up to 2,048** at depth 512 (DEBRIS-J: 512-lane batches took 0.97 and 0.96 of a 2,048-lane call; DEBRIS-M: 639-lane launches 113 to 131 ms at binary64 against 138.67 ms for 2,048).
- **ESTIMATE of each program's launch at s = 1,** from DEBRIS-J's J0c (138.67 ms at binary64 and 239.68 ms at binary256, degree 7 at 512), scaled by the program's cost on the box's CPU at W = 1 against DEBRIS-I's I5 (7,278 and 4,632 object-seconds a second):
  - S: about 232 ms at binary64 and 420 ms at binary256;
  - F: about 338 and 591 ms;
  - Z: about 0.4 to 1.3 s, F's times by 1.2 to 2.2 (ESTIMATE: no compile of Z yet; F's lane params are 796 and Z's 1,752).
  - The card may scale worse than the CPU: F's and Z's fields ride as lane params in device memory.
- **So F's and Z's launches, and S's at binary256, likely pass 250 ms at every lane count** (INFERRED). Without a chunk that holds, every slow launch halves the next chunk without shortening the launch. DEBRIS-N's reopen after a slow call buys back one full launch a reopen.
- **What a held chunk would give** (ESTIMATE, lanes a launch / the launch's time × 15 s, if launch time stays flat up to kmax): Z at 256 MiB, about 2,900 to 9,300 objects at real time across the formats; at G3G's 1 GiB, 1,008 lanes a launch, about 11,600 to 37,800. These rest on the launch ESTIMATEs above and are not a prediction the round is held to.

### The machines (READ, the TimeSheet at 2026-12-08 17:36)

- **The RTX 5060 Ti and `cft-gpu`:** cft-fp256's G3F tonight to Wednesday 06:30 (B0851, B0852), then its verifier and merge gates Wednesday 07:00 to 16:30 (B0856, B0857), then cft-REBOUND's GPU release gate from Wednesday 16:45 to **Thursday 08:30** (B0817, B0818). Then cft-REBOUND's G4 Thursday 08:30 to 11:30 (B0862), G3G Thursday 12:00 to 20:00 (B0869), and G3G's verifier and merge gates Friday 07:00 to 16:30 (B0874). **So the card is free for this round from Friday 16:30 at the earliest.**
- **The desktop:** `shared` beside each of those (B0853, B0858, B0819).
- **The box:** S003 `shared` on the nights of Monday to Thursday, 18:00 to 07:45; cft-fp256's preflight Wednesday 07:50 to 09:30 (B0837); S004 from Friday 18:00 to Monday 07:45. Its days are otherwise free.

## The design, and why

**1. Z, the full model.** `o_gen.py` at degree 20, layout LF (`bank: bands, scal, srpc; lane: grav, de, frame`), as (a) was, with radiation pressure and the shadow. Its source is (a)'s, so its lane params are 1,752 (COMPUTED in DEBRIS-O). It is compiled for `sw:4096` at binary64, binary128 and binary256.
- **Why 4,096:** (a) needed 2,313 slots at `sw:2048`'s spill count, and depths are powers of two. A deeper target may spill differently (INFERRED), so only the compile settles it. If Z's scratch passes 4,096, it is refused, and the lead tells Logan before any card work on Z.
- **Why not 8,192:** an indexing program's reach is the depth its handle was opened at, so 4,096 carries twice the lanes a launch of 8,192 (relayed: "Open at the smallest depth that holds the program").
- **Its cost:** (a) took 12,866.7 CPU-s to its scratch check. F's binary128 and binary256 compiles took 0.998 and 1.065 times its binary64 one. So each of Z's compiles is about 3.6 CPU-hours (ESTIMATE, 3 to 6 hours: the deeper target's allocation is not measured). They run at once, three processes, each capped at 21,600 CPU-s (decision 4).
- **The pin for the compile:** cftc from DEBRIS-O's archive at `9e8ff270`, as for F and S, so that all three programs come from one compiler (decision 2).

**2. Z's gates on the CPU, P1:** DEBRIS-O's, for Z, with Z in F's place.
- **O1:** O's builds, reused by hash; Z's images and banks recorded with their manifests.
- **O2:** I1's runs and criterion on 8 lanes a format, as F's, with C3 and C4.
- **O3:** the parts (b) to (h) do not depend on the degree. Their part systems are generated again for Z and must equal F's sources byte for byte, so F's O3 results carry over by hash. The gravity part (a) at degree 20 is compiled and held to M1's kernel at binary256 only, under (a)'s criterion, with C5 (decision 5).
- **O4:** I3's day of 64 objects on the box, against M1's full model, which is Z's forces exactly: degree 20, 28 bands, radiation pressure, `frame` = 1, native64 with `--cr` and cft64 / cft128 / cft256. With C-O4 (radiation pressure off) and C-O5 (degree 19), each margin asserted from M1 alone first. If C-O5's margin is not met, C-O5b (degree 7) is judged in its place, by O's rule.
- **O5:** I4 (a) and (b) through Z's gravity part, at binary256, and its truncation against degree 20 reported (it should be 0 at degree 20).
- **O6:** Z's rates on the box at the three formats on 1, 18 and 36 workers, in one `sensitive` window, with M1's full model at cft256 beside them, as O6.
- **O7 is not run:** Z is the full model.

**3. The card's pin.** libcft from cft-fp256's main at G3G's merge, which carries G3F, as an archive kept in the ledger's `tools\` with its SHA-256, built in `cft-gpu` with `HIP=1` as DEBRIS-J built it. If G3G has not merged by Monday 12-14, the pin is G3F's merge, in case N (decision 7).
- **Images from two cftc versions.** The card loads images compiled by `9e8ff270`'s cftc. cftc's output moved from version 8 to 9 since then, and "for a source naming none of [pow, powr, pown, rootn, compound], 9 writes the same images, banks and text files as 8, and only the manifest's 'version' line moves" (relayed 12-01).
  - P0 checks it for S at four formats and F at binary64: each compiled again by the pin's cftc, with its image and bank equal by SHA-256 to O's.
  - Z is not compiled twice (about 11 CPU-hours). Its equality is INFERRED from that check.
- **The tier:** the card's runs use the pin's default, the fixed tier. P2 runs S at binary256 once more under `CFT_HIP_TIER=generic`, which must give the same bits.

**4. The call, in two cases fixed now.**
- **Case H, the chunk holds:** the pin has a normal-build setting that fixes the chunk. Every run sets it to the program's kmax, and every call is kmax lanes, one launch. The reopen rule is off. Case H is expected, at G3G's pin.
  - S's kmax at 1 GiB is 8,064, and launch time is known to be flat only up to 2,048 lanes. So for S, P4's chunk is P3's point with the most lanes a second, 2,048 or kmax.
- **Case N, it does not:** every call is kmax lanes, with DEBRIS-N's `--reopen-slow 1.6`. After a slow launch, the next call runs as two launches at about twice the time, and the reopen follows it (INFERRED from the rule). The reopens are counted, as in DEBRIS-N, and a run with more than one reopen in 100 calls is flagged a storm and reported, not voided.
- **In both cases:**
  - every call carries one step, s = 1, as DEBRIS-N's did;
  - the abort rule moves from 1,000 ms to **5,000 ms** (decision 6). DEBRIS-J set 1,000 ms against Windows' default 2-s timeout; this desktop's is 60 s (relayed). 5,000 ms leaves a factor of 12 and still stops a run that has gone wrong;
  - the depth is the program's own: S 512, F 2,048, Z 4,096.

**5. P2, correctness on the card.** Every criterion is bit for bit, fixed now.
- **P2-day:** I3's 64 objects for the first hour of O4's day (240 steps), each program at each format, against the software executor's states at every boundary O4 kept in that hour: DEBRIS-O's box records for F and S, P1's O4 records for Z. States, t and lane flags.
- **P2-draw, at scale:** in every P4 run, 16 lanes drawn with `random.Random(20261210)` before the run, plus lanes 0, kmax − 1, kmax and N − 1, are replayed on the desktop by n_run with no artifact and no split, as DEBRIS-N's N-draw. Each must equal the card's lane at every kept boundary.
- **P2-nest:** DEBRIS-N's N-nest, for each program and format.
- **P2-tier:** S at binary256, P2-day's hour under the generic tier, equal to the fixed tier's.
- **Marks:** counted by program, format, run and lane, and replayed by the interpreter on the desktop before use. A gate's criterion is evaluated only on states unmarked or replayed equal.
- **Controls, each of which must fail:** DEBRIS-N's C-N1 (a planted ulp, by its lane rule), C-N2 (a swap across a call's edge, at lanes kmax − 1 and kmax), C-N3 (the abort, at `--abort-ms 1`), C-N4 (the device), C-N5 (the stage) and C-N6 (the nest), each for Z at binary256; and **C-P1:** Z's P2-day run compared against F's software records must fail at the first boundary.

**6. P3, the launch.** A measurement with no pass condition, its configurations fixed now.
- For each program at each format: one process a point, a fresh handle, the warm-up call of 8 lanes, then 5 timed calls of L lanes at s = 1, for L = 8, 64, 2,048 where it is below kmax, and kmax. In case N the warm-up's slow launch halves the chunk, so a timed call of kmax lanes runs as more launches; P3 states that, and reports the calls' times as they are.
- **Reported:** each point's median and spread of the 5 calls, and kmax × 15 s / the kmax call's median, the projection P4 starts from.
- **The card's temperature and clocks** from `nvidia-smi` beside each process.

**7. P4, capacity.** DEBRIS-N's method, with these changes:
- **Sizes:** N1 from 2,048 lanes, doubling, to the stop rule. Calls of kmax lanes, the last one partial.
- **The projection** that picks each flight's length and N2's sizes comes from P3's kmax call, not from DEBRIS-J's X.
- **The population** is DEBRIS-N's: the seed's 2,687 objects from DEBRIS-M's base and their copies, each lane's params its object's own, laid out for each program by `o_vals.py`. The copies stay synthetic and stay in the ledger.
- **Statistics, validity, the samplers and the report** are DEBRIS-N's, every run stating the card's and the desktop's other load.
- **The order,** each line run to its end before the next (decision 3):
  1. Z at binary64, then binary256, then binary128: N1 and N2;
  2. F at binary64 and binary256: N1 and N2;
  3. S at binary64 and binary256: N1 and N2.
- **In case N,** after Z's binary64 N1 and N2, the lead brings Logan the numbers and asks whether to go on or to wait for the follow-up parcel (decision 7).

**8. P5, Z's hour:** DEBRIS-N's N3 for Z at binary64 and binary256, each at its largest size measured at R ≥ 1.1, with R in each 10 minutes of wall time, the reopens, and the card's temperature and clocks every 60 s. A format whose 1.1 size is below 2,048 lanes runs its hour at the largest size measured at R ≥ 1.0, labelled so.

**9. Formats:** binary64, binary128 and binary256 in P1 and P2; P4 as §7 orders; no binary32 on the card.

**10. What v1.0 needs from this round:** for each program and format run, its capacity at 1.0 and 1.1, its launch, its correctness on the card, and Z's hour. Logan then fixes v1.0's model, size and formats (v1.0's decision 5). The lead proposes the largest population each format holds at 1.1 times real time.

**11. Certificates:** built for, and not implemented (Logan, 2026-11-12). Each card run's provenance record binds its image, depth, chunk setting, tier, build and outputs, as DEBRIS-N's did.

## The cost

**The desktop** (ESTIMATE), in CPU-minutes by cycles:

| part | cap | expected |
|---|---|---|
| Z's three compiles, at once | 360 each (decision 4) | 650 (about 215 each) |
| Z's gravity part at binary256 | 360 | up to 215 (the field dominates the program, INFERRED) |
| P0's image check: S at four formats, F at binary64 | none | about 23 (O's compile times) |
| the rest of phase 1: P1's O2 to O5 on the desktop, the stage and the harness | none | 60 to 120 |
| phase 2: P2's replays and the analysis | none | 10 to 30 |

- **Z's compiles take about 4 hours of wall time with three of the desktop's 12 processors,** beside cft-fp256's and cft-REBOUND's `shared` bookings (B0858, B0819). Their GPU stages are timed, and the 5060 Ti's `hip` stage already runs 1,058 to 1,166 s against its 1,200 s ceiling (relayed 12-08). So before they start, the lead asks the Overseer whether three CPU-bound processes suit those bookings, and names the hours in the TimeSheet.

**The box** (ESTIMATE):
- P1's O4: Z at three formats and M1's full model at four kinds, with C-O4's and C-O5's M1 runs, on 18 workers: about 90 minutes (M1's full model at cft256 takes about 21 minutes a day of 64 objects at G4's rate on 36 workers, and O4's comparable run took 160 runs in 2 h 42 min; Z's program costs about 1.5 times F's, INFERRED);
- O6 for Z: about 45 minutes in one `sensitive` window (O6's 45 runs took 91.8 minutes of run wall time for two programs);
- both in the day, outside S003.

**The card** (ESTIMATE; wide, because no launch of F or Z has been timed):

| part | case H | case N |
|---|---|---|
| P0's card half: the build, the device, the controls | 30 min | 30 min |
| P3: 3 programs × 3 formats × 3 points | 30 to 60 min | 30 to 60 min |
| P2-day and P2-tier: 10 hours of 64 lanes | 30 to 40 min (about 18 to 23 minutes of flight, each launch's ESTIMATE × 240, and a minute a run) | the same |
| P4: Z at three formats, F and S at two | 6 to 9 hours (DEBRIS-N's plan estimated 2.1 hours for its N1 and N2 at two formats) | Z at binary64 only, then decision 7: about 1.5 hours |
| P5: Z's two hours | about 2.2 hours | after decision 7 |
| **in all** | **about 10 to 14 hours** | **about 3 to 4 hours, then decision 7** |

- Decision 8 caps the card at 16 hours, with a cut order.

**No download and no CelesTrak request.**

## The timeline

| when | who | what |
|---|---|---|
| Tuesday 2026-12-08, evening | the lead | this draft |
| Wednesday 12-09, from 06:00 | the lead; plan-verifier-P | this plan's checker and plan-verifier-P; the plan to Logan |
| Wednesday, on Logan's word | the lead | Phase 0 (no card: it is cft-fp256's to 16:30 and cft-REBOUND's from 16:45); the dispatch |
| Wednesday into Thursday | DEBRIS-P, phase 1 | Z's compiles first, at the hours the Overseer and the TimeSheet allow; the stage, the harness, P1 on the desktop, P0's image check, the card harness with P2's desktop half; the hand-off |
| Thursday 12-10, in the day | the lead | P1's O4 and O6 on the box |
| from G3G's merge, Friday 12-11 after 16:30 at the earliest, in card windows named to Logan a day ahead | the lead | the pin's archive and the card's build, P0's card half, P3, P2-day, then P4 and P5 in decision 3's order |
| after the card's runs: Monday 12-14 or later without a weekend window | DEBRIS-P, phase 2; verifier-P | the replays, the analysis, the build report; the verification |
| after verifier-P | the lead | the merge, merge-check-P and the record; the push on Logan's word; v1.0's decision 5 to Logan |

A weekend card window needs Logan's word (decision 8). The card is booked by others from now to Friday 16:30, so P's card work waits for G3G's merge in any case.

## The shape

| who | job | model | when |
|---|---|---|---|
| the lead (this session) | Phase 0; every box and card run, its staging, its bookings and the lock; the samplers; files each message; the merge and the round's record | Opus | throughout |
| plan-verifier-P | check this plan before Logan sees it | Sonnet | Wednesday morning |
| DEBRIS-P | phase 1: Z, its gates on the desktop, the image check, the stage, the card harness, P2's desktop half and the hand-off; phase 2: the replays, the analysis and the build report | Opus (decision 1) | after Logan's approval |
| verifier-P | disconfirm the build, its gates and the card's and the box's records | Sonnet (decision 1) | when DEBRIS-P reports |
| merge-check-P | check any narrowing the lead makes at the merge | Haiku | after verifier-P, if the lead narrows anything |

## Phase 0: the lead, before dispatch

1. **Logan's decisions,** recorded verbatim.
2. **The archives:** DEBRIS-O's `tools\cft-fp256-9e8ff270.tar`, its SHA-256 checked again; and, after G3G's merge, the pin's archive in `tools\`, with its SHA-256 and the commit it names. The lead reads G3F's and G3G's merges in cft-fp256's log first.
3. **Ledger files:** `DEBRIS-P.md` and `verifier-P.md`, headers only, and the folder `debris-p\`.
4. **The Overseer:** one message asking whether Z's three compiles, about 4 hours of three CPU-bound processes, suit cft-fp256's and cft-REBOUND's `shared` desktop bookings, and when. The TimeSheet stays the lock: the lead books a desktop `notice` for the hours it names, and never waits on the Overseer for a free window.
5. **The TimeSheet:** a desktop `notice` for phase 1. After the hand-off: the box for O4 (`shared` at nice 19 when longer than short work) and O6 (`sensitive`, in the day); the card's windows, `rtx5060ti` and `wsl-cft-gpu` `exclusive` with the desktop `sensitive`, named to Logan a day ahead.
6. **cft-fp256's lead is not asked anything new.** G3G's merge, or its failure, sets case H or N.
7. **Dispatch,** as below.

## Dispatch

- **The prompt:** a dispatch note and the agent's brief, followed verbatim by three sections of this plan: "Dispatch", "Rules every brief carries" and "READY". A script writes the prompt from this file. After dispatch, `dispatch\check_prompts.py` checks the prompt against the harness's transcript.
- **The test escalation:** each agent sends one as it starts:
  - it writes `test escalation from <name>` in its own ledger file;
  - it sends the same words to the lead (SendMessage to `main`);
  - the lead replies "received" and records the round trip in `lead.md`.
- If no test escalation arrives within ten minutes of a dispatch, the lead reads that agent's ledger file and says so in `lead.md`.
- **DEBRIS-P runs in two phases:**
  - Phase 1's final message is its **hand-off.**
  - The lead files it and runs, in this order: the box's O4, then O6 in its window; the card's build and P0's card half, with its controls first; P3; P2-day and P2-tier; P4 and P5 in decision 3's order.
  - If a box or card run fails, the lead resumes DEBRIS-P with the failing log. DEBRIS-P fixes it on the desktop and hands off again.
  - When the records are in place, the lead resumes DEBRIS-P for phase 2. Phase 2's final message is DEBRIS-P's report.
- **Ending its turn ends an agent's run,** and its final message becomes its report or hand-off. A later message from the lead resumes it.

## Rules every brief carries

These come from three places: Logan's standing rules (carried from cft-fp256 and cft-rebound, 2026-09 to 2026-11), canonical ParcelRound, and the rulings of rounds DEBRIS-B to DEBRIS-O.

- **The ledger** is `C:\Users\logan\source\repos\cft-debris-ledger\`.
  - One file per author, append only: this round adds `DEBRIS-P.md` and `verifier-P.md`. Correct an entry by appending beneath it.
  - Every heading's time comes from `date`, never from memory.
  - Read `lead.md` before starting, before resting anything on another study's number, and before the final report. Verifiers read `lead.md` only, and the files it points them to.
  - **Escalation:** write the entry first, then message the lead (SendMessage to `main`). Never end your turn to wait, except at the end of a phase. No agent messages another session.
  - Write an entry only when it would change another agent's work or the lead's, never for progress.
  - **Scratch:** your own folder, `C:\Users\logan\source\repos\cft-debris-scratch\<name>\`. Read no other agent's scratch, except DEBRIS-O's images and banks, which DEBRIS-P copies into its own scratch and checks by SHA-256.
  - **Data kept out of the repository:** `cft-debris-ledger\debris-p\`, for every output that names an object or holds a state.
- **Read-only, except your own outputs and scratch.**
  - cft-rebound, cft-fp256 and the TimeSheet are other sessions' live repositories. Read their files; in git, use only `git -C <repo> log` and `git -C <repo> show`. Never write in them, never run `git status` there, and never run a bare `git stash`.
  - In the TimeSheet you may run `timesheet.py check` and `list`, which only read.
  - cft-fp256 is Apache-2.0. Extract and build its archives only in your scratch.
  - In cft-debris, write only where your brief says. Commit nothing: the lead commits after verification.
- **The repository is public and MIT.**
  - Every source file you write carries a header naming cft-debris and the MIT licence.
  - Copy no third-party source or data into the repository: no cft-fp256 code, no image or bank, no gravity, DE421 or Earth-orientation values, no frame table, no GP data. The generated sources carry every such value as a parameter with a default the source states without data.
  - **Per-object data stay out of the repository.** Logs in the repository name objects only by their index in DEBRIS-H's seed, and carry hashes, counts and aggregates, never a state. The copies are synthetic and never leave the ledger.
  - **No machine's address or home path** goes in the repository: write a run's root as `<root>`, and keep any log that names one in the ledger, with a copy for the repository that does not.
  - This project's own earlier code is MIT, and may be reused with a note of where it came from.
- **No downloads, installs or package managers, and no requests to any data service.** CelesTrak in particular: no agent requests it. This round's files are in the downloads, the ledger's `tools\`, `debris-h\`, `debris-i\`, `debris-m\`, `debris-n\` and `debris-o\`. If another file would settle a question, ask the lead; each file needs Logan's approval.
- **No GPU, WSL, card or box.**
  - **amd-arc-box, the cards and `cft-gpu` are the lead's.** No agent connects to the box, opens a WSL distro, or opens a `hip:N` device. Every run there is the lead's, in its bookings and under cft-fp256's lock, from commands you hand it. Code meant for the box or `cft-gpu` builds and runs on the desktop's software executor too, and scripts that run there use Python 3.12's standard library only.
  - The RTX 4070 is never used. The RX 7600 is not used in this round.
- **Keys:** this round uses no keys and signs nothing. Never look in `~/.ssh`.
- **Timings: none on the desktop.** The desktop is shared, and desktop runs are functional tests. A compile's CPU time by cycles is recorded as its cost, not as a rate. The round's rates are the box's and the card's, from the lead's runs. A calibration on the desktop fixes durations and nothing else.
- **At most 4 processes at once on the desktop,** counting every child process you start, the long compiles included. Z's three compiles start only at the hours the lead names (Phase 0, item 4).
- **A pause asked by another project** reaches you from the lead. Start no new process on the desktop until the lead says. A process already running goes on unless the lead says to stop it; a compile stopped so is recorded not determined, with the reason.
- **CPU budget** means the CPU time of the processes you start on the desktop, counted by cycles: `QueryProcessCycleTime` through Python's `ctypes`, divided by 2.5e9 cycles a second (BELIEVED), with `GetProcessTimes` beside it. DEBRIS-I's `tests\i_lib.py` does both, and may be reused.
- **Long jobs:** run them through the Bash tool, in the foreground with a timeout of at most 600000 ms or with run_in_background. Never use nohup, and never end your turn while one of your jobs is running.
- **C on the desktop:** put `C:\msys64\mingw64\bin` first on PATH and check that `gcc -dumpmachine` prints `x86_64-w64-mingw32`. libcft's Windows build line is `make -C host CC=gcc OS=Windows_NT TMP=/tmp TEMP=/tmp <targets>`. Every native fused multiply-add goes through `_mm_fmadd_sd` or `_mm_fmadd_ss`. Reuse `tests\build_o.sh`'s pattern.
- **C on the box and in `cft-gpu` (the lead's runs):** gcc 13.3.0 on the box, as DEBRIS-O; in `cft-gpu`, `make -C host HIP=1` as DEBRIS-J and DEBRIS-N built it.
- **Python:** on the desktop, `C:\Users\logan\AppData\Local\Programs\Miniconda3\python.exe -I -B`, with numpy and mpmath; cftc and the interpreter run from the archive's `python\` folder in your scratch. Never run `py_compile` or anything else that writes `__pycache__` in the repository or the ledger.
- **Processes and files:** kill only processes you started, and only by PID. Delete only what you made, and never through a computed path.
- **Earlier studies' records are read-only.** Before your report, check all of these:
  - `sha256sum -c SHA256SUMS` run from `studies\` shows 32 OK;
  - `find studies/debris-a -type f | wc -l` gives 29;
  - `sha256sum -c MANIFEST.sha256` shows 54 OK from `studies\debris-b\`, 136 from `debris-c\`, 73 from `debris-d\`, 60 from `debris-e\`, 61 from `debris-f\`, 43 from `debris-g\`, 149 from `debris-h\`, 119 from `debris-i\`, 38 from `debris-j\`, 37 from `debris-k\`, 38 from `debris-l\`, 151 from `debris-m\`, 89 from `debris-n\` and 96 from `debris-o\`;
  - there is no `__pycache__` anywhere under `studies\`.
- **Host traps:**
  - **System32 before PATH:** from Python, a bare `bash` is the WSL launcher and a bare `timeout` is `TIMEOUT.EXE`. Start every program from Python by its full path, or through the Bash tool.
  - **MSYS `.exe` transparency:** writing a file `X` beside an existing `X.exe` writes to `X.exe`.
  - **CRLF:** any text-mode write from Python on Windows turns every newline into CR+LF. Write bytes, or open with `newline="\n"`, wherever a file's bytes matter. The box's and `cft-gpu`'s shells will not run a script with CR bytes.
  - **Backslashes:** write any script that contains backslashes with the Write tool, and write Windows paths in commands with forward slashes.
  - **`cd`:** use absolute paths, or `git -C`.
  - **`grep` and CR:** Git Bash's `grep` strips the CR at each line end unless given `-U`. Count CRLF with Python.
  - **Windows paths in `sha256sum`:** pass forward-slashed paths.
  - **MSYS path conversion:** set `MSYS_NO_PATHCONV=1` for any command line that passes a Linux path through Git Bash.
  - **Transcripts:** a harness task's `%TEMP%` output file is empty while the agent runs.
  - **Never start a process under `pythonw`,** or detached, on the desktop.
- **No helper agents.**
- **Your final message is your report,** or, for DEBRIS-P's phase 1, its hand-off. Its word limit is in your brief.
- **Before you report,** stop any background work you started. End with what you did not do, and with anything your brief got wrong.

## READY, stated before the first pass

READY applies to DEBRIS-P and to every verifier's verdict. Every load-bearing claim must rest on one of:
- a measurement, with its command and output;
- a fetched source, cited by URL;
- arithmetic from labelled inputs.

Otherwise it is stated as a limit, in terms of the behaviour it concedes. A claim's domain and quantifier are claims, and so is a figure's definition. A number carried over from an earlier study keeps its definition, or it is re-measured.

**From rounds DEBRIS-B to DEBRIS-O:**
- **Every control states its pass and fail criteria before the data, and the code asserts them.** A control that fails as specified is reported as failed, whatever replaces it.
- **Every agreement claim states its tolerance before the data,** with its basis.
- **A measurement with no pass condition states its statistics, its configurations and its sample before the data.** P3, P4, P5 and O6's rates are such measurements.
- **Every log names the SHA-256 of the script that wrote it,** and the criterion that script asserted. Keep every version of a script that wrote a log, under a name carrying the first 12 hex digits of its hash. Never overwrite a log: number each run's log.
- **Every build prints the SHA-256 of every source it compiles,** and every compile of a cft source prints the source's SHA-256 and the image's.
- **A compile has three outcomes:** compiled, with its manifest; refused, by cftc's own name; or not determined at its cap. A compile not determined is never reported as refused.
- **An ESTIMATE names its basis and its range,** and is never added to a MEASURED figure without saying so.
- **A bound over many trials holds only when the trials are independent.** Say what varies from trial to trial.
- **A cause is claimed only when a run isolates it.** Otherwise it is inferred, and labelled so.
- **Every throughput figure names its configuration** (the program, the format, the depth, the lanes a call and a launch, the chunk setting or the reopen rule, the tier, the workers or the card) and the other load of its interval.
- **Every ratio of times says what it divides:** wall times or CPU times, and on which clock. A card's rate is timed on the wall clock, and DEBRIS-N's finding that `cft-gpu`'s CLOCK_MONOTONIC runs slow is carried: R is computed from the wall clock, with the monotonic figure beside it.
- **Every comparison names both sides exactly:** the program's format, image SHA-256 and depth; the device's line or the software executor; M1's kind and switches; the inputs' hashes; and the stage times.
- **Every mark is counted where it happens,** by program, format, routine and run.
  - On the desktop, every marked lane is replayed by the interpreter before its state is used.
  - On the box and the card the interpreter cannot run, so a run carries the executor's state on and logs each mark with its lane, segment and the boundary state before it. DEBRIS-P replays each on the desktop in phase 2. If the replay equals the executor's state, the run stands; if not, that lane's later states are void. Past 10 lanes to redo, it asks the lead first.
  - A gate's criterion is evaluated only on states that are unmarked or replayed equal.
- **A capacity is a size the card was run at,** never an interpolation. The report says "the loop steps N objects at R", not "a service carries N".

**New in this round:**
- **Every card run names its device by its line,** its build by `cft_build_id()`, its tier, its depth, its kmax and its chunk setting or reopen rule. A run whose line does not name the RTX 5060 Ti is void.
- **A GPU failure is reported by its status and its sentence,** and a poisoned handle's run is void, not partly used.
- **Case H or case N** is stated for every card run, with the pin that sets it.

A verifier may reuse a run instead of re-running it only when all three of these hold:
- someone other than the author of the work made the run;
- its inputs are identical, file hashes included;
- the verifier re-runs from clean whatever it doubts.

The box's and the card's runs are the lead's, from DEBRIS-P's code. So their logs count as made by someone other than DEBRIS-P, but not as independent of DEBRIS-P's code.

Only a wrong answer sends work back: a false claim, a measurement or check that cannot fail, or code that does not build or does not do what its gate says it does. Everything else is a note the lead records, and a sentence that claims too much is narrowed at the merge.
- **Loop cap (Logan, 2026-10-15, carried through the lead's memory):** after three NOT READYs for narrowing reasons, the next pass blocks only on wrong answers.
- **Threat model (Logan, 2026-10-02):** each verifier's brief states one, and findings outside it do not reopen the loop.

## Logan's decisions (each default stands unless changed)

1. **Models:**
   - (a) **Opus for DEBRIS-P, Sonnet for verifier-P,** and Haiku for a merge-check, as in DEBRIS-O;
   - (b) Sonnet for DEBRIS-P and Haiku for verifier-P.
   - Default: (a).
2. **The pins:**
   - (a) **Z compiled by cftc at `9e8ff270`,** as F and S were; **the card on libcft at G3G's merge,** or at G3F's in case N; S's and F's binary64 images checked equal at the card's pin;
   - (b) everything at G3G's merge, Z compiled after it: Z's compiles then start Friday evening at the earliest.
   - Default: (a).
3. **The programs on the card, and their order:**
   - (a) **Z at three formats with N1, N2 and Z's hour at binary64 and binary256; then F and S at binary64 and binary256 with N1 and N2,** in §7's order;
   - (b) Z only;
   - (c) all three at all three formats, each with its hour: about 20 hours of card time (ESTIMATE).
   - Default: (a).
4. **Z's compiles:** three at once on the desktop, each capped at 21,600 CPU-s (6 hours, about 1.7 times (a)'s). One refused or not determined is reported, and Z runs at the formats that compiled. If binary64 does not compile, the lead tells Logan before any card work on Z. Default: as written.
5. **Z's gravity part:**
   - (a) **at binary256 only,** one compile capped at 21,600 CPU-s, the other parts carried from F by hash;
   - (b) at three formats;
   - (c) none, Z held by O2 and O4 alone.
   - Default: (a).
6. **The abort:** a call over **5,000 ms** stops a run, against DEBRIS-J's and DEBRIS-N's 1,000 ms, on cft-fp256's reading of this desktop's 60-s GPU timeout. The alternative: 1,000 ms, which may stop Z at binary256 (its launch ESTIMATE is up to 1.3 s). Default: 5,000 ms.
7. **Case N** (G3G has not merged by Monday 12-14, so no chunk holds at the card's pin):
   - (a) **P0, P3, P2-day and Z's binary64 N1 and N2,** then the lead brings Logan the numbers and asks whether to go on or wait for the follow-up parcel;
   - (b) the whole of §7 with the reopen rule;
   - (c) no card work until G3G merges.
   - Default: (a).
8. **The card's time:** windows on weekdays, booked a day ahead and named to Logan, from G3G's merge, Friday 16:30 at the earliest; at most 16 hours of card time for the round. A weekend window only on Logan's word. If time runs short, the lead cuts in this order: S's N2, F's N2, S's N1, F's N1, Z's binary128 N2. Default: as written.
9. **Budgets:**
   - DEBRIS-P's phase 1: 12 hours of wall time and 240 CPU-minutes on the desktop beside Z's and its gravity part's compiles, with a message to the lead before passing 180. Fixes after a failed box or card run: 2 hours and 15 CPU-minutes in all. Phase 2: 4 hours and 40 CPU-minutes;
   - verifier-P: 3 hours and 30 CPU-minutes on the desktop, and up to 30 CPU-minutes on the box and 30 minutes of card time, run by the lead at its request;
   - a merge-check: 25 minutes.
   - Default: these.
10. **Outputs, per-object data and the push:** the lead commits after verification and the merge; every state, copy and per-object table stays in the ledger's `debris-p\`; the push waits for Logan's word. Default: as written.

## Not in this round

- **The service,** CelesTrak, and any download or account.
- **A certificate,** written or audited.
- **Any change to M1's library** or to DEBRIS-O's programs. `src\` stays byte for byte as at commit 1646c96. New code goes in `tests\`.
- **Any change to cft-fp256,** or a new request to its lead.
- **The RX 7600, the Arc A750, the RTX 4070 and the U50.**
- **Another density model,** and DEBRIS-K's decay watch.

---

## Brief: DEBRIS-P

You are **DEBRIS-P** in cft-debris, a project for space-debris tracking and simulation. Its folder, `C:\Users\logan\source\repos\cft-debris`, is a public git repository under the MIT licence.

You build **Z**, M1's full force model as a cft program at `sw:4096`, and hold it to DEBRIS-O's gates on the CPU. You prepare the box's runs and the card's runs, which the lead makes. Then, after the lead's runs, you analyse their records and write the build report. You never connect to the box or open a GPU or WSL. You commit nothing.

**Two phases.**
- **Phase 1:** 12 hours of wall time and 240 CPU-minutes on the desktop, beside Z's compiles and its gravity part's; message the lead before passing 180. At most 4 processes at once, the compiles included. It ends with your hand-off, your final message, under 1,000 words:
  - Z's compiles and manifests, and P1's results on the desktop;
  - P0's image check at the card's pin;
  - the files the lead stages to the box and to `cft-gpu`, with their SHA-256, and each run folder's layout;
  - the exact commands in order, each with its expected wall time (ESTIMATE) and what it must print, for the box (O4, O6) and the card (P0's card half, P3, P2-day, P2-tier, P4 and P5, each in case H and case N);
  - what is per-object and must come back to the ledger, not the repository.
- **Fixes:** if a box or card run fails, the lead resumes you with its log. Fix, re-test on the desktop, and hand off again: up to 2 hours and 15 CPU-minutes in all.
- **Phase 2:** 4 hours and 40 CPU-minutes. The lead resumes you when the records are in `studies\debris-p\box\` and `studies\debris-p\gpu\` (aggregates) and the ledger's `debris-p\` (per-object). First replay every mark the runs logged, and the P2-draw lanes. Then evaluate P1's O4 and O6, P2, P3, P4 and P5, and write the build report. Your final message then is your report.
- **Message the lead** before passing any budget, and before any single desktop run you expect to pass 5 CPU-minutes. Z's compiles and its gravity part's are announced as they start instead, each with its cap.

**Start here:**
1. This plan, and `lead.md` from its heading dated 2026-12-08 17:08 to its end.
2. DEBRIS-O: `studies\DEBRIS-O-plan.md`, `studies\DEBRIS-O-build.md`, `studies\DEBRIS-O-report.md`, its code (`tests\o_*` and `build_o.sh`), its records in `studies\debris-o\` and the ledger's `debris-o\`, and its images in `cft-debris-scratch\DEBRIS-O\images\`.
3. DEBRIS-N: `studies\DEBRIS-N-plan.md`, `studies\DEBRIS-N-build.md`, its code (`tests\n_*`), and the ledger's `debris-n\`.
4. DEBRIS-J's `tests\j_run.c` and `studies\DEBRIS-J-build.md` on the card's build and device line.
5. cft-fp256's archive at `9e8ff270` in the ledger's `tools\`, and the pin's archive when the lead places it; the ledger's `relayed\` files of 2026-11-18, 2026-11-30, 2026-12-01 and 2026-12-08.

**Where it goes:**
- `tests\`: new code, `p_*` files. Reuse earlier code by copying it into new files with a note of where it came from; earlier files stay unchanged. A file reused unchanged, such as `n_run.c`, is named, not copied.
- `studies\debris-p\`: the logs, records and generated sources (data-free), with a `MANIFEST.sha256`. The lead puts the box's and the card's aggregate logs in `studies\debris-p\box\` and `studies\debris-p\gpu\`.
- `studies\DEBRIS-P-build.md`: the build report.
- `cft-debris-ledger\debris-p\`: every output that names an object or holds its state, and every INIT and copy.
- **In your scratch only:** cft-fp256's sources, libcft's builds, every image and bank, and every executable.
- **Paths:** every script takes its paths from its arguments or its run folder, and none hard-codes a home folder.

**Z first** ("The design" §1). Generate Z with `o_gen.py` as (a) was, at `sw:4096`, and start its three compiles as three processes, each with its cap, at the hours the lead names. Record each in `studies\debris-p\compiles.tsv` as DEBRIS-O recorded O0. Message the lead when each ends. While they run, build the rest.

**The gates and measurements** ("The design" §2 to §8), each with its criteria written into its script before its data and asserted in code, and each control failing as specified:
- **P1:** O1 to O5 for Z on the desktop and the box; O6 for Z on the box.
- **P0's image check** at the card's pin.
- **The card harness,** `tests\p_harness.py` and `p_gpu.sh`, from `n_harness.py` and `n_gpu.sh`, with notes: the program's depth and kmax, the chunk setting in case H and the reopen rule in case N, the 5,000-ms abort, the tier named, and the stage of each program's INIT from DEBRIS-M's base and DEBRIS-N's copies, its lane params from `o_vals.py`.
- **P2** with its controls; **P3; P4; P5.** P2's desktop half runs on the software executor in phase 1: the stage, the nest and the draw's replay path, on 4,096 lanes of Z at binary64 for 40 steps.

**The build report,** `studies\DEBRIS-P-build.md`, covers: what was built, and how to build and run it; Z's compiles and manifest; P1's gates; P0's image check; each card gate's criteria and result; P3's launches; P4's capacities and P5's hour, each with its case, tier, chunk and other load; what v1.0 can claim from them; and the limits.

**Your report** (phase 2's final message, under 1,200 words): what you built, each gate's result, the measurements, what you did not do, and anything this brief got wrong. Label every figure.

## Brief: verifier-P (completed when DEBRIS-P reports)

You are **verifier-P** in cft-debris. Your job is to disconfirm DEBRIS-P's build, its gates and the box's and the card's records, never to fix them. Edit no file outside your scratch. You never connect to the box or open a GPU: any run you need there, the lead runs from your script.

**Threat model.** A wrong answer in DEBRIS-P's work:
- a check that cannot fail;
- a compile reported refused that was not determined;
- a program that differs from its definition, or from M1's full model;
- a card lane compared with the software executor at different inputs, boundaries, depths or images;
- a capacity that is not a size run, or a rate not as defined, or measured outside its window or its case;
- a launch time from a point whose chunk was not what the record says;
- third-party data, an image, a copy, a home path or per-object data in the repository.

Findings outside this model are notes and do not reopen the loop.

**Attack these, in this order:**
1. **Z's compile:** its manifest against `compiles.tsv`, its depth and scratch, and its source equal to (a)'s.
2. **P0's image check:** re-hash two images at the pin.
3. **P1's O2:** re-run the interpreter against the executor on 4 lanes of your own choosing for Z at binary256.
4. **P2:** re-run the comparison of two card records of your choosing against the software executor's, and replay 4 drawn lanes yourself.
5. **The controls bite:** re-run C-N1, C-N2, C-N6 and C-P1 from the records.
6. **P3 and P4:** recompute R and X for three runs from their calls files, and check each capacity against the sizes run and the stop rule.
7. **The repository:** no catalogue number, state, copy, data value, home path or personal string under `studies\` or `tests\`.

**Budget:** 3 hours of wall time and 30 CPU-minutes on the desktop, up to 30 CPU-minutes on the box and 30 minutes of card time, both run by the lead. Message the lead before passing any.

**Report:** your final message, under 1,200 words. Give each attack's verdict (confirmed, defect, or not determined) with its evidence. For every defect, give the exact passage and what it should say.

## What earlier rounds taught, applied here

- **A compile left running with no record** (DEBRIS-I's I6): every compile's outcome is one of three, recorded, with its cap.
- **A chunk that halves on a slow launch** (DEBRIS-J's B1, DEBRIS-N's reopen): the call's two cases are fixed before the data, and G3G was asked for, and approved, before the round.
- **A clock not checked against an outside one** (DEBRIS-N): R is computed on the wall clock.
- **Too many processes on the shared desktop** (DEBRIS-G): the limit of 4 counts the long compiles, and their hours go through the Overseer first.
- **Lane counts read without the indexing rule:** S's 2,016 lanes a launch, not the 2,048 relayed in November, which was a non-indexing case (relayed 12-08).

## The lead's slips so far

1. **The `ldx` counts sent to cft-fp256 at 17:15:19 counted a comment line** in each image (20, 18 and 5 for 19, 17 and 4). The conclusion held. A correction went to cft-fp256 at once (`lead.md`, 2026-12-08 17:16).
