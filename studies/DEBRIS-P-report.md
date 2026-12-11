# DEBRIS-P's phase 2 report

The agent's final message, which is its report, filed verbatim by cft-debris's lead at 2026-12-11 00:50:33 -0700 with `cft-debris-ledger\dispatch\file_report.py`. Model claude-opus-5-5; final message timestamped 2026-12-11T07:49:00.225Z (UTC). Harness usage: <subagent_tokens>296390</subagent_tokens><tool_uses>171</tool_uses><duration_ms>1699761</duration_ms>. The text below is identical in the agent's own transcript and in the completion notice the lead received (as sent); a one-character change was shown to break that comparison. Body SHA-256 `4fa2172506417c51214921534ad895724b646a9a03e8e1ee2094944510aed177`.

This is DEBRIS-P's phase 2 report, copied at the merge as filed in the ledger's `filed\DEBRIS-P-report.md`, with its two desktop paths written `<root>` and `<ledger>`, the desktop application's two process names written as their pseudonyms in `studies\debris-p\logs\load.005.log` (other-app-7 and other-app-5), and two more desktop application names, which it gave as examples, written as the ledger map's other-app-3 and other-app-55 (merge-check-P's finding); nothing else is changed but this paragraph. It was written before verifier-P's check and before the rerun of 2026-12-11: Z binary256's capacity is the rerun's (`DEBRIS-P-rerun-report.md` and the build report), and the other user's last sample is 17:46:06, not 17:46:16 (verifier-P's note D).

---

Phase 2 is finished and every gate passes. One thing needs your attention first: from 16:22:46 to 17:46:16 another application on the desktop was using the RTX 5060 Ti, which was booked to us, and it slowed Z binary256's P4 capacity runs by about 6 %. Nothing is committed, nothing of mine is running, and the work came in at 16.6 CPU-minutes (MEASURED) and about 30 minutes of wall time, from 00:20 to 00:50.

## What I added in phase 2
- **`tests\p_harness.py`** has a new option, `--p2day-dir`, so the replay picks the fixed tier's full P2-day folder by name. The card never ran this version.
- **`tests\p_analyze.py`** is new: phase 2's O4 and O6 for Z, copied from `o_analyze.py` with a note saying so.
- **`tests\p_load.py`** is new. It reads w1's sampler files against each timed card run and has no pass condition.
- **Logs:** `phase2.001`, `replay.001` to `.005` and `load.005`, in `studies\debris-p\logs`.
- **Ledger:** the replay records went to `debris-p\replay\` (406 files, checked against the scratch originals).
- **Manifest:** `MANIFEST.sha256` now covers 113 files: the 84 from before unchanged, plus the box and card logs as they stand. All verify; its SHA-256 is e11627f9.

## Gates (MEASURED)
- **P1, phase 2** (8/0):
  - Z's day of 64 objects is within I3's tolerance of M1 at all three formats, with 0 values over.
  - The median share of the tolerance is 2.82e-4 at binary64 and 4.6e-6 at binary128 and binary256.
  - The C-O4 and C-O5 margins are met, and both controls fail as they must.
  - O6's 24 runs are all valid. On the box, Z binary64 ran at 1,531.9 object-seconds a second on 1 worker and 20,843.9 on 18.
- **P2-day:** Z against P1's O4 box records gave 0 differences at all three formats. S and F, from r3's 22/0 run, also gave 0.
- **P2-draw:** 58 valid runs and 1,154 lanes, with 0 differences. Three S runs have 18 lanes rather than 20 because N fits in one call. The two void Z binary128 runs weren't replayed; their repeats were.
- **Marks:** none in any run, so nothing needed replaying or redoing.
- **P2-nest:** 0 differences. **P2-tier:** the generic tier gave the same bits as the fixed tier, and its 64-lane calls were 3.87 times slower (243.70 ms against 62.90 ms).
- **Controls:** C-N1 to C-N6, C-P1 and C-K each failed, as they must.

## Measurements (all case H, fixed tier, R on the wall clock)

| Program, format | Chunk | 1.1 size: lanes, R | 1.0 run: lanes, R |
|---|---|---|---|
| Z binary64 | 1,008 | 14,336, 1.1369 | 14,336, 1.1332 |
| Z binary128 | 1,008 | 24,576, 1.1753 | 26,624, 1.0838 |
| Z binary256 | 584 | 10,240, 1.2908 | 12,288, 1.0848 |
| F binary64 | 2,016 | 59,392, 1.1199 | 65,536, 1.0174 |
| F binary256 | 1,296 | 51,200, 1.1557 | 57,344, 1.0209 |
| S binary64 | 8,064 | 262,144 (harness cap), 1.8801 | 262,144, 1.8863 |
| S binary256 | 3,520 | 262,144 (harness cap), 1.3573 | 262,144, 1.3660 |

**P5, Z's hour:**
- **binary64:** 14,336 objects at R 1.1327 over 3,707.89 s. Every 10-minute window was at 1.125 or more.
- **binary256:** 10,240 objects at R 1.3734. Every window was at 1.35 or more.
- That binary256 run lasted only 58.25 minutes. Its 320 steps were set from P4's R of 1.29, so it finished early.
- A window's R moves in steps of 0.025 (COMPUTED: one 15-s step in 600 s).

## The card's other user (finding)
- w1's `gpu.tsv` shows **other-app-7 on the 5060 Ti** from 16:22:46 to 17:46:16 (Copy engine mean 6.2 %, 3D 1.4 %). Alongside it, other-app-5 ran at 27 % 3D on another adapter, and the desktop's other load rose to 9.7 processors from about 5.5.
- **Effect:** within single runs, calls took 5.8 % longer once it started (Z binary256 at 16,384 lanes) and 5.5 % longer (Z binary128 at 16,384).
- **What it covered:** all three of Z binary256's N2 runs, and Z binary128's N1 up to 16,384, including both void runs. Those two read 12 % and 11 % idle card use after the run, over the `--util-max 10` limit; that the other user caused them is INFERRED.
- **What it missed:** Z binary64 and Z binary128's capacity runs were clear of it.

## Your notes
1. **binary128 against binary64:** at Z's 1.1 sizes, binary128 throughput is 1.77 times binary64's (COMPUTED). HOSTAPI.md says fp64 programs stay on the generic kernel (READ), and the generic tier measured 3.87 times slower, so that explains it (INFERRED).
2. **Clock:** each run's R_mono/R, read from its record, matches your figures: 1.0040 at the start of the evening, rising to 1.0573 for S. R and the window values use the wall clock throughout.
3. **P5 against P4 at binary256:** P4's N2 calls averaged 639.1–640.4 ms against P5's 604.4 ms, about 6 % longer (COMPUTED). P5's R over P4's is 1.064. The cause is the card's other user (INFERRED). At P5's rate, 12,288 lanes would run at about 1.14 (ESTIMATE), so 12,288 at 1.1 is not measured. A clean rerun of Z binary256's N2 would take about 30 minutes on the card (ESTIMATE), if Logan wants that figure.
4. **Caps:** the harness's `init_cap` capped S at 262,144 lanes (READ). If X stays flat past that, S's 1.1 sizes would be about 449,000 at binary64 and 326,000 at binary256 (ESTIMATE). F binary64 was not capped: the stop rule ended its sweep (131,072 projected R 0.509), and its 1.0 run landed at 65,536 because 67,584 projects 0.987 (COMPUTED).
5. **kmax correction:** it's in the report. My predicted binary64 values for all three programs were wrong, and so were F's and Z's binary128; S's binary128 and every binary256 value were right. No card run used the prediction.
6. **Z against P1's O4 box records:** done, with 0 differences at all three formats.

## The other loads you listed (MEASURED)
I compared calls inside each event with calls outside it in the same run:

| Load | Inside / outside | Effect |
|---|---|---|
| Overseer's collection | 1.003 | none |
| OpenPHY's first slip (P5 binary256) | 1.004 | Window 1's R of 1.35 is one quantisation step below the others |
| OpenPHY's second slip | 1.001 | none |
| cleanmgr | 1.000 and 0.999 | none |
| G2, G4, Undertone, short commands | not separable | none seen (INFERRED) |

The first calls of a run are slower (257.5 ms against 228.9), so a comparison that falls at a run's start mixes the start with the load.

## Privacy
- `load.001` to `.004` named the desktop's own applications (other-app-3, other-app-55 and the like). I moved them to the ledger's `debris-p\phase2\load-logs-named\` and removed them from the study by name.
- `load.005` has the same figures but calls those processes other-app-N. The card's other user is other-app-7. The map from pseudonym to name is in `debris-p\phase2\load-names.tsv`.
- I scanned the study and the report: no paths, host names, addresses, application names or unredacted bus.

## Not done
- **Replay selftest:** I didn't rerun it, because there were no marks to replay. It passed 20/0 in phase 1.
- **r3's full P2-day log** (22/0) is only in the ledger's `back.002`, and its bus isn't redacted. You may want to place a redacted copy in the study.

## Where the brief was wrong
- **O5 (c):** "it should be 0 at degree 20" can only hold against M1 at degree 20, not against a degree-180 field.
- **The plan names no s = 1 image.**
- **"To the stop rule":** N1's sweep also stops at the harness's cap.
- **P5's length** is set in steps from P4's R, so a faster run ends early.
- **The plan's letters for the gravity part are swapped:** it calls gravity (a), but in DEBRIS-O's letters, which the logs use, gravity is (b) and the central term is (a).

Files are in `<root>`:
- studies\DEBRIS-P-build.md
- studies\debris-p\MANIFEST.sha256
- studies\debris-p\logs\
- tests\p_load.py
- tests\p_analyze.py
- tests\p_harness.py

The ledger is `<ledger>\DEBRIS-P.md`.
