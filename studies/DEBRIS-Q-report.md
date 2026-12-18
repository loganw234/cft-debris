# DEBRIS-Q's phase 2 report

The agent's final message, which is its report, filed verbatim by cft-debris's lead at 2026-12-17 13:02:32 -0700 with `cft-debris-ledger\dispatch\file_report.py`. Model claude-opus-5-5; final message timestamped 2026-12-17T20:02:10.053Z (UTC). Harness usage: <subagent_tokens>292888</subagent_tokens><tool_uses>142</tool_uses><duration_ms>1533270</duration_ms>. The text below is identical in the agent's own transcript and in the completion notice the lead received (after unescaping the notice's HTML entities); a one-character change was shown to break that comparison. Body SHA-256 `7b92b7415ecc3edd52dbe2310383723543a3a4b75937b6f98736dd036cd91b62`.

This is DEBRIS-Q's phase 2 report, copied at the merge as filed in the ledger's `filed\DEBRIS-Q-report.md`, with its two desktop paths written `<root>` and `<ledger>`; nothing else is changed but this paragraph. It was written before verifier-Q's check. verifier-Q found one defect in the fetcher, repeat requests after a restart or a fault inside a slot (`DEBRIS-Q-verifier-Q-report.md`), which DEBRIS-Q fixed in two rounds (`DEBRIS-Q-fix-1-report.md` and `DEBRIS-Q-fix-2-report.md`). The fetcher in `tests\` and the build report's section 12 are the fixed ones; Q3 ran the fetcher as it was before the fix, and made its 32 requests without meeting the defect.

---

## DEBRIS-Q phase 2: report to the lead

S1 to S6 all pass. S1 passes only by your reading of §2 (slip 5), and the build report says so. One item is yours to finish: the hidden-start script is written, but its control (a test start through WMI) is yours to run. Phase 2 ran 12:36 to 13:01 and used 0.43 CPU-min (MEASURED, cycle-CPU). Nothing is running and nothing is committed.

**What I built**
- `tests\q_p2.py`: judges Q2 and Q3 from their records, read only. Each mode's criteria are written in the script before its data and asserted. Logs are `studies\debris-q\logs\p2_*.NNN.log`; the spells' process names go only to the ledger (`debris-q\p2\spells.q3.tsv`).
- `tests\q_svc.py`: text fixes only (now `07fb4dc6…`, against `919c5310…` used in Q2 and Q3; the diff is these two changes).
  - The TRACK line now reads "runs staged for H hours (6H pieces), P pieces to run (… h)".
  - `starts.tsv` now writes the root as `<root>`.
- `tests\q_winstart.ps1` (new; `m_winstart.ps1` unchanged): a WMI start with `ShowWindow` 0 (hidden), `-Show` for the control, and `-DryRun`. Its start record counts console windows before the start and 2 s after, and the console hosts created.
- `studies\DEBRIS-Q-build.md`: added §2a (the user's section: start, stop, read) and §7 to §11 (the method, Q2, Q3 against S1-S6, the v1.0 criteria, the limits).
- `studies\debris-q\MANIFEST.sha256` regenerated: 93 files, all ok. The final checks hold: SHA256SUMS 32 OK, debris-a 29 files, the b to p manifests unchanged and ok, no `__pycache__`.

**Gates (MEASURED)**
- **S1, pacing: PASS by your reading** (`p2_pace.001`).
  - No run piece started over 300 s behind.
  - Both reruns fell inside the restart's spell (06:23:35.654 to 06:27:41.090): lags 287.6 s (Q64) and 394.7 s (Q256).
  - Piece p0107 then started 0.0 s and 48.1 s behind.
  - Q64: lag 0.0 s on all 144 pieces; wall 106.6 / 107.8 / 112.3 s (min / median / max).
  - Q256: lag 47.7 / 49.0 / 58.8 s; wall 116.2 / 118.8 / 121.6 s.
  - LATE 0 on both tracks.
  - Read by the letter, (a) fails: Q256 was behind outside any spell in 141 of 144 pieces. That is the design lag.
- **S2, the bits: PASS** (`p2_bits.001`). 48 of 48 replays were equal, each at the piece and lanes the draw gives (recomputed). 2 of 2 reruns were equal in all 4 comparisons. Marks were 0 in all 288 rows; both selftests were equal; there were no alerts. Q2p's 2 replays and 2 reruns were equal too.
- **S3, fetches: PASS** (`p2_fetch.001`). 8 of 8 slots and 32 responses, all 200. Each slot's first request came 2.9 to 9.5 s after it was due, with requests 10.0 s apart; every body's hash and row count matched its table.
- **S4, checks: PASS** (`p2_checks.003`).
  - I recomputed the eligible sets independently of the companion: 32, 204, 1,221 and 739 at slots 3, 4, 7 and 8, equal to the check tables. b, k and the partners recomputed equal too.
  - 2,196 checks a track, all `checked`; T1 and T3b failures 0.
- **S5, manifest: PASS** (`p2_manifest.001`). The plan names no manifest checks, so I fixed them in the script before the data.
  - The ledger copies match their `COPIED.sha256` (Q2r 91, Q2p 107, Q3 2,040 files).
  - Every record's and marks file's hash and size match its row, and every lane's t is T_s + 600(p+1).
  - Each first-due time matches the clock map, and each lag is max(0, launch − due).
  - The reruns' new records equal the run rows' records.
- **S6, events: PASS** (`p2_events.001`). Group changes recomputed from the slots: 2 joins (slots 4 and 7), the same 2 rows as `events.q.tsv`, with their evidence hashes matching. No lane on either track came at or below 6,498,137 m (least radius 6,612,817 m), so there are no decays.
- **The q_svc.py fixes:** `p2_svctext.002` passes. It ran 8 lanes, 1 piece, unpaced, on the desktop's software n_run, using 4.3 CPU-s.

**Spells** (MEASURED, each kind fixed in the script before the data)
- **(4) The planned restart:** as above, 245 s.
- **(2) The desktop's other load above 8 processors, ours removed:** 35 spells, 10 to 640 s, peaks 8.06 to 11.72 processors. Pieces ran in 21 of them, with walls at most 4.5 s and lags at most 3.2 s from their medians.
  - Includes Wed 15:07:33 to 15:13:03 (peak 10.85).
- **(1) The card:** one 10-s sample at Thu 12:16:25, the System process's copy engine at 1.13 %, between pieces.
- **(3) The lock:** none.
- **Other work in the WSL VM (not a §2 spell kind):**
  - Thu 10:27:25 to 10:39:45, up to 5.66 processors above ours. This is "another project's run" (INFERRED from your note). Pieces 131 and 132 were unchanged.
  - Thu 06:07:43 to 06:08:03, 1.51 processors, unidentified. INFERRED: possibly our own service preparing piece 105.

**Measurements**
- **Miss by horizon:** identical on both tracks to the printed millimetre. Medians:
  - 1.627 km at 6-24 h;
  - 4.409 km at 24-48 h;
  - 7.367 km at 48-72 h;
  - 19.877 km at 72-168 h;
  - 49.832 km at 168 h and more.
- **Q64 against Q256:** over all 2,690 lanes the largest difference grows from 1.15e-7 m at hour 1 to 1.47e-5 m at hour 24. At the checks it is at most 6.3e-6 m.

**Your notes**
1. **SIGTERM:** Q1 (c) raised it inside the service's own process on Windows; Q2p's real `kill -TERM` was seen 0.10 s later and the run exited 0. Both are in the limits.
2. **Slip 14** (`p2_clock.001`-`.003`; readings added after the first log's data are labelled so). The samplers' `sample` mode gives no direct clock reading, so I used the VM's busy edges as a Windows-side clock.
   - In Q3 (141 of 144 cycles), Windows minus WSL was −0.109 s at the median onset and −0.080 s at the median end. The refitted drift was at most 0.21 s over 24 h, about 2.4 ppm.
   - Per cycle, the ratio of the two clocks' spans was 0.998 to 1.004 (10th-90th percentile), and the same under loads of 6 processors or more. There is no sign of N's 3-7 % slow clock.
   - For Q2r, the start cannot be timed: its sampler began 1.9 s before the first launch, with the VM already busy. The end agrees to +0.071 s.
   - Left open: Q2r's start offset. INFERRED from Q3: R_both on Windows' clock is 2.6364 to 2.6384.
   - Your 12-15 line says the times "come from Windows' clock, through cft-gpu". They come from the VM's real-time clock, which Q3 shows tracked Windows' clock closely.
3. **n_run's hash:** the two build consoles, with times and roots masked, differ only in the hashes of `libcft.a` (`5b03ebce` against `36f83631`) and n_run. The inputs and commands are identical, so the difference starts in the library build.
   - The cause is INFERRED: archive member times, or the CUDA compiler's per-compilation identifiers.
   - What stays pinned instead: each piece's INIT, runs and record hashes, the device line, and bit-equal replays on a third executor.
4. **TRACK text:** the arithmetic was right (25 hours of runs staged, 144 pieces = 24 h run), but the wording was ambiguous. It is fixed; nothing was re-run.
5. **Hidden start:** written, and its `-DryRun` checked both ways (nothing started). I did not run the control: the brief allows me no detached start. Yours to run:
   - With `-Show` first: `powershell -NoProfile -ExecutionPolicy Bypass -File tests\q_winstart.ps1 -Tag ctl-show -OutDir <ledger>\debris-q\lead\winstart -Command "C:\Windows\System32\PING.EXE -n 20 127.0.0.1" -Show`. Expect `new console windows` ≥ 1, or a host listed.
   - Then the same with `-Tag ctl-hide` and no `-Show`. Expect new console windows 0 and of its tree 0, with `ctl-hide.stdout.txt` holding 20 replies after about 19 s.
   - If `-Show` shows nothing, the window check is blind on this desktop: judge by eye.
6. **The hand-off's length:** noted.
7. **Events:** the repository carries the count only.
8. **S5:** done, as above.

**Not done:** no card, WSL, box or network use; no timings; Q2 and Q3 were not re-run.

**Errors**
- **My harness errors** (logs kept as written):
  - `p2_checks.001`: the leap table was not loaded.
  - `p2_checks.002`: t was compared as unnormalised fractions.
  - `p2_svctext.001`: my selection counted the "TRACK … done" line.
  - My 12:53 ledger entry said 37 spells; it is 35, corrected in a later entry.
- **What the plan or brief got wrong:**
  - §2 (a) by its letter cannot hold for the second track (slip 5).
  - The plan put the restart at about hour 12; it came at 17.7.
  - S5 names no checks.
  - The TRACK text was ambiguous.
  - `starts.tsv` recorded the root as given.
- **For you:**
  - The placed `studies\debris-q\gpu\` records contain the VM user's home path: the roots in both `starts.tsv` files, and the lock path in `service.json` and in the logs' line 20. There is no personal name. I left them as placed; redacting them is your call.
  - A v1.0 stage needs the new `q_svc.py`, so its `EXPECTED.sha256` will differ from Q3's.

Files are in `<root>\`:
- `tests\q_p2.py`
- `tests\q_svc.py`
- `tests\q_winstart.ps1`
- `studies\DEBRIS-Q-build.md`
- `studies\debris-q\logs\`

My ledger is `<ledger>\DEBRIS-Q.md`.
