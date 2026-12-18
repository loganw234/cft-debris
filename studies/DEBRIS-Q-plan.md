# DEBRIS-Q: the v1.0 service (the plan)

The plan of round DEBRIS-Q in cft-debris, written by the project's lead. **Draft 1, 2026-12-14,** written under the week's plan Logan approved that morning ("Approve with defaults (Recommended)"). No checker has run on it.

Labels as in earlier rounds:
- **MEASURED:** a run's own output, with its log.
- **COMPUTED:** arithmetic from labelled inputs.
- **READ:** a named record, with its place.
- **READ (relayed):** a message from another session's lead, filed verbatim in the ledger's `relayed\`. It is the sender's word, unchecked.
- **ESTIMATE**, with its basis and its range; **BELIEVED**; **INFERRED.**

**Names.**
- **M1** is the C propagator in `src\`.
- **Z** is M1's full force model as one cft program (DEBRIS-P): degree 20, 28 drag bands, radiation pressure with the conical shadow, the Sun and the Moon, layout LF, `sw:4096`.
- **Q64 and Q256** are the service's two card tracks: Z at binary64 and at binary256, each over the same objects.
- **A piece** is 40 steps of 15 s, 600 s of simulated time, run as one driver process, as in DEBRIS-M.
- **Behind** means a piece launched after its first step was due. **The lag** is how far.

## The question, in Logan's words

- **His goal** (2026-11-12): "a simulation capable of realtime (or slightly faster) simulation on a consumer card, so a 24x7 sim could run on a local box here for long run tests, validating itself with the open datasets update intervals, scaling tracked objects as the main scaling parameter presumably".
- **v1.0** (2026-12-01, 14:51:04): "Draft it, aim for the full M1 model on the card, the results of that can dictate how many objects and which formats." The plan to v1.0 (ledger `plans\v1.0.md`) names this round: "DEBRIS-Q: the v1.0 service, at the size and formats Logan fixed."
- **Decision 5** (2026-12-14, between 08:13:43 and 08:15:08, his answers in the app's question dialog): "binary64 + binary256 (Recommended)", each object in both, and "The 2,687 real objects (Recommended)".

## What DEBRIS-Q is for

DEBRIS-M ran the card's tracks for 60 hours, but checked them against CelesTrak only after the run, crashed on SIGTERM, ran the old degree-7 program, and was started as a lab procedure. DEBRIS-P put M1's full model on the card. DEBRIS-Q builds the service v1.0 runs, and answers:
1. **Q-Q1, the service:** one command starts Q64 and Q256 over the real objects on the RTX 5060 Ti, paced to real time, with checkpoints, a status file and one command to stop. Does it run, stop and restart cleanly, SIGTERM included?
2. **Q-Q2, the two formats together:** how fast do Q64 and Q256 run together at the real objects (MEASURED, no pass condition)?
3. **Q-Q3, the live checks:** does the service fetch each CelesTrak update within CelesTrak's rules, check its tracks against every eligible new set as the run goes, and report the miss by horizon?
4. **Q-Q4, the bits:** do sampled pieces, replayed on the CPU's software executor during the run, equal the card's records bit for bit?
5. **Q-Q5, the shake-down:** does the whole service hold for 24 hours on the card, under the catch-up rule fixed below?

It also fixes **the v1.0 run's criteria** before that run (`v1.0.md`, round 6). It does not make the 72-hour run, the tag or the release; it does not build for someone else (DEBRIS-R); and it adds no real objects.

## What DEBRIS-Q starts from

### DEBRIS-M's service (READ, `tests\m_gsvc.py` and `studies\DEBRIS-M-*.md`, at `969b8f4`)

- **`m_gsvc.py`** (modes init, start, stop, memprobe), with `m_lib.py`, `m_stage.py`, `m_gpu.sh` and `m_winstart.ps1` (the start through WMI).
- **Each 40-step piece is one `j_run` process** (`--seg-steps 1 --keep-every 40 --warmup-lanes 8 --abort-ms 1000 --artifact hip:0 --expect-device`, `m_gsvc.py`:615-619). An hour is 6 pieces.
- **Checkpoints:** each good piece's record, `out/<track>/pNNNN.aKK.seg.bin`, is hashed into `manifest.tsv` (:758). On restart, `resume_points` walks the manifest, reruns the latest piece and compares its record and marks bit for bit, logged in `rewrites.tsv`; a difference stops the track (:740-757, :859-871).
- **Pacing:** step k is due at `unix_ref + (T_s + 15k − t_ref)/speed`, DEBRIS-H's clock map. A piece starts 60 s before its first step is due; after a delay, pieces run back to back (:886-896). A failed attempt is retried after 60 s, and a track stops after at least 6 failures in a row and 3,600 s (:776-784).
- **The lock:** `/root/lead-gpu5060.lock`, polled each second for up to 480 s, passed to `j_run` (:515-538).
- **The status file,** `status.json`, every minute and after each piece (:793-806). **Stop:** `m_gsvc.py stop` writes `STOP.<time>` (:906-910); a PAUSE file exists.
- **The SIGTERM defect** (verifier-M, `studies\DEBRIS-M-verifier-M-report.md`:16-18): line 641 raises TypeError if SIGTERM arrives while a `j_run` runs, because `stop_requested()` returns True from `self.term` before `stop_seen` is set. verifier-M's other edges (:100-104): a stop written while no service runs is ignored; two stops in one second collide; PAUSE is not read before a restart's rerun; a lock held over an hour stops a track at its 8th attempt. None is fixed.
- **Its results** (round record): L1 failed by its letter (6 late pieces, 74 attempts with a call of 1,000 ms or more, the longest 53,034.8 ms, in four spells while another program held about 13.6 GB of the card); L2 passed (72 drawn pieces and 18 retried pieces equal, 0 marks).
- **The G check** (`tests\m_check.py`), after the run on the desktop: each eligible new set's epoch e, the track's 600-s boundary b nearest e (|b − e| ≤ 300 s), SGP4 from the new set at b and b + 1 s through Orekit on the desktop's Java 8, the GCRF miss and its radial, along-track and cross-track parts, and T1 for every check; count, median and 90th percentile by horizon.

### DEBRIS-H's fetcher and checks (READ, `tests\h_fetch.py`, `tests\h_check.py`, `studies\DEBRIS-H-plan.md`)

- **The query:** `https://celestrak.org/NORAD/elements/gp.php?GROUP=<group>&FORMAT=csv`, for `stations`, `fengyun-1c-debris`, `iridium-33-debris` and `cosmos-2251-debris`. Slots every 3 hours, the four groups 10 s apart, gzip, a generic User-Agent, no redirect, no retry.
- **CelesTrak's usage policy** as H read it (updated 2026-11-16, paraphrased, H plan :96-102):
  - GP data are updated every 2 hours; each update is fetched at most once;
  - machine-to-machine software stops querying at the first response that is not HTTP 200, and reports it to a person;
  - after a 500 or 503, all requests stop for at least 15 minutes;
  - the directory query, at most once an hour.
  - A block would reach every machine behind Logan's router (the lead's reading, H plan).
- **What stopped H's fetcher:** the second slot in a row with no response (slot 16), and an HTTP 500 (slot 20), each by H's rule that any failure stops it for good until Logan's word. Over 72 hours: 70 requests, 65 answered 200, 4 without a response, 1 HTTP 500.
- **T1** (the miss moves by the reference's velocity × 1 s, within 1 %) held throughout. **T3** (a check against the next object in catalogue order, with mean motions more than 1e-3 rev/day apart, must miss by over 100 km) failed by its letter in H and M on co-planar fragments.
- **The population** is fixed at T_s. The seed keeps sets no more than 30 days old with perigee at least 200 km. M1 marks an object decayed below 6,498.137 km. Arrivals and decays are counted, not added.
- **Events:** the ledger's `events\events.tsv` (columns `id, round, kind, cat, name, intl, group, tracks, t_from_utc, t_to_utc, label, detail, evidence, related`; kinds `m1_decay`, `left_group`, `joined_group`, `decay_record`), written by the lead's scripts in `events\`.

### DEBRIS-P (READ, `studies\DEBRIS-P-build.md`, at `8198e39`)

- **Z's images** at binary64 and binary256, with their s = 1 images and banks, are in the ledger's `debris-p\gpu-stage\r4\in\` (`img\Z\`, `base\Z\`, `runs\Z\<fmt>\`). The pin is cft-fp256's `d364fa38` (`tools\cft-fp256-d364fa38.tar`).
- **The driver** is DEBRIS-N's `tests\n_run.c` (`j_run` with `--chunk`), run in case H with `CFT_HIP_PROG_CHUNK` held at kmax: **1,008 lanes at binary64 and 584 at binary256** (READ, P0(k)).
- **Z's kmax call** took 879.88 ms at binary64 and 608.26 ms at binary256 (MEASURED, P3, medians). binary64 runs on libcft's generic tier and binary256 on its fixed tier.
- **Capacity at 1.1 times real time,** each format alone: 14,336 objects at binary64 and 12,288 at binary256 (MEASURED, P4 and its rerun).
- **Bits:** Z on the card equals the software executor (P2-day and P2-draw, 1,274 replayed lanes, 0 differences) and stays within I3's tolerance of M1 on the box.
- **The desktop's other user:** an application of the desktop's user slowed Z's calls by about 6 % while it used the card (P's finding).
- **`cft-gpu`'s monotonic clock** ran 0.4 to 7 % above the wall clock (DEBRIS-N and P). Pacing uses the wall clock.

### At the real objects (COMPUTED from P's figures; ESTIMATE where marked)

- **2,687 objects** take 3 calls a step at binary64 (1,008 + 1,008 + 671 lanes) and 5 at binary256 (4 × 584 + 351).
- **If a call costs its kmax call's time** (an upper bound: P's runs show partial calls shorter), a step takes about 2.64 s at binary64 and 3.04 s at binary256, 5.68 s for both, against its 15 s. That is about 2.6 times real time for the two tracks together (ESTIMATE), and a piece of each takes about 106 and 122 s.
- **Catch-up:** at R, a backlog shrinks by R − 1 seconds a second. At 2.6, an hour behind is recovered in about 38 minutes (COMPUTED).
- **The seed's count** will differ a little from 2,687. A fresh seed at T_s by H's rule (30 days, 200 km) gives whatever the four groups hold that day.

### The seed and the frame (READ, the ledger and `tests\`)

- **A run needs a fresh seed.** CelesTrak serves only current sets, and DEBRIS-H's seed is from 2026-11-18.
  - `tests\h_seed.py fit` makes a seed: it decodes each set with Orekit's SGP4 (`f5_sgp4.js`, Java 8 through Nashorn) and fits M1's state at T_s (`h_seed.py`:8-9, 48).
  - Its fetch at T_s is the lead's, as H's S_H0 was.
  - Its CPU time is not in this plan's records (not determined; H fitted 2,688 objects on the box).
- **Z's frame values come from `frame_h0.bin`** (SHA-256 `dd69fe0b…`, the ledger's `debris-h\`), built from `finals2000A.daily` of 2026-11-16. **It covers 2026-10-17 to 2026-12-28 only** (READ, `DEBRIS-I-plan.md`:72).
  - A shake-down and v1.0 run ending by 12-28 can use it.
  - Any later run needs a new table, which needs a fresh `finals2000A.daily` and `tai-utc.dat`, each a download on Logan's yes. A new table changes Z's lane params (the stage), not its images.

### The machines (READ, the TimeSheet at 2026-12-14 08:11)

- **The RTX 5060 Ti and `cft-gpu`:** no booking from today to Thursday. cft-fp256 holds the card under its lock and books its own blocks; the lead asks the desk for Q's windows a day ahead.
- **The desktop:** Logan's model training until about 10:00 to 11:00 today (his word).
- **The box:** cft-fp256's S003 nights (18:00 to 07:45, `shared`, low priority). Q does not need the box.

## The design, and why

**1. The tracks.** Q64 and Q256 run Z's s = 1 images through `n_run` in case H, at kmax, with the 5,000-ms abort of DEBRIS-P. They cover the same objects, which make one fixed population from T_s.
- Each piece is one `n_run` process, as in M. The two tracks share the card through the lock, so their pieces alternate.
- **The INIT** is M's: the base from the seed at T_s, then each piece from the previous record. Z's lane params come from DEBRIS-O's `o_vals.py`, as in P, with `frame_h0.bin`.
- **Seeds:**
  - Q2 runs from P's stage, DEBRIS-H's seed at its own T_s. It needs no fetch, since its pacing and bits are what it measures.
  - Q3 and the v1.0 run each start from a fresh seed. The lead fetches the four groups at T_s − 2 h, and `h_seed.py fit` runs on the desktop at below-normal priority. A seed's T_s and its sets' hashes are recorded before the run starts.

**2. Pacing and the catch-up rule,** fixed now, before any data.
- A piece is due to launch 60 s before its first step is due, by the wall clock (`time.time()`), on DEBRIS-H's clock map at speed 1.
- **Behind,** pieces run back to back until each track is due again.
- **The rule:**
  - (a) **Spells.** Behind is allowed only in a spell of other load. A spell is one of these:
    - another process using the card at 1 % or more in the sampler;
    - the desktop's other load above 8 processors;
    - the lock held by another session;
    - a restart.
  - (b) **The cap and the recovery.** The lag never passes 30 minutes, and each track is on time again within 60 minutes of a spell's end.
  - (c) **Outside a spell,** no piece starts more than 5 minutes behind.
- **Why these numbers:**
  - at about 2.6 times real time, 30 minutes behind is recovered in about 19 minutes (COMPUTED);
  - DEBRIS-M's four card spells lasted minutes to about an hour, and its longest call was 53 s (READ);
  - the 8-processor line sits above P's quiet-desktop medians (2.3 to 4.1 processors, MEASURED) and below Thursday's 9.7 beside the other user.
- **The sampler** (`tests\n_winsampler.ps1`, every 10 s) runs beside every card run, so each spell is named from its record, not guessed.

**3. Checkpoints and restart:** M's manifest and resume, unchanged in kind. A restart reruns each track's latest piece and compares it bit for bit; a difference stops that track and is reported. Fixed besides:
- PAUSE is read before a restart's rerun;
- each stop file is unique, with the PID and nanoseconds;
- a stop written while no service runs is reported at the next start;
- a lock held by another session over an hour pauses the track and says so in the status file, instead of counting failures.

**4. Start, stop and status.**
- **`q_svc.py start | stop | pause | resume | status`.** `start` refuses if a service runs; `status` prints `status.json` in a few lines.
- **SIGTERM and SIGINT** set a flag that the main loop reads once a second. The running piece finishes, or is stopped by PID after a grace of 120 s (then it is rerun at the next start), and the service writes its status and exits 0.
- **From Windows,** one PowerShell script starts the service in `cft-gpu` through WMI, as M's did, so it outlives the session that started it.
- **The status file** gains each track's lag, the last fetch slot and its outcome, the checks done, the replays done and any alert waiting for a person.

**5. The fetcher**: H's query, groups, gzip, generic User-Agent and 3-hour slots. No agent requests CelesTrak; the fetcher is the lead's run. Its failure rule follows CelesTrak's policy as H read it:
- **A non-200 response,** or a body that fails its check, ends that slot: no further request in it. It writes an alert in the status file for a person.
- **After a 500 or 503,** nothing is requested for at least 15 minutes. The next slot is 3 hours later.
- **No response within 60 s** ends the slot the same way.
- **403 and 429** (refused, or too many requests) stop the fetcher until Logan's word, as any failure stopped H's. Every other failure is retried at the next slot only. Each update is fetched at most once.
- **The checks never stop for good:** a slot that fails is counted, and its sets are checked at the next good slot.
- **The difference from H:** H stopped for good at any failure, and that cost it 2 of its 3 days of checks. CelesTrak's own 15-minute rule implies that requests resume after a server error, and a 3-hour slot is twelve times that. A 403 or 429 is the policy's warning sign and still needs a person. Decision 5 holds the alternative.

**6. The live checks:** M's G check, run on each slot as it lands instead of after the run.
- **What it checks:** for each eligible new set, the track's state at the boundary nearest its epoch, against SGP4 from the set at that boundary and 1 s after, through Orekit on the desktop's Java 8, as `m_check.py` did.
- **Each check carries T1.**
- **T3 is replaced by T3b,** because T3 failed by its letter on co-planar fragments in H and M. T3b checks against a set from a different group of the four whose orbit plane differs by more than 5°, and must miss by over 100 km. DEBRIS-Q fixes the pairing rule before data and asserts it on H's recorded slots.
- **Output, per slot:** a check table, in the ledger, by seed index. The status file and a running summary carry the count, median and 90th percentile by horizon (H's bins), for Q64 and Q256 apart.
- **Where:** the checks run on the desktop's Windows side, at below-normal priority, reading the track records from `cft-gpu`. Decision 4 holds the box as the alternative.

**7. The replays.** Each hour, per track, one piece drawn by `random.Random(<seed fixed in the plan's hand-off>)`:
- its 16 drawn lanes plus lanes 0, kmax − 1, kmax and N − 1, replayed by the desktop's `n_run` on the software executor from the same INIT, and compared bit for bit with the card's record;
- every marked lane, always.
- At below-normal priority, one replay at a time: about 1 CPU-minute an hour (ESTIMATE from O6's box rates).
- A difference raises an alert and marks the piece's later states void for the checks. It does not stop the service.

**8. Decays and group changes.**
- A lane whose radius falls below 6,498.137 km is marked decayed. Its checks stop, and the lane runs on, ignored.
- At each good slot, an object that leaves its group's file, or a new catalogue number that joins one, is logged.
- These go to `events.q.tsv` in the run's folder, in `events.tsv`'s columns. The lead reviews each row before it joins the ledger's `events\events.tsv`.
- The population stays fixed through a run. New objects join only at a new T_s, on the lead's review.

## The gates

**Q1, the desktop (DEBRIS-Q's phase 1, the software executor, functional):** the whole service at small scale. It uses 64 objects, a faster clock (speed > 1, allowed only with `--test`) and a local stub server that serves H's recorded slot files from the ledger. No request goes to CelesTrak. The service must show:
- (a) start, pieces, manifest and status;
- (b) stop, pause and resume;
- (c) SIGTERM mid-piece, then restart, with the rerun equal;
- (d) a kill by PID, then restart, with the rerun equal;
- (e) the stub's 500, 503, timeout, 403 and 429, each handled by §5's rule and logged;
- (f) checks on H's slots with T1, and T3b's pairing asserted;
- (g) replays equal;
- (h) a planted decay and a planted group change, each written in `events.q.tsv`'s form;
- (i) a fresh seed made by `h_seed.py fit` from H's recorded slot files for the 64 objects, staged and run, with its CPU time recorded so the lead can plan the real seed's.

**Q1's controls, each of which must fail as specified:**
- C-Q1, one bit flipped in a checkpoint record: the restart's comparison must stop that track;
- C-Q2, a planted lane change in a card-shaped record: the replay must report it;
- C-Q3, the stub serving a 403: the fetcher must stop and alert;
- C-Q4, a check against the wrong epoch by 60 s: T1 must fail;
- C-Q5, a stop file written twice in one second: both must be seen.

**Q2, the card (the lead's run, about 3 hours, ESTIMATE):** the build and device line; then, at the real objects, Q64 and Q256 unpaced for 6 pieces each (Q-Q2's rate, MEASURED, booked `sensitive`). Then an hour paced, with one SIGTERM and one restart, and the hour's drawn pieces replayed equal.

**Q3, the shake-down (the lead's run, 24 hours on the card):** the whole service with live fetches (8 slots), live checks, hourly replays and one planned restart at about hour 12. Its criteria, fixed now:
- **S1, pacing:** §2's rule (a) to (c) holds, with every spell named from the sampler.
- **S2, the bits:** every replay and every rerun equal; every mark replayed.
- **S3, the fetches:** every slot made or its failure handled by §5's rule. No 403 or 429.
- **S4, the checks:** every eligible set checked or counted out by rule; T1 on every check, and T3b as fixed.
- **S5, the manifest:** `manifest.tsv` checks; the planned restart's reruns equal.
- **S6, events:** every decay and group change written with its evidence.
- **Measured, no pass condition:** the miss by horizon per track, Q64 against Q256 by horizon, the lag's distribution, and each spell.

**The v1.0 run's criteria** (`v1.0.md`, round 6), fixed now: S1 to S6 over 72 hours, with no planned restart and **V0, no intervention.** No one acts on the service between start and end, except a stop Logan asks for, which voids the run. A failed fetch is not an intervention, and neither is its alert.

## The cost

- **DEBRIS-Q's phase 1:** the service, the stub, the checks' live form, the replays, and Q1 with its controls. ESTIMATE: 8 to 12 hours of wall time and 60 to 120 CPU-minutes on the desktop. The service is M's with changes, and the checks are M's and H's.
- **The card:** Q2 about 3 hours, Q3 24 hours. Later, the v1.0 run's 72 hours.
- **Phase 2** (the analysis of Q2 and Q3, and the build report): 3 to 4 hours, 40 CPU-minutes.
- **verifier-Q:** 3 hours and 30 CPU-minutes.
- **CelesTrak:** Q3 makes 32 requests (8 slots × 4 groups), and the v1.0 run 96. Both are the lead's.

## The timeline (ESTIMATE)

| when | what |
|---|---|
| Mon 12-14 | this plan to Logan |
| Tue 12-15 | Phase 0; DEBRIS-Q dispatched once his training has ended; phase 1 on the desktop |
| Wed 12-16 | Q1 passes; hand-off; Q2 on the card in a window the lead books a day ahead |
| Thu 12-17 to Fri 12-18 | Q3's 24 hours, from about noon to noon |
| Fri 12-18 | phase 2, verifier-Q; then Logan's word on the v1.0 run (a weekend run needs it) |
| Fri 18:00 to Mon 18:00 | the v1.0 run, if all of that holds |

If any step slips, the v1.0 run moves to a later weekend; Logan says which, given the holidays. **A run that ends after 2026-12-28** also needs a new frame table, from a fresh `finals2000A.daily` and `tai-utc.dat` on his yes (decision 9).

## The shape

| who | job | model | when |
|---|---|---|---|
| the lead (this session) | Phase 0; every card run, its staging, its bookings and the lock; the samplers; the fetches; the merge and the round's record | Opus | throughout |
| DEBRIS-Q | phase 1: the service, the stub, the checks, the replays, Q1 and the hand-off; phase 2: the analysis and the build report | Opus (decision 1) | after Logan's approval |
| verifier-Q | disconfirm the service, its gates and the card's records | Sonnet (decision 1) | when DEBRIS-Q reports |
| merge-check-Q | check the merge and the round's record | Haiku | after verifier-Q |

## Phase 0: the lead, before dispatch

1. **Logan's decisions,** recorded verbatim.
2. **Ledger files:** `DEBRIS-Q.md` and `verifier-Q.md`, headers only, and the folder `debris-q\`.
3. **The stage's inputs:** P's `gpu-stage\r4\in\` checked by its SHA-256 list, and a copy for Q.
4. **The desk:** one message asking for Q2's window (about 3 hours, Wednesday) and Q3's (24 hours, Thursday to Friday) on the 5060 Ti and `cft-gpu`. The TimeSheet stays the lock.
5. **The TimeSheet:** a desktop `notice` for phase 1. For Q2, the card `exclusive` and the desktop `sensitive`. For Q3, the card and `cft-gpu` `exclusive` and the desktop `notice`, with the sampler beside (decision 6).
6. **Dispatch,** as below.

## Dispatch

- **The prompt:** a dispatch note and the agent's brief, followed verbatim by three sections of this plan: "Dispatch", "Rules every brief carries" and "READY". A script writes the prompt from this file, and `dispatch\check_prompts.py` checks it against the harness's transcript.
- **The test escalation:** each agent writes `test escalation from <name>` in its own ledger file and sends the same words to the lead (SendMessage to `main`); the lead replies "received" and records it in `lead.md`.
- **DEBRIS-Q runs in two phases.** Phase 1's final message is its hand-off. The lead files it and runs Q2, then Q3. If a card run fails, the lead resumes DEBRIS-Q with the failing log, and it fixes and hands off again. When the records are in place, the lead resumes it for phase 2, whose final message is its report.
- **Ending its turn ends an agent's run,** and its final message becomes its report or hand-off.

## Rules every brief carries

These come from Logan's standing rules (carried from cft-fp256 and cft-rebound, 2026-09 to 2026-11), canonical ParcelRound, and the rulings of rounds DEBRIS-B to DEBRIS-P.

- **The ledger** is `C:\Users\logan\source\repos\cft-debris-ledger\`.
  - One file per author, append only: this round adds `DEBRIS-Q.md` and `verifier-Q.md`. Correct an entry by appending beneath it.
  - Every heading's time comes from `date`, never from memory.
  - Read `lead.md` before starting, before resting anything on another study's number, and before the final report. Verifiers read `lead.md` only, and the files it points them to.
  - **Escalation:** write the entry first, then message the lead (SendMessage to `main`). Never end your turn to wait, except at the end of a phase. No agent messages another session.
  - Write an entry only when it would change another agent's work or the lead's, never for progress.
  - **Scratch:** your own folder, `C:\Users\logan\source\repos\cft-debris-scratch\<name>\`. Read no other agent's scratch.
  - **Data kept out of the repository:** `cft-debris-ledger\debris-q\`, for every output that names an object or holds a state.
- **Read-only, except your own outputs and scratch.**
  - cft-rebound, cft-fp256 and the TimeSheet are other sessions' live repositories. Read their files; in git, use only `git -C <repo> log` and `git -C <repo> show`. Never write in them, never run `git status` there, and never run a bare `git stash`.
  - In the TimeSheet you may run `timesheet.py check` and `list`, which only read.
  - cft-fp256 is Apache-2.0. Extract and build its archives only in your scratch.
  - In cft-debris, write only where your brief says. Commit nothing: the lead commits after verification.
- **The repository is public and MIT.**
  - Every source file you write carries a header naming cft-debris and the MIT licence.
  - Copy no third-party source or data into the repository: no cft-fp256 code, no image or bank, no gravity, DE421 or Earth-orientation values, no GP data, no Orekit.
  - **Per-object data stay out of the repository.** Logs in the repository name objects only by their seed index, and carry hashes, counts and aggregates, never a state or an element set.
  - **No machine's address or home path** goes in the repository: write a run's root as `<root>`.
  - This project's own earlier code is MIT, and may be reused with a note of where it came from.
- **No downloads, installs or package managers, and no requests to any data service.** CelesTrak in particular: no agent requests it. The fetcher is tested against a local stub serving H's recorded files from the ledger. If another file would settle a question, ask the lead; each file needs Logan's approval.
- **No GPU, WSL, card or box.**
  - **amd-arc-box, the cards and `cft-gpu` are the lead's.** No agent connects to the box, opens a WSL distro, or opens a `hip:N` device. Every run there is the lead's, from commands you hand it. Code meant for `cft-gpu` builds and runs on the desktop's software executor too, and its Python uses 3.12's standard library only.
  - The RTX 4070 is never used. The RX 7600 is not used in this round.
- **Keys:** this round uses no keys and signs nothing. Never look in `~/.ssh`.
- **Timings: none on the desktop.** Desktop runs are functional tests. The round's rates and pacing are the card's, from the lead's runs.
- **At most 4 processes at once on the desktop,** counting every child process you start.
- **A pause asked by another project** reaches you from the lead. Start no new process on the desktop until the lead says.
- **CPU budget** means the CPU time of the processes you start on the desktop, counted by cycles (`QueryProcessCycleTime` through Python's `ctypes`, as DEBRIS-I's `tests\i_lib.py` does).
- **Long jobs:** run them through the Bash tool, in the foreground with a timeout of at most 600000 ms or with run_in_background. Never use nohup, and never end your turn while one of your jobs is running.
- **C on the desktop:** put `C:\msys64\mingw64\bin` first on PATH and check that `gcc -dumpmachine` prints `x86_64-w64-mingw32`. Reuse `tests\build_p.sh`'s pattern. In `cft-gpu` (the lead's runs), `make -C host HIP=1` as DEBRIS-J, N and P built it.
- **Python:** on the desktop, `C:\Users\logan\AppData\Local\Programs\Miniconda3\python.exe -I -B`, with numpy and mpmath. Java: the desktop's Java 8, as `m_check.py` uses it. Never write `__pycache__` in the repository or the ledger.
- **Processes and files:** kill only processes you started, and only by PID. Delete only what you made, and never through a computed path.
- **Earlier studies' records are read-only.** Before your report, check all of these:
  - `sha256sum -c SHA256SUMS` run from `studies\` shows 32 OK;
  - `find studies/debris-a -type f | wc -l` gives 29;
  - `sha256sum -c MANIFEST.sha256` shows 54 OK from `studies\debris-b\`, 136 from `debris-c\`, 73 from `debris-d\`, 60 from `debris-e\`, 61 from `debris-f\`, 43 from `debris-g\`, 149 from `debris-h\`, 119 from `debris-i\`, 38 from `debris-j\`, 37 from `debris-k\`, 38 from `debris-l\`, 151 from `debris-m\`, 89 from `debris-n\`, 96 from `debris-o\` and 117 from `debris-p\`;
  - there is no `__pycache__` anywhere under `studies\`.
- **Host traps:**
  - **System32 before PATH:** from Python, a bare `bash` is the WSL launcher and a bare `timeout` is `TIMEOUT.EXE`. Start every program from Python by its full path, or through the Bash tool.
  - **MSYS `.exe` transparency:** writing a file `X` beside an existing `X.exe` writes to `X.exe`.
  - **CRLF:** any text-mode write from Python on Windows turns every newline into CR+LF. Write bytes, or open with `newline="\n"`, wherever a file's bytes matter. `cft-gpu`'s shell will not run a script with CR bytes.
  - **Backslashes:** write any script that contains backslashes with the Write tool, and write Windows paths in commands with forward slashes.
  - **`cd`:** use absolute paths, or `git -C`.
  - **`grep` and CR:** Git Bash's `grep` strips the CR at each line end unless given `-U`. Count CRLF with Python.
  - **MSYS path conversion:** set `MSYS_NO_PATHCONV=1` for any command line that passes a Linux path through Git Bash.
  - **Never start a process under `pythonw`,** or detached, on the desktop, except the lead's WMI start of a service.
- **No helper agents.**
- **Your final message is your report,** or, for DEBRIS-Q's phase 1, its hand-off. Its word limit is in your brief.
- **Before you report,** stop any background work you started. End with what you did not do, and with anything your brief got wrong.

## READY, stated before the first pass

READY applies to DEBRIS-Q and to every verifier's verdict. Every load-bearing claim must rest on one of:
- a measurement, with its command and output;
- a fetched source, cited by URL;
- arithmetic from labelled inputs.

Otherwise it is stated as a limit, in terms of the behaviour it concedes. A claim's domain and quantifier are claims, and so is a figure's definition. A number carried over from an earlier study keeps its definition, or it is re-measured.

**From rounds DEBRIS-B to DEBRIS-P:**
- **Every control states its pass and fail criteria before the data, and the code asserts them.** A control that fails as specified is reported as failed, whatever replaces it.
- **Every agreement claim states its tolerance before the data,** with its basis.
- **A measurement with no pass condition states its statistics, its configurations and its sample before the data.** Q2's rate, the miss by horizon and the lag are such measurements.
- **Every log names the SHA-256 of the script that wrote it,** and the criterion that script asserted. Keep every version of a script that wrote a log, under a name carrying the first 12 hex digits of its hash. Never overwrite a log: number each run's log.
- **Every build prints the SHA-256 of every source it compiles.**
- **An ESTIMATE names its basis and its range,** and is never added to a MEASURED figure without saying so.
- **A cause is claimed only when a run isolates it.** Otherwise it is inferred, and labelled so. A spell's cause is named from the sampler's record.
- **Every throughput figure names its configuration** (the program, the format, the lanes a call, the chunk setting, the tier, the card) and the other load of its interval. Rates and lags are timed on the wall clock.
- **Every comparison names both sides exactly:** the image's SHA-256 and depth, the device's line or the software executor, the INIT's hash and the boundaries.
- **Every mark is counted where it happens,** and replayed on the desktop before its state is used. A check uses only states unmarked or replayed equal.
- **Every card run names its device by its line,** its build by `cft_build_id()`, its tier, its depth, its kmax and its chunk setting. A run whose line does not name the RTX 5060 Ti is void.
- **A GPU failure is reported by its status and its sentence.**

**New in this round:**
- **Every fetch is logged** with its slot, URL, status, bytes, SHA-256 and the rule that followed it. A test never reaches CelesTrak.
- **Every pacing claim names the clock map and the spells,** each spell with its sampler record.

A verifier may reuse a run instead of re-running it only when all three of these hold: someone other than the author made the run; its inputs are identical, file hashes included; and the verifier re-runs from clean whatever it doubts. The card's runs are the lead's, from DEBRIS-Q's code.

Only a wrong answer sends work back: a false claim, a check that cannot fail, or code that does not build or does not do what its gate says. Everything else is a note the lead records, and a sentence that claims too much is narrowed at the merge.
- **Loop cap (Logan, 2026-10-15):** after three NOT READYs for narrowing reasons, the next pass blocks only on wrong answers.
- **Threat model (Logan, 2026-10-02):** each verifier's brief states one, and findings outside it do not reopen the loop.

## Logan's decisions (each default stands unless changed)

1. **Models:** (a) **Opus for DEBRIS-Q, Sonnet for verifier-Q, Haiku for the merge-check;** (b) Sonnet for DEBRIS-Q. Default: (a).
2. **The catch-up rule** (§2): (a) **as written:** spells only, a 30-minute cap, on time within 60 minutes of a spell's end, 5 minutes outside spells; (b) tighter: a 15-minute cap and 30 minutes to recover; (c) looser: measure only, no pass condition. Default: (a).
3. **The fetch rule** (§5): (a) **as written:** a failed slot is skipped and alerted, the fetcher goes on at the next slot, and 403 or 429 stops it until Logan's word; (b) H's rule: any failure stops it until Logan's word. Default: (a).
4. **Where the checks and replays run:** (a) **the desktop's Windows side,** at below-normal priority, with its Java 8, as `m_check.py` ran; (b) the box, as in H, with the records copied each slot. Default: (a).
5. **Decays and new objects** (§8): (a) **the population fixed through a run;** decays marked and their checks stopped; changes logged for the lead's review; (b) new objects added at the next restart. Default: (a).
6. **The card's time and bookings:**
   - Q2: about 3 hours, the card `exclusive` and the desktop `sensitive`.
   - Q3: 24 hours, the card and `cft-gpu` `exclusive` and the desktop `notice`, with the sampler beside.
   - Each window is booked a day ahead and named to Logan. During Q3 and the v1.0 run, nothing else uses the 5060 Ti: the desktop application that used it in P stays closed, and so does any of Logan's own GPU work on that card.
   - Default: as written.
7. **Budgets:**
   - DEBRIS-Q's phase 1: 12 hours of wall time and 120 CPU-minutes, with a message before passing 90;
   - fixes after a failed card run: 2 hours and 15 CPU-minutes;
   - phase 2: 4 hours and 40 CPU-minutes;
   - verifier-Q: 3 hours and 30 CPU-minutes, and up to 30 minutes of card time run by the lead;
   - the merge-check: 25 minutes.
   - Default: these.
8. **Outputs and the push:** the lead commits after verification and the merge; every state, check table and per-object event stays in the ledger's `debris-q\`; the push waits for Logan's word. Default: as written.
9. **The frame table** (`frame_h0.bin`, to 2026-12-28):
   - (a) **keep it** while Q3 and the v1.0 run end by 12-28. If the run moves later, the lead asks Logan then for the two downloads.
   - (b) Fetch a fresh `finals2000A.daily` and `tai-utc.dat` now (two downloads, on his yes), and build a new table that runs into January.
   - Default: (a).

## Not in this round

- **The v1.0 run itself,** the tag and the release (rounds 6 and after, each on Logan's word).
- **A build for someone else** (DEBRIS-R), and settings in place of this desktop's paths, beyond what Q's own scripts need.
- **More real objects,** another CelesTrak group, or any account.
- **Any change to M1's library, to Z, or to cft-fp256.** `src\` stays as it is; new code goes in `tests\`.
- **Certificates, another density model,** and DEBRIS-K's decay watch.
- **The RX 7600, the Arc A750, the RTX 4070 and the U50.**

---

## Brief: DEBRIS-Q

You are **DEBRIS-Q** in cft-debris, a project for space-debris tracking and simulation. Its folder, `C:\Users\logan\source\repos\cft-debris`, is a public git repository under the MIT licence.

You build **the v1.0 service**: Z, M1's full model as a cft program, run as two card tracks (binary64 and binary256) over the real objects, paced to real time, with checkpoints, a status file, start and stop commands, live checks against CelesTrak's updates, hourly CPU replays and event logging. The lead runs it on the card. You never connect to the box or open a GPU or WSL, and you never request CelesTrak. You commit nothing.

**Two phases.**
- **Phase 1:** 12 hours of wall time and 120 CPU-minutes on the desktop; message the lead before passing 90. It ends with your hand-off, your final message, under 1,000 words:
  - what you built, and Q1's results with its controls;
  - the files the lead stages to `cft-gpu`, with their SHA-256;
  - the exact commands for Q2 and Q3, each with its expected wall time (ESTIMATE) and what it must print;
  - the replays' seed and the run folder's layout;
  - what is per-object and must stay in the ledger.
- **Fixes:** if a card run fails, the lead resumes you with its log: up to 2 hours and 15 CPU-minutes in all.
- **Phase 2:** 4 hours and 40 CPU-minutes, once Q2's and Q3's records are in the ledger's `debris-q\` (per-object) and `studies\debris-q\gpu\` (aggregates). Evaluate Q2 and Q3 against their criteria, and write the build report. Your final message then is your report.

**Start here:**
1. This plan, and `lead.md` from its heading dated 2026-12-14 to its end.
2. DEBRIS-M: `studies\DEBRIS-M-plan.md`, `-build.md`, `-verifier-M-report.md` and `-round-record.md`, and its code (`tests\m_*`).
3. DEBRIS-H: `studies\DEBRIS-H-plan.md` and its code (`tests\h_fetch.py`, `h_check.py`, `h_lib.py`, `h_audit.py`), and the ledger's `debris-h\` slot files, which your stub serves.
4. DEBRIS-P: `studies\DEBRIS-P-build.md`, `tests\p_harness.py`, `p_gpu.sh`, `build_p.sh`, and the ledger's `debris-p\gpu-stage\r4\in\`.
5. DEBRIS-N: `tests\n_run.c` and `tests\n_winsampler.ps1`.
6. The ledger's `events\README.md` and `events.tsv`.

**Where it goes:**
- `tests\`: new code, `q_*` files. Reuse earlier code by copying it into new files with a note of where it came from; earlier files stay unchanged.
- `studies\debris-q\`: logs and records (data-free), with a `MANIFEST.sha256`.
- `studies\DEBRIS-Q-build.md`: the build report, with a user's section: how to start, stop and read the service.
- `cft-debris-ledger\debris-q\`: every output that names an object or holds its state.
- **Paths:** every script takes its paths from its arguments or a configuration file; none hard-codes a home folder.

**Build, in this order** ("The design" §1 to §8): the service from `m_gsvc.py` with §3's and §4's fixes; the seed and stage path from `h_seed.py` and P's stage; the fetcher (§5) and the stub; the live checks (§6) with T3b; the replays (§7); events (§8). Then Q1 and its controls, each criterion written into its script before its data and asserted in code.

**The build report** covers: what was built and how to run it; Q1; Q2's rate; Q3 against S1 to S6, with the measurements; the v1.0 run's criteria as written here; and the limits.

**Your report** (phase 2's final message, under 1,200 words): what you built, each gate's result, the measurements, what you did not do, and anything this brief got wrong. Label every figure.

## Brief: verifier-Q (completed when DEBRIS-Q reports)

You are **verifier-Q** in cft-debris. Your job is to disconfirm DEBRIS-Q's service, its gates and the card's records, never to fix them. Edit no file outside your scratch. You never connect to the box, open a GPU, or request CelesTrak.

**Threat model.** A wrong answer in DEBRIS-Q's work:
- a check or control that cannot fail;
- a restart whose rerun was not compared, or compared against itself;
- a replay at different inputs, boundaries or images from the card's;
- a pacing verdict that ignores a late piece, or names a spell its sampler does not show;
- a fetch rule that can query CelesTrak more often than §5 allows;
- third-party data, a home path or per-object data in the repository.

Findings outside this model are notes and do not reopen the loop.

**Attack these, in this order:**
1. SIGTERM and stop: re-run Q1 (c) and C-Q5 on the desktop.
2. The fetcher: against the stub, show the most requests it can make in 24 hours under each failure.
3. Two restarts' reruns from Q3's records.
4. Four replays of your own choosing from Q3's records.
5. The lag and spells: recompute S1 for Q3 from the status and sampler records.
6. Twenty checks of your own choosing: the reference at b, the miss, T1.
7. The repository: no catalogue number, state, element set, data value, home path or personal string under `studies\` or `tests\`.

**Budget:** 3 hours of wall time and 30 CPU-minutes on the desktop, and up to 30 minutes of card time, run by the lead. Message the lead before passing any.

**Report:** your final message, under 1,200 words. Give each attack's verdict (confirmed, defect, or not determined) with its evidence. For every defect, give the exact passage and what it should say.

## What earlier rounds taught, applied here

- **A fetcher that stops for good** (DEBRIS-H): it lost 2 of 3 days of checks. §5 skips a failed slot within CelesTrak's rules, and keeps a stop for 403 and 429.
- **Checks only after the run** (DEBRIS-M): §6 runs them on each slot.
- **A crash on SIGTERM** (verifier-M): §4 fixes it and Q1 (c) tests it.
- **Pacing failed by its letter beside other loads** (H7(e), M's L1): §2 names spells from the sampler and fixes a cap and a recovery time before the data.
- **T3 on co-planar fragments** (H and M): T3b pairs across groups and planes.
- **A clock not checked against an outside one** (DEBRIS-N): pacing uses the wall clock.
- **Another user on the card** (DEBRIS-P): the card is kept free of it, and the sampler names any user at 1 % or more.

## The lead's slips so far

None yet.
