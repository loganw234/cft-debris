# DEBRIS-P's rerun fold-in report

The agent's final message, which is its report, filed verbatim by cft-debris's lead at 2026-12-11 07:54 -0700 with `cft-debris-ledger\dispatch\file_report.py`. Model claude-opus-5-5; final message timestamped 2026-12-11T14:54:04.949Z (UTC). Harness usage: <subagent_tokens>142187</subagent_tokens><tool_uses>73</tool_uses><duration_ms>555651</duration_ms>. The text below is identical in the agent's own transcript and in the completion notice the lead received (as sent); a one-character change was shown to break that comparison. Body SHA-256 `e35f924b5edd44ee7f660332e32786a28fb77bf04a70c3e7f803fab76244e78c`.

This is DEBRIS-P's report of folding in the rerun of Z binary256's capacity (2026-12-11, 06:40 to 07:42, on Logan's word) and verifier-P's notes, copied at the merge as filed in the ledger's `filed\DEBRIS-P-rerun-report.md`, with its one full desktop path written `<root>` and this paragraph added. No verifier checked these additions; merge-check-P checked them against their records at the merge.

---

I've folded the rerun into the records: the replay passes, the load reading is written, and the build report, manifest and ledger are updated. It was done by 07:54, ahead of 10:00. Nothing was committed, and the plan's line 271 is untouched.

**Files written or changed (SHA-256)**
- `<root>\studies\DEBRIS-P-build.md`: 687e5f70b8e45e5791e5b4508b957f796ffbcd49036fac552e8f786390fd95f9
- `...\studies\debris-p\logs\replay.006.log`: 0b0cb28f84c06552de7db125ed90946cf53716235e8b55268a95f199d960be74
- `...\studies\debris-p\logs\load.006.log`: 98e622a84275a21aa3c396de32e5c2b5b5167f518506bf30992853f468404bab
- `...\tests\p_load.py`, with its kept copy `studies\debris-p\scripts\p_load.d7ad29dfca41.py`: d7ad29dfca4167cdafcc9befae1c685f62291a5ac4613a2c39942bd4c5775a53
- `...\studies\debris-p\MANIFEST.sha256`: d9a9f754711a0efa69f8c331953eb18765726539570f1c27b3dad6783263b0a3
- In the ledger:
  - the replay's per-run output in `debris-p\replay\replay-20261211-074536\` (42 files), with `debris-p\replay.006.SHA256SUMS`;
  - `debris-p\phase2\load-names.tsv`, now 123 names (cc5bfa67…); the old 122-name map is kept as `load-names.005.tsv`;
  - `debris-p\MANIFEST.before-rerun.sha256`;
  - an entry in `DEBRIS-P.md` (07:53:41).

**Replay (`replay.006`, 7/0)**
- B0 passes on all 175 staged files.
- All six runs PASS DRAW with 20 lanes each and 0 differences: N1 at 2,048, 4,096, 8,192 and 16,384, N2 at 12,288, and the 1.0 run at 12,288.
- There were 0 marks to replay. CPU-only, on the desktop.

**Load reading (`load.006`, MEASURED unless labelled)**
- **The card:** no process but the VM reached 1 %. System's copy engine peaked at 0.497 % and a python process at 0.007 % (3D). Thursday's application does not appear.
- **The desktop:** the other processes' median was 2.29 to 3.82 processors per run, with a largest sample of 6.23.
- **Relayed touches:** all fall before 06:40:06 except the two greps. I took those as 06:59 to 07:01 (ESTIMATE); calls inside against outside were 566.6 / 566.4 ms, so no effect.
- **Against Thursday (COMPUTED):** R is 0.4–0.7 % higher at 2,048 to 8,192 lanes, 3.2 % at 16,384, 7.1 % at N2 12,288 and 7.5 % in the 1.0 run.
- **Name map:** one new process name appeared and is mapped as other-app-123. Named logs stay in the ledger only.

**Z binary256's capacity in the build report, word for word**
"Z binary256's capacity is the rerun's of 12-11 (MEASURED, `gpu_p4_Z.002`): the 1.1 size is 12,288 lanes at R 1.1624 (X 14,284), and the 1.0 run is 12,288 lanes at R 1.1666 (X 14,336). The edge lies between 12,288 and 16,384 lanes (N1 16,384: R 0.8711), at about 14,300 lanes for 1.0 and about 13,000 for 1.1 (ESTIMATE, from X). Thursday's runs at that format (`p4-Z.001`) were measured beside another user (16:22:46-17:46:06) and are a lower bound: at 12,288 lanes the rerun's R is 7.1-7.5 % above theirs (COMPUTED from the two records)."

**Other changes to the build report**
- Thursday's Z binary256 rows are kept and marked as you asked, with a table comparing them to the rerun.
- **Note A:** there is a new table of where each format's edge lies, and S's rows are now called the largest sizes run, not capacities. P5's binary256 is given as 58.25 minutes wherever it is claimed.
- **Note B:** "`--util-max 10` passed every run whose idle readings were 8 to 10 % while the other user held the card, with its memory at 52 MiB against 12 (within `--mem-max-mib 64`), and voided only the two that read 11 and 12 %" (READ).
- **Note D:** the other user's interval now ends at 17:46:06.
- **Tags:** every claim keeps its tag.
- **Also:** P3's Z binary256 ratio is now 0.992, and P2-draw totals 64 runs and 1,274 lanes. The intro now says verifier-P checked phase 2 but not the rerun's additions.
- No other file of mine states the capacity. My earlier ledger entries are marked as superseded.

**MANIFEST:** 117 files: the 113 earlier ones unchanged, plus `gpu_p4_Z.002.log`, `replay.006.log`, `load.006.log` and the kept `p_load` script. `sha256sum -c` passes on all 117.

**CPU:** 2.4 CPU-minutes by cycles (the replay 142.0 CPU-seconds, three `p_load` runs 0.8 each), plus under 0.5 for scans and hashes (ESTIMATE). The budget was 20.

**Before the merge**
1. **A phase-2 error:** the 1.0 run's size comes from the harness's projection between N1 sizes, not from X. I fixed two sentences: 14,336 lanes project R 0.9949 for Z binary256, and 67,584 project 0.988 for F binary64.
2. **P5's hour still stands at 10,240 lanes:** that is Thursday's 1.1 size, and there is no hour at 12,288. The report says so.
3. **Two process slips, both fixed:**
   - My first `load` run was numbered 001 in the study, because the named logs had left that folder. I removed it by name and wrote 006 from a scratch folder holding copies of 001 to 005.
   - A carriage return slipped into one line of the build report; it is fixed and the file now has none.
4. **Privacy scan:** no hits in any file written, except your name in the build report's approval line, which is in the report from before.
5. **The ledger** has one more file name and the copy count (42) than this report.
