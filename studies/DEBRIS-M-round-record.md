# Round DEBRIS-M: the record

The lead's record of round DEBRIS-M in cft-debris, 2026-11-24 to 2026-11-30.
- **Logan's requests,** in chat:
  - 2026-11-24 at 06:46, "Draft it", for the week's third item: a long run over the weekend with a GPU track;
  - at 07:24, the plan's approval, "Plan is approved, if the Radeon card is free you could potentially run there instead.";
  - at 09:31, "They may run over ssh as cft does it to utilize tje RX7600";
  - 2026-11-28, "Anything of note occur yet?", answered by visit 1;
  - 2026-11-30 at about 03:57, of the first two spells of slow calls: "*Yes that usage was my doing the other night."
- **The week's aim** (`plans\week-2026-11-23.md` in the ledger, item 3, approved 2026-11-23): the 24/7 service with a GPU track beside the CPU tracks, from Friday evening to Monday morning, checked against CelesTrak as DEBRIS-H was.
- **The plan of record:** `DEBRIS-M-plan.md`, draft 3 (SHA-256 `d1893c4f545b4d0d1254a3a2ca07ee12c7cfd92996d0d51c06397ab888cc1186`).
  - plan-verifier-M (Sonnet) checked draft 1 and found one blocker and twelve defects, all upheld. Its re-check of draft 2 found no new blocker and five points, all answered in draft 3.
  - The lead's checker, `check_plan_m.py`, passed draft 3 at 136 checks (logs in the ledger).
- **The ledger:** `cft-debris-ledger\`, a folder beside this repository and outside it (`lead.md`, `DEBRIS-M.md` and `verifier-M.md`).

## What ran

| who | model | job | when | CPU | output |
|---|---|---|---|---|---|
| plan-verifier-M | Sonnet 5.5 | check draft 1, then re-check draft 2 | 2026-11-24, 06:57 to 07:15 | small | its findings, answered in the plan; both reports in the ledger's `filed\` |
| DEBRIS-M, phase 1 | Opus 5.5 | the GPU service, the stages, the G check, the screen and their gates | 2026-11-24, 07:28 to 09:15 (105.9 min by the harness) | 37.4 min by cycles, plus about 1.5 unmetered (ESTIMATE) | `tests\m_*`, `studies\debris-m\`; its hand-off in the ledger's `filed\` |
| the lead, M4 and M2 | Opus 5.5 | M4 on amd-arc-box; M2 on the RX 7600, then on the RTX 5060 Ti | 2026-11-24, 09:20 to 10:53 | the machines' | the ledger's `debris-m\box\m4\` and `debris-m\gpu\m2-*\` |
| verifier-M, first pass | Sonnet 5.5 | disconfirm the build before the launch | 2026-11-24, 10:57 to 11:06 | small | its report, in `DEBRIS-M-verifier-M-report.md` |
| the lead, the run | Opus 5.5 | the launch, two visits, the end, the audit and the copies | 2026-11-27 15:00 to 2026-11-30 06:42 | the machines' | the ledger's `debris-m\box\r1\`, `debris-m\gpu\wk\` and `debris-m\win\` |
| DEBRIS-M, phase 2 | Opus 5.5 | L1 to L6, the audit of the G tracks, the report | 2026-11-30, 06:44 to 07:11 (26.9 min) | 606.2 s by cycles, plus about 5 s unmetered | `tests\m_analyze.py`, `studies\debris-m\logs\`, `DEBRIS-M-report.md` |
| verifier-M, second pass | Sonnet 5.5 | disconfirm the run's records and phase 2 | 2026-11-30, 07:13 to 07:22 (8.7 min) | within its 15 minutes | its report, in `DEBRIS-M-verifier-M-report.md` |
| merge-check-M | Haiku 5.5 | check the lead's merge | 2026-11-30, 07:40 to 07:44 (3.8 min) | runs of seconds, not measured | its report, in the ledger's `filed\` |

- **Delivery:** every prompt and message arrived identical to its filed copy (`check_prompts.py`, or a whole-text match in the agent's transcript, each with a one-character control that differed), and every agent ran on the model the plan named.
- **TimeSheet:** each booking was released when its holder finished. The weekend held:
  - B0321, the box `shared`, Friday 15:00 to Monday 07:30;
  - B0333 `rtx5060ti` `shared`, B0334 `wsl-cft-gpu` `exclusive` and B0335 the desktop `notice`, Friday 17:00 to Monday 07:30.
  - All four were released by 06:41:44 on Monday.

## What it found, after verification and the merge

DEBRIS-M's report is `DEBRIS-M-report.md`, with its desktop paths written `<root>` and `<ledger>` at the merge. verifier-M's two reports are `DEBRIS-M-verifier-M-report.md`. Everything below is MEASURED from the run's records unless labelled.

1. **The card ran the whole window,** 2026-11-27 17:58:51 to 2026-11-30 05:58:51 (T_s = 2026-11-28 01:00:00 TDB):
   - G64 and G256 each completed 360 of 360 pieces of 40 steps. The service ended at 05:48:36, after its last piece, with exit 0, and its Windows holder had exited.
   - **L2, the bits, passes.** 72 pieces of 64 lanes, drawn with `random.Random(20261128)`, and the 18 pieces retried after aborts, equal the desktop's software executor bit for bit, state and lane byte. verifier-M replayed 40 more lane-pieces of its own choosing, all equal.
   - No mark occurred, and every attempt's device line equals M2's reference line.
2. **L1, real time on the card, fails as written:**
   - six pieces ended late: G64's p144 by 394.4 s, and G256's p34 and p144 to p147 by 133.8 to 1,795.3 s;
   - 74 attempts had a call of 1,000 ms or more, the longest 53,034.8 ms. Each was stopped by the 1,000-ms rule and retried 60 s later, by the plan's failure rule;
   - the good pieces' largest calls were 691.7 ms (G64) and 493.2 ms (G256);
   - 11 G64 pieces and 13 G256 pieces started behind.
3. **The four spells of aborted calls** (verifier-M recounted each):

   | spell | failed attempts | the card's memory in use before them |
   |---|---|---|
   | Friday 23:28 to 23:59 | 18 | 13,593 to 13,603 MiB |
   | Saturday 02:48 to 03:09 | 7 | 13,593 to 13,595 MiB |
   | Saturday 17:58 to 18:37 | 44 | 3,874 to 6,495 MiB, the card 32 to 98% busy |
   | Monday 04:08 to 04:11 | 5 | 13,593 MiB, 48 to 58% busy |

   - Before the good attempts, the card's median memory use was 12 MiB. So another program held most of the card in three spells.
   - Logan's word covers the first two. The third and fourth are not attributed.
   - **The third came within about 20 minutes of stopping both tracks:** the service stops a track only after failures in a row over at least an hour, and it ran 39 minutes (verifier-M).
4. **The box ran its two tracks for 60 hours,** A256 (cft256, 18 workers) and A64 (native64):
   - both reached step 14,400 with 0 restarts; the audit passed (d1) and (d2) on both;
   - **A256 ran behind real time beside the box's other weekend load,** cft-fp256's S004 and Undertone's Vivado: it was late at 247,109 of 259,200 worker-steps, its largest lag 5,024.2 s (Sunday 20:23). Its last worker finished 971.5 s after the end was due;
   - A64 was never late;
   - neither track decayed an object.
5. **L3, the box's criteria** (DEBRIS-H's H7):
   - (a), (c), (d) and (f) pass. A256's median miss under 24 hours is 1.367 km over 1,067 checks, and its divergence from A64 at the end is a median of 1.076e-05 m and a largest of 5.674e-05 m;
   - (b) is measured: T1 held on all 20,280 check-methods, and T3 had 6 hits (slots 7, 9, 11, 12 twice, and 20), so it reads FAIL by its letter, as DEBRIS-H's did;
   - (e) is measured: only one hour qualified, so it is not determined.
6. **L4, the checks against CelesTrak's new sets:** 6,760 checks a track, the median and 90th percentile of the miss in km:

   | horizon | G64 = G256 | A256 = A64 | (B), SGP4 from the seed's set |
   |---|---|---|---|
   | 6 to 24 h | 1.398 / 4.167 | 1.367 / 4.157 | 0.125 / 0.410 |
   | 1 to 2 d | 4.077 / 10.582 | 4.047 / 10.644 | 0.268 / 1.025 |
   | 2 to 3 d | 9.430 / 22.367 | 9.554 / 22.226 | 0.508 / 2.442 |
   | 3 to 7 d | 18.999 / 47.467 | 18.856 / 47.522 | 0.903 / 4.990 |
   | 7 d or more | 61.059 / 241.893 | 60.080 / 239.914 | 13.150 / 87.761 |

   The card's tracks miss about as M1's do, and SGP4 from the seed's set misses far less, as in DEBRIS-H and DEBRIS-K.
7. **L5, the formats and the model:**
   - G64 against G256 at 60 hours: a median of 1.084e-05 m, the largest 5.588e-05 m;
   - G64 against A64, the program's forces against M1's full model: 415.6 m median and 2,853 m largest at 24 hours, and 1,058.2 m and 6,768.6 m at 60 hours. Its largest over the run was 6,989.2 m.
8. **L6, the weekend's events:**
   - (i) passes: 107 events, and every one of the 24 behind pieces has a logged cause. One fetch had no response, slot 6's for fengyun-1c-debris, and no fetch stopped the service;
   - (ii) fails as written: the clocks' offsets at the end were not logged (the lead's slip). Readings 1 h 14 min after the end gave the box +1.19 s and `cft-gpu` +0.07 s from the desktop.
9. **The RX 7600 failed M2 before the run.** C-M3's binary256 call over 2,687 lanes took 24.2 s, 54.5 times J3's on the 5060 Ti, against the 1,000-ms rule. Its sequencer kernel uses 16,836 bytes of local memory a thread. binary64 was fine there. So both G tracks ran on the RTX 5060 Ti, the plan's default card.
10. **The events log** gained six group changes, E0009 to E0014, in the ledger's `events\events.tsv`.
11. **What it is not:**
    - The card's forces are the program's: degree 7, the Sun, the Moon and drag, without radiation pressure. They are not M1's full model.
    - The card's tracks were checked after the run, not live.
    - The box's lag measures its weekend load beside another session's, not M1's speed.

**DEBRIS-M's disclosures,** recorded here:
- it widened L6 (i)'s rule for a behind piece's cause after a development trial and before its run of record. verifier-M found the result unchanged under the strictest reading;
- its process count peaked at 6, counting the Bash tool's shells;
- its report's body is 1,343 words by `file_report.py`'s count, against its brief's 1,200.

**verifier-M's notes,** recorded here:
- **The SIGTERM crash** in `tests\m_gsvc.py` (its first pass): a stop by SIGTERM during a `j_run` call raises an error. A restart reruns the piece, so no data is wrong. It is recorded, not fixed, and the run never reached it.
- **The service's other edges** (its first pass), each recorded and none reached in the run, which had no stop, pause, restart or wait for the lock:
  - a stop written while no service runs is ignored by name;
  - two stops in the same second collide, though the first still stops the service;
  - PAUSE is not read before a restart's rerun;
  - a lock held over an hour stops a track at its 8th attempt, and both tracks the same way.
- **The frame table** (its first pass): the card's stage log names no frame table for the 360 pieces. Only DEBRIS-H's `frame_h0.bin`, or another table as long, could have fed them, so the table is INFERRED, not read. The box's service and audit name `in/frame_h0.bin` in their own commands.
- **The screen** had not run on Linux at the first pass. It ran on the box at the launch, on 2026-11-27, and excluded none (`lead.md` 15:23).
- **The report's number count** (its second pass): DEBRIS-M's report says its scan checked 2,701 numbers, where verifier-M checked the seed's 2,687. The 14 were not chased.
- **L6 (i)'s causes** (its second pass): the cause logged for a behind piece is a symptom, an abort. What caused the aborts is not logged; two spells are attributed by Logan's word.
- **What its second pass did not do:** re-propagate A256 or A64, run SGP4 apart from the project's Orekit decoder, or replay whole pieces. It replayed 8 lanes of 5 pieces.
- **The desktop paths** in this round's report and plan, decided at the merge (below).

## Rulings and events

- **2026-11-24:**
  - 06:46 to 07:15: drafts 1 to 3, plan-verifier-M's two reports; 07:24, Logan's approval, with the RX 7600 as an alternative.
  - 07:28: DEBRIS-M dispatched on Opus. 09:15: its hand-off. The plan's `program_runs_spec` unit was the lead's slip (below).
  - 09:20: M4 passed on amd-arc-box. 09:31: Logan named the RX 7600. 09:46: **M2 failed on the RX 7600.** 10:53: **M2 passed on the RTX 5060 Ti.**
  - 11:06: **verifier-M's first pass:** no wrong answer, so the launch stood; the SIGTERM defect recorded.
- **2026-11-27:** Undertone's Vivado jobs allowed into B0321 on the lead's terms. 15:00 to 17:23: S_M0, the seed, H5 and the screen, the G base, both services started, the G service through Windows' WMI. 17:58:51: T_s.
- **2026-11-28 05:09, visit 1,** on Logan's question: A256 up to 55 minutes behind under the box's weekend load; two spells of slow calls on the card, retried.
- **2026-11-30:**
  - 03:58, visit 2: Logan's word on the first two spells; a third spell on Saturday evening, the slot-6 no-response, T3's hits.
  - 05:58:51: the end. 06:33 to 06:42: the end confirmed, the box's audit, both copies verified, all four bookings released.
  - 06:50: the group changes into `events.tsv`.
  - 06:44 to 07:11: phase 2. 07:22: **verifier-M's second pass: no wrong answer. Ruling: no send-back.**
- **The merge:**
  - DEBRIS-M's report kept as filed in the ledger, and its repository copy written with `<root>` and `<ledger>` for its desktop paths, as round J did for verifier-J's;
  - verifier-M's two reports joined in one file, with the same rule;
  - the box's records copied as DEBRIS-H's merge took them, and the card's service records with its PCI bus written `<bus>` and the shared lock's path `<lock>`;
  - `studies\debris-m\MANIFEST.sha256` written by the lead (151 files), since DEBRIS-M wrote none;
  - **the plans' paths:** `DEBRIS-M-plan.md` keeps two lines naming the desktop's user folder and one naming the shared lock in WSL, as the committed plans of DEBRIS-H to DEBRIS-K do. This is the convention verifier-J called one, not a defect;
  - **07:44: merge-check-M** confirmed the hashes, both report copies, the records' copies and the manifest, and the record's figures and cost. It found:
    - the README's "other use of the card slowed it in four spells" beyond the record, which attributes two;
    - the README's "every piece replayed" loose, since 72 pieces and the 18 retried ones were replayed;
    - the record's "4,776 files" for the card's copy, which hold their list beside them;
    - the holder's end time missing;
    - verifier-M's notes on the service's edges, the frame table, the screen, the number count, the causes and its not-done items unanswered.

    All were fixed in its terms: the README's sentence and row, the count, the time, and verifier-M's notes listed above. The fixes were not checked again.

## What the plan got wrong

- **`program_runs_spec` at 240 segments** would have spanned 40 hours, since its unit is 40-step segments. An hour is 6. DEBRIS-M used 6.
- **M1(d)'s six attempts:** with the rule's "whichever comes later", a 60-s retry and a 6-minute window, a track stops at the 7th.
- **C-M3's lane 21:** its one-ulp plant is rounded away at binary256. A rule fixed before any card run took the first lane from 21 up whose plant survives, lane 22.
- **S_M0's file name** had to be `gp-<group>-SH0.csv`, and seed 2 had to be fitted for the combine and H5, though no track uses it.
- **The plan asked for the clocks' offsets at the end** without a step that logs them. The lead logged none (below).

## The lead's slips

- **`program_runs_spec`'s unit** in the plan, above. DEBRIS-M found it.
- **`wsl.exe` through the login shell:** a check's `$?` was expanded before `bash -c` saw it, so it read 0. Later checks used `--exec` (`lead.md`, 2026-11-27 17:03).
- **Saturday's ESTIMATE** of A256's end, about 4.5 hours late, was too high. It finished 16 minutes late.
- **The clocks' end offsets** were not logged, so L6 (ii) fails.
- **The events tool** was run on the ledger's `events.tsv` without the dry run on a copy its README asks for. The rows were read whole and are as intended.
- **"About 13.6 GB"** to Logan for another program's 13,593 MiB of the card, about 13.3 GiB, corrected in `lead.md` at 07:28.
- **A booking's release** was first tried under `cft-debris` for bookings held as `cft-debris/DEBRIS-M`, and refused.

## Cost

Tokens processed per agent, from the harness's transcripts, by `dispatch\cost.py` (MEASURED at 07:34 on 2026-11-30; merge-check-M's at 07:44):

| agent | model | calls | tokens processed |
|---|---|---|---|
| plan-verifier-M | Sonnet 5.5 | 42 | 6,614,526 |
| DEBRIS-M, both phases | Opus 5.5 | 444 | 247,580,022 |
| verifier-M, both passes | Sonnet 5.5 | 110 | 27,011,521 |
| merge-check-M | Haiku 5.5 | 25 | 2,482,086 |
| the agents' total | | | 283,688,155 |
| the lead, from Logan's "Draft it" at 06:46 on 2026-11-24 | Opus 5.5 | 3,927 | 228,082,904 |

- **The lead's figure is shared** with everything the lead did in those days: the README's update, the week's plan of 2026-11-30, DEBRIS-N's plan and the daily wake-ups. It also covers the launch, the visits and the run's end. It is not split.
- **The known-answer check,** the last call's context against the harness's own `subagent_tokens`: DEBRIS-M 361,554 against 361,665 (0.03%), verifier-M 362,429 against 363,128 (0.2%), merge-check-M exact (151,655).
- Nearly all of every agent's tokens are cache reads.

## Where things are

**In this repository:**
- `studies\DEBRIS-M-plan.md` (draft 3);
- `studies\debris-m\`, under its `MANIFEST.sha256` (151 files):
  - `logs\`, the desktop gates' and phase 2's logs;
  - `scripts\`, every kept version of a script that wrote a log;
  - `box\`, the box's service logs, checks, manifest, configuration, clock map and fetch tables;
  - `gpu\wk\`, the card's service log, status, configuration, clock map and manifest, with its bus written `<bus>`;
- `studies\DEBRIS-M-report.md`, with its desktop paths written `<root>` and `<ledger>`, and `studies\DEBRIS-M-verifier-M-report.md`, both passes, with the same rule;
- `tests\m_gsvc.py`, `m_lib.py`, `m_stage.py`, `m_card.py`, `m_check.py`, `m_gates.py`, `m_screen.c`, `m_screen.py`, `m_gpu.sh`, `m_build.sh`, `m_winstart.ps1`, `m_wincheck.py` and `m_analyze.py`;
- this record.

**In the ledger:**
- `lead.md`, `DEBRIS-M.md` and `verifier-M.md`;
- `filed\`: plan-verifier-M's two reports, DEBRIS-M's hand-off, its report as filed, verifier-M's two reports and merge-check-M's;
- `dispatch\`: the prompts, the briefs' completions, the phase 2 message, the plan's drafts, and the plan checker with its logs;
- `debris-m\`:
  - `box\r1\`, the box's run as copied back (7,483 files), `box\wk\` (the seed and the screen), `box\m4\`, `box-stage\`;
  - `gpu\wk\`, the card's run as copied back (4,776 files, with their list `COPIED.sha256` beside them), `gpu\m2-*\`, `gpu-base\`, `gpu-stage\`;
  - `win\`, the Windows holder's records; `lead\`, the lead's scans, audit console and clock readings; `phase2\`, DEBRIS-M's per-piece and per-object tables;
- `events\events.tsv`, rows E0009 to E0014, and `events\add_scan_rows3.py`;
- `relayed\`: cft-fp256's answers on the card, `cft-gpu` and nvidia-box;
- `tools\merge-m\` (the merge's script and log) and `tools\scan-m\` (the lead's scan).

**Kept out of the repository:** the seed and its fits, the base INITs and runs files, every state and checkpoint, the card's per-piece records, the fetched GP files, the per-object tables, and the Windows holder's records, which name the desktop's paths and processes.

## Open, for Logan

- **Pushing this round** to the public repository.
- **The week's decision 6, after this merge:** nvidia-box's `~/cft-debris-m` removed, and the box's `r1` `svc/ckpt/` and `build/` removed after every file is checked against the ledger.
- **The card's slow spells:** a 24/7 service on the desktop shares the card with Logan's own use. DEBRIS-N's plan samples that load beside every run.
- **The SIGTERM defect** in `tests\m_gsvc.py`, recorded and not fixed.
- **The RX 7600's binary256 slowness,** a finding for cft-fp256's lead, sent only on Logan's word.
