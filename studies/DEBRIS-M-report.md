# DEBRIS-M's report (phase 2)

The agent's final message, which is its report, filed verbatim by cft-debris's lead at 2026-11-30 07:12:11 -0700 with `cft-debris-ledger\dispatch\file_report.py`. Model claude-opus-5-5; final message timestamped 2026-11-30T14:11:38.366Z (UTC). Harness usage: <subagent_tokens>361665</subagent_tokens><tool_uses>117</tool_uses><duration_ms>1613117</duration_ms>. The text below is identical in the agent's own transcript and in the completion notice the lead received (after unescaping the notice's HTML entities); a one-character change was shown to break that comparison. Body SHA-256 `21862fa0e0b6b63fab654947085ed6149e83b1b8efe9c3f89ab1ea8bcc18d6fa`.

At the merge the lead wrote the report's full desktop paths as `<root>` (this repository), `<ledger>` (the ledger beside it), `<scratch>` (the agents' scratch folders) and `<downloads>`. The text as filed is kept in the ledger as `filed\DEBRIS-M-report.as-filed.md`. Nothing else is changed.

---

**DEBRIS-M, phase 2: no wrong answer found. Every piece of the card's output I replayed on the desktop came out bit for bit equal, and the box's judged criteria pass. L1 fails as written on late pieces and on slow calls, all caused by four spells of aborts on the card. L6 fails as written because nobody logged the clocks' offsets at the end of the run.**

Everything below was measured from the ledger's copies unless marked otherwise. Nothing ran on a card, in WSL or on the box. Nothing is committed.

**Verdicts**
- **L1, the G tracks in real time** (`l1.001.log`, 13 checks, 4 failed):
  - **(a) PASS.** Both tracks recorded 360 of 360 pieces. Each record holds one segment (0, 40), and every lane's time is T_s + 600 (p + 1). I rebuilt every piece's starting state from the base and the previous record. Its SHA-256 matches the provenance of all 794 attempts, so the chain holds.
  - **(b) FAIL as written:** six pieces were late.
    - G64: p144, by 394.4 s.
    - G256: p34, p144, p145, p146 and p147, by 133.8 s to 1,795.3 s.
  - **(c) FAIL as written.**
    - 74 attempts (G64 29, G256 45) had a call of 1,000 ms or more, the longest 53,034.8 ms.
    - Each was a j_run exit-6 abort that the service retried.
    - The good pieces' largest calls were 691.7 ms (G64) and 493.2 ms (G256).
  - **(d) PASS.** All 794 device lines equal M2's reference line D0, and D0 equals J0's line.
  - **(e)** 11 G64 pieces and 13 G256 pieces started behind. My recount from the manifest equals status.json, the SUMMARY lines and the log's piece lines. There were no reruns to drop, and no two attempts overlapped.
- **L2, the bits** (`audit.001.log`, 6 checks, 0 failed): **PASS.**
  - All 72 replays (36 pieces a track, 64 lanes each, `random.Random(20261128)`) equal the card's records bit for bit, state and lane byte: 4,608 lane-pieces.
  - The control C-L2 passed: lane 29 alone differed in G64 p7.
  - There were 0 marks in all 794 marks files and in the manifest, so nothing needed replaying.
  - There was one start and no `rewrites.tsv`, so there was no restart comparison to check.
  - An extra check I defined after seeing the data (`retried.001.log`): the 18 pieces retried after aborts (G64 10, G256 8; 64 lanes each, `random.Random(20261130)`) are also all equal, 1,152 lane-pieces.
- **L3, the box** (`box.001.log`, 12 checks, 0 failed). This calls DEBRIS-H's `h_analyze.py` unchanged, except that METHODS is narrowed to A256, A64 and B. All 7,483 copied files equal the box's own manifest.
  - **(a) PASS.**
  - **(c) PASS:** A256's median miss under 24 h is 1.367 km over 1,067 checks.
  - **(d) PASS:** 6,859 checkpoints re-hashed, and the box's own audit passed 10 of 10 sampled segments on both tracks.
  - **(f) PASS:** zero divergence at k 0. At k 14,400 the median is 1.076e-05 m and the largest 5.674e-05 m.
  - **(b), measured:** T1 held on all 20,280 check-methods. T3 had 6 hits (slots 7, 9, 11, 12 twice, 20), so as written it would read FAIL.
  - **(e), measured:** only one hour qualified, so as written it is NOT DETERMINED.
    - A256 was late at 247,109 of 259,200 steps. Its largest lag was 5,024.2 s, on Sunday at 20:23.
    - A64 was never late.
- **L4, the checks:** 6,760 checks a track. The sets found eligible equal the box's tables, and T1 holds on every check. G is taken at the 10-minute boundary nearest each set's epoch, up to 300 s from it. No set fell under 6 h. Median / 90th percentile, in km:

  | horizon | G64 = G256 | A256 = A64 | (B) |
  |---|---|---|---|
  | 6–24 h | 1.398 / 4.167 | 1.367 / 4.157 | 0.125 / 0.410 |
  | 1–2 d | 4.077 / 10.582 | 4.047 / 10.644 | 0.268 / 1.025 |
  | 2–3 d | 9.430 / 22.367 | 9.554 / 22.226 | 0.508 / 2.442 |
  | 3–7 d | 18.999 / 47.467 | 18.856 / 47.522 | 0.903 / 4.990 |
  | ≥7 d | 61.059 / 241.893 | 60.080 / 239.914 | 13.150 / 87.761 |

- **L5, the comparisons** (`l5.001.log`):

  | | median | largest |
  |---|---|---|
  | G64 against G256, at 60 h | 1.084e-05 m | 5.588e-05 m |
  | G64 against A64 (the model gap), at 24 h | 415.6 m | 2,853 m |
  | G64 against A64, at 60 h | 1,058.2 m | 6,768.6 m |

  The model gap's largest over the run is 6,989.2 m, at boundary K 355.
- **L6, the weekend's events** (`l6.001.log`):
  - **(i) PASS.** There were 107 events, and all 24 behind pieces have a logged cause. There was one fetch without a 200: slot 6, fengyun-1c-debris, a read timeout. There was no stop, restart, pause or mark.
  - **(ii) FAIL as written.** `lead.md` records only the launch's desktop–box agreement, about 0.5 s. Nothing was logged for cft-gpu or at the end.
  - From the records, cft-gpu's clock was at most 0.401 s ahead of the desktop's at the launch. That is a one-sided bound.

**The four spells** (measured; I don't attribute the use)

| spell | failed attempts | the card before those attempts |
|---|---|---|
| Fri 23:28–23:59 | 18 | 13,593–13,603 MiB used |
| Sat 02:48–03:09 | 7 | 13,593–13,595 MiB |
| Sat 17:58–18:37 | 44 | 3,874–6,495 MiB, 32–98% busy |
| Mon 04:08–04:11 | 5 (both tracks' p349) | 13,593 MiB, 48–58% busy |

Before the good attempts the card's median memory use was 12 MiB. Logan's word covers the first two spells.

**Disclosures**
- **I changed one rule after seeing data.** After the dev trial l6-d1, and before the run of record, I widened L6 (i)'s rule for a behind piece's cause. The first wording missed G256 p144, whose own 26 failed attempts are logged. The script's criteria say this.
- Each run of record followed a dev trial whose outputs stayed in my scratch.
- **Process count:** at most 4 python, j_run and java processes at once. Counting the Bash tool's shells, the peak was 6, from 07:03:40 to 07:06:43. That is over the brief's 4 if those shells count as children.
- My logs write the PCI bus as `bus <bus>`. The ledger's G files (`gsvc.001.log` and the attempts' stderr, prov and open files) still carry it, for your redaction at the merge.

**Records**
- Script: `<root>\tests\m_analyze.py` (d32e00fa…). Every version that wrote a log is kept in `studies\debris-m\scripts\`.
- Logs (`gcheck.001.log` was written by `m_check.py`, unchanged):
  - `<root>\studies\debris-m\logs\l1.001.log`
  - `<root>\studies\debris-m\logs\audit.001.log`
  - `<root>\studies\debris-m\logs\retried.001.log`
  - `<root>\studies\debris-m\logs\box.001.log`
  - `<root>\studies\debris-m\logs\gcheck.001.log`
  - `<root>\studies\debris-m\logs\l5.001.log`
  - `<root>\studies\debris-m\logs\l6.001.log`
- Per-attempt, per-piece and per-object tables: `<ledger>\debris-m\phase2\`.
- My ledger entry: `<ledger>\DEBRIS-M.md`, at 07:09:24, with a correction beneath it.
- **CPU, measured by cycles:** 606.2 s, plus about 5 s unmetered (an estimate), of the 30 minutes. Finished at 07:10.
- **Privacy scan of the 13 new repository files:**
  - none holds a home path, a bus, a URL or a catalogue number (2,701 numbers checked);
  - "Logan" appears only as the decision-maker in prose, as in `h_analyze.py`.

**Not done**
- No piece was re-run on a card. The audit compares the desktop's executor against the card's records.
- No replay covers all lanes of a piece; each uses 64, as the plan says.
- The SIGTERM defect in `m_gsvc.py` is recorded, not fixed. This run never reached it: the service ended done, exit 0.
- I measured no clock offsets, since I cannot reach the machines.

**Where the brief or the records were wrong or loose**
- The brief's "from piece 348 each track gained one behind piece" was a fourth abort spell (Monday 04:08, p349), not an unexplained lag.
- `h_analyze.py`'s timeline heading says "local -0700", but the box log's times it prints are UTC. This comes from DEBRIS-H and is left as merged.
- The plan asks for the clocks' offsets at the end, and nobody logged them.
