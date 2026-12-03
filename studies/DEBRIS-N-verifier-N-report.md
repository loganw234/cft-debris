# DEBRIS-N: verifier-N's report

The agent's final message, which is its report, filed verbatim by cft-debris's lead at 2026-12-03 07:33:32 -0700 with `cft-debris-ledger\dispatch\file_report.py`. Model claude-sonnet-5-5; final message timestamped 2026-12-03T14:33:03.029Z (UTC). Harness usage: <subagent_tokens>257014</subagent_tokens><tool_uses>78</tool_uses><duration_ms>777516</duration_ms>. The text below is identical in the agent's own transcript and in the completion notice the lead received (after unescaping the notice's HTML entities); a one-character change was shown to break that comparison. Body SHA-256 `26a18819af6ce6ff057f33769815647bb5f159e1c4bf2507b28957725773636f`.

At the merge the lead wrote this report's full desktop paths as `<root>` (this repository), `<ledger>` (the ledger beside it) and `<scratch>` (the agents' scratch folders). The text as filed is in the ledger's `filed\DEBRIS-N-verifier-N-report.md`. Nothing else is changed.

---

**verifier-N report.** I found no wrong answer. Attacks 1 to 6 and 8 are confirmed and 7 is confirmed with two notes. All work was on the desktop, in my scratch. I used no card, WSL, nvidia-smi or other machine, and I changed nothing in cft-debris. CPU cost was about 5 to 6 CPU-minutes (estimated from run times, not metered by cycles), within the 25.

**Defects:** none inside the threat model.

**1. Driver: confirmed.**
- I read the whole diff of `n_run.c` against `j_run.c`. Beyond renames, it adds only `--chunk`, `--reopen-slow`, `--reopen-every`, the guard, the calls file and the warm-up made into a function. The chunk slicing offsets for A, scratch in and out, deposits, counts and lane flags are correct.
- I rebuilt both drivers with `build_n.sh desktop`. N0(a): on 64 lanes for 40 steps, n_run's `.seg.bin` and `.marks.bin` equal j_run's at both formats.
- N0(b) and (c) at 200 lanes for 40 steps at both formats. `--chunk 61` and `--reopen-every 2` (19 reopens) each give the unsplit run's records and marks byte for byte. This is my own chunk and size, and it is the full 40 steps that N0(b) and (c) as run on the desktop did not reach.

**2. Copies: confirmed.**
- I rebuilt copies 3, 29, 61, 88 and 97 for all 2,687 objects from the plan's definition, with a script of my own. All 13,435 records match `copies-f64.bin` byte for byte.
- My own INIT hashes at 8,192 and 40,960 lanes (binary64) equal `plan.json`'s.
- My binary256 widening equals `base-fp256`'s words, and I used it in attack 5.

**3. Device and windows: confirmed.**
- All 47 open captures and all 27 provenance files name the RTX 5060 Ti, with bus `<bus>`. 26 runs are DONE, and only C-N3 is ABORTED.
- All 19 N1-N3 runs share depth 512, s = 1, chunk 2048, `--abort-ms 1000`, `--reopen-slow 1.6` and the same images. Their runs-file hashes match the staged ones, and the guard references are 138.67 and 239.68.
- I recomputed the other load over each timed region from `samples.tsv`. It agrees with `load.002`: others at 4.4 to 7.0 processors in the medians and 11.6 at most, VM about 1.02.
- A note: the sampler's `card_vm` column is 0 in every row. The VM's GPU work shows as `vmwp:3D` in `card_all` and `card_top`. Other processes' GPU use is at most 1.06 %.
- Stop rules as run:
  - N1: fp64 stops at 262,144 (R 0.9445, wall 0.883). fp256 skips 262,144 (1.0002 × ½ = 0.50, under 0.8).
  - N2: I reproduced the ladder sizes and projections by hand: 223,232, 212,992, 202,752, then 245,760 at fp64; 118,784 then 131,072 at fp256.
  - N3: both formats run 7 pieces, as ceil(6R) gives.

**4. N-anchor and N-nest: confirmed.** My own code reads the seg files directly.
- Anchor: lanes 0 to 2,686 at step 40 equal DEBRIS-M's piece 0 (staged hashes match `plan.json`) in every n1 run, states and lane bytes, at both formats.
- Nest: fp64 has 55 pairs and 105 record comparisons, fp256 has 28 pairs and 58, all with 0 differences.

**5. N-draw: confirmed.**
- I replayed four lanes of my own choosing with `n_run`, from INIT rows I built myself: fp64 lanes 150,001 and 61,439, and fp256 lanes 100,003 and 34,816 (a chunk edge).
- Each matches the card's n3 run bit for bit at all 7 boundaries through step 280, states and lane byte.

**6. Controls: confirmed.**
- C-N1 reproduces as failed as specified, with `plant_up` as in the harness (toward +infinity). Lane 2,687's difference is gone from step 120 on, and lane 2,688's is already gone at step 40. Lane 2,689 survives all 6 boundaries, so C-N1b is right.
- A plant that adds 1 to the magnitude survives on all three lanes. The control therefore depends on the plant's direction, which is fine because the rule is fixed.
- C-N2 (swap of lanes 2,047 and 2,048) and C-N6 (one flipped byte) were detected by my own comparator on the n3 and n2 fp64 records. These are demonstrations of my own comparator, not a re-run of DEBRIS-N's compare mode.

**7. Measurement and clock: confirmed.**
- R_mono from the calls files equals DEBRIS-N's. My wall-clock R, by interpolation between smi rows or by a straight fit, agrees within their stated error for all 19 runs. N3's 10-minute windows on the wall clock match exactly (fp256 44, 45, 45, 44, 45, 44 steps; fp64 45, 45, 46, 46, 45, 45).
- The wall clock kept real time:
  - the lock edges (n1 08:16:44 to 09:47:15, n3 17:40:34 to 19:45:21) match the samplers' VM-busy edges to 10 s;
  - `clock.tsv` offsets run +1.0 s to +0.02 s in w1 and +0.39 s to +0.19 s in w2.
- The calls themselves agree on the wall clock. fp64 median call is 123.8 ms mono × 1.065 = 131.8 ms in n1 and 131.9 ms in n2, so the monotonic clock is the one that ran slow.
- Reopens: 1 in all runs (fp64 n3, a 265 ms call over 1.6 × the median, the median 129.8), and no unreopened over-threshold call.
- Two notes on "nothing flips":
  - **Ladder steered by the slow clock.** N2's projections used N1's monotonic R, 6 to 7 % high at fp64. Projecting from N1's wall R gives 208,896 as the first fp64 ladder size (COMPUTED). At the measured X of about 232,000 that is R ≈ 1.11 (INFERRED), and the next size up, 212,992, measured 1.0896. So the fp64 1.1 capacity (202,752) is probably about 3 % below the true one. The sizes run and the decisions as made do not change, and the report's gap statement covers it.
  - **fp256 gap overstated.** At X ≈ 132,000 the 1.1 limit is about 120,000 lanes. The next multiple of 2,048 above 118,784 is 120,832, so 118,784 is the largest multiple of 2,048 at R ≥ 1.1 (COMPUTED). The "10.3 % gap" overstates it.
  - N1 fp256 at 131,072 has R 1.0002 against an error of about 0.17 %. N2's repeat (1.0079) carries the 1.0 claim, not N1.
- **Chunk halving never showed.** At fp256 there are 7 or 8 calls over 250 ms per large run (up to 324 ms), and none is followed by a slow call. The plan's chunk-halving premise is not seen in the data, so the reopen guard was never exercised at fp256.

**8. Repository: confirmed, with two notes.**
- The lead's scan log reports no pattern hits that I could not explain, and my own grep found the same. The 34 "known catalogue number" files are all lane-number coincidences in drawn-lane lists.
- `sha256sum -c` gives 89 OK for `studies/debris-n`, 32 for `SHA256SUMS`, and 211 for `COPIED.sha256`. There is no `__pycache__`, and `debris-a` has 29 files. No PCI bus is present (provenance copies show `<redacted>`).
- Notes (the lead's scan already flags the first):
  - `studies/DEBRIS-N-plan.md` lines 286, 292 and 318 hold `C:\Users\logan\...` home paths. Committed rounds B and C carry the same, so it is precedent, but it is against the rule.
  - `tests/n_winsampler.ps1` has no cft-debris MIT header (grep finds no licence line). `tests/n_gpu.sh` has it at line 8, after the scan's 800-byte window.

**What the brief got wrong:**
- The brief counts the `n_run` hashes `17f28af8…` and `acd3000f…` as sources. They are binary hashes. The source is `36950f85…`, and the card staged exactly that and `n_harness` `da8456c4…`.

**What I did not do:**
- I did not re-run DEBRIS-N's own N0(b) at full 4,096 lanes. I used my own size, which reaches 40 steps.
- I did not re-run the harness's compare, replay or controls modes. I rebuilt their logic in my own code.
- I did not check DEBRIS-J's or DEBRIS-M's timings for the same clock drift.
- I did not verify the binary256 widening of every copy, only of the lanes I replayed and of sampled base rows.
- I did not use any card time.

My scripts and builds are in `<scratch>\verifier-N\`. My ledger entry is in `<ledger>\verifier-N.md`.
