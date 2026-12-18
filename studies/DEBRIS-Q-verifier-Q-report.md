# verifier-Q's report

The agent's final message, which is its report, filed verbatim by cft-debris's lead at 2026-12-17 13:15:52 -0700 with `cft-debris-ledger\dispatch\file_report.py`. Model claude-sonnet-5-5; final message timestamped 2026-12-17T20:15:44.155Z (UTC). Harness usage: <subagent_tokens>177893</subagent_tokens><tool_uses>74</tool_uses><duration_ms>468276</duration_ms>. The text below is identical in the agent's own transcript and in the completion notice the lead received (after unescaping the notice's HTML entities); a one-character change was shown to break that comparison. Body SHA-256 `61bf9831e3493d34ebf23d47aa4ef8bea992a9cd29a3761c5f713fbc4c569993`.

This is verifier-Q's report on DEBRIS-Q's service, copied at the merge as filed in the ledger's `filed\verifier-Q-report.md`, with one user-folder path it quotes from the plan written `<user folder>\...` and this paragraph added. Its one defect (attack 2) was sent back to DEBRIS-Q and fixed in fix 1; its re-check of fix 1 found a regression, fixed in fix 2; its re-check of fix 2 found no wrong answer. Its two notes (the marks' replay ran only as its self-test; the plan's user-folder paths and its naming of cft-rebound) are recorded in `DEBRIS-Q-round-record.md`.

---

**verifier-Q report.** One defect, in attack 2; the other six attacks found none. I made no card request and had no contact with the box, WSL or CelesTrak. I used about 4 CPU-minutes of the desktop's budget and left no process running. The defect is also in my ledger file.

**Defect: attack 2, the fetcher can re-query CelesTrak every 10 s without end.**
- **Passage:** `tests\q_fetch.py` `run_slot` writes a slot to `slots.tsv` only when the slot ends. `tests\q_win.py` `loop` (about line 423) catches any exception in a tick and carries on.
- **Trigger:** the companion is killed after a slot's first request. On restart the slot counts as not attempted, and `run_slot` makes one request. It then dies in `write_new` with `FileExistsError` on `slotNN/gp-stations.csv`. The tick catches that, and the next tick (10 s later) requests again. The same would follow any exception in `run_slot` after a request, such as a full disk.
- **Reproduction:** with a fake opener, one call killed in the third request, then three restart calls (`fx.py` in my scratch). Each call made one request and raised `FileExistsError`.
- **Why it matters:** this breaks §5's "each update is fetched at most once" and CelesTrak's own rule.
- **What it should say:** a `begun` row counted as attempted must be written to `slots.tsv` before the first request. A mid-slot restart then ends the slot, or writes `STOP`. `run_slot` raising should write `STOP` and alert, not retry.
- **Scope:** Q3 never hit it. Its 8 slots and 32 requests were all clean.

**Attack verdicts**
1. **SIGTERM and stop: confirmed, with a limit.**
   - **Limit:** I could not re-run Q1 (c) and C-Q5 as written. Q1's stage is not kept, and `q_q1.py` `make_root` requires the stage's `q_svc.py` to equal the repository's. That no longer holds after the text change.
   - **Substitute run:** I ran the Q3 stage's `q_svc.py` (919c5310) on 16 lanes and 3 pieces.
   - **SIGTERM:** with `TEST_SIGTERM` the service logged "STOP signal 15 seen", finished piece 0, and exited 0 without launching piece 1.
   - **Two stop files in one second:** both appear in `stops.tsv` as "seen by the running service", and the service ended after the running piece.
   - **Bit flip:** a flipped bit in the earlier record stopped that track on restart.
   - **Real SIGTERM (Q2p):** `kill -TERM` at 12:41:11.143 is followed by "STOP signal 15" at 12:41:11.242 and EXIT 0 at 12:42:50. Both tracks resumed (Q64 at piece 3, Q256 at piece 2).
2. **The fetcher: defect (above).**
   - **Failure paths:** otherwise one request ends a slot on any non-200 or no response, 403 and 429 write `STOP`, and a 500 or 503 holds for 900 s. The most it can make is 4 requests a slot, 32 in 24 h, plus the loop above.
   - **Q3's records:** 32 requests, spacing 10.00 to 10.002 s, first requests 2.9 to 9.5 s after each due time.
3. **Reruns: confirmed.**
   - **Code:** `q_svc.py` compares `L.read(m["record"])` (the earlier file) with `L.read(res["record"])` (the new attempt `a02`, a different file).
   - **Hashes:** the SHA-256 of `a01`, `a02` and the manifest agree for Q2p Q64 p2, Q2p Q256 p1, Q3 Q64 p106 and Q3 Q256 p106.
   - **Replay on my own build:** Q64 p106 (lanes 7, 1234, 2689) and Q256 p106 (lanes 8, 700, 2689) were equal.
4. **Replays: confirmed.**
   - **My four, on a fresh `n_run` build of 9e8ff270:** Q64 p50, Q256 p77 (lanes 600, 1500, 2688, 2689), Q64 p107 and Q256 p105 (lane 584, the second chunk) were all equal.
   - **Control:** a planted difference at lane 600 was caught.
5. **S1 and spells: confirmed, with a note.**
   - **Lags:** recomputed from `manifest.tsv`, Q64 is 0 on all 144 pieces. Q256 runs 47.7 to 58.8 s, median 49.0 s, none over 300 s, matching `p2_pace.001`.
   - **Spells:** the card spell (12:16:25) and the WSL VM spell (10:27 to 10:39, taken as 17:27:45Z to 17:39:45Z in the sampler's UTC) match `samples.tsv`. My count of samples with others above 8 is 79, against 138 for DEBRIS-Q's own rule; I could not reproduce that rule exactly.
   - **Note:** no lag outside the restart exceeds 300 s, so the spells never decide the S1 verdict.
   - **Note, slip-14 claim:** the report says drift is "at most 0.21 s over 24 h, about 2.4 ppm". That is the refit after dropping cycles more than 1 s from the median. The all-cycle fits were -0.51 s and +0.30 s (-5.9 and +3.5 ppm). The method also has 10-s samples and a linear-ramp assumption. It should state both fits and the resolution.
6. **Twenty checks: confirmed.**
   - **Sample:** I drew 20 checks from slots 3, 4, 7 and 8, including each slot's longest horizon (about 666 h at most), and recomputed each with its own track's records.
   - **Result:** the miss matched the recorded value in all 20, on both tracks. The Q64 and Q256 positions differ by 1e-9 to 4e-6 m, so the identical misses are real, not one track copied.
   - **Table:** over all 2,196 rows, T1 and T3b pass, and misses differ by 1 mm in 4 rows.
   - **Gates:** S4's recount of eligible sets (32, 204, 1,221 and 739 across slots 3, 4, 7 and 8) can fail. The replay can fail.
   - **Weak spot:** Q3 had no marks, so the marks' replay ran only as its own self-test.
7. **Repository: confirmed, with notes.**
   - **`PLACED.tsv`:** 29 of 29 placed hashes match, and `MANIFEST.sha256` shows 93 OK.
   - **Scans:** I found no catalogue number, element set, desktop application name or peer name under `studies\debris-q` or `tests\q_*`.
   - **Notes:** the 11 `gpu` files with `/root/` paths are left on the lead's word. `studies\DEBRIS-Q-plan.md` has `<user folder>\...` paths and names cft-rebound, as older pushed plans do.
   - **`q_svc.py` change:** a diff against the Q3 stage's `q_svc.py` (919c5310) shows only the TRACK log line and the `<root>` rewrite in `starts.tsv`. It parses, and `PIECES_AN_HOUR` and `PIECE_S` exist.
   - **Companion code:** the five companion files that ran Q3 hash the same as the repository's.

**What the brief got wrong:** it asks for Q1 (c) and C-Q5 to be re-run, but Q1's stage is not retained, and `q_q1.py`'s own check against the repository's `q_svc.py` now fails.

**What I did not do:** I did not re-run the full Q1 or the full spell classification. The 20 checks, the four replays and the reruns are samples, not totals.
