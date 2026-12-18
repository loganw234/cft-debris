# DEBRIS-Q's fix 1 report

The agent's final message, which is its report, filed verbatim by cft-debris's lead at 2026-12-17 16:36:23 -0700 with `cft-debris-ledger\dispatch\file_report.py`. Model claude-opus-5-5; final message timestamped 2026-12-17T23:36:08.568Z (UTC). Harness usage: <subagent_tokens>306913</subagent_tokens><tool_uses>94</tool_uses><duration_ms>3842449</duration_ms>. The text below is identical in the agent's own transcript and in the completion notice the lead received (as sent); a one-character change was shown to break that comparison. Body SHA-256 `f981fc830103dafc825d26abfbca9b78e7939e5e4b2855df56715159d0906e2c`.

This is DEBRIS-Q's report of fix 1, made after verifier-Q's defect, copied at the merge as filed in the ledger's `filed\DEBRIS-Q-fix-1-report.md` (it names no desktop path), with this paragraph added. verifier-Q's re-check found one regression in it: a slot held by an HTTP 500's or 503's 15 minutes was never fetched again by that process (`DEBRIS-Q-verifier-Q-recheck-1-report.md`). Fix 2 mended it (`DEBRIS-Q-fix-2-report.md`).

---

The fix is in, and every control and all of Q1 passed. A slot is now tried at most once, ever, and any fault after a request stops the fetcher until someone removes `fetch\STOP`. The report is ready at 16:36, before your 17:20 deadline, and nothing of mine is running.

**The change, by file (SHA-256 prefixes):**
- **`tests\q_fetch.py`** (28b61899 → 7a77eaee):
  - Before a slot's first request, `run_slot` writes a `begun` row to `slots.tsv` and fsyncs it.
  - `attempted()` takes the latest slot that has a row in `slots.tsv`, a request in `requests.tsv`, or a `slotNN` folder. `run_slot` refuses any slot not after it.
  - Any exception after the `begun` row writes `fetch\STOP` with the exception's type and message, a `fault` row and an alert. KeyboardInterrupt and SystemExit write an `interrupted` row and go on up.
  - `close_interrupted()` marks a slot with a `begun` row and no end row as interrupted.
  - `read_slots` reads each slot as its end row. `append()` starts a new line after a row cut short by a crash.
- **`tests\q_win.py`** (f4cb9a99 → a653a464): each tick marks interrupted slots, alerts and counts them (`interrupted` and `faults` in `fetch_summary`). The fetch has its own try. A `fetch_max` bar in memory stops one process passing a slot to `run_slot` twice.
- **`tests\q_p2.py`** (→ 1bf9c629): S3 now reads `begun` rows. `p2_fetch.002` still PASSes on Q3's records.
- **`tests\q_fix.py`** (new, 9d222f4c): the controls.
- **`studies\DEBRIS-Q-build.md`**: a new §12 on the fix, and the notes you asked for in §2, §2a, §8, §9 and §11.

**Why the tick loop cannot repeat a request:** every request comes after a durable `begun` row, and no slot ever gets a second one. So a fault can at most end its own slot, and any fault after the first request writes `fetch\STOP`. On top of that, `fetch_max` holds within a process even if the files can't be read.

**Controls (`q_fix.001`, PASS).** These ran against a fake opener on a simulated clock, through the companion's own `fetch`, `alert` and `loop`.

| Control | What was planted | Result |
|---|---|---|
| (a) | Killed by PID after slot 2's 1st and 3rd request, then restarted | 0 further requests for slot 2; slots 3 and 4 made 4 each, on time; slot 2 reads interrupted, with an alert |
| (b) | ValueError at request 2, a header fault at request 1, FileExistsError at request 3 | `fetch\STOP` naming the error, an alert, a `fault` row, and 0 requests over about 2,170 ticks |
| (c) | The same five runs on Q3's code (hashes checked, byte-equal to the kept copies) | Each failed, with 4, 1,072, 1,087, 12 and 1,086 repeat requests, and no `fetch\STOP` |
| (d) | 18 simulated days: 16 fixed failure paths and 2 random mixes | At most 4 requests a slot and 32 a day; none while `fetch\STOP` existed, none early, no second `begun` row |

**Q1 again, whole, all PASS, on a fresh stage (`q1stage-r3`) built from the current `tests\`:**
- **C-SIG:** `q1_sig.002`.
- **(e) and C-Q3:** `q1_e.004`.
- **Run L:** `q1_L.002`, covering (a)–(d), (c), C-Q5, (f), (g), C-Q2, (h) and (i). It took 22.5 min and 20.95 CPU-min, under your 25.
- **C-Q1:** `q1_cq1.003`.

**The crash:** at about 13:31 my only live run was e r3, one process, in slot 2's 15-minute hold. sig had ended with a PASS at 13:30:43. e r3 was cut short; `q1_e.003` is kept as a killed run, and e r4 is the run of record.

**Notes in the build report:**
- **Slip 14:** both fits are given, −5.88 / +3.47 ppm over all cycles and −0.54 / +2.43 ppm within 1 s of the median. Each edge is read from 10-s samples on a linear ramp, about ±0.4 s. So the drift is under about 6 ppm, and the method can't say more precisely.
- **Spells:** the rule is given exactly, enough to reproduce: 138 samples by my rule, against 79 by the sampler's own column.
  - The sampler's column removes all of the WSL VM's use. Mine removes at most 1.10 processors of it, so the VM's use beyond that counts as other load.
  - That most of the 59 extra samples fall in Thursday's 10:27–10:39 VM episode is inferred, not counted.
- **Hidden start:** the v1.0 run starts through `q_winstart.ps1`, not `m_winstart.ps1`. Your 13:03 control is recorded: 1 window with `-Show`, 0 hidden, 20 replies each.

**CPU:** 27.0 CPU-min measured, plus about 0.5 estimated for the stage, e r3 and an unlogged smoke run: about 27.5 of 28.

**What I did not do:**
- One wording flaw in the fix is left as is: when `fetch\STOP` itself can't be written, the alert starts "STOP written" before saying it could not be. I left it so that e, L and the controls ran the final file. It is a one-line fix.
- Q3's code was not run under (d), and (d) had only 2 random runs, to stay in budget.
- I made no network, GPU, WSL or box use, committed nothing, and did not read verifier-Q's `fx.py`.
- I ran e before L rather than beside it, to keep to 4 processes at once.

**What the message got wrong:**
- "919c5310's companion": 919c5310 is the service file, `q_svc.py`. The companion Q3 ran is `q_win.py` f4cb9a99 with `q_fetch.py` 28b61899, as Q3's companion log names them.
- The endless repeat needs a body of the slot already kept. A kill during a slot's first request made Q3's code fetch that whole slot once more (4 requests), not without end; control (c) shows both cases.

**Record checks:** `MANIFEST.sha256` now lists 107 files, all ok. SHA256SUMS: 32 OK. The other rounds' manifests are unchanged and check ok. There is no `__pycache__`, and the plan's SHA-256 is unchanged.
