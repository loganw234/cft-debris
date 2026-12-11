#!/bin/bash
# p_gpu.sh - cft-debris DEBRIS-P: the lead's wrapper for one card step in WSL's cft-gpu (the RTX 5060 Ti). It checks the
# tools, copies the staged run folder into the run folder once (a run folder's in/ is never refreshed; a new staging
# takes a new run folder) and checks every staged file's SHA-256 and that no staged script holds a CR byte, then runs
# tests/p_harness.py's gpu-<mode> there, which checks every staged file again before anything runs and takes the lock
# around its card work. Mode "back" copies the run folder's logs/ and out/ (never work/: the INIT files are rebuilt from
# the staged bases and copies) to a new folder the lead names, with a checked SHA-256 list; it touches no GPU and takes
# no lock.
# A COPY of tests/n_gpu.sh (DEBRIS-N's, from DEBRIS-J's j_gpu.sh and DEBRIS-M's m_gpu.sh; cft-debris's own, MIT), made by
# DEBRIS-P on 2026-12-08. Its changes: the modes are P's (p0, p3, p2day, p4, p5, back), it runs p_harness.py, and
# "back" also copies build/build.console.txt as before; nothing else changes. n_gpu.sh stays as it was.
# cft-debris, MIT licence (see LICENSE at the repository root).
#
# usage (the lead, from Windows; every path, the lock and the toolchain are the lead's parameters):
#   MSYS_NO_PATHCONV=1 wsl.exe -d cft-gpu --exec bash <staged in/ on /mnt/c>/tests/p_gpu.sh <p0|p3|p2day|p4|p5> \
#       <staged in/ folder on /mnt/c> <run folder in cft-gpu> <lock file> [p_harness.py options]
#   MSYS_NO_PATHCONV=1 wsl.exe -d cft-gpu --exec bash <staged in/ on /mnt/c>/tests/p_gpu.sh back \
#       <staged in/ folder on /mnt/c> <run folder in cft-gpu> <destination folder on /mnt/c, new>
# In an option's value a '+' stands for a space (--expect-device NVIDIA+GeForce+RTX+5060+Ti), so that no quoting has to
# survive the trip through wsl.exe.
set -euo pipefail
if [ "$#" -lt 4 ]; then
  echo "usage: p_gpu.sh <p0|p3|p2day|p4|p5|back> <staged in/ folder> <run folder> <lock file | destination> [options]"; exit 64
fi
MODE="$1"; STAGE="$2"; ROOT="$3"; FOURTH="$4"; shift 4
case "$MODE" in p0|p3|p2day|p4|p5|back) ;; *) echo "p_gpu.sh: unknown mode $MODE"; exit 64 ;; esac
echo "p_gpu.sh $MODE: started $(date '+%Y-%m-%d %H:%M:%S %z'); this script $(sha256sum < "$0" | cut -c1-64)"
if [ "$MODE" = back ]; then
  DEST="$FOURTH"
  [ -d "$ROOT/logs" ] && [ -d "$ROOT/out" ] || { echo "p_gpu.sh back: no logs/ and out/ in the run folder"; exit 1; }
  [ ! -e "$DEST" ] || { echo "p_gpu.sh back: the destination exists: refused (a copy goes to a new folder)"; exit 1; }
  mkdir -p "$DEST"
  cp -r "$ROOT/logs" "$ROOT/out" "$DEST/"
  [ -f "$ROOT/build/build.console.txt" ] && { mkdir -p "$DEST/build"; cp "$ROOT/build/build.console.txt" "$DEST/build/"; }
  (cd "$DEST" && find . -type f ! -name COPIED.sha256 | sed 's#^\./##' | LC_ALL=C sort | while read -r f; do
     printf '%s  %s\n' "$(cd "$ROOT" && sha256sum < "$f" | cut -c1-64)" "$f"; done) > "$DEST/COPIED.sha256"
  (cd "$DEST" && sha256sum -c --quiet COPIED.sha256) && echo "p_gpu.sh back: $(wc -l < "$DEST/COPIED.sha256") files copied and verified against the run folder's"
  echo "p_gpu.sh back: ended $(date '+%Y-%m-%d %H:%M:%S %z')"
  exit 0
fi
LOCK="$FOURTH"
for t in python3 flock nvidia-smi make tar sha256sum; do
  p=$(command -v "$t") || { echo "p_gpu.sh: MISSING $t"; exit 1; }
  echo "tool $t: $p"
done
python3 --version
[ -f "$LOCK" ] || { echo "p_gpu.sh: no lock file at the path given: refused (this script never creates it)"; exit 1; }
if [ ! -d "$ROOT/in" ]; then
  [ -f "$STAGE/EXPECTED.sha256" ] || { echo "p_gpu.sh: the staged folder has no EXPECTED.sha256"; exit 1; }
  mkdir -p "$ROOT"
  cp -r "$STAGE" "$ROOT/in"
  echo "p_gpu.sh: copied the staged folder into <run>/in ($(find "$ROOT/in" -type f | wc -l) files)"
else
  echo "p_gpu.sh: <run>/in exists: not copied again"
fi
(cd "$ROOT/in" && sha256sum -c --quiet EXPECTED.sha256) && echo "p_gpu.sh: every file of EXPECTED.sha256 checked ($(wc -l < "$ROOT/in/EXPECTED.sha256") files)"
if grep -l $'\r' "$ROOT"/in/tests/* >/dev/null 2>&1; then echo "p_gpu.sh: a staged script holds a CR byte"; exit 1; fi
rc=0
python3 -I -B "$ROOT/in/tests/p_harness.py" "gpu-$MODE" --root "$ROOT" --lock "$LOCK" "$@" || rc=$?
echo "p_gpu.sh $MODE: ended $(date '+%Y-%m-%d %H:%M:%S %z'), exit $rc"
exit $rc
