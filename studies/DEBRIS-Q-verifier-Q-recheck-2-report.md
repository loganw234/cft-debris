# verifier-Q's re-check 2 report

The agent's final message, which is its report, filed verbatim by cft-debris's lead at 2026-12-17 16:56:36 -0700 with `cft-debris-ledger\dispatch\file_report.py`. Model claude-sonnet-5-5; final message timestamped 2026-12-17T23:56:14.636Z (UTC). Harness usage: <subagent_tokens>243818</subagent_tokens><tool_uses>5</tool_uses><duration_ms>45344</duration_ms>. The text below is identical in the agent's own transcript and in the completion notice the lead received (after unescaping the notice's HTML entities); a one-character change was shown to break that comparison. Body SHA-256 `4ae339bf6ae46e1b68010ce4110e1bbbd0bf58a97ee567485860f4932be7f2b5`.

This is verifier-Q's re-check of fix 2, the round's last check, copied at the merge as filed in the ledger's `filed\verifier-Q-recheck-2-report.md`, with its one desktop path written `<ledger>` and this paragraph added. It found no wrong answer. Its notes a and c are answered in the paragraph of `DEBRIS-Q-fix-2-report.md`; notes b and d are recorded in `DEBRIS-Q-round-record.md`.

---

**verifier-Q re-check of fix 2: no wrong answer. Two notes (attacks 3 and 4).**

**Attack 1: confirmed.**
- **Run:** my `held.py` on `q_win.py` 650705c7 and `q_fetch.py` c35f00b1.
- **Result:** slot 1 gets the 500, and slot 2 is requested at t=250, when the hold ends. That is 4 requests, with rows `begun` then `ok`. Slots 3 to 5 follow with 4 each. The fix-1 code logged slot 2 as `missed`.
- **`fx2.py`:** it repeats attack 1 and the file-damage cases. They give the same results as before, with 0 repeat requests (the one-time re-request after all three slot records are deleted is unchanged).

**Attack 2: confirmed.**
- **Rollback paths:** `fetch_max` is restored only on `held` or `refused`. `run_slot` returns `held` before the `missed` rows and the `begun` row. Every `refused` return is also before them: STOP exists, `j<=last`, not yet due, or the URL not allowed.
- **Exceptions:** an exception skips the rollback, so the slot stays barred in the process.
- **A refused slot cannot be called again:** a `j<=last` refusal means the slot is already attempted, and `due_slot` and `attempted()` then stop the call.
- **`ok` and `ended`:** both keep the bar.

**Attack 3: confirmed, with a note.**
- **Fault slots:** a fault slot reads `ended` when STOP cannot be written, and `stopped` when it is written.
- **Readers:** `fetch_summary` counts faults by the note's "fault" prefix, which both cases carry. Only `ok` slots go to the checks. S3 reads the `fault` row, which is unchanged.
- **Note:** `ended` also covers HTTP failures, so `fetch_summary`'s `ended` count now includes fault slots that STOP could not stop. The `faults` field separates them.

**Attack 4: controls can fail, with a note.**
- **(e):** it fails on fix-1's code (`q_fix.002`: E2, E3 and E4 fail).
- **(f):** it was not run on fix-1's code, so no failing counterpart is shown. Its F1 (the "NOT stopped" wording) and F5 (`ended`, not `stopped`) would fail on fix-1 by construction.
- **`q_fix.002`'s FAIL:** it is reported as FAIL, and its (d) line is the one that failed.
- **The `q_fix.003` correction:** it is sound, because it moves the late slots so that the third held slot is reached. The script labels it as made after the data.
- **Note on the summary line:** it reads "(d) the bound over 1 simulated days (16 fixed paths, 2 random) ... the all-ok run 32 requests; every fixed path's fault fired". That is the full run's wording for a one-run re-run that made 23 requests and fired 8 faults. It should read "the catch-up run alone, 1 simulated day: at most 4 requests a slot, 23 in the day; D1 to D6 hold; its 8 planted faults fired". This is a note, not a wrong answer, because the figures after it are the run's own.

**Attack 5: confirmed.** §12 says Q1 ran the fix-1 files (7a77eaee and a653a464). It lists what fix 2 changes beyond the held and refused path: the unwritable-STOP note and status, the fault count and the docstrings. It says Q1 never hit these, and that L was not re-run.

**What I did not do:**
- I did not re-run `q_fix` or Q1.
- I did not check the 113-file manifest.
- I ran `held.py` and `fx2.py` at about 16:56, four minutes before 17:00, at under 0.1 CPU-min. No network, GPU, WSL or box.

My ledger entry is in `<ledger>\verifier-Q.md`.
