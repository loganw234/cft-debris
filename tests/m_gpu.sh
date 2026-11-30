#!/bin/bash
# m_gpu.sh - cft-debris DEBRIS-M: the lead's wrapper for the GPU tracks' steps on a Linux GPU host: WSL's cft-gpu (the
# RTX 5060 Ti) or nvidia-box (the RX 7600). It copies the staged folder in once, builds j_run, adds a base folder, runs
# the service and the gate scripts from the run root, and copies the records back with a checked SHA-256 list.
# cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-M, 2026-11-24, from DEBRIS-J's
# tests/j_gpu.sh (cft-debris's own, MIT).
#
# usage (every path and setting is the lead's parameter; nothing here names another session's path):
#   bash m_gpu.sh prep    <staged in/ folder> <root>              copy the stage into <root>/in (once) and check it
#   bash m_gpu.sh build-nvidia <root> <HIP_ROOT> <HIP_ARCH> <HIP_CUDA>   DEBRIS-J's build_j.sh gpu (the RTX 5060 Ti)
#   bash m_gpu.sh build-amd    <root> [HIP_ROOT] [HIP_ARCH]        tests/m_build.sh (the RX 7600; /opt/rocm, gfx1102)
#   bash m_gpu.sh addbase <base folder> <root> <tag>               copy m_stage.py base's folder to <root>/base/<tag>
#   bash m_gpu.sh py      <root> <script> [args...]               python3 -I -B <root>/in/tests/<script> args, from <root>
#   bash m_gpu.sh start   <root> <run>                            the service in the foreground (WMI's wsl.exe or setsid)
#   bash m_gpu.sh back    <root> <destination, new> <item>...     copy <root>/<item>s (run folders, control folders,
#                                                                 build logs) with COPIED.sha256, checked; work/ is never
#                                                                 copied (the INITs are rebuilt from the base and the records)
# In an option's value a '+' stands for a space, so that no quoting has to survive wsl.exe or ssh.
set -euo pipefail
MODE="${1:-}"
case "$MODE" in prep|build-nvidia|build-amd|addbase|py|start|back) ;; *) echo "usage: m_gpu.sh prep|build-nvidia|build-amd|addbase|py|start|back ..."; exit 64 ;; esac
shift
echo "m_gpu.sh $MODE: started $(date '+%Y-%m-%d %H:%M:%S %z')"
case "$MODE" in
prep)
  STAGE="$1"; ROOT="$2"
  for t in python3 flock make tar sha256sum; do
    p=$(command -v "$t") || { echo "m_gpu.sh: MISSING $t"; exit 1; }
    echo "tool $t: $p"
  done
  for t in nvidia-smi amd-smi; do echo "tool $t: $(command -v $t || echo absent)"; done
  python3 --version
  [ -f "$STAGE/EXPECTED.sha256" ] || { echo "m_gpu.sh: the staged folder has no EXPECTED.sha256"; exit 1; }
  if [ -d "$ROOT/in" ]; then
    echo "m_gpu.sh: <root>/in exists: not copied again"
  else
    mkdir -p "$ROOT"
    cp -r "$STAGE" "$ROOT/in"
    echo "m_gpu.sh: copied the staged folder into <root>/in ($(find "$ROOT/in" -type f | wc -l) files)"
  fi
  (cd "$ROOT/in" && sha256sum -c --quiet EXPECTED.sha256) && echo "m_gpu.sh prep: every file of EXPECTED.sha256 checked ($(wc -l < "$ROOT/in/EXPECTED.sha256") files)"
  if grep -l $'\r' "$ROOT"/in/tests/* >/dev/null 2>&1; then echo "m_gpu.sh: a staged script holds a CR byte"; exit 1; fi
  ;;
build-nvidia)
  ROOT="$1"
  [ ! -e "$ROOT/build/j_run" ] || { echo "m_gpu.sh: <root>/build/j_run exists: a build goes to a new root"; exit 1; }
  mkdir -p "$ROOT/build"
  HIP=1 HIP_PLATFORM=nvidia HIP_ROOT="$2" HIP_ARCH="$3" HIP_CUDA="$4" \
    bash "$ROOT/in/tests/build_j.sh" gpu "$ROOT/build" "$ROOT/in/cft-fp256-9e8ff270.tar" "$ROOT/in/tests" 2>&1 | tee "$ROOT/build/build.console.txt"
  [ "${PIPESTATUS[0]}" = 0 ] || exit 1
  echo "j_run sha256 $(sha256sum < "$ROOT/build/j_run" | cut -c1-64)"
  ;;
build-amd)
  ROOT="$1"
  [ ! -e "$ROOT/build/j_run" ] || { echo "m_gpu.sh: <root>/build/j_run exists: a build goes to a new root"; exit 1; }
  mkdir -p "$ROOT/build"
  HIP_ROOT="${2:-/opt/rocm}" HIP_ARCH="${3:-gfx1102}" \
    bash "$ROOT/in/tests/m_build.sh" "$ROOT/build" "$ROOT/in/cft-fp256-9e8ff270.tar" "$ROOT/in/tests" 2>&1 | tee "$ROOT/build/build.console.txt"
  [ "${PIPESTATUS[0]}" = 0 ] || exit 1
  echo "j_run sha256 $(sha256sum < "$ROOT/build/j_run" | cut -c1-64)"
  ;;
addbase)
  SRC="$1"; ROOT="$2"; TAG="$3"
  [ ! -e "$ROOT/base/$TAG" ] || { echo "m_gpu.sh: <root>/base/$TAG exists: refused"; exit 1; }
  mkdir -p "$ROOT/base"
  cp -r "$SRC" "$ROOT/base/$TAG"
  (cd "$ROOT/base/$TAG" && sha256sum -c --quiet EXPECTED.sha256) && echo "m_gpu.sh addbase: base/$TAG: $(wc -l < "$ROOT/base/$TAG/EXPECTED.sha256") files checked"
  ;;
py)
  ROOT="$1"; SCR="$2"; shift 2
  cd "$ROOT"
  rc=0
  python3 -I -B "in/tests/$SCR" "$@" || rc=$?
  echo "m_gpu.sh py $SCR: ended $(date '+%Y-%m-%d %H:%M:%S %z'), exit $rc"
  exit $rc
  ;;
start)
  ROOT="$1"; RUN="$2"
  cd "$ROOT"
  rc=0
  python3 -I -B in/tests/m_gsvc.py start . "$RUN" || rc=$?
  echo "m_gpu.sh start: the service ended $(date '+%Y-%m-%d %H:%M:%S %z'), exit $rc"
  exit $rc
  ;;
back)
  ROOT="$1"; DEST="$2"; shift 2
  [ ! -e "$DEST" ] || { echo "m_gpu.sh back: the destination exists: refused (a copy goes to a new folder)"; exit 1; }
  mkdir -p "$DEST"
  for it in "$@"; do
    [ -e "$ROOT/$it" ] || { echo "m_gpu.sh back: no $it in the root"; exit 1; }
    mkdir -p "$DEST/$(dirname "$it")"
    if [ -d "$ROOT/$it" ]; then
      (cd "$ROOT" && find "$it" -path '*/work' -prune -o -type f -print) | while read -r f; do
        mkdir -p "$DEST/$(dirname "$f")"; cp -p "$ROOT/$f" "$DEST/$f"; done
    else
      cp -p "$ROOT/$it" "$DEST/$it"
    fi
  done
  (cd "$DEST" && find . -type f ! -name COPIED.sha256 | sed 's#^\./##' | LC_ALL=C sort | while read -r f; do
     printf '%s  %s\n' "$(cd "$ROOT" && sha256sum < "$f" | cut -c1-64)" "$f"; done) > "$DEST/COPIED.sha256"
  (cd "$DEST" && sha256sum -c --quiet COPIED.sha256) && echo "m_gpu.sh back: $(wc -l < "$DEST/COPIED.sha256") files copied and verified against the root's"
  ;;
esac
echo "m_gpu.sh $MODE: ended $(date '+%Y-%m-%d %H:%M:%S %z')"
