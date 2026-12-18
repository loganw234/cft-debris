#!/bin/bash
# q_gpu.sh - cft-debris DEBRIS-Q: the lead's wrapper for the v1.0 service in WSL's cft-gpu (the RTX 5060 Ti). It checks
# the tools, copies the staged in/ into <root>/in once (a root's in/ is never refreshed: a new stage takes a new root)
# and checks every staged file's SHA-256 and that no staged script holds a CR byte, builds n_run at the pin
# (tests/build_p.sh gpu, unchanged), and runs tests/q_svc.py's commands there. Mode "back" copies a run folder's records
# to a new folder the lead names, with a checked SHA-256 list; it touches no GPU and takes no lock.
# A COPY in kind of tests/p_gpu.sh and m_gpu.sh (DEBRIS-P's and DEBRIS-M's; cft-debris's own, MIT), made by DEBRIS-Q on
# 2026-12-14; those stay as they were.
# cft-debris, MIT licence (see LICENSE at the repository root).
#
# usage (the lead, from Windows; every path, the lock and the toolchain are the lead's parameters):
#   MSYS_NO_PATHCONV=1 wsl.exe -d cft-gpu --exec bash <staged in/ on /mnt/c>/tests/q_gpu.sh prep <staged in/> <root>
#   MSYS_NO_PATHCONV=1 wsl.exe -d cft-gpu --exec env HIP=1 HIP_PLATFORM=nvidia HIP_ROOT=<dir> HIP_ARCH=<arch> \
#       HIP_CUDA=<dir> bash <root>/in/tests/q_gpu.sh build <root> <pin .tar> <pin SHA-256> <pin commit>
#   MSYS_NO_PATHCONV=1 wsl.exe -d cft-gpu --exec bash <root>/in/tests/q_gpu.sh svc <root> <init|start|stop|pause|resume|status|rate> <run> [q_svc options]
#   MSYS_NO_PATHCONV=1 wsl.exe -d cft-gpu --exec bash <root>/in/tests/q_gpu.sh back <root> <run> <destination on /mnt/c, new>
# In an option's value a '+' stands for a space (--expect-device NVIDIA+GeForce+RTX+5060+Ti), so that no quoting has to
# survive the trip through wsl.exe. The run folder is <root>/<run>; q_svc.py runs from <root>.
set -euo pipefail
if [ "$#" -lt 2 ]; then
  echo "usage: q_gpu.sh <prep|build|svc|back> ..."; exit 64
fi
MODE="$1"; shift
echo "q_gpu.sh $MODE: started $(date '+%Y-%m-%d %H:%M:%S %z'); this script $(sha256sum < "$0" | cut -c1-64)"
case "$MODE" in
prep)
  STAGE="$1"; ROOT="$2"
  for t in python3 make tar sha256sum; do
    p=$(command -v "$t") || { echo "q_gpu.sh: MISSING $t"; exit 1; }
    echo "tool $t: $p"
  done
  python3 --version
  if [ ! -d "$ROOT/in" ]; then
    [ -f "$STAGE/EXPECTED.sha256" ] || { echo "q_gpu.sh: the staged folder has no EXPECTED.sha256"; exit 1; }
    mkdir -p "$ROOT"
    cp -r "$STAGE" "$ROOT/in"
    echo "q_gpu.sh: copied the staged folder into <root>/in ($(find "$ROOT/in" -type f | wc -l) files)"
  else
    echo "q_gpu.sh: <root>/in exists: not copied again"
  fi
  (cd "$ROOT/in" && sha256sum -c --quiet EXPECTED.sha256) && echo "q_gpu.sh: every file of EXPECTED.sha256 checked ($(wc -l < "$ROOT/in/EXPECTED.sha256") files)"
  if grep -l $'\r' "$ROOT"/in/tests/* >/dev/null 2>&1; then echo "q_gpu.sh: a staged script holds a CR byte"; exit 1; fi
  echo "q_gpu.sh: EXPECTED.sha256 $(sha256sum < "$ROOT/in/EXPECTED.sha256" | cut -c1-64); plan.json $(sha256sum < "$ROOT/in/plan.json" | cut -c1-64)"
  echo "PREP PASS"
  ;;
build)
  ROOT="$1"; TAR="$2"; SHA="$3"; COMMIT="$4"
  [ -d "$ROOT/in" ] || { echo "q_gpu.sh build: no <root>/in (prep first)"; exit 1; }
  [ ! -e "$ROOT/build" ] || { echo "q_gpu.sh build: <root>/build exists: a build is made once a root"; exit 1; }
  mkdir -p "$ROOT/build"
  set +e
  bash "$ROOT/in/tests/build_p.sh" gpu "$ROOT/build" "$TAR" "$SHA" "$COMMIT" "$ROOT/in/tests" 2>&1 | tee "$ROOT/build/build.console.txt"
  rc=${PIPESTATUS[0]}
  set -e
  [ "$rc" -eq 0 ] && [ -x "$ROOT/build/n_run" ] || { echo "q_gpu.sh build: FAILED (exit $rc)"; exit 1; }
  echo "q_gpu.sh build: n_run $(sha256sum < "$ROOT/build/n_run" | cut -c1-64)"
  echo "BUILD PASS"
  ;;
svc)
  ROOT="$1"; CMD="$2"; RUN="$3"; shift 3
  [ -d "$ROOT/in" ] || { echo "q_gpu.sh svc: no <root>/in"; exit 1; }
  if [ "$CMD" = start ] || [ "$CMD" = init ]; then
    (cd "$ROOT/in" && sha256sum -c --quiet EXPECTED.sha256) || { echo "q_gpu.sh: the stage does not match its EXPECTED.sha256"; exit 1; }
    if grep -l $'\r' "$ROOT"/in/tests/* >/dev/null 2>&1; then echo "q_gpu.sh: a staged script holds a CR byte"; exit 1; fi
  fi
  rc=0
  python3 -I -B "$ROOT/in/tests/q_svc.py" "$CMD" "$ROOT" "$RUN" "$@" || rc=$?
  echo "q_gpu.sh svc $CMD: ended $(date '+%Y-%m-%d %H:%M:%S %z'), exit $rc"
  exit $rc
  ;;
back)
  ROOT="$1"; RUN="$2"; DEST="$3"
  R="$ROOT/$RUN"
  [ -f "$R/service.json" ] || { echo "q_gpu.sh back: no service.json in the run folder"; exit 1; }
  [ ! -e "$DEST" ] || { echo "q_gpu.sh back: the destination exists: refused (a copy goes to a new folder)"; exit 1; }
  mkdir -p "$DEST/$RUN"
  (cd "$R" && for f in service.json clock_map.json manifest.tsv status.json rewrites.tsv stops.tsv test-base-*.init.bin; do
     [ -e "$f" ] && cp "$f" "$DEST/$RUN/"; done; true)
  for d in logs out; do [ -d "$R/$d" ] && cp -r "$R/$d" "$DEST/$RUN/"; done
  [ -f "$ROOT/build/build.console.txt" ] && { mkdir -p "$DEST/build"; cp "$ROOT/build/build.console.txt" "$DEST/build/"; }
  (cd "$DEST" && find . -type f ! -name COPIED.sha256 | sed 's#^\./##' | LC_ALL=C sort | while read -r f; do
     src="$ROOT/$f"; printf '%s  %s\n' "$(sha256sum < "$src" | cut -c1-64)" "$f"; done) > "$DEST/COPIED.sha256"
  (cd "$DEST" && sha256sum -c --quiet COPIED.sha256) && echo "q_gpu.sh back: $(wc -l < "$DEST/COPIED.sha256") files copied and verified against the run folder's"
  echo "q_gpu.sh back: ended $(date '+%Y-%m-%d %H:%M:%S %z')"
  ;;
*)
  echo "q_gpu.sh: unknown mode $MODE"; exit 64 ;;
esac
