#!/bin/bash
# q_build.sh - cft-debris DEBRIS-Q: the desktop's programs for the v1.0 service's Windows side (the replays, the stage
# and the seed), all against one libcft software build of cft-fp256 9e8ff270, as DEBRIS-P's desktop replays were built:
#   1. tests/build_p.sh desktop (DEBRIS-P's, unchanged): libcft.a from the archive, n_run.exe and j_run.exe;
#   2. tests/build_o.sh build (DEBRIS-O's, unchanged): M1 (src/ as commit 1646c96) with tests/o_m1i.c as o_m1i.exe
#      (the frame values of a run's bank: tests/o_harness.py's m1_frames), and i_run.exe;
#   3. tests/m1f.c (DEBRIS-F's, unchanged) as m1f.exe against the same M1 objects, as tests/h_build.py builds it
#      (tests/h_seed.py fit's fitter and catch-up).
# cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-Q, 2026-12-14; its steps are the
# scripts named above, called unchanged, and h_build.py's m1f compile line (cft-debris's own, MIT).
#
# usage (Git Bash, desktop): bash q_build.sh <work dir> <archive .tar> <archive SHA-256> <commit> <repo dir>
#
# CRITERIA (written before any build; asserted - the script stops at the first failure):
#   Q-B1 build_p.sh desktop ends "BUILD PASS (desktop)";
#   Q-B2 the source list for build_o.sh is src/ as commit 1646c96 holds it (git show 1646c96:src/<file>), and
#        build_o.sh build ends "BUILD PASS";
#   Q-B3 m1f.c's SHA-256 is printed before its compile; it compiles and links at build_f.sh's O2 flags;
#   Q-B4 the SHA-256 of every binary made is printed.
set -euo pipefail
WORK="${1:?}"; TAR="${2:?}"; SHA="${3:?}"; COMMIT="${4:?}"; REPO="${5:?}"
export PATH="/c/msys64/mingw64/bin:/usr/bin:$PATH"
echo "q_build.sh $(sha256sum < "$0" | cut -c1-64); started $(date '+%Y-%m-%d %H:%M:%S %z')"
M=$(gcc -dumpmachine); echo "gcc -dumpmachine: $M"; [ "$M" = x86_64-w64-mingw32 ] || { echo "not mingw64"; exit 1; }
mkdir -p "$WORK"
bash "$REPO/tests/build_p.sh" desktop "$WORK" "$TAR" "$SHA" "$COMMIT" "$REPO/tests" > "$WORK/build_p.console.txt" 2>&1 || {
  echo "CRITERION Q-B1 FAILED"; tail -20 "$WORK/build_p.console.txt"; exit 1; }
sed "s#$WORK#<work>#g; s#$REPO#<repo>#g" "$WORK/build_p.console.txt" | grep -E "^(A1|B[0-9]|CRITERION|BUILD)" || true
grep -q "^BUILD PASS (desktop)" "$WORK/build_p.console.txt" || { echo "CRITERION Q-B1 FAILED"; exit 1; }
echo "CRITERION Q-B1 PASS"
EXP="$WORK/src-1646c96.sha256"
: > "$EXP"
for f in $(git -C "$REPO" show --name-only --format= 1646c96:src/ | grep -v '^$' | grep -v '^tree '); do
  h=$(git -C "$REPO" show "1646c96:src/$f" | sha256sum | cut -c1-64)
  printf '%s  %s\n' "$h" "$f" >> "$EXP"
done
echo "Q-B2 the source list: $(wc -l < "$EXP") files from git show 1646c96:src/, sha256 $(sha256sum < "$EXP" | cut -c1-64)"
TREE="$WORK/cft-fp256-$COMMIT"
mkdir -p "$WORK/m1"
bash "$REPO/tests/build_o.sh" build "$TREE/host" "$WORK/m1" "$REPO/src" "$REPO/tests" "$EXP" > "$WORK/build_o.console.txt" 2>&1 || {
  echo "CRITERION Q-B2 FAILED"; tail -20 "$WORK/build_o.console.txt"; exit 1; }
sed "s#$WORK#<work>#g; s#$REPO#<repo>#g" "$WORK/build_o.console.txt" | grep -E "^(CRITERION|BUILD|libcft|cft.h|linked)" || true
grep -q "^BUILD PASS" "$WORK/build_o.console.txt" || { echo "CRITERION Q-B2 FAILED"; exit 1; }
echo "CRITERION Q-B2 PASS"
O2="-std=c11 -O2 -ffp-contract=off -Wall -Wextra"
echo "Q-B3 tests/m1f.c $(sha256sum < "$REPO/tests/m1f.c" | cut -c1-64)"
gcc $O2 -I"$TREE/host/include" -I"$REPO/src" -c "$REPO/tests/m1f.c" -o "$WORK/m1/obj/m1f.o"
gcc -o "$WORK/m1/m1f.exe" "$WORK/m1/obj/m1f.o" "$WORK"/m1/obj/kind_*.o "$WORK/m1/obj/m1_common.o" "$WORK/m1/obj/gfc.o" \
    "$WORK/m1/obj/de421.o" "$WORK/m1/obj/m1_ftab.o" "$WORK/m1/obj/m1_nodes.o" "$TREE/host/libcft.a" -lm
echo "CRITERION Q-B3 PASS"
for b in "$WORK/n_run.exe" "$WORK/j_run.exe" "$WORK/m1/o_m1i.exe" "$WORK/m1/i_run.exe" "$WORK/m1/m1f.exe"; do
  echo "Q-B4 ${b#$WORK/} $(sha256sum < "$b" | cut -c1-64)"
done
echo "CRITERION Q-B4 PASS"
echo "BUILD PASS (q_build desktop) $(date '+%Y-%m-%d %H:%M:%S %z')"
