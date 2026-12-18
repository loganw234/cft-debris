# DEBRIS-Q: the v1.0 service, built, tested on the desktop, and run on the card (build report)

Written by DEBRIS-Q, 2026-12-14 (phase 1) and 2026-12-17 (phase 2), for cft-debris (MIT). The plan of record is `studies\DEBRIS-Q-plan.md`, draft 1 (SHA-256 `ba00cf6046df35a5...`), approved by Logan at 09:44 on 12-14 with all nine decisions at their defaults.
- Phase 1 (§1 to §6): what was built, how to run it, and Q1 (the desktop gate).
- Phase 2 (§2a, §7 to §11): the user's section; Q2 and Q3, the lead's card runs, judged from their records; the v1.0 run's criteria; the limits.
- Fix round 1 (§12, and notes in §2, §2a, §8, §9, §11), 2026-12-17: the fetcher's fix for verifier-Q's defect, its controls, and Q1's service and fetcher controls again.

**Labels** are the plan's: MEASURED (a log in `studies\debris-q\logs\`, each naming its script's SHA-256 and its criteria; each script version is kept in `studies\debris-q\scripts\` under the first 12 hex digits of its hash), READ, COMPUTED, ESTIMATE (with basis and range), BELIEVED, INFERRED. Per-object data (seeds, states, check tables, run folders) stay in the ledger's `debris-q\`. Logs here name objects only by seed index.

## 1. What was built

| file | what it does |
|---|---|
| `tests\q_svc.py` | The service: `init`, `start`, `stop`, `pause`, `resume`, `status`, `rate`. Two tracks (Q64, Q256), one piece = one `n_run` (case H, s = 1 images), paced on a clock map, checkpoints in `manifest.tsv`, restart reruns compared bit for bit, the SIGTERM flag. A copy of DEBRIS-M's `m_gsvc.py` with the plan's §1-§4 changes; standard library only. |
| `tests\q_gpu.sh` | The lead's wrapper in cft-gpu: `prep` (copy and check the stage), `build` (n_run at the pin, through `build_p.sh` unchanged), `svc` (q_svc.py's commands), `back` (copy a run folder out, with a checked SHA-256 list). |
| `tests\q_stage.py` | The seed and stage path: `bank`, `runs`, `ctl`, `seed1`, `base`, `stage` (a fresh seed's stage), `q2` (Q2's stage, from DEBRIS-P's), `redact`. |
| `tests\q_win.py` | The Windows companion, one process at below-normal priority: the fetch (§5), group changes and decays (§8), the live checks (§6), the hourly replays and the marks' replay (§7), `wstatus.json` (which the service folds into `status.json`). It reads the run folder by a configured path and writes nothing there. |
| `tests\q_fetch.py` | The fetcher: H's query, groups, gzip and User-Agent, 3-hour slots, and §5's rule. From fix round 1, each slot is tried once, ever, and any fault after a request stops the fetcher (§12). |
| `tests\q_check.py` | The live checks: eligibility, b, SGP4 through Orekit (Java 8), the miss, T1, T3b; mode `t3b-h` asserts T3b's pairing on DEBRIS-H's slots. |
| `tests\q_replay.py` | The hourly replay of a drawn piece on the desktop's software `n_run`, the marks' replay (cft_golden's interpreter), and the marks' selftest. |
| `tests\q_stub.py` | Q1's stand-in for CelesTrak, on 127.0.0.1 only: DEBRIS-H's recorded slot files, with planted faults and group changes. |
| `tests\q_q1.py` | Gate Q1: modes `e`, `sig`, `L`, `cq1`. |
| `tests\q_lib.py`, `q_below.py`, `q_build.sh` | The configuration, logs, the replay draw (seed 20261214); below-normal starts; the desktop build. |
| `tests\q_p2.py` | Phase 2: Q2 and Q3 judged from their records (S1 to S6, the spells, the clock), and the desktop check of `q_svc.py`'s text fixes (§7 to §11). |
| `tests\q_winstart.ps1` | Phase 2: the WMI start with the console hidden, `-Show` for its control, `-DryRun` (§2a, §11). |
| `tests\q_fix.py` | Fix round 1: the fetcher fix's controls (a) to (d), on a fake opener and a simulated clock, and the same controls on Q3's code; from fix 2, (e) a hold after a catch-up and (f) STOP that cannot be written (§12). |

## 2. How to run it

A run has three parts:
- **A root:** a folder holding `in/`, the stage, with its own `EXPECTED.sha256` and `plan.json`.
- **A run folder** in the root, made by `init`.
- **The companion's out folder,** on Windows.

On the card host, through `tests/q_gpu.sh`:

```
q_gpu.sh prep <staged in/> <root>                 # copy in/ once; check every file's SHA-256; no CR byte in a script
q_gpu.sh build <root> <pin .tar> <pin SHA-256> <pin commit>
q_gpu.sh svc <root> init <run> --track Q64:fp64:<chunk> --track Q256:fp256:<chunk> --pieces N
        --clock real --leaps <tai-utc.dat> [--companion-status <wstatus.json>] [card options]
q_gpu.sh svc <root> start|stop|pause|resume|status|rate <run>
q_gpu.sh back <root> <run> <new folder>           # copy the records out, with a checked SHA-256 list
```

Each command's role:
- `start` holds the terminal until the service ends. It is started through WMI, so no shell owns it. Q2 and Q3 used `tests\m_winstart.ps1`, which opens a visible window. **The v1.0 run starts through `tests\q_winstart.ps1`**, which does the same with the console hidden (§2a). The lead's control passed at 2026-12-17 13:03 (§11).
- `stop` writes a `STOP.<pid>.<ns>` file. `pause` writes `PAUSE`; `resume` renames it. SIGTERM and SIGINT act as `stop`.
- A restart is `start` again: each track's latest recorded piece runs again and must equal its record.

The companion runs on Windows: `q_win.py run --cfg <companion.json> [--until-done]`, and `q_win.py stop --cfg ...`.

The lead's exact commands for Q2 and Q3 are in the ledger's `debris-q\q2-q3-commands.md`.

## 2a. Start, stop and read the service (the user's section)

The service runs in WSL's `cft-gpu` beside the RTX 5060 Ti. The companion runs on Windows. Below, `<root>` is the service's root in `cft-gpu` and `<run>` its run folder's name (Q3's run was `Q3`).

**Start.** Once a run folder exists (`init`, §2), start the service from Windows so that no shell owns it:

```
powershell -NoProfile -ExecutionPolicy Bypass -File tests\q_winstart.ps1 -Tag <new name> -OutDir <a Windows folder>
    -Command "C:\Windows\System32\wsl.exe -d cft-gpu -- bash <root>/in/tests/q_gpu.sh svc <root> start <run>"
```

- This is the v1.0 run's start, not `m_winstart.ps1`.
- The script records the start in `<OutDir>\<Tag>.start.json` (refused if it exists), with the console's window hidden. `-Show` gives the visible window of `m_winstart.ps1`; `-DryRun` prints what it would do and starts nothing.
- **Its control** (the lead, 2026-12-17 13:03, MEASURED; the ledger's `debris-q\lead\winstart\ctl-show.*` and `ctl-hide.*`): a 20-ping command started with `-Show` opened 1 new window (Windows Terminal's), and started hidden opened 0. Both pings wrote 20 replies. So the hidden start runs its command to the end with no window to close.
- Then start the companion on Windows, at below-normal priority: `q_win.py run --cfg <companion.json>`.
- A start when a service already runs is refused. A start after a stop is a restart: each track's latest piece runs again and must equal its record (`REWRITE ... equal`).

**Stop.** `q_gpu.sh svc <root> stop <run>` writes a stop file. The running piece finishes, the service writes its status and exits 0. A `kill -TERM` of the service's process does the same. Never close a window to stop it, and never kill `wsl.exe`: either can end the piece without a record (it is rerun at the next start). Stop the companion with `q_win.py stop --cfg <companion.json>`.

**Pause and resume.** `pause` holds new launches after the running piece; `resume` lets them go. The pieces missed are run back to back afterwards (the catch-up of §2 of the plan).

**Read.**
- `q_gpu.sh svc <root> status <run>` prints `status.json` in a few lines: its age and the pid; pause and stop; each track's state, piece, lag now and largest, behind, late and marks; the companion's fetch, checks, replays and events; and every ALERT waiting for a person.
- `rate <run>` prints each track's median piece wall and R over the recorded pieces.
- `logs/qsvc.NNN.log`, one a start: `TRACK` (the stage checked), `RESUME`, `LAUNCH`, `PIECE <track> pNNNN aNN run: OK; ... on time | BEHIND lag X s; ...` (one a piece), `RERUN` and `REWRITE` (a restart's check), `STOP`, `ALERT`, `END`, `EXIT`.
- The companion's `wstatus.json` and `logs/qwin.NNN.log`: `FETCH` (one a slot), `CHECKS`, `REPLAY ... EQUAL` (one a track and hour), `SELFTEST`, `EVENT`, `ALERT`. Its `checks/slotNN.tsv`, `replays.tsv` and `events.q.tsv` are per-object: keep them in the ledger.

**When an alert needs a person.**
- A fetch answered 403 or 429 writes the companion's `fetch/STOP` and stops the fetcher; only Logan's word removes it. Other fetch failures only skip their slot.
- From fix round 1 (§12): any fault inside a slot after its first request (a file that cannot be written, a response not expected) also writes `fetch/STOP`, naming the fault, and its slot reads `fault` in `slots.tsv`. If STOP itself cannot be written, the alert says so and the fetcher goes on with the next slot. A slot whose process ended mid-slot reads `interrupted`, with an alert, and is never requested again. Each slot is tried once, ever.
- A restart's rerun that differs stops its track (`track Q64 stopped: ...`). Do not restart it over the difference; report it.
- A replay that differs raises an alert and voids the track's later checks; the service runs on.
- The card's lock held by another session for over an hour pauses the track and says so.

## 3. Q1, the desktop gate

**The setup:**
- 64 objects; their seed is (i)'s fresh seed, from H's SH0 fetch.
- T_s is 2,933,400 s on M1's TDB axis.
- Both tracks run on the desktop's software `n_run` (mingw, libcft at 9e8ff270). This is the functional form; no timings were made.
- The stub stands in for CelesTrak, on 127.0.0.1 only.
- Every criterion is fixed in its script before the data, and asserted.
- The verdicts are MEASURED, in `studies\debris-q\logs\`.

| | what | log | result |
|---|---|---|---|
| (a) | 18 pieces a track, each record held to the manifest; the final status (lag, behind, late, the companion's status folded in) | `q1_L.001` A1 | PASS |
| (b) | Pause: no launch between PAUSE and its removal. A stop ends after the running piece, exit 0. A stop file written while no service ran is reported at the next start, not acted on. Every restart's reruns equal (6 of 6). | `q1_L.001` B1-B4 | PASS |
| (c) | SIGTERM raised in the service's own process mid-piece: `STOP signal 15 (SIGTERM) seen`. The piece ended OK and was recorded; exit 0; the restart's reruns were equal. | `q1_L.001` C1, B4 | PASS |
| (d) | The service killed by its PID mid-piece (TerminateProcess). Its `n_run` ended within 0.2 s (the job object). The killed piece had no row; the next start recorded it as attempt 2, and its reruns were equal. | `q1_L.001` D1, B4 | PASS |
| (e) | The stub's 500, 503, timeout (75 s against the 60-s limit), bad body, 429 and 403, each by §5's rule and logged | `q1_e.002` (r1 `q1_e.001`: §6) | PASS |
| (f) | Live checks on H's slots 1-5, both tracks: T1 on every check, T3b on every check with a partner. Statuses: checked 12 and 14, decayed 2, beyond 24 and 24. T1 outside 1 %: 0. T3b: 20 with a partner, 0 failed. | `q1_L.001` F1 | PASS |
| (f) | T3b's pairing on H's first-day slots (J3's binary64 track): 2,418 checks, all with a partner more than 100 km away; the least plane angle 12.19° | `q_t3b_h.001` | PASS |
| (g) | 6 hourly replays (3 hours × 2 tracks, 20 lanes each), all equal. The marks' selftest (lanes 0 and 1, each track) equal. | `q1_L.001` G1 | PASS |
| (h) | `events.q.tsv` in events.tsv's columns, 5 rows: the planted decay (Q64, seed index 15) as one `m1_decay`; the planted drop as one `left_group`; the planted add as one `joined_group`; two group changes from H's own slot 1 | `q1_L.001` H1 | PASS |
| (i) | A fresh 64-object seed by `h_seed.py fit` from H's SH0 fetch, staged and run. Its CPU: 186.0 cycle-CPU-s (65.8 s of process time) and 108.9 s of wall time at `--procs 2` | `h_seed_fit1.001`, `q1_L.001` I1 | PASS |
| C-Q1 | A bit flipped in Q64's last record and in Q256's piece 5. Q64's rerun differs and the track stops. Q256 stops at resume (piece 5 against its manifest SHA-256) with no rerun. Exit 0, one alert a track. | `q1_cq1.002` | PASS (fails as specified) |
| C-Q2 | Hour 1's replay of Q256 with one drawn lane's x moved one unit up reports that lane, and only it | `q1_L.001` C2 | PASS (fails as specified) |
| C-Q3 | The stub's 403: the fetcher writes STOP and alerts, and makes no further request | `q1_e.002` | PASS (fails as specified) |
| C-Q4 | **As written, it could not fail by construction** (§6). Replaced by the broken 1-s pair (b and b + 61 s), whose T1 error is 466,108 m and fails. The same check at b and b + 1 s passes. | `q_t3b_h.001` | PASS (replacement fails as specified) |
| C-Q5 | Two stop files 1 ms apart: both are in `stops.tsv`, seen by the running service | `q1_L.001` C5 | PASS |
| C-SIG | The dispatch's control of (c): the same raise with SIG_IGN in place of the handler gives no STOP line, launches pieces 1 and 2 after the signal, and exits 0 with no stop. So the handler is what stopped the piece in (c). | `q1_sig.001` | PASS |

**Pacing in run L** is functional, at the test's speed 8 on a shared desktop. The clock map was `launch:+30 s`.
- Spells of the OK pieces: 23 on time, 19 BEHIND, 11 LATE. Behind and late are counted, with no pass condition.
- The largest lag: 91.4 s on Q64 and 134.2 s on Q256.
- Software pieces take 21-33 s of wall time against a 75-s piece at speed 8, and the planned restarts add more.

**CPU (cycles / 2.5e9, `tests/cpurun.py` and in-script accounting):**
- run L: 1,205.7 s;
- (e) r1 and r2: 26.6 s and 26.8 s;
- C-SIG: 63.6 s;
- C-Q1: 21.4 s;
- the companion over run L's copy (the Q2 form, below): 54.3 s.

**The companion over a copied-back run folder** (a functional check for Q2's step 6, not a gate):
- The run: `q_win.py run --until-done` with no fetch, over run L's ledger copy (no `in/`, no `work/`, no INIT or runs files).
- Result: both selftests EQUAL, and 6 replays equal with the same draws as run L. It took 59 s of wall time.

### (e) and C-Q3

`q1_e.002` (r2, 11:31-12:10) is the run of record. The stub served DEBRIS-H's recorded slots, with one entry of its script for each slot made, 60 s apart:
- slot 1: ok;
- slot 2: 500 on the second group;
- slot 3: ok;
- slot 4: 503;
- slot 5: ok;
- slot 6: no response (75 s);
- slot 7: a bad body;
- slot 8: ok;
- slot 9: 429;
- slot 10: 403.

Results (MEASURED):
- **E1:** the 4 ok slots were kept, each body byte for byte H's recorded file.
- **E2:** the next request came 900.4 s after the 500 and 900.1 s after the 503, on the stub's own log. Each ended its slot with an alert, and the slot after it was made.
- **Missed slots:** the slots due while the fetcher held were marked missed, not made.
- **E3:** the no response ended its slot with an alert and no STOP.
- **E4:** the bad body was kept as rejected, and its slot ended with an alert.
- **E5:** the 429 wrote STOP and alerted, and no request was made until the simulated person renamed it.
- **C-Q3:** the 403 wrote STOP and alerted. The stub saw 0 requests after it over 66 s, and the next slot was refused.
- **E6:** one User-Agent; every URL on 127.0.0.1; each group at most once a slot.

## 4. The run folder and the companion's folder

**The run folder** `<root>/<run>/` is written only by the service:
- `service.json` holds init's settings and is hashed into every log.
- `clock_map.json` holds the clock (real: H's map with the leap table; `launch:+S`; or unpaced).
- `manifest.tsv` has one row a recorded piece: track, piece, attempt, the record's and marks' paths, SHA-256 and bytes, launch, end, kind, the INIT's and runs file's SHA-256, first due time and lag.
- `rewrites.tsv` has one row a restart's rerun: record, marks, the manifest's hash and inputs, each equal or different.
- `stops.tsv` lists every stop file seen.
- `status.json` holds pid, clock, pause, stop, each track's state, lag, behind, late, marks and last piece, the alerts, and the companion's `wstatus.json` folded in.
- `logs/qsvc.NNN.log` is one log a start; `logs/starts.tsv` maps each start's pid to its log.
- `out/<track>/pNNNN.aNN.{seg.bin, marks.bin, calls.tsv, prov.txt, stdout.txt, stderr.txt, open.txt}` holds each attempt's record (the state at the piece's end, every lane), marks and the executor's call log.
- `work/<track>.{init,runs}.bin` is the running piece's inputs, rebuilt from the stage and the previous record.
- Control files: `service.lock`, `STOP.*`, `PAUSE`.

**The companion's out folder** is written only by the companion:
- `fetch/slotNN/gp-<group>.csv`;
- `fetch/requests.tsv`, one row a request: slot, group, URL, time, outcome, bytes, SHA-256, encoding, rows, findings and the rule that followed;
- `fetch/slots.tsv` and `fetch/STOP`;
- `checks/slotNN.tsv`, one row a check: per object, so ledger only;
- `replays/` (work), `replays.tsv` (track, hour, piece, lanes, equal or DIFFERENT, why, differences, planted) and `marks.tsv`;
- `events.q.tsv`, `wstatus.json`, `companion_state.json` and `logs/qwin.NNN.log`.

**Per-object data stay in the ledger:**
- seeds;
- stages (bases);
- records and marks;
- check tables;
- fetched files;
- events;
- the copied run folders.

## 5. Configuration keys (for DEBRIS-R's settings file)

- **The scripts' configuration** (`--cfg`, JSON; `tests\q_lib.py` `cfg_load`). Required: `repo`, `scratch`, `ledger`, `downloads`, `java`, `boxin`, `fp256`, `bin`, `m1bin`, `frame_table`, `py`. Optional: `logs`, `kept`, `dq`, `work`. Logs write each root key's value as `<key>`.
- **The companion** (`q_win.py`, JSON):
  - `root`, `run`, `stage`, `out`, `nrun`, `java`, `boxin`, `fp256`, `repo`;
  - `seed_files` (`{group: csv}`; none for a seedless stage);
  - `fetch` (`enabled`, `t0_unix`, `slot_s` 10800, `spacing_s` 10, `base` (null = CelesTrak's), `last_slot`);
  - `tick_s`.
  - Tests only: `test` and `plants`. Without `test`, the companion refuses a non-default `slot_s`, `spacing_s` or `base`, and any plant.
- **The service** (`q_svc.py init`):
  - `--track NAME:FMT:CHUNK` (repeated), `--pieces`, `--clock`, `--leaps`, `--companion-status`, `--stage`, `--nrun`;
  - card: `--chunk-env`, `--artifact`, `--expect-device`, `--env KEY=VALUE`, `--lock`, `--smi`, `--smi-index`;
  - limits: `--abort-ms`, `--warmup`, `--early`, `--retry`, `--fail-min`, `--fail-window`, `--lock-wait`, `--lock-alert`, `--stop-grace`;
  - tests: `--test`, `--speed`, `--test-lanes`, `--test-abort`, `--test-sigterm`.
- **Fixed in code:** the replays' seed 20261214 (`q_lib.REPLAY_SEED`), depth 4096, 40 one-step segments of 15 s a piece, and the decay radius 6,498,137 m.

## 6. Deviations from the plan, and defects found

- **C-Q4 as written could not fail by construction.** T1 differences the reference at b and at b + 1 s, so a 60-s shift common to both instants cannot fail it (MEASURED: T1 error 3.27 m, the miss 467.7 km). The broken 1-s pair (b and b + 61 s) replaces it, and fails T1 as required (466,108 m). The lead's ruling, 12-14: the lead's slip 4.
- **The seed of Q2** is DEBRIS-M's (P's stage), not DEBRIS-H's as the plan's line 103 says (the lead's slip 3; nothing built on the wrong figure).
- **events.q.tsv lives in the companion's folder,** not the run folder: the Windows side reads the run folder only (the dispatch's correction).
- **SIGTERM on the desktop** is raised inside the service's own process (`TEST_SIGTERM`, `--test` only): on Windows a SIGTERM from outside a process ends it without its handler. The outside `kill -TERM` path is tested on cft-gpu in Q2.
- **The desktop's (d) is TerminateProcess,** the hard kill (`os.kill(pid, SIGTERM)` on Windows). The service's children are in a job object closed with it (on Linux, PDEATHSIG). On cft-gpu, `kill -TERM` is the handler's path (Q2); a `kill -KILL` there is (d)'s.
- **Q1 (e) r1 (`q1_e.001`) failed 2 of its checks through a defect in its judge, not in the fetcher.** E2 (the 503) and C-Q3 (the 403) compared the fetcher's request times, taken before sending, with the stub's log times, taken on receipt 1-2 ms later, through a 1-ms margin. So each fault's own request counted as a later request.
  - The stub's log shows the fetcher kept the rule (MEASURED, the ledger's `debris-q\q1\e-r1\stub\requests.tsv`): the next request came 900.3 s after the 500 and 900.4 s after the 503, and 60.2 s after the 429 (after the simulated person's rename). None came after the 403.
  - The fix reads what came after each fault on the stub's own log, entry by entry. The criteria are unchanged. r2 (`q1_e.002`) is the run of record.
- **C-Q1's first run (`q1_cq1.001`) stopped before its service started,** on a harness error: the copied run folder already held start consoles 1-4. The fix counts them. `q1_cq1.002` is the run of record. Log 001 has no verdict and stays as it is.
- **Run L's log named three catalogue numbers** in its PLANTS line (line 52), against the brief's rule that logs here name objects by seed index only.
  - The original is kept byte for byte in the ledger's `debris-q\logs-raw\q1_L.001.log` (SHA-256 `459f0594...`).
  - The copy here is headed by that hash, with line 52 written in seed indices (15 and 39; the added row's source is not in the seed). Nothing else differs.
  - `q_q1.py` now logs seed indices only.
- **A slot's 403 or 429** writes `fetch/STOP`. No request follows until a person renames it, as in DEBRIS-H.

## 7. Phase 2: how Q2 and Q3 were judged

- **The records** are the lead's, read only:
  - aggregates placed in `studies\debris-q\gpu\` by the lead (`PLACED.tsv` names each source with both hashes);
  - per-object copies in the ledger's `debris-q\` (`q3-back`, `q2-back-r`, `q2-back-p`, the companions' folders, the seed, the stage, the samplers).
- **One script,** `tests\q_p2.py`, with seven modes (`pace`, `bits`, `fetch`, `checks`, `manifest`, `events`, `clock`) and `svctext` (§11). Each mode's criteria are written in the script before its data and asserted. Its logs are `studies\debris-q\logs\p2_<mode>.NNN.log`: counts, times and aggregates only. The spells' process names went to the ledger only (`debris-q\p2\spells.q3.tsv`).
- **Harness errors, kept as written:** `p2_checks.001` stopped before its first check (the leap table not loaded); `p2_checks.002` stopped after S4's verdicts, in the Q64-against-Q256 part (t compared as unnormalised fractions). `p2_checks.003` is the run of record. `p2_clock.001` did not find Q2r's onset (below); `.002` and `.003` add readings labelled "added after the data".
- **CPU:** phase 2's analysis used under 1 CPU-minute (MEASURED, cycle-CPU, the scratch's `cpu.tsv`).

## 8. Q2, the card: the build and the rate

**The build** (the lead's `q_gpu.sh build`, READ from its consoles): n_run at the pin (cft-fp256's tar, SHA-256 `6c56d178...`), on hipcc for sm_120 with CUDA 12.9.
- Q2's n_run is `63a8cba8...`, Q3's `04ee6308...`.
- Both consoles show the same inputs: the tar, `include/cft.h`, `build_p.sh`, `tests/n_run.c` (`36950f85...`) and the build script. With times and roots masked, their only differences are the hashes of `libcft.a` (`5b03ebce...` and `36f83631...`) and of n_run.
- So the difference starts at the library, before n_run is linked. INFERRED, not tested: the build is not byte-reproducible (an archive's member times, or the CUDA compiler's per-compilation identifiers). The lead's `strings` check found neither root's name in either binary.
- **What is pinned instead of the binary:** each start's log names n_run's SHA-256 and the device's line, and every piece's line says `device same as the reference`. The manifest holds each piece's INIT, runs file and record SHA-256 (§9 S5). And a third executor, the desktop's software n_run, replays the card's pieces bit for bit: 50 replays and 4 reruns, all equal (§9 S2). The bits are held to the inputs, not to one binary.

**The paced hour with SIGTERM (Q2p, 12-14):**
- The real `kill -TERM` in `cft-gpu` gave `STOP signal 15 (SIGTERM) seen` 0.10 s later. The running piece (Q64 p0002) ended OK, and the service exited 0. This is the outside SIGTERM that Q1 (c) could not send on Windows (§6).
- The restart's reruns (Q64 p0002, Q256 p0001) were equal. Both replays of hour 0 and both selftests were equal (`p2_bits.001`).
- Lags (MEASURED, `p2_pace.001`): Q64 0.0 s on every run piece, 57.7 s on its rerun. Q256 49.3 to 51.2 s, 289.7 s on p0002 after the restart, and 767.1 s on its rerun.

**The rate (Q2r, 12-15, unpaced, 6 pieces a track at 2,687 objects; the lead's `rate`, MEASURED):**

| track | piece wall, median | range | R_track |
|---|---|---|---|
| Q64 (binary64) | 107.74 s | 107.49 to 107.83 s | 5.5724 |
| Q256 (binary256) | 118.58 s | 118.36 to 119.00 s | 5.0580 |

- **R_both = 2.6379,** both tracks over 1,364.72 s, within the plan's ESTIMATE (about 2.4, range 1.8 to 3.2).
- **The clock behind it (slip 14):** the service's times are `time.time()` in `cft-gpu`, the VM's real-time clock. DEBRIS-N found the VM's monotonic clock slow by 3 to 7 % under desktop load. The samplers ran in `sample` mode, not `clock` mode, so there is no direct reading of the VM's clock against Windows'.
  - **What phase 2 measured instead** (`p2_clock.001` to `.003`): the WSL VM's processor use in the sampler rises when a piece launches and falls when it ends. Each edge is placed inside its 10-s sample by its fraction, giving a Windows time to set against the log's WSL time.
  - **In Q3, 24 hours, 141 of 144 cycles** (3 left out for other work in the VM): Windows − WSL was −0.109 s at the median onset (10th to 90th percentile −0.705 to +0.331 s) and −0.080 s at the median end.
  - **The drift, both fits** (`p2_clock.003`). A least-squares line over all 141 cycles has slope −5.88 ppm at the onsets and +3.47 ppm at the ends: −0.51 s and +0.30 s over 24 h (residual sd 1.89 s and 0.96 s, pulled by a few outliers up to −22.2 s and +9.6 s). Refitted on the cycles within 1 s of the median (138 onsets, 134 ends; this refit was added after the data and is labelled so in the log): −0.54 ppm and +2.43 ppm, −0.05 s and +0.21 s over 24 h (residual sd 0.38 s and 0.42 s). The earlier text here gave only the refit.
  - **The method's resolution:** each edge comes from 10-s samples, placed in its sample by its fraction on the assumption of a linear ramp, about ±0.4 s an edge (§11). A drift of 0.2 to 0.5 s over 24 h, a few ppm, is near that resolution: both fits say the drift is under about 6 ppm, and neither can say more precisely what it is.
  - **Cycle by cycle** (about 230 s each), WSL span over Windows span was 0.99806 to 1.00391 (10th to 90th percentile). At a desktop busy median of 6 processors or more (13 cycles) it was 0.99753 to 1.00439 (10th to 90th percentile), median 1.00194.
  - So in Q3 the VM's real-time clock kept Windows' time to within about 0.1 s at the median, with a drift under about 6 ppm (0.5 s over 24 h by the all-cycle fit), at every load bin. There is no sign of N's 3 to 7 % (MEASURED).
  - **For Q2r itself:** its sampler began 1.9 s before the first launch with the VM already busy (the service's own start), so the onset cannot be timed. The end agrees to +0.071 s.
  - **What is left open:** Q2r's start offset, so its span on Windows' clock is not measured. INFERRED from Q3, under a like desktop load (Q2r busy median 2.88, Q3 2.94): if Q2r's start offset lies within Q3's 10th-to-90th range, R_both on Windows' clock lies between 2.6364 and 2.6384.
- **The lead's note,** that Q2r's times "come from Windows' clock, through cft-gpu", needs one correction: they come from the VM's real-time clock, which Q3 shows held to Windows' (above).

## 9. Q3, the shake-down, against S1 to S6

**The run** (the lead's, READ):
- T_s was 2026-12-16 12:38:50.816 −0700 (5,341,200 s on M1's TDB axis), with 2,690 objects from the fresh seed.
- It ended with `END` and `EXIT 0` at 12-17 12:31:52, after 144 of 144 pieces a track.
- The planned restart came at about hour 17.7, not at hour 12 as the plan said (the lead's timing): `svc stop` at 06:23:35, restarted through WMI at 06:23:50.
- The companion made 8 slots and was stopped by its STOP file at 12:32:16.
- The seed's fit took 137 CPU-min (the lead's; ESTIMATE 130, range 100 to 160).

| | criterion (the plan's) | result | log |
|---|---|---|---|
| S1 | §2's rule (a) to (c), every spell named from the sampler | **PASS by the lead's reading** (below) | `p2_pace.001` |
| S2 | every replay and every rerun equal; every mark replayed | **PASS:** 48 of 48 replays equal, each at the piece and 20 lanes the draw gives (recomputed); 2 of 2 reruns equal in all 4 comparisons; marks 0 in all 288 rows, so none to replay; both selftests equal; no alert | `p2_bits.001` |
| S3 | every slot made or its failure handled by §5's rule; no 403 or 429 | **PASS:** 8 of 8 slots, 32 requests, every one 200; each group once a slot; each slot's first request 2.9 to 9.5 s after its due time, 10.0 s apart; every kept body's SHA-256 and row count its table's | `p2_fetch.001` |
| S4 | every eligible set checked or counted out by rule; T1 on every check, and T3b as fixed | **PASS:** the eligible sets recomputed independently of the companion: 0, 0, 32, 204, 0, 0, 1,221 and 739 at slots 1 to 8, equal to the check tables; e_q, b and k recomputed equal; 2,196 checks a track, all `checked`; T1 failures 0 (flag and the 1 % bound recomputed); T3b partners recomputed equal, failures 0, none without a partner | `p2_checks.003` |
| S5 | `manifest.tsv` checks; the planned restart's reruns equal | **PASS** (the checks fixed in `q_p2.py`, as the plan named none): the ledger's copies match their `COPIED.sha256` (Q2r 91, Q2p 107, Q3 2,040 files); 144 run rows a track, pieces 0 to 143 once; every record and marks file present with the row's SHA-256 and bytes; marks empty; each record one record whose every lane's t is T_s + 600 (p + 1); each first due time the clock map's; lag = max(0, launch − due); the reruns' new records and marks equal the run rows'; every INIT SHA-256 distinct. Q2r and Q2p the same | `p2_manifest.001` |
| S6 | every decay and group change written with its evidence | **PASS:** group changes recomputed from the seed fetch and the 8 slots: 2, both `joined_group` (slots 4 and 7), equal to `events.q.tsv`'s 2 rows, whose evidence names files whose SHA-256 match; no lane at or below 6,498,137 m on either track at any of the 144 boundaries (the least radius 6,612,817 m), so no decay; the lead entered both rows in the ledger's `events.tsv` | `p2_events.001` |

**S1, by the lead's reading of §2.**
- The reading is the lead's (slip 5, recorded on 12-14 before Q3's data). (c) holds everywhere. (a) applies only to lags above (c)'s 5-minute line: such a lag must fall in a named spell, (b) caps it at 30 minutes, and the track must be on time within 60 minutes of the spell's end. The second track's lag by design, about 50 s, is measured and reported, not a failure.
- Read by the letter, (a) fails: Q256 was behind in 141 of its 144 run pieces outside any spell, because the shared card's lock makes it wait for Q64's piece (MEASURED).
- **Results (MEASURED):**
  - 0 run pieces over 300 s behind.
  - The 2 reruns (lags 287.6 s on Q64 and 394.7 s on Q256) fell inside the restart's spell, under the 30-minute cap.
  - Each track's next piece (p0107) started 0.0 s and 48.1 s behind, 25 s and 133 s after the spell ended.

| track | lag: min / 10th / median / 90th / max | behind | piece wall: min / 10th / median / 90th / max | LATE |
|---|---|---|---|---|
| Q64 | 0.0 / 0.0 / 0.0 / 0.0 / 0.0 s | 0 of 144 | 106.6 / 106.9 / 107.8 / 108.9 / 112.3 s | 0 |
| Q256 | 47.7 / 47.9 / 49.0 / 50.1 / 58.8 s | 144 of 144 | 116.2 / 117.3 / 118.8 / 119.8 / 121.6 s | 0 |

**The spells** (MEASURED, `p2_pace.001`; each kind fixed in the script before the data):
- **(4) The planned restart:** 06:23:35.654 (the stop file) to 06:27:41.090 (the last REWRITE), 245 s.
- **(2) The desktop's other load above 8 processors** (busy, less the sampler's own, the WSL VM's share for our pieces, the companion, its n_run replays and its Java checks):
  - 35 spells, 10 s to 640 s, peaks 8.06 to 11.72 processors.
  - The longest were Wed 15:07:33-15:13:03 (330 s, peak 10.85) and Thu 10:27:35-10:38:15 (640 s, peak 11.72; the second spell below adds to it).
  - Pieces ran in 21 of them. Their walls were at most 4.5 s and their lags at most 3.2 s from their track's medians. None moved a piece.
  - **The rule, exactly** (a note of fix round 1; `q_p2.py`'s `mode_pace`, `p2_pace.001`). The data are the sampler's `samples.tsv` (columns `busy`, `vm`, `self`, in processors from cycle counts, one row a 10-s sample ending at `utc`, of length `dt_s`) and its `procs.tsv`.
    - For sample k: other_k = busy − self − min(vm, c) − ours_k.
    - c = 1.10 if any of our pieces overlaps [utc − dt_s − 2 s, utc + 2 s], and 0.10 otherwise. "Our pieces" are each piece's run rows, from the first launch to the last end, and the two reruns.
    - ours_k = the sum of `procs.tsv`'s `cpu` rows for sample k whose PID is the companion's (read from `qwin.001.log`'s "; pid N") or whose name is `n_run`, `n_run.exe`, `java` or `java.exe`.
    - A sample counts when other_k > 8.0, and counted samples at most 60 s apart form one spell. That gives **138 samples** in the 35 spells.
  - **The sampler's own `others` column** is busy − vm − self: all of the VM removed, and ours not. It exceeds 8.0 in **79 samples** (logged beside, and the count verifier-Q found). The rule above removes at most 1.10 processors of the VM, so the VM's use beyond that counts as other load. That is why it counts more. INFERRED: most of the 59 extra samples lie in the episode of other work in the VM below (Thu 10:27:25-10:39:45, about 74 samples, the VM up to 6.74 processors).
- **(1) The card at 1 % or more, other than the VM:** one 10-s sample, Thu 12:16:25, the System process's copy engine at 1.13 %, between pieces.
- **(3) The lock held by another session:** none (lock wait 0.0 s on every piece).
- **Other work in the WSL VM** (an episode, not a spell kind of §2):
  - Thu 10:27:25 to 10:39:45, up to 5.66 processors above ours (the VM at 6.74). It matches another project's run, booked on the desktop and released at 10:39:54 (INFERRED from the lead's note). Pieces 131 and 132 ran in it unchanged.
  - Thu 06:07:43 to 06:08:03, 1.51 processors above ours, just before Q64 p0105's launch, with no piece running. Not identified; INFERRED possibly our own service preparing that piece.
- **The desktop over Q3** (processors of 12, min / 10th / median / 90th / max): busy 1.22 / 1.39 / 2.94 / 5.65 / 11.90; others, ours removed, 0.83 / 1.24 / 2.52 / 5.09 / 11.72; the WSL VM 0.02 / 0.03 / 0.04 / 1.02 / 6.74.

**Measured, no pass condition** (`p2_checks.003`):

| horizon | checks | miss median | 90th | max |
|---|---|---|---|---|
| 6-24 h | 1,005 | 1.627 km | 4.152 km | 22.312 km |
| 24-48 h | 891 | 4.409 km | 9.034 km | 45.028 km |
| 48-72 h | 140 | 7.367 km | 17.807 km | 98.488 km |
| 72-168 h | 132 | 19.877 km | 50.654 km | 436.729 km |
| 168 h and more | 28 | 49.832 km | 164.221 km | 218.891 km |

- The two tracks' misses are equal to the printed millimetre in every bin.
- **Q64 against Q256:** the distance between the tracks' positions at each check's boundary had a median of 3.5e-7 to 9.3e-7 m by bin, and a maximum of 6.3e-6 m.
  - Over all 2,690 lanes at each hour's boundary, the maximum grew from 1.15e-7 m at hour 1 to 1.47e-5 m at hour 24 (the median from 2.4e-8 to 2.7e-6 m).
  - binary64's rounding over a day of Z is under 15 micrometres, for every object.

## 10. The v1.0 run's criteria, as written

From the plan ("The gates"), fixed before Q3: S1 to S6 over 72 hours, with no planned restart, and **V0, no intervention.** No one acts on the service between start and end, except a stop Logan asks for, which voids the run. A failed fetch is not an intervention, and neither is its alert.

For the run, S1 is judged as in §9: by the lead's reading of §2, unless Logan rules otherwise before it starts. The plan's (a) by its letter cannot hold for the second track.

## 11. Limits

- **SIGTERM, both ways.** On the desktop, Q1 (c) raised SIGTERM inside the service's own process (`TEST_SIGTERM`, `--test` only): a SIGTERM sent to a process on Windows ends it without its handler. The handler's control (C-SIG) showed it was the handler that stopped the piece. On the card's host, Q2p sent a real `kill -TERM` from outside, and it passed (§8). The Windows companion has no SIGTERM path; it stops by its STOP file.
- **The clock (slip 14).** Q2r's R_both rests on the VM's real-time clock. Q3 shows that clock held to Windows' within about 0.1 s at the median, with a drift under about 6 ppm (both fits in §8: −5.88 and +3.47 ppm over all cycles, −0.54 and +2.43 ppm within 1 s of the median), but Q2r's own start offset is not measured (§8). The VM's busy edges are a proxy accurate to about ±0.4 s an edge. The sampler's `clock` mode beside the v1.0 run would give a direct reading.
- **The binary.** n_run is not byte-reproducible from the same inputs (§8, INFERRED cause). What is reproducible is the records: the same INIT and runs give the same record on the card and on the desktop's software executor.
- **Hidden starts.** `m_winstart.ps1`'s starts opened visible console windows, and closing one would kill its process. `tests\q_winstart.ps1` passes `Win32_ProcessStartup.ShowWindow` = 0 (SW_HIDE) to `Win32_Process.Create`, with `-Show` (1) for the control.
  - Its start record counts the console windows before the start and 2 s after, any new visible window of the started process's tree, and the console hosts created.
  - DEBRIS-Q ran only its `-DryRun` (both ways: the startup object built, the window look working, nothing started). The brief allows no detached start of DEBRIS-Q's own, so the control was the lead's.
  - **The control passed** (the lead, 2026-12-17 13:03, MEASURED; `debris-q\lead\winstart\ctl-show.start.json` and `ctl-hide.start.json` in the ledger). The command was a 20-ping. With `-Show` it opened 1 new visible window, of Windows Terminal's class. Hidden, it opened 0 new windows, and its console host stayed inside the started tree. Both wrote 20 replies. So SW_HIDE holds with Windows Terminal as the default terminal on this desktop.
  - The v1.0 run starts through `q_winstart.ps1`, not `m_winstart.ps1`.
- **The planned restart's place:** hour 17.7, not about hour 12 as the plan said (the lead's timing; nothing depends on it).
- **The TRACK line's text** read "25 hours, 144 pieces" in Q3. The arithmetic was right: 25 hours of runs files were staged (hours 0 to 24, 150 pieces), and 144 pieces of 40 steps of 15 s (24 h) ran. The words did not say which was which. `q_svc.py` now writes "runs staged for 25 hours (150 pieces), 144 pieces to run (24.00 h)". Nothing was re-run for it; the check is `p2_svctext.002` on the desktop (`.001` failed on its own selection of lines, a harness error).
- **Machine paths in the placed records.** Q2's and Q3's `logs/starts.tsv` carry the run's root as given (a folder in the VM user's home folder), and `service.json` and the logs' line 20 carry the card's lock path in the same home folder. No personal name is in them. `q_svc.py` now writes the root as `<root>` in `starts.tsv` (`p2_svctext.002`). The lock path is a service argument (`--lock`), so the lead chooses it. The placed copies are left as they are; redacting them is the lead's call.
- **The service's file changed after Q3.** Q2 and Q3 ran `q_svc.py` `919c5310...` (kept in `studies\debris-q\scripts\`). The repository's is now `07fb4dc6...`. The diff is the two text fixes above and nothing else. A v1.0 stage must carry the new file, so its `EXPECTED.sha256` differs from Q3's.
- **Events:** the two group changes are in the ledger's `events.tsv` (2 rows of round DEBRIS-Q). This repository carries only their count.
- **Not done in phase 2:** no run on the card, WSL, the box or the network; no timing; Q2 and Q3 were not re-run.

## 12. Fix round 1: the fetcher (verifier-Q's defect), 2026-12-17

**The defect** (found by verifier-Q in Q3's code: `q_win.py` `f4cb9a99...`, `q_fetch.py` `28b61899...`; Q3 never hit it):
- `run_slot` wrote a slot's row to `slots.tsv` only when the slot ended, and `read_slots` counted a slot with no row as not attempted.
- A companion killed after a slot's first request, then restarted, requested that slot again. Where a body of the slot was already kept, `write_new` raised `FileExistsError`. The tick loop caught it, alerted and tried again 10 s later, without end. Any exception after a request did the same.
- That breaks §5 of the plan ("each update is fetched at most once") and CelesTrak's terms.

**The fix** (`tests\q_fetch.py` `7a77eaee145b83eb...`, `tests\q_win.py` `a653a464d6db2c29...`; the rules are in each file's docstring):
1. **One attempt a slot, ever.** Before a slot's first request, `run_slot` appends a row `j begun` to `slots.tsv`, and fsyncs it.
   - A slot counts as attempted if `slots.tsv` holds any row of it, `requests.tsv` any request of it, or its `slotNN` folder exists (`attempted()`).
   - `run_slot` refuses any slot not after the latest attempted. So no request is made without a durable begun row, and no slot gets a second one: at most 4 requests a slot, whatever fails.
2. **Any exception after the begun row** writes a row `j fault` and an alert, and, **where `fetch\STOP` can be written,** STOP with the exception's type and message. No request then follows until a person removes STOP, as for a 403 or 429.
   - **If STOP cannot be written** (the disk full, say; fix 2), the row and the alert say "STOP could NOT be written ... the fetcher is NOT stopped", and `run_slot` returns `ended`. The begun row still bars that slot, and the next slot is tried when due, under rule 1's bound.
   - A `KeyboardInterrupt` or `SystemExit` there writes `j interrupted` and goes on up.
3. **A slot begun with no end row** (its process was killed mid-slot) is marked `j interrupted` at the companion's next tick, counted in `wstatus.json`'s `fetch_summary` (`interrupted`; faults as `faults`) and alerted. It is never requested again, and the next slot tries again when due.
4. **The tick loop** still catches every exception and ticks again. Rules 1 and 2 are what make that safe: a fault can at most end its own slot.
   - Beyond them, the fetch has its own `try` ("companion fetch failed").
   - `fetch_max`, set before each call, keeps one process from passing a slot to `run_slot` twice, even if the files could not be read or were changed.
   - Fix 2: if `run_slot` returns `held` or `refused`, `fetch_max` is put back. Both statuses are returned before any begun row and any request. So a slot held by a 500's or 503's 15 minutes is fetched when the hold ends, as `q_fetch.py`'s rule says. Every other status, and an exception, leaves the bar in place.
   - `append()` starts a new line after a row cut short by a crash, so a cut row cannot hide the next slot's begun row.
5. **The readers.**
   - `read_slots` gives each slot's end row (begun alone reads `begun`).
   - Q1 (e)'s judge reads through it.
   - `q_p2.py`'s S3 reads begun rows the same way (`p2_fetch.002`, PASS on Q3's records, as `.001`).
- **The cost:** an interrupted or faulted slot loses its update; the next slot, 3 hours later, brings the sets. A fault holds the fetcher until a person's word, where STOP can be written.
- **A limit: one companion per run folder.** Nothing locks the fetch folder. Two companions at once on one folder could each pass the same slot before either's begun row lands, about 8 requests in one slot (verifier-Q's note). Start one only.

**The controls** (`q_fix.001`; criteria fixed in `tests\q_fix.py` before the data). Every request went to a fake opener in a child process, on a simulated clock, through the companion's own `fetch`, `alert` and `loop`.
- **(a) Killed by PID mid-request,** after slot 2's 1st and after its 3rd request, then restarted for about 2,160 ticks. PASS both: 0 further requests for slot 2; slots 3 and 4 made 4 requests each, 0.5 to 1.0 s after due; slot 2 read `begun`, `interrupted`, with an alert; no STOP.
- **(b) A fault inside `run_slot` after a request**, each PASS, with STOP naming the type, an alert, a `fault` row, and 0 requests over the next about 2,170 ticks:
  - b1: `ValueError` at the 2nd request;
  - b2: `AttributeError` from the 1st response's headers;
  - b3: `FileExistsError` at the 3rd (verifier-Q's path).
- **(c) Q3's code**, its SHA-256 checked and byte-equal to the kept copies, fails each run, its no-repeat criterion among the failures. Requests for the slot after the fault or the restart:
  - (a) after 1: 4 (the slot fetched again);
  - (a) after 3: 1,072;
  - b1: 1,087; b2: 12 (the slot again, then slots 3 and 4); b3: 1,086.
  - No STOP was written in any of them.
- **(d) The bound,** PASS: 18 simulated days (T0 to T0 + 24 h, slots 1 to 8 due, 8,652 ticks of 10 s each).
  - **16 fixed paths,** one per run, each planted in every slot at request 1, 2, 3 or 4 in turn: ok; HTTP 500, 503, 404, 403 and 429; no response; a time-out; a bad body; an exception in the opener; a header fault; a write fault; an emulated kill, then a restart 30 s later; the begun row not written; a request row not written; an exception with STOP not writable. A person removed STOP 1,800 s after it appeared.
  - **2 random mixes,** with restarts at random times and a random or no person.
  - **Results.** The most requests in a slot: 4. In a day: 32, only in the all-ok run; each fault path's run made 20, and a begun row that could not be written made 0. No request came outside `run_slot`, none while STOP existed, none before its slot was due, and no slot had a second begun row.
  - **In all:** 138 faults fired, 8 kills, 28 process starts, 44 STOP removals.
  - **CPU:** `q_fix.001` used 231.5 cycle-CPU-s.

**Q1 again, whole, on a fresh stage** from the repository's current `tests\`:
- **The stage** is `q_stage_stage.004`: 29 files, `EXPECTED.sha256` `9dd63afa...`, `q_svc.py` `07fb4dc6...`. It differs from phase 1's stage only by `q_svc.py`'s text fixes.
- **All PASS:**
  - `q1_sig.002` (C-SIG);
  - `q1_e.004` ((e) and C-Q3 on the fixed fetcher: 10 slots made, E1 to E6);
  - `q1_L.002` ((a) to (d), (c) by the raised SIGTERM, C-Q5's two stop files 0.001 s apart, (f), (g), C-Q2, (h), (i); the companion's 5 slots each read `begun`, `ok`);
  - `q1_cq1.003` (C-Q1 on L r2's root).
- **The crash.** e r3 (`q1_e.003`) was cut short by the desktop's crash at about 13:31, in slot 2's hold. It is kept as it is: a killed run, with no verdict.
- **CPU** (cycle-CPU, MEASURED): sig 78.7 s, e 30.3 s, L 1,257.2 s, cq1 21.3 s.

- **Which files Q1 ran.** Q1's runs ran the fix-1 files, `q_fetch.py` `7a77eaee...` and `q_win.py` `a653a464...`. Fix 2 (below) changes three things, as the diff against the kept copies shows:
  - In `q_win.py`: `fetch_max` is put back on `held` and `refused`, and `fetch_summary` counts faults by their note.
  - In `q_fetch.py`: the note and status of a fault whose STOP cannot be written.
  - The docstrings.
  - None of these paths came up in Q1: no slot of L's companion was held or refused, and none faulted. Q1 was not re-run.

### Fix 2 (verifier-Q's re-check, 2026-12-17)

**The regression in fix 1:** `q_win.py` set `fetch_max` before `run_slot` and kept it for `held` and `refused` too.
- A slot held by a 500's or 503's 15 minutes was then never passed again by that process. When the hold ended, it alerted "due again by the files", and the next slot wrote it as `missed`. That is against `q_fetch.py`'s own rule; Q3's code fetched such a slot when the hold ended.
- Live, it needs a slot attempted about 2.75 h or more late that then gets a 500 or 503. It loses an update and never adds a request.
- Also, the note of a fault whose STOP could not be written began "STOP written".

**The change:**
- `tests\q_win.py` (a653a464 → `650705c7...`): `fetch_max` is put back when `run_slot` returns `held` or `refused`. Faults are counted by their note.
- `tests\q_fetch.py` (7a77eaee → `c35f00b1...`): when STOP cannot be written, the note reads "STOP could NOT be written (...); the fetcher is NOT stopped and tries the next slot when due; this slot is not requested again", and the status is `ended`, not `stopped`.

**The controls** (`q_fix.002` and `.003`):
- **(e) A hold after a catch-up,** PASS: slot 1 attempted 2.9 h late and answered 500. No request came in the hold. Slot 2 was fetched once, 4 requests, at the hold's end (+0.0 s), and reads `begun`, `ok`. There was no bar alert, and slot 3 was on time. On the fix-1 code the same run fails as it must: slot 2 made 0 requests, was written `missed`, and the bar alerted.
- **(f) STOP that cannot be written,** PASS: the alert and the fault row say the fetcher is NOT stopped; there is no STOP; 0 more requests for slot 2; slots 3 and 4 on time; the companion records slot 2 as `ended`.
- **(a), (b) and (c) again,** each as in `q_fix.001`: the new code PASSes, and Q3's code fails with the same repeat counts.
- **(d) with (e)'s path.**
  - In `q_fix.002`, 18 of 19 days passed. The new catch-up-hold run failed only its not-empty check: D1 to D6 held, but the run ended at T0 + 24 h + 120 s, before its third held slot (slot 8, fetched at +600 s) was due to be fetched. That was a harness error.
  - The run was corrected after the data, as labelled in the script: the late slots are now 1, 4 and 6. Re-run alone as `q_fix.003`, PASS: 23 requests; slots 2, 5 and 7 made 4 each; at most 4 a slot. Its summary line keeps the full run's stock wording ("16 fixed paths").
- **CPU:** 242.6 and 7.3 cycle-CPU-s.
