# DEBRIS-Q's fix 2 report

The agent's final message, which is its report, filed verbatim by cft-debris's lead at 2026-12-17 16:54:47 -0700 with `cft-debris-ledger\dispatch\file_report.py`. Model claude-opus-5-5; final message timestamped 2026-12-17T23:54:37.687Z (UTC). Harness usage: <subagent_tokens>359421</subagent_tokens><tool_uses>48</tool_uses><duration_ms>776249</duration_ms>. The text below is identical in the agent's own transcript and in the completion notice the lead received (as sent); a one-character change was shown to break that comparison. Body SHA-256 `7d0d40f2867fbff89066aa4f334ce1fe1e4395b8b0531e6fa71174c6a6f60738`.

This is DEBRIS-Q's report of fix 2, copied at the merge as filed in the ledger's `filed\DEBRIS-Q-fix-2-report.md` (it names no desktop path), with this paragraph added. The summary line of `studies\debris-q\logs\q_fix.003.log` keeps the full run's stock wording ("16 fixed paths, 2 random", "the all-ok run 32 requests"). The run that log records is the catch-up-hold run alone: 1 simulated day, at most 4 requests a slot, 23 requests in the day, 8 planted faults fired (its line `(d) fixed-catchup-hold`; verifier-Q's re-check 2, note c). Since fix 2, `wstatus.json`'s `fetch_summary` counts as `ended` both the slots ended early by the fetch rules (a failed request, no response, a bad body) and the faults whose STOP could not be written; its `faults` field counts the slots whose note begins "fault", so the two are told apart (note a).

---

Fix 2 is in, and the fix-2 controls pass on the new code. The first full run failed one check. That was a harness error in my new catch-up test, not the fetcher; the corrected run is `q_fix.003`, and it passes. Report at 16:54, inside the 17:20 deadline; nothing of mine is running and nothing is committed.

**The change, by file (SHA-256 prefixes):**
- **`tests\q_win.py`** (a653a464 → 650705c7):
  - `fetch_max` goes back to its earlier value when `run_slot` returns `held` or `refused`. Both come back before any `begun` row or request. So a slot held by a 500 or 503 is fetched when the 15-minute hold ends. Every other status, and an exception, still leaves the bar in place.
  - Faults are now counted by their note.
- **`tests\q_fetch.py`** (7a77eaee → c35f00b1):
  - When STOP itself cannot be written, the note now reads "STOP could NOT be written (…); the fetcher is NOT stopped and tries the next slot when due; this slot is not requested again", and the status is `ended`, not `stopped`.
  - The docstrings say the same.
- **`tests\q_fix.py`** (→ d7876693): adds controls (e) and (f), the catch-up-hold path in (d), random downtime spells in (d), and the `--fix1` and `--d-only` options.
- **`studies\DEBRIS-Q-build.md`** §12:
  - "Every fault stops the fetcher" now says "where STOP can be written", and says what happens otherwise.
  - It adds the one-companion-per-run-folder limit: nothing locks the folder, and two at once could make about 8 requests in a slot.
  - It records fix 2.
  - It says Q1 ran the fix-1 files (7a77eaee and a653a464), and what the diff changes. Besides the held and refused path, it also changes the unwritable-STOP note and status, the fault count, and docstrings. Q1 never hit any of these, so L was not re-run.

**Controls:**

| Control | Result |
|---|---|
| (e) hold after a catch-up | PASS. Slot 1 was 2.9 h late and got a 500. Slot 2: 0 requests during the hold, then 4 at its end, read `begun`, `ok`. No bar alert. |
| (e) on the fix-1 code | Fails as required: slot 2 made 0 requests, was written `missed`, and the bar alerted. |
| (f) STOP cannot be written | PASS. The alert and the `fault` row say the fetcher is NOT stopped; no STOP file; 0 more requests for slot 2; slots 3 and 4 on time; the companion records slot 2 as `ended`. |
| (a), (b) | PASS on the new code. |
| (c) | Q3's code fails each run, with the same repeat counts as before. |
| (d) bound, `q_fix.002` | 18 of 19 simulated days PASS. |
| (d) catch-up run, `q_fix.003` | PASS: 23 requests, 4 each in slots 2, 5 and 7, and at most 4 in any slot. |

The one failure in `q_fix.002` was the new catch-up-hold run's not-empty check. The request bound (D1 to D6) held. The run ended at 24 h + 120 s, before its third held slot (slot 8) could be fetched. I moved the late slots to 1, 4 and 6, labelled in the script as corrected after the data, and re-ran that one run alone as `q_fix.003`. Its summary line still carries the full run's stock wording ("16 fixed paths").

**CPU:** fix 2 used 250 cycle-CPU-s. The round's total is 31.2 CPU-min measured, plus about 0.75 estimated for the stage, e r3 and two unlogged smoke runs: about 31.9 of the 33.

**Records:** `studies\debris-q\MANIFEST.sha256` now lists 113 files, all OK. SHA256SUMS shows 32 OK. The other rounds' manifests are unchanged and check OK. There is no `__pycache__`, and the plan's hash is unchanged.

**What I did not do:**
- I did not re-run L, e or cq1.
- I did not re-run the rest of `q_fix.002` after the correction; its other 18 results stand.
- I did not read verifier-Q's `held.py` or `fx.py`.
- No network, GPU, WSL or box.
