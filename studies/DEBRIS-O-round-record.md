# Round DEBRIS-O: the record

The lead's record of round DEBRIS-O in cft-debris, 2026-12-07 to 2026-12-08.
- **Logan's requests,** in chat:
  - 2026-12-01 at 15:03:11, the plan to v1.0, approved "with its defaults". It puts this round first: M1's force model as a cft program, as large as fits;
  - 2026-12-04, that DEBRIS-O waits until Monday 2026-12-07;
  - 2026-12-07 at 06:48:22, the plan's approval, "Approve defaults".
- **The plan of record:** `DEBRIS-O-plan.md`, draft 6 (SHA-256 `5b24a1c9fa82ab38ce45117da595cd677531bc23e022ce9a40e8665212ff9431`).
  - plan-verifier-O (Sonnet) checked draft 1 and found no blocker and nine defects. Three narrower re-checks followed: of draft 2 (two new defects), of drafts 3 and 4 (two), and of draft 5 (one claim too broad). Each is answered in the plan's closing sections.
  - The lead's checker passed drafts 1 to 6 at 149, 187, 195, 197, 202 and 204 checks, 0 failed (logs in the ledger).
- **The ledger:** `cft-debris-ledger\`, a folder beside this repository and outside it (`lead.md`, `DEBRIS-O.md` and `verifier-O.md`).

## What ran

| who | model | job | when | CPU | output |
|---|---|---|---|---|---|
| plan-verifier-O | Sonnet 5.5 | check draft 1, then re-check drafts 2, 4 and 5 | 2026-12-07, 04:39 to 05:43 (7.9, 2.0, 1.7 and 1.0 min by the harness) | small | its findings, answered in the plan; its four reports in the ledger's `filed\` |
| DEBRIS-O, phase 1 | Opus 5.5 | O0's compiles and the route; the generator, the values, the harness; every desktop gate; the stage for the box | 2026-12-07, 06:53 to 12:06 (313.2 min by the harness) | about 205 CPU-min by cycles, 212 with the rehearsal, beside (a)'s 214.4 | `tests\o_*`, `tests\build_o.sh`, `studies\debris-o\`; its hand-off in the ledger's `filed\` |
| the lead, the box | Opus 5.5 | the box build, box-o1 and O4's full run; then O6 | 2026-12-07, 12:09 to 14:56; 2026-12-08, 10:29 to 12:01 | the box's, at nice 19 | the ledger's `debris-o\box\`; the logs in `studies\debris-o\box\logs\` |
| DEBRIS-O, phase 2 | Opus 5.5 | the marks, O4, O6, O7 and the build report | 2026-12-08, 12:03 to 12:10 (6.9 min by the harness) | about 2 CPU-min (ESTIMATE) | `DEBRIS-O-build.md`, `studies\debris-o\logs\phase2.001.log` |
| verifier-O | Sonnet 5.5 | disconfirm the build, its gates and the box's records | 2026-12-08, 12:13 to 12:30 (16.3 min by the harness) | 10 to 15 min, its ESTIMATE, not metered | its report, in `DEBRIS-O-verifier-O-report.md` |
| DEBRIS-O, the fix | Opus 5.5 | answer verifier-O's defect | 2026-12-08, 12:32 to 12:41 (9.0 min by the harness) | under 1 CPU-min; `o_gh2.py` 3.2 CPU-s by cycles | `tests\o_gh2.py`, `logs\o3gh.002.log`; its report in `DEBRIS-O-fix-report.md` |
| verifier-O, the re-check | Sonnet 5.5 | re-check the fix, and only the fix | 2026-12-08, 12:41 to 12:43 (1.1 min by the harness) | about 1 min, its ESTIMATE | its report, in `DEBRIS-O-verifier-O-recheck-report.md` |
| merge-check-O | Haiku 5.5 | check the lead's merge | 2026-12-08, 13:00 to 13:03 (3.7 min by the harness) | runs of seconds, not measured | its report, in the ledger's `filed\` |

- **Delivery:** DEBRIS-O's prompt (`lead.md`'s entry of 2026-12-07 06:54), verifier-O's (the entry of 2026-12-08 12:15) and merge-check-O's (2026-12-08, the merge's entry) arrived identical to their filed copies by `dispatch\check_prompts.py`. Each was held to its copy with a one-character control that differed. The phase 2 message, the fix message and the re-check message are filed in the ledger's `dispatch\` as sent. Each agent ran on the model the plan named (`dispatch\cost.py`'s model column).
- **TimeSheet,** the round's bookings:
  - B0709 and B0710, the desktop `notice`s for plan-verifier-O, released at 04:48 and 05:46:09 on 2026-12-07;
  - B0724, the desktop `notice` for phase 1, released at 12:07:48 on 2026-12-07;
  - B0771, the box `shared` for O4's full run, brought forward from Tuesday, and B0768, Tuesday's fallback, both released at 14:57:49 and 14:57:50 on 2026-12-07;
  - B0828, the box `sensitive` from 10:28, booked when the box fell idle early on 2026-12-08, and B0769, the `sensitive` window O6 had held from 12:30, both released at 12:01:22. O6 never reached B0769's start;
  - B0838 (phase 2), B0840 (the fix) and B0839 (verifier-O and its re-check), the desktop `notice`s, released at 12:11:05, 12:41:38 and 12:43:32 on 2026-12-08;
  - B0841, the desktop `notice` for merge-check-O, released at 13:04:09.

## What it found, after verification and the merge

DEBRIS-O's build report is `DEBRIS-O-build.md`, added to at the merge where marked. Its report is `DEBRIS-O-report.md`, verifier-O's two are `DEBRIS-O-verifier-O-report.md` and `DEBRIS-O-verifier-O-recheck-report.md`, and the fix's is `DEBRIS-O-fix-report.md`, each with any desktop path written as a placeholder. Figures below are the build report's, by its labels.

1. **The full model does not fit, so the route is B** (MEASURED, `compiles.tsv`):
   - degree 20 with every term in lane memory (layout LF) was refused by cftc for scratch capacity: 2,313 slots a lane against the executor's 2,048, after 12,866.7 of its 14,400 CPU-s;
   - with the field in the shared bank instead, it would need about 1,740 bank slots against 512 (COMPUTED from the measured growth, not compiled);
   - **F** is degree 12 in LF at `sw:2048`, at binary64, binary128 and binary256. Degrees 13 and 14 were not determined at the 1,800 CPU-s cap, so they are not shown not to fit;
   - **S** is degree 8 with the field in the bank (L2) at `sw:512`, at binary32, binary64, binary128 and binary256. Degree 9 was refused (539 against 512).
   - Both carry radiation pressure and the conical shadow as M1 computes them, which DEBRIS-I's program did not.
2. **The bits** (MEASURED):
   - every lane of both programs equals cftc's reference interpreter bit for bit, states and flags, at every format (O2), and the box's executor gives the desktop's segments on all 43 of O2's cases (box-o1);
   - each part equals M1 with 0 values differing at binary128 and binary256 (O3), on 1,370 inputs for the shadow and radiation pressure and on the fix's 24;
   - every marks file the box wrote is empty, so nothing needed replaying.
3. **O4, a day of 64 objects on the box:** every program and format stays within the plan's tolerance of M1 at its forces, 0 values over of 55,296 each. The largest share of the tolerance is 1.03e-2 at binary64 and 1.79e-4 at binary128 and binary256. The controls that drop radiation pressure or a degree fail against the programs, as they must.
4. **O6, the rates on the box's CPUs** (MEASURED, object-seconds a second):
   - F at binary256 runs 1,879 on one worker and 25,041 on 18. That is 5.35 and 5.12 times M1's cft256 at F's forces, and 6.47 and 6.21 times M1's full model. S runs 7.02 and 7.14 times, and 9.10 and 9.30;
   - from 18 workers to 36 the programs lose 3 to 8 %, while M1 gains; the cause is not isolated;
   - for scale only: F at binary256 on 18 workers would carry 9.3 times DEBRIS-G's catalogue of 2,686 objects in real time, against 1.50 for M1's full model at cft256. F is not the full model.
5. **O7, the gap to the full model** (M1 alone, native64): after 24 hours F's positions differ from the full model's by 253 m at the median and 1,540 m at most, mostly along-track, and S's by 372 m and 3,379 m. This is a difference between models, not an error.
6. **O-C, the earlier card rounds' clocks** (COMPUTED from the ledger's records):
   - DEBRIS-J's card clock ran within about 0.5 % of the wall, so J-3's 57.61 and 33.44 times real time become 57.36 and 33.28;
   - DEBRIS-M's G256 clock ran about 3 % slow over its run: the wall span over the monotonic span is 1.03155 ± 0.00042, an interval that understates the spread. Its count of calls of 1 s or more stays 45 after the correction.
7. **The box ran faster than the desktop:** 1.11 to 1.43 times the desktop's rates of 2026-12-07, against I5's 0.81 to 1.05 (COMPUTED; the lead recomputed the 15 factors at the merge).

**verifier-O's defect** was O3 (g)(h)'s finding, in `o3gh.001.log` and the build report's limits, that no penumbra input can lie both outside the band and 2⁻²⁴ A from every edge. The finding looked at x/A alone, and the shadow's second argument, (C − x)/B, reaches its bound (A/B)² times sooner. So such inputs exist wherever B ≫ A, as for every Earth orbit below about 170,000 km (`o3gh.002.log`'s criteria). verifier-O called it "a false claim plus a coverage gap, not a wrong answer". The round's rule treats a false claim as wrong, so the lead sent it back. DEBRIS-O agreed and built 24 such inputs (`tests\o_gh2.py`). `o3gh.002.log` passes on them at every format, 14 checks, 0 failed. verifier-O's re-check found no defect: its own derivation, its own placement of the 24, a plant of its own that the placement check catches, and a clean re-run.

**verifier-O's other notes,** each answered:
- **Confirmed:** O0's route and hashes, S's O2 on lanes of its own, O3, O4's configuration, the controls it ran, the sources' lack of data, O6's records and ratios, O-C's regressions, and the repository's state. Its "What the brief got wrong" is "nothing material".
- **What it did not check,** now a limit in the build report's section 8: F's O2, C-O5b, the plan's controls beyond those listed there, the box-over-desktop factors and the ratios to G4. The lead recomputed the last two at the merge, and both stand (section 10).
- **That the equal shares at binary128 and binary256 point to a term other than rounding** stays INFERRED, as the build report labels it.

## Rulings and events

- **2026-12-07:**
  - 04:03: the day began early, on Logan's word. 04:39 to 05:46: the plan's drafts 1 to 6, with plan-verifier-O's report and three re-checks; 06:00, the plan to Logan; 06:48:22, his approval.
  - 06:53:29: DEBRIS-O dispatched on Opus.
  - 07:14: O0 (c) ended, so S is degree 8 in L2. 09:00: (b) ended, so F is degree 12 in LF, unless (a) compiled.
  - 09:28 to 09:50: grav at degree 12's part system compiled at `sw:2048` after cftc refused it at `sw:512`. It also ran at binary32 and on 16 lanes, beyond the plan (a deviation).
  - 10:42: **ruling:** O6's runs sized by the 70 s rule without I5's step floor, which would have made the window 7 to 12 hours on the box (slip 18). DEBRIS-O sized each run at 88.3 s of the desktop's rate, the largest known box factor applied (10:50).
  - 11:01: **ruling:** the desktop's rule of 4 processes cannot be met by a bash build under MSYS (slip 19). The changed build script's check was reduced to its source check and a diff, and its first full build was the box's.
  - 11:45:23: **(a) refused for scratch capacity; route B is final.**
  - 11:58: a box-o1 rehearsal on the desktop, from a scratch copy, on the lead's yes, beyond the plan.
  - 12:06: the hand-off, early. 12:08 to 12:13: the stage copied to the box and verified; the box build passed 5/0 and box-o1 54/0.
  - 12:13:52 to 14:56:13: **O4's full run on the box,** brought forward from Tuesday, `shared` at nice 19 beside another session's load: 2/0, all 160 runs exit 0, 0 marks.
- **2026-12-08:**
  - 08:28: Logan's arrangement for shared hardware and time between projects, recorded in the ledger. 08:29: six desktop notices of cft-debris's from earlier rounds, still active past their ends, released.
  - 10:28: another session's day on the box ended early, so the box was quiet. **O6 was brought forward:** 10:29:04 to 12:01:09, 46/0, all 45 runs valid on their first try, foreign load at most 0.071 %.
  - 12:01 to 12:03: the box's records copied to the ledger (1,511 files, their manifest verified) and the logs to this repository, with one root path written `<root>`.
  - 12:03: phase 2. 12:10: DEBRIS-O's report. 12:13: verifier-O dispatched.
  - 12:15: **the desktop's host name found in 19 committed files of rounds D, F and G,** while widening this round's scan. It is put to Logan, and nothing is changed until he answers.
  - 12:30: verifier-O's report, with one defect. Its copy in the ledger masks the host name it quoted. 12:32: **ruling: sent back** within the fix budget.
  - 12:41: the fix. 12:43: **the re-check, no defect.**
- **The merge** (`tools\merge-o\` in the ledger):
  - the build report added to at six passages, one of them a new limit, each marked and listed in its section 10, with the text as reported kept in the ledger;
  - the four reports copied, verifier-O's with its desktop paths written `<ledger>` and `<scratch>`, and a note before each one's text;
  - the README's opening, table, build notes, manifests, licence and per-object list;
  - **13:03: merge-check-O** confirmed the hashes, the build report's seven edits and its section 10, the 15 box factors and the three ratios to G4 recomputed, the four copies, the README and the scans. It found:
    - in the build report, "880 to 936 CPU-s" for 877 to 936 (section 2's 877.2, 879.3 and 936.4), and section 8 silent on the penumbra count that the 24 inputs now meet, the re-check's note;
    - in this record, the box's four logs and runs file called five logs; and the record, its placeholders added, not scanned again.

    All were fixed in its terms, and the record scanned again (`scan_debris_o.003.log`). Not upheld: the copy's note "as above" (the lead's redaction note stands above it); "170,000 km" as unsourced (it is `o3gh.002.log`'s, now cited); the plan-verifier's end (its last final message, 05:43:53); "06:48:22" (quoted in `lead.md`'s 06:51 entry from the transcript); and "12:15" (the time of `lead.md`'s entry, now said so).

## What the plan got wrong

- **O6's "about 2 hours":** I5's step floor, copied into the sizing, made the window 284 minutes at the desktop's rates (slip 18).
- **The compile-time ratio** at `sw:2048`, INFERRED at 1.31 to 1.40, measured 1.065 at binary256 and 0.998 at binary128.
- **The rule of 4 processes** on the desktop counts MSYS's waiting forks, so no bash build can meet it (slip 19).
- **The box factors:** the sizing assumed at most 1.261 from I5's records. S at binary128 ran 1.43 times its desktop rate, so its one-worker run lasted 64.5 s, still above V6's 60.

## The lead's slips

Slips 15 to 17 are listed in the plan. In this round, after it:
- **18 and 19,** above.
- **20:** `printf` turned a `\b` in a path into a backspace in a correction to `lead.md` (2026-12-08 12:32). It was corrected by a second entry written with the Write tool, as the standing rule says.
- **A near repeat of 16:** an edit to the plan's checker through a shell heredoc lost two backslashes in its regexes. The lead saw it in the edit's own output and mended it before any log was written.
- **Two wrong lines in `lead.md`,** each corrected by the entry after it:
  - that DEBRIS-A's files name a session's temporary folder only as a word: they hold the temporary paths of the session that wrote that study;
  - a file count read from a listing that `head` had cut short.
- **Stale bookings:** six desktop notices of rounds DEBRIS-G, DEBRIS-H and DEBRIS-N stayed active past their ends, because the lead's closes read only the TimeSheet's default view, which hides them. They were released on 2026-12-08 at 08:29, and each close now also reads the full list.

## Cost

Tokens processed per agent, from the harness's transcripts, by `dispatch\cost.py` (MEASURED at 12:54 on 2026-12-08; merge-check-O's at 13:04):

| agent | model | calls | tokens processed |
|---|---|---|---|
| plan-verifier-O | Sonnet 5.5 | 58 | 9,397,354 |
| DEBRIS-O, both phases and the fix | Opus 5.5 | 645 | 144,818,405 |
| verifier-O, with its re-check | Sonnet 5.5 | 100 | 17,597,145 |
| merge-check-O | Haiku 5.5 | 19 | 2,430,724 |
| the agents' total | | | 174,243,628 |
| the lead, from 04:03 on 2026-12-07 | Opus 5.5 | 565 | 119,877,137 |

- **The lead's figure is shared** with everything else the lead did in those days: the daily wake-ups, the arrangement for shared hardware and the scan of every tracked file among them. It is not split.
- **The known-answer check,** the last call's context against the harness's own `subagent_tokens`: plan-verifier-O exact (260,193), DEBRIS-O exact (150,730), verifier-O exact (265,510), merge-check-O exact (190,268).
- Nearly all of every agent's tokens are cache reads.

## Where things are

**In this repository:**
- `studies\DEBRIS-O-plan.md` (draft 6). Like the committed plans of DEBRIS-H to DEBRIS-N, it keeps the 4 lines naming the desktop's user folder that its briefs gave the agents, the Python path among them;
- `studies\DEBRIS-O-build.md`, added to at the merge where marked;
- `studies\debris-o\`, under its `MANIFEST.sha256` (96 files):
  - `logs\`, every gate's log on the desktop, the fix's among them;
  - `box\logs\`, the box's four logs and O6's runs file, with the run folder written `<root>` in one;
  - `scripts\`, every kept version of a script that wrote a log;
  - `systems\`, the programs' and the parts' sources in cft-fp256's language, with no data value in them;
  - `compiles.tsv` and the `programs` files, every compile's record and the images' hashes;
- `studies\DEBRIS-O-report.md`, `studies\DEBRIS-O-verifier-O-report.md`, `studies\DEBRIS-O-fix-report.md` and `studies\DEBRIS-O-verifier-O-recheck-report.md`;
- `tests\o_gen.py`, `o_vals.py`, `o_compile.py`, `o_probe.py`, `o_harness.py`, `o_gh2.py`, `o_analyze.py`, `o_clock.py`, `o_m1i.c` and `build_o.sh`;
- this record.

**In the ledger:**
- `lead.md`, `DEBRIS-O.md` and `verifier-O.md`;
- `filed\`: plan-verifier-O's four reports, DEBRIS-O's hand-off, report and fix report, the build report as reported, and verifier-O's two reports;
- `dispatch\`: the prompts, the brief's completion, the phase 2, fix and re-check messages, the plan's drafts, and the plan checker with its logs;
- `debris-o\`: the shadow and radiation pressure inputs, O4's sample, the box's stage, the box's records as copied back (`box\`, 1,511 files under their manifest), and phase 2's per-object tables;
- `tools\merge-o\`, the merge's scripts and logs.

**Kept out of the repository:** every per-object input, state and table, the compiled images and banks (they carry cft-fp256's routines), and the box's run folder.

## Open, for Logan

- **Pushing this round** to the public repository.
- **The host name in 19 files** of rounds D, F and G, already public: a commit that redacts them and remakes those rounds' manifests (the lead's recommendation), that and a rewrite of history, or nothing.
- **Route B's gap and the request to cft-fp256** (the plan's decision 7): either a deeper scratch target or a larger bank would let the full model fit. The gap and a drafted request come to Logan first, and nothing goes to cft-fp256 without his word.
- **DEBRIS-P,** the next round of the plan to v1.0, which decides the size and the formats; its plan comes to Logan before it starts.
