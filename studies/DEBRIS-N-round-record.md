# Round DEBRIS-N: the record

The lead's record of round DEBRIS-N in cft-debris, 2026-11-30 to 2026-12-03.
- **Logan's requests,** in chat:
  - 2026-11-30 at 06:30:07, "Approve defaults", for the week's plan, whose second item is this round: the RTX 5060 Ti's real-time capacity;
  - at 08:58:47, the plan's approval, "Debris N reviewed and approved with defaults";
  - at 11:26:45, on phase 1's CPU budget: "My apologies I missed that. You may make the decision as you are more directly informed at the moment";
  - 2026-12-01 at 07:46:39, on the desktop's other load: "Just measure and report the load".
- **The plan of record:** `DEBRIS-N-plan.md`, draft 3 (SHA-256 `850aa5eacbb3769bf19d8bf58687c6e18ced3b2d7c601ea1e772be1cae4e837f`).
  - plan-verifier-N (Sonnet) checked draft 1 and found no blocker and ten defects, D1 to D10, all upheld but part of D10. Its re-check of draft 2 found no blocker and left D4 open on a new defect, N-D1. Draft 3 answers N-D1, N-D2 and four of five notes; the fifth was not upheld.
  - The lead's checker passed drafts 1 to 3 at 128, 141 and 144 checks, 0 failed (logs in the ledger).
- **The ledger:** `cft-debris-ledger\`, a folder beside this repository and outside it (`lead.md`, `DEBRIS-N.md` and `verifier-N.md`).

## What ran

| who | model | job | when | CPU | output |
|---|---|---|---|---|---|
| plan-verifier-N | Sonnet 5.5 | check draft 1, then re-check draft 2 | 2026-11-30, 07:14 to 07:31 (5.7 and 1.6 min by the harness) | small | its findings, answered in the plan; both reports in the ledger's `filed\` |
| DEBRIS-N, phase 1 | Opus 5.5 | the driver, the copies, the stage, the harness and N0's desktop half | 2026-11-30, 09:09 to 11:23 (133.8 min by the harness) | 28.8 min by cycles, plus about 3.6 unmetered (ESTIMATE) | `tests\n_*`, `studies\debris-n\`; its hand-off in the ledger's `filed\` |
| the lead, the samplers | Opus 5.5 | the Windows load samplers, tested; a passive read beside another session's card run | 2026-12-01, 06:35 to 07:07, and 17:48 to 18:25 | small | `tests\n_winsampler.ps1`; the ledger's `debris-n\lead\winsampler-test\` |
| the lead, the card | Opus 5.5 | n0, n1 and n2 in the day window; n3 and `back` in the evening, with the samplers w1 and w2 | 2026-12-02, 07:47 to 10:47, and 17:22 to 19:47 | the card's and `cft-gpu`'s | the ledger's `debris-n\gpu\` |
| DEBRIS-N, phase 2 | Opus 5.5 | the comparisons, the replays, the analysis and the build report | 2026-12-03, 06:38 to 07:13 (34.8 min by the harness) | about 2.6 min (ESTIMATE) | `DEBRIS-N-build.md`, `studies\debris-n\logs\`, `studies\debris-n\gpu\r1\` |
| verifier-N | Sonnet 5.5 | disconfirm the build, its gates and the card's records | 2026-12-03, 07:20 to 07:33 (13.0 min by the harness) | about 5 to 6 min, estimated from run times, not metered by cycles | its report, in `DEBRIS-N-verifier-N-report.md` |
| merge-check-N | Haiku 5.5 | check the lead's merge | 2026-12-03, 07:45 to 07:51 (6.1 min by the harness) | runs of seconds, not measured | its report, in the ledger's `filed\` |

- **Delivery:** DEBRIS-N's prompt (`lead.md`, 2026-11-30 09:10), its phase 2 message (2026-12-03 06:39) and verifier-N's prompt (07:20) arrived identical to their filed copies: the phase 2 message inside the harness's wrapper, and verifier-N's prompt apart from surrounding whitespace. Each was held to its copy with a one-character control that differed. Each agent ran on the model the plan named (`dispatch\cost.py`'s model column).
- **TimeSheet,** the round's bookings:
  - B0511, the desktop `notice`, for phase 1, released at 11:24:46 on 2026-11-30 (the TimeSheet's log; `lead.md` has 11:24:45);
  - B0521 to B0523 (`rtx5060ti` and `wsl-cft-gpu` `exclusive`, the desktop `sensitive`), 2026-12-02 08:00 to 12:00, released at 10:46:44;
  - B0524 to B0526, the same, 17:30 to 20:15, and B0527 to B0529, Thursday's reserve, released at 19:46:55 and 19:46:56 on 2026-12-02 (the TimeSheet's log; `lead.md` has 19:46:57). The reserve was not used;
  - B0564, the desktop `notice`, 2026-12-01 17:50 to 18:30, for the passive read, which ended at 18:25;
  - B0638 (phase 2) and B0641 (verifier-N), the desktop `notice`, released at 07:14:10 and 07:33:35 on 2026-12-03.

## What it found, after verification and the merge

DEBRIS-N's build report is `DEBRIS-N-build.md`, narrowed at the merge where marked. Its report is `DEBRIS-N-report.md` and verifier-N's is `DEBRIS-N-verifier-N-report.md`, each with its desktop paths written as placeholders. Figures below are the build report's, by its labels.

1. **The driver's clock ran slow.** n_run timed every call on CLOCK_MONOTONIC in `cft-gpu`, and that clock ran slow against `cft-gpu`'s wall clock, which kept to Windows' clock (MEASURED):
   - wall over monotonic was 1.059 to 1.072 in n1's binary64 runs, 1.000 to 1.024 in n1's binary256 runs, 1.000 to 1.002 in n2, and 1.031 and 1.034 in n3;
   - the wall clock was stepped forward 2 to 3 s at a time. It stayed within about 1 s of Windows' at each window's ends (`clock.tsv`), and within 10 s of the samplers' VM-load edges at each command's ends;
   - its cause is not isolated. It ran slow while the desktop's other load was high (INFERRED), but the link is loose: one n2 run had others at 5.40 processors and no drift (verifier-N).
   - The plan defines R by wall time, so DEBRIS-N corrected R in phase 2, after the data, by placing each call on the wall clock between the nvidia-smi rows. Both figures are reported.
2. **Q-N1, the capacity** (sizes MEASURED, each a size the card ran; R by the plan's definition):

   | format | R ≥ 1.0 | R ≥ 1.1 |
   |---|---|---|
   | binary64 | 223,232 objects (R 1.0373); 245,760 measured 0.9393 | 202,752 (n2 1.1443, n3 1.1371); 212,992 measured 1.0896 |
   | binary256 | 131,072 (n2 1.0079; n1's 1.0002 is within its error); nothing larger was run, by the skip rule | 118,784 (n2 1.1098, n3 1.1149); the next size run, 131,072 |

   - binary64's 1.1 size is probably about 3 % below the true limit: N2's ladder chose its sizes from N1's driver R, which ran 6 to 7 % high (verifier-N's note, upheld at the merge).
   - binary256's 1.1 size is probably the largest multiple of 2,048 at R ≥ 1.1: by the measured X, 120,832 would run at about R 1.09 (COMPUTED, not a run).
3. **Q-N3, an hour at each 1.1 size** (MEASURED windows, R by the plan's definition):
   - binary256 at 118,784: R 1.1149 over 62.8 minutes; its 10-minute windows 1.100, 1.125, 1.125, 1.100, 1.125 and 1.100;
   - binary64 at 202,752: R 1.1371 over 61.6 minutes; its windows 1.125, 1.125, 1.150, 1.150, 1.125 and 1.125;
   - the trend is 1.000 at both formats. A window's R moves in steps of 0.025.
   - One reopen (binary64, 0.18 s). No call reached 1,000 ms.
4. **Q-N2, the bits** (MEASURED, `compare.001`, 111 checks, 0 failed):
   - no marks: the 26 marks files are empty;
   - N0's card half, N-anchor against DEBRIS-M's piece 0, N-nest (83 pairs) and N-draw (19 runs) show 0 differences;
   - C-N1b reports exactly lane 2,689 at all 6 boundaries, and C-N2 and C-N6 exactly their plants. C-N1 failed as specified in phase 1.
   - This covers the lanes compared, not every lane of every run.
5. **The rate was steady** (COMPUTED by the plan's R): binary64 230,540 to 234,128 object-seconds a second over 11 runs, and binary256 131,100 to 133,591 over 8, against DEBRIS-J's J2, 233,407 and 134,395 (the plan's "What DEBRIS-N starts from"). By the driver's clock binary64 seemed to fall 6.3 % between n1 and n2; that was the clock.
6. **The load beside the runs** (MEASURED by the samplers, processors of 12 counted by cycles): the desktop's other processes took 4 to 7 processors in the runs' medians, with bursts to all 12 in n3. The WSL VM took about 1.0. The card was quiet: other processes' largest use was 1.062 %, System's Copy engine.
7. **The slow calls** (MEASURED times, INFERRED causes): binary256's two largest calls in N3 (324.4 and 309.0 ms) fell inside the desktop's Blender bursts. binary64's largest (265.3 ms) set off the reopen while other processes took 10.45 processors.

**verifier-N's other notes,** each answered:
- **The chunk halving** the plan expects was not seen at binary256, so the reopen guard ran only once (added to the build report's limits at the merge).
- **The plan's home paths:** `DEBRIS-N-plan.md` keeps three lines naming the desktop's user folder, as the committed plans of DEBRIS-H to DEBRIS-M do. This is the convention, recorded as in DEBRIS-M's merge.
- **`tests\n_winsampler.ps1`** had no licence line. The merge adds one in its opening comment; the version the samplers ran is kept in the ledger.
- **`tests\n_gpu.sh`** carries its licence line at line 8, past the lead's scan's 800-byte window. No change.
- **Not upheld:**
  - that the sampler's `card_vm` column is 0 in every row: w1 has 33 rows and w2 25 above 0 (MEASURED by the lead);
  - that the brief counts n_run's two build hashes as sources: the lead found no such passage.
- **C-N1's plant direction:** a plant that adds 1 to the magnitude survives on lanes 2,687 to 2,689, so C-N1's outcome depends on the plant's direction (the harness's `plant_up`, toward +infinity). The rule was fixed before any card data (`lead.md`, 2026-11-30 09:57), so nothing changes.
- **Its CPU** was estimated from run times, not metered by cycles as the rules say. It is within its 25 minutes either way.
- **What it did not do:** re-run DEBRIS-N's N0(b) at 4,096 lanes (it ran its own size, through 40 steps), re-run the harness's compare, replay or control modes (it rebuilt their logic), check DEBRIS-J's or DEBRIS-M's timings, check every copy's binary256 widening, or use card time.

## Rulings and events

- **2026-11-30:**
  - 06:30:07, the week's plan approved; to 07:31, the plan's drafts 1 to 3, with plan-verifier-N's report and re-check; 08:58:47, Logan's approval.
  - 09:09: DEBRIS-N dispatched on Opus.
  - 09:19: phase 1's CPU budget asked of Logan, since the plan's estimate left out N0(b) and (c) (slip 6).
  - 09:57: **C-N1 failed as specified;** ruling: C-N1b, fixed before any card data (slip 7).
  - 10:11: ruling: the 8-lane warm-up stays, with each handle's own memory read after its first full call, and the median guard at 1.3 times J0c's calls (slips 8 and 9).
  - 10:18 to 10:28: DEBRIS-N's desktop runs paused for another session's timings, on its lead's request.
  - 11:23: the hand-off; its readings of the plan upheld (slips 10 and 11).
  - 11:27: on Logan's word that the lead decides, **N0(b) and (c) keep their 8-step desktop half,** recorded as narrower than the plan; phase 1's budget stays at 40.
- **2026-12-01:**
  - 06:35 to 07:07: the samplers written and tested (slip 13).
  - 07:11: Wednesday's command sheet. The hand-off's `W` line fails as written in Git Bash, so the sheet exports `MSYS_NO_PATHCONV` instead.
  - 17:48 to 18:25: the passive read x001, beside another session's card run.
- **2026-12-02:**
  - 08:10 to 10:45: n0, n1 and n2, each passing (18, 40 and 49 checks, 0 failed).
  - 17:40:34 to 19:45:21: n3, 21 checks, 0 failed. Its console is block-buffered, so its PROJECTED END was read from the harness's own log.
  - 19:46: `back` copied and verified 211 files; every booking released.
- **2026-12-03:**
  - 06:38: phase 2. 06:50:59: DEBRIS-N's note on the clock; the lead's own check agreed (06:54), and Logan was told that the N3 figures given him the night before were the driver's.
  - 07:13: DEBRIS-N's report. 07:33: **verifier-N: no wrong answer. Ruling: no send-back.**
- **The merge:**
  - the build report narrowed at eight passages and given two limits, each marked and listed in its section 15, with the text as reported kept in the ledger;
  - the reports copied with their desktop paths written `<root>`, `<ledger>` and `<scratch>`;
  - the sampler's licence line;
  - **07:51: merge-check-N** confirmed the hashes, the build report's ten edits and its section 15, both report copies and the sampler's one line. It found:
    - in section 15, two citations (the "6.4 to 7.4 %" and the source of the factors) and the lead's projection figures, 210,436 and 225,150 for 210,430 and 225,149;
    - in this record, the wall clock's scope, two release times, the delivery's wording, a slip with no source, the source of J2's figures and verifier-N's note on C-N1's plant, unanswered;
    - in the README, the clock's cause stated without its label.

    All were fixed in its terms, and the fixes were not checked again. Its note that the scan's log does not show the 36 hits outside hashes is not upheld: the log's line "outside one: 36" gives them.

## What the plan got wrong

- **R by wall time, timed on CLOCK_MONOTONIC:** the plan defines R by the timed region's wall time, and specifies a driver that times on `cft-gpu`'s monotonic clock, never checked against an outside clock. That clock ran slow by up to 7 %.
- **Phase 1's CPU ESTIMATE** left out N0(b) and (c) (slip 6).
- **C-N1's probe rule** tested survival over 40 steps for a control flown over 240 (slip 7).
- **The memory rule** would have voided every rate run with an 8-lane warm-up, since the card's scratch pool grows at the first full call (slip 8).
- **The median hole:** a chunk halved before the median is set would never trigger a reopen (slip 9).
- **The skip rule's words** invert its own worked example (slip 10).
- **N3's "two runs"** hold only up to 12 pieces (slip 11).
- **The samplers:** `Get-Counter` cannot sample every 10 s on this desktop, and `% Processor Time` under-reports (slip 13).
- **The chunk halving** the plan expects was not seen at binary256.
- **The plan's "about 8 %"** is not shown wrong (section 15 of the build report).

## The lead's slips

Slips 1 to 5 are the plan's drafts', listed in the plan. In this round, after it:
- **6 to 11,** the plan's, above, each found by DEBRIS-N in phase 1 and answered in `lead.md`.
- **13,** the samplers' counters, above.
- **14:** the lead reported N1 to N3's R to Logan without checking the driver's clock against an outside one, though each run's nvidia-smi rows held both clocks. It took phase 2 to set them side by side.
- **Slip 12** belongs to DEBRIS-M's clean-up after its merge: a gating process check read after the removal (`lead.md`, 2026-11-30 11:37).
- **The lead's first message on the clock** called the driver's figures the plan's, and the second corrected it (2026-12-03).
- **A booking's release** was first tried under `cft-debris` for B0638, held as `cft-debris/DEBRIS-N`, and refused, as in DEBRIS-M (`lead.md`, 2026-12-03, the entry after merge-check-N's report).
- **An entry's time:** `lead.md`'s 07:17 entry gave its checks as "07:14 to 07:2x"; they ran from 07:14 to 07:17, corrected in the 07:20 entry.

## Cost

Tokens processed per agent, from the harness's transcripts, by `dispatch\cost.py` (MEASURED at 07:4x on 2026-12-03; merge-check-N's at 07:52):

| agent | model | calls | tokens processed |
|---|---|---|---|
| plan-verifier-N | Sonnet 5.5 | 29 | 3,634,089 |
| DEBRIS-N, both phases | Opus 5.5 | 289 | 153,041,136 |
| verifier-N | Sonnet 5.5 | 77 | 13,557,599 |
| merge-check-N | Haiku 5.5 | 21 | 2,891,628 |
| the agents' total | | | 173,124,452 |
| the lead, from the week's plan at 06:27 on 2026-11-30 | Opus 5.5 | 786 | 243,667,515 |

- **The lead's figure is shared** with everything the lead did in those days: DEBRIS-M's close, the plan to v1.0 and the daily wake-ups among them. It is not split.
- **The known-answer check,** the last call's context against the harness's own `subagent_tokens`: plan-verifier-N exact (182,757), DEBRIS-N exact (241,621), verifier-N 256,632 against 257,014 (0.15 %), merge-check-N exact (189,189).
- Nearly all of every agent's tokens are cache reads.

## Where things are

**In this repository:**
- `studies\DEBRIS-N-plan.md` (draft 3);
- `studies\DEBRIS-N-build.md`, narrowed at the merge where marked;
- `studies\debris-n\`, under its `MANIFEST.sha256` (89 files):
  - `logs\`, both phases' logs;
  - `scripts\`, every kept version of a script that wrote a log;
  - `gpu\r1\`, the card's logs, each command's results, provenance and nvidia-smi samples, with the run folder written `<root>`, the bus redacted and the lock written `<lock>`;
- `studies\DEBRIS-N-report.md` and `studies\DEBRIS-N-verifier-N-report.md`, with their desktop paths written as placeholders;
- `tests\n_run.c`, `build_n.sh`, `n_copies.py`, `n_harness.py`, `n_gpu.sh` and `n_winsampler.ps1`;
- this record.

**In the ledger:**
- `lead.md`, `DEBRIS-N.md` and `verifier-N.md`;
- `filed\`: plan-verifier-N's two reports, DEBRIS-N's hand-off and report, the build report as reported, verifier-N's report and merge-check-N's;
- `dispatch\`: the prompts, the briefs' completions, the phase 2 message, the plan's drafts, and the plan checker with its logs;
- `debris-n\`:
  - `gpu\`, the consoles, the run folder as copied back (212 files with `COPIED.sha256`), and the samplers' w1 and w2;
  - `gpu-stage\`, the stages; `copies\` and `desktop\`, phase 1's records;
  - `lead\`, Wednesday's command sheet, the samplers' tests and the sampler as run;
- `tools\merge-n\` (the merge's script and log) and `tools\scan-n\` (the lead's scan).

**Kept out of the repository:** the copies file, the INIT and runs files, every state, the card's per-lane records and per-call logs, and the samplers' logs, which name the desktop's processes.

## Open, for Logan

- **Pushing this round** to the public repository.
- **Earlier rounds' card timings:** whether DEBRIS-J's and DEBRIS-M's rates read high on the same clock. The lead will bring a check into DEBRIS-O's plan, which goes to Logan before it starts.
- **The console's buffering:** `python3 -u` in a later round's wrapper would show PROJECTED END as it is printed.
- **The weekend run** (the week's decision 4, default none), asked on Friday now that this round's gates passed.
