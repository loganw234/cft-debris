# verifier-M's reports

verifier-M checked DEBRIS-M twice: its first pass before the launch (2026-11-24) and its second after phase 2 (2026-11-30). Both reports follow, each as filed verbatim in the ledger's `filed\`, under its own heading. At the merge the lead wrote their full desktop paths as `<root>`, `<ledger>` and `<scratch>`. Nothing else is changed.

## verifier-M, first pass

The agent's final message, which is its report, filed verbatim by cft-debris's lead at 2026-11-24 11:06:50 -0700 with `cft-debris-ledger\dispatch\file_report.py`. Model claude-sonnet-5-5; final message timestamped 2026-11-24T18:06:06.556Z (UTC). Harness usage: <subagent_tokens>270485</subagent_tokens><tool_uses>64</tool_uses><duration_ms>553840</duration_ms>. The text below is identical in the agent's own transcript and in the completion notice the lead received (as sent); a one-character change was shown to break that comparison. Body SHA-256 `c6e59e8e579c32480637ae65896ebe1fd4bc5ad54e18701b8c8c3fb1d97a3324`.

---

**verifier-M, first pass: no wrong answer found, so nothing here stops Friday's launch.** I found one defect against the service's own docstring, and several things that were never run or never logged.

My scripts are in `<scratch>\verifier-M\` (v1 to v7, `wkroot`). My ledger entry is in `<ledger>\verifier-M.md`. The escalation test went through, and the lead replied "received".

**Defect (non-blocking)**
- **SIGTERM crash.** `m_gsvc.py` line 641 crashes if SIGTERM arrives while a j_run is running. `stop_requested()` returns True from `self.term` before it sets `stop_seen`, so `now() - self.stop_seen` raises TypeError. The docstring says SIGTERM is a stop. I reproduced the expression in `v7_sigterm.py`.
- **Effect.** The service dies mid-piece and j_run dies with it. The restart reruns the piece, so no data is wrong.
- **When it could happen.** `wsl -t` or a WSL shutdown. A killed holder `wsl.exe` would probably not reach it.

**Verdicts, numbered as in the brief**
1. **Chain and hours: holds.**
   - With my own parser (`v2_pieces.py`) I checked all 360 pieces per format in `gpu-stage\r3`. Each is 40 segments, with t at T0 + 600p. All six pieces of an hour carry identical bank and shared bytes. There are 60 distinct shared sets.
   - Every hour's shared set holds its own centre T0 + 1800 (`v4_tc.py`). The stage uses 6 segments of 40 steps, which is the hour (log: "fit over 3718800 to 3722400").
   - M1(a) compares against one uninterrupted 4-hour run, so a wrong hour bank would fail it. A wrong t would fail with j_run's exit 4.
   - M2(a) covers hour 0 only. Hours 1 to 59 rest on M1(a) at DEBRIS-H's first four hours and on the shared code.
2. **Restart and stop: holds, with limits.**
   - A stop written while no service runs is ignored by name. That is deliberate and matches M2: the restart came 13 s after the stop.
   - Two stops in the same second collide, but the first still stops the service.
   - The rerun compares record and marks before the next piece starts, and chaining uses the manifest's record, whose hash was checked.
   - PAUSE is not read before a restart's rerun, so a rerun launches while PAUSE exists.
3. **Failure rule: holds.**
   - I drove `finish()` with synthetic attempts (`v6_failrule.py`). One failure then a success clears the count. Continuous failure stops at attempt 61 after 3,600 s. Five failures then a success, repeated 50 times, never stops. Ten failures in 5 minutes do not stop it.
   - M1(d)'s restated criterion can still fail: a gap under 60 s, a gap over its bound, or a stop before the 7th attempt.
   - A lock held over an hour stops a track at attempt 8 (480 s wait plus 60 s retry), and both tracks stop the same way until Monday.
4. **Marks: holds.** They are counted per piece from `marks.bin`. Phase 2's "used only once replayed equal" criterion is not enforced in the service, which chains through a marked state by design. M2 had 0 marks.
5. **Stages: hold.**
   - Both stages pass `sha256sum -c`: 751 files in `gpu-stage\r3` (`a456b1b7…`) and the box's `in\` (`0f74d208…`), plus `m\`.
   - `tai-utc.dat` is identical in both stages (`3524e1ae…`).
   - The stage log names no frame table for the 360 pieces. `frame_f.bin` ends at 2,938,624 s, so only `frame_h0.bin` or another long table can have fed them. M0 checks the table only in `m_gates`' own config.
6. **Controls: each can fail.**
   - **C-M3** (lane 22): the card log shows exactly lane 22 differing. The lane-21 probe on the desktop executor, before any card run, justifies the move.
   - **W2** was restated after `wt1` failed on `services.exe` and `wininit.exe`, which root every chain. Its core, parent WmiPrvSE and no shared ancestor in the checker's own session, still fails for a shell-started process. The lead's control ctl1 showed W2 and W3 failing.
   - **C-M4, C-M5, C-M5b, C-M6, C-M1** pass on their logs. Each has a stated failing case: C-M5b is logged by `m_screen` and not by `m1h`, and C-M6 gives 2,304 values over the tolerance.
7. **Screen: holds.**
   - `m_screen.c` equals `m1h.c` but for the 9-line header and the RMIN line (`diff`, and the logged hashes `b2f00d14…` and `b37aae29…`).
   - M5 logs exactly seed indices 1178 and 1595, at steps 15274 and 1256, against `m1h`'s 15328 and 1396. The 25 km margin caught no other object in 2,688.
   - The box builds (M4) passed; the screen has not run on Linux.
8. **M3 and M6: hold.**
   - **M3.** The G check uses b as the nearest 600-s boundary with |b − e| ≤ 300 s. The reference is SGP4 at b, and 2,418 first-day sets equal the box's tables. M3(a) tests wiring only, as the plan says.
   - **Window and DE421.** All 60 hours sit inside the Moon sub-interval [3715200, 4060800] and the Sun and EMB interval [2678400, 4060800], and C2 asserts this. The window crosses no boundary. M6's boundary at 2026-12-02 00:00 TDB is outside it, and M6 passes with every value under 2.1e-4 of its tolerance.
9. **M2 on the 5060 Ti: holds.**
   - All 14 stdout files carry the 5060 Ti device line. The largest call is 495.457 ms, and `COPIED.sha256` verifies for all 111 files.
   - The two reruns are BEHIND by 84.7 s and 100.9 s but end before their last step is due, so they are not LATE. They are not counted anyway, because reruns skip the counters.
   - **Own code.** `v1_j3.py` found all six pieces per format equal to J3's records in `debris-j\gpu\r1\out\j3.001` (body bytes, header aside). I compared files and did not re-execute any piece.
10. **Friday's commands: work as written.**
    - I ran `m_gsvc.py init --set weekend --clock real` on a stand-in base. It printed unix_ref 1795827530.8169785. My own approximation is 1795827530.816, and the 0.9 ms gap is the TDB−TT term.
    - It printed T_s due Friday 17:58:50.816 −0700 and the last step due Monday 05:58:50.8.
    - `m_stage.py base` and the weekend path of `init` were never run as a gate. No `stage_base` log exists. Friday is their first real run, and B1 to B3 assert in code. A crash in `mode_base` could leave a half-written `wk1` folder that blocks a rerun under the same tag.

**Also noted**
- A rerun's log line can read LATE; phase 2's recount of L1 must drop kind `rerun`.
- Repository scan: no home path, GPU bus, catalogue number or binary in `tests\m_*` or `studies\debris-m`. The ledger's M2 logs carry the card's bus, so they need redacting before they go to the repository.

**Not done**
- No piece re-executed (no j_run build for the desktop, and no cards).
- `mode_base` not run.
- No SATCAT or network access.
- The frame table's hash for the 360 pieces is inferred, not read.
- M2(a) hours beyond hour 0 are not checked against J3 on the card.
- CPU used: under 1 minute by estimate, not metered.

**Where the brief was wrong or loose**
- Item 5 says "superseded r1 and r2 for the card, r1 for the box"; true.
- Item 9's "recompute a piece" cannot be done on the desktop without a j_run build; I compared records only.

## verifier-M's report, second pass

The agent's final message, which is its report, filed verbatim by cft-debris's lead at 2026-11-30 07:22:57 -0700 with `cft-debris-ledger\dispatch\file_report.py`. Model claude-sonnet-5-5; final message timestamped 2026-11-30T14:22:09.822Z (UTC). Harness usage: <subagent_tokens>363128</subagent_tokens><tool_uses>49</tool_uses><duration_ms>519224</duration_ms>. The text below is identical in the agent's own transcript and in the completion notice the lead received (as sent); a one-character change was shown to break that comparison. Body SHA-256 `05695f0ed8ce8c5478264916c0ea9ce2df9347b3df4332927f5dc873d7f1973f`.

---

**verifier-M, second pass: no wrong answer found in DEBRIS-M's phase 2.** I recomputed every attack from the records with my own code (`<scratch>\verifier-M\`, scripts v10 to v19) and found no figure that disagrees with its log. One thing needs the lead's decision before the merge: home paths in three studies files (see "Repository" below). I did not message the lead during the pass, and I stayed inside the budget.

**1. L2, the bits: holds.**
- I built my own desktop `j_run.exe` from `tests\j_run.c` (its source hash `7faef139` matches). The binary is `9a04d066`, against `19d3ad89` for DEBRIS-M's; I take that as a link stamp, as the project has before.
- I replayed G64 p211 and p301, and G256 p87, p262 and p0. Each used 8 lanes (7, 338, 669, 1000, 1331, 1662, 1993, 2324), none in that piece's drawn lanes.
- All 40 lane-pieces equal the card's records, state and lane byte.
- I also hashed all 794 attempts' INITs against the base with the previous record's state. 0 differ.
- The audit's draw is 36 pieces a track and 64 lanes each, 72 entries. It follows its stated `random.Random(20261128)` rule for G64's pieces.

**2. L1, the count: holds.**
- I recounted from the attempts' own stdout and provenance files, the manifest and the service log.
- There are 794 attempts (389 + 405), 720 DONE and 74 ABORTED.
- The aborted attempts are G64 29 and G256 45, and they are the only ones with a call of 1,000 ms or more. The longest is 53,034.8 ms. The good pieces' largest calls are 691.7 and 493.2 ms.
- Late pieces are G64 p144, and G256 p34 and p144 to p147, with the report's seconds. Behind pieces are 11 and 13.
- All 720 manifest rows have kind `run`, so no rerun was there to drop. No two attempts overlap, and there is one distinct device line.
- That device line equals M2's reference line (D0).
- The four spells' times, attempt counts and card memory and use before them equal the report's. One thing the report does not say: spell 3 (Saturday 17:58 to 18:37) ran 39 minutes with 44 aborts. The service's rule (6 attempts in a row and at least an hour since the first) stops a track only once an hour has passed. It was about 20 minutes short of stopping both tracks.

**3. L4, the checks: holds.**
- For G64 I recomputed three checks of my own choosing (slots 9, 12 and 19, seed idx 1011, 1025 and 1004). My Orekit references, with my position taken from the card record at b, give misses of 1831.707, 37953.696 and 2194.944 m, equal to `gcheck.001.log`'s data table to the millimetre.
- For A256 I used the box table's own position and my own reference at e. I get 2265.758, 38468.707 and 1433.499 m against the table's 2265.757, 38468.709 and 1433.496 m. I did not re-propagate A256.
- I recomputed all five horizon cells, with medians and 90th percentiles for G64, G256, A256, A64 and (B), from the data table. They equal the report's table, and the cell counts sum to 6,760 a track.
- The eligible sets per slot, and the maximum |b − e| of 299.97 s, are as stated.

**4. L5: holds.**
- At boundaries K 200 and 360 I recomputed all 2,687 lanes. The medians and maxima equal `boundaries.tsv` exactly.
- That includes the five objects I printed. The report's 24-hour model gap (415.6 and 2,853 m) and the 60-hour G64–G256 figure are in the table. Its largest G64–A64 distance over the run is 6,989.2 m at K 355.

**5. L6 (i): holds, but the widened rule is weaker than it needs to be.**
- The widened clause lets any failed attempt of either track in a window count as a cause. On these data it makes no difference: under the strictest reading (own failed attempt, or a chain of late predecessors back to one), all 24 behind pieces still have a cause. 18 have their own failures and 6 chain.
- The cause logged is only a symptom, an abort. The cause of the aborts is not logged.
- The 107 events are 74 + 24 + 6 late + 1 fetch + 2 box starts. The box's two START lines are its two tracks.

**6. Report against logs: holds.** I checked each of these against its log or table:
- the L3 figures: 7,483 files (I re-verified `MANIFEST.r1.copy-001.sha256`), 1.367 km over 1,067 checks, 6,859 checkpoints, 10 of 10 audit segments and the k 14,400 divergence;
- T3's six hits and the 247,109 of 259,200 late A256 steps, with its 5,024.2 s largest lag at Sunday 20:23 local;
- the 4,776 files in `gpu\wk\COPIED.sha256` (verified), and 0 marks in all 794 marks files.

**Repository: one defect to fix before the merge.**
- **Defect:** `C:\Users\logan\...` paths appear in `studies\DEBRIS-M-report.md` (10 times), `DEBRIS-M-plan.md` (2) and `DEBRIS-N-plan.md` (3). `DEBRIS-M-plan.md` also has `/root/lead-gpu5060.lock` once.
- **Precedent:** older studies files already in the repository carry the same kind of path.
- **Rule:** the rule is "no home path", and DEBRIS-M's own scan covered 13 files but not the report.
- **Clean:** `tests\m_analyze.py` and `studies\debris-m\` contain no catalogue number (2,687 seed numbers checked), no state, no bus, URL, email or IP. The only hex float is T_s. "Logan" appears only in prose.
- **One difference:** the report says 2,701 numbers were checked, and I checked 2,687; I did not chase the 14.

**Not done**
- I did not re-propagate A256 or A64.
- I did not run SGP4 independently of the project's Orekit decoder.
- I did not replay marked lane-segments, because there are none.
- I did not check the clock readings (L6 (ii) stands as the report states it).
- My replays covered 8 lanes of 5 pieces, not whole pieces.

My ledger entry is at `<ledger>\verifier-M.md`.
