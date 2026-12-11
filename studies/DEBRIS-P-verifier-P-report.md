# verifier-P's report

The agent's final message, which is its report, filed verbatim by cft-debris's lead at 2026-12-11 01:11:19 -0700 with `cft-debris-ledger\dispatch\file_report.py`. Model claude-sonnet-5-5; final message timestamped 2026-12-11T08:11:08.758Z (UTC). Harness usage: <subagent_tokens>293120</subagent_tokens><tool_uses>108</tool_uses><duration_ms>1031318</duration_ms>. The text below is identical in the agent's own transcript and in the completion notice the lead received (as sent); a one-character change was shown to break that comparison. Body SHA-256 `5e710f8ee36af5ba2347b3007323b9cae2ae7ece27d4930b59cf46b1cb78da0a`.

This is verifier-P's report on DEBRIS-P's build, copied at the merge as filed in the ledger's `filed\verifier-P-report.md` (it names no desktop path), with this paragraph added. Its notes A, B and D were folded into the build report by DEBRIS-P at the lead's request on 2026-12-11; note C was ruled by the lead (the tooling names stay). It did not check the rerun of 2026-12-11, which came after it.

---

**verifier-P report.** I found no defect in DEBRIS-P's build, gates or records. Attacks 1 to 7 are confirmed, with four notes (A to D below) that narrow wording and do not reopen the loop.

I used no card, box, WSL or helper agents. I did not run the cycle counter. My CPU use is an estimate of about 6 CPU-minutes. All my work is in `cft-debris-scratch\verifier-P\`, and I wrote an entry in `verifier-P.md`. For O2, the replay and the controls I ran DEBRIS-P's own `p_o.py` and `p_harness.py`. I used a copy in my scratch, with one change in `o_harness.py` to select my own lanes.

**Verdicts**

1. **Z's compile: confirmed.**
   - The three image SHA-256s (af96733f, 4a9f15c6, ac640410) and manifest SHA-256s (b838dd33, 11c7f7c1, b94bbe0c) equal `compiles.tsv`.
   - The source SHA-256 b2d061b2 equals DEBRIS-O's `program-d20-LF.cftl`.
   - Depth is 4096, and scratch is 2,313 slots (7 state, 1,752 lane params, 554 spills).
   - Bank slots (248/265/293) and instructions (58,289/58,509/58,814) match the tsv.
   - 46 of the 47 rows compiled (the 47th is the header line), and none was refused.
2. **P0's image check: confirmed.**
   - I re-hashed two staged images from different formats: S binary128 (324f6d7f) and F binary64 (c5a35f45).
   - Both equal the tsv's rows at 9e8ff270 and at d364fa38.
3. **P1's O2: confirmed.**
   - Z binary256 on test-seed lanes 5, 23, 41 and 62, 160 steps (4 segments × 4 lanes): (a), (b) and (c) pass, and the C3 control bites.
   - The bank file was not kept, so I rebuilt it from the staged runs file with the parameter slots zeroed. Its SHA-256 equals the compile's bank, 8fdbd6a8.
4. **P2: confirmed.**
   - The harness replays of P4 F binary256 at 57,344 lanes and P5 Z binary64 at 14,336 lanes (20 drawn lanes each) gave 0 differences.
   - My own 4 lanes in each, run with the software executor and no chunk, also gave 0 differences at every kept boundary. The F lanes were 7000, 23456, 40001 and 57000. The Z lanes were 3000, 9000, 12000 and 14000.
   - "No marks" is read from the records, not assumed. Across all 60 rows (223 records, 5.43 million lane bytes) no lane byte has bits 5 to 7 set. Every `marks.bin` is 0 bytes, and every stdout reports `REPORT marks 0`.
5. **The controls bite: confirmed.**
   - C-N1 (lane 2687), C-N2 (lanes 583 and 584) and C-N6 re-ran 7 checks with 0 failed.
   - I recomputed C-P1 from the records. Z at all three formats against F's and S's software records gives 384 differences each, first at step 40.
6. **P3 and P4: confirmed.**
   - I recomputed R, R_mono and X from the calls files for all 60 runs, and they match the harness's rows.
   - Every run is case H with chunk equal to kmax, kmax lanes a call, 0 reopens and the RTX 5060 Ti line. The depths are 4096, 2048 and 512.
   - Every capacity follows the 2,048-multiple projection rule and the stop rule. I redid the projections for Z at all three formats and F binary256 by hand.
   - P3's kmax-call projections agree with P4's X within 6 %.
   - The four hard questions:
     - **The card's other user (other-app-7).**
       - It was on the card from 23:22:46 to 00:46:06 UTC (16:22:46 to 17:46:06 local), 501 samples. It overlaps Z binary256's N2 runs and N1 16,384 (the last 29 %), and Z binary128's N1 up to 16,384 (the last 16,384 run only partly), including the two void runs. It does not touch Z binary64 or Z binary128's N2.
       - So Z binary256's 10,240 (R 1.2908) and 12,288 (R 1.0848) are size runs but not clean capacities. Clean, the same 10,240 ran at R 1.3734 (P5), and 12,288 projects to about 1.14 (X flat). The 1.1 size is therefore a lower bound, and the 12,288 ladder step failed (1.0851) only because of the other user (INFERRED).
       - **The 6 % cause follows from the records, but is not isolated.** Within one run, calls step +6.2 % (599.7 to 636.6 ms) at the onset in Z binary256 N1 16,384. In Z binary128 N1 16,384 they step −5.0 % (519.2 to 493.0 ms) when the user leaves. The SM clock was 2865 MHz in both P4 and P5, with temperature about 3 °C higher under load.
       - The same application also raised the desktop's other CPU load from about 5.5 to 9.7 processors. Card contention and host contention cannot be separated.
     - **S at 262,144 lanes.** These are the largest sizes run, not capacities. R is 1.88 and 1.37, so the real 1.1 and 1.0 sizes are above them, and Q-P4 is unanswered for S. DEBRIS-P's table says "(cap)" and its estimates are correct (about 449,000 and 494,000 lanes at binary64, 326,000 and 358,000 at binary256).
     - **F binary64's 1.0 run at 65,536.** N1 at 65,536 gave R 1.0178. The sweep stopped because 131,072 projects to 0.509, below 0.8. Using X = 66,678, 67,584 lanes projects to 0.987, so 65,536 is the largest 2,048-multiple that projects to R 1.0 or more.
     - **P5 binary256's 58.25 minutes.** It meets N3's rule: 8 ten-minute pieces fill 3,600 s at P4's R of 1.2908 (4,800/1.2908 = 3,719 s). It ran short because R was 1.3734. It is 97 % of an hour, not an hour. I recomputed the window R values, and they match the report.
     - **The clock.** The calls-file R_mono (1.3003 for Z binary256 N2) matches the harness. R_mono over R is 1.0073 for that run and 1.0385 for P5 binary256. The card VM's wall clock drifted about 5 ppm against the host over the night (`clock.tsv`), so the wall clock is the right one.
7. **The repository: confirmed.**
   - I scanned all 125 untracked files and found no home path, bus, address, email, catalogue number, state, copy, or user-application name. `AppData` appears only in the plan's line 271, as in the committed N and O plans.
   - `MANIFEST.sha256` shows 113 OK. The 32 SHA256SUMS, debris-a (29 files) and every earlier manifest also pass, and there is no `__pycache__`.

**Notes (none reopens the loop)**

- **A. Narrowing for the merge.**
  - Z binary256's capacity rows should say "measured beside another user; a lower bound".
  - Z binary64's "1.0 run" at 14,336 is not near 1.0. The true edge lies between 14,336 and 16,384: N1 at 16,384 gave R 0.9957 on the wall clock and 1.0002 on the monotonic clock. The same applies to Z binary256 (12,288 to 16,384) and Z binary128 (26,624 to 32,768).
  - "An hour" for P5 binary256 is 58.25 minutes.
- **B. The `--util-max 10` gate** passed runs while another user held the card at 9 to 10 % idle use. It only voided the two Z binary128 runs that read 11 and 12 %.
- **C. `tests\p_load.py` and its kept copies** carry an allowlist of Windows, WSL, Docker, `claude` and `node` process names. `load.005.log` also names `claude` and `com.docker.backend`. These are tooling names, not personal applications, but they are names from the desktop's process list. The lead decides.
- **D. The brief:** the other user's last sample is 17:46:06 local, not 17:46:16 (17:46:16 is the next sample time). The brief's 5.5 to 5.8 % is DEBRIS-P's figure. I measured 6.2 % and −5.0 % by my own cut.

**Not done:** I did not re-run O4 or O6 against M1 and did not read `box_o6`. I did not replay Z binary256's P4 runs or any S run. I did not re-run the marks replay (there are none). The O2 re-run is Z binary256 only. I did not ask the lead for card or box time.
