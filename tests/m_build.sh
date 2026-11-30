#!/bin/bash
# m_build.sh - cft-debris DEBRIS-M: build libcft from cft-fp256's archive at 9e8ff270 with the GPU backend on ROCm
# (HIP_PLATFORM=amd), and link tests/j_run.c against it, for the RX 7600 (gfx1102) in nvidia-box. Adapted from DEBRIS-J's
# tests/build_j.sh (its gpu mode, for HIP's NVIDIA layer; cft-debris's own, MIT), which stays as it was: the archive's
# checks, the compiler's, libcft's make with its hip-symcheck line, the hashes and the link are its steps, with the
# Makefile's amd settings (host/Makefile at 9e8ff270: HIP_ROOT, HIP_ARCH, and HIPLIBS -L$HIP_ROOT/lib
# -Wl,-rpath,$HIP_ROOT/lib -lamdhip64 -lstdc++).
# cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-M, 2026-11-24.
#
# usage: [HIP_ROOT=<dir>] [HIP_ARCH=<arch>] bash m_build.sh <work dir> <archive .tar> <tests dir>
#   HIP_ROOT defaults to /opt/rocm and HIP_ARCH to gfx1102 (cft-fp256's settings on nvidia-box, relayed 2026-11-24);
#   both are printed. The work dir is the build's own folder; the archive is extracted into <work>/cft-fp256-9e8ff270.
#
# CRITERIA (written before any build; asserted - the script stops at the first failure):
#   G0 HIP_PLATFORM is amd (set here); HIP_ROOT and HIP_ARCH printed; HIP_ROOT/bin/hipcc and HIP_ROOT/lib exist;
#   A1 the archive's SHA-256 is 7814576d5d4d23fa4c1797553a32cd19b4e1d4c8f2d67fb7faecc9cfecb1c4bb (9e8ff270's); no member is
#      absolute or climbs out with ..; the extracted tree equals the archive (tar --diff: contents, size, type, presence);
#   B1 cc -dumpmachine is x86_64-linux-gnu;
#   B2 make -C host HIP=1 HIP_PLATFORM=amd HIP_ROOT HIP_ARCH libcft.a builds, and its hip-symcheck line ("... none in
#      both") is printed (the Makefile holds libcft.a to it);
#   B3 the SHA-256 of j_run.c, cft.h and libcft.a are printed before the link;
#   B4 j_run links with the Makefile's amd HIPLIBS; its SHA-256 is printed; ldd names libamdhip64 from HIP_ROOT's lib.
set -euo pipefail
if [ "$#" -ne 3 ]; then echo "usage: [HIP_ROOT=..] [HIP_ARCH=..] bash m_build.sh <work dir> <archive .tar> <tests dir>"; exit 64; fi
WORK="$1"; TAR="$2"; TST="$3"
HIP_PLATFORM=amd
HIP_ROOT="${HIP_ROOT:-/opt/rocm}"
HIP_ARCH="${HIP_ARCH:-gfx1102}"
ARCHIVE_SHA=7814576d5d4d23fa4c1797553a32cd19b4e1d4c8f2d67fb7faecc9cfecb1c4bb
TREE="$WORK/cft-fp256-9e8ff270"

echo "G0: HIP_PLATFORM=$HIP_PLATFORM HIP_ROOT=$HIP_ROOT HIP_ARCH=$HIP_ARCH"
if [ ! -x "$HIP_ROOT/bin/hipcc" ] || [ ! -d "$HIP_ROOT/lib" ]; then
  echo "CRITERION G0 FAILED: no $HIP_ROOT/bin/hipcc or no $HIP_ROOT/lib"; exit 1
fi
echo "CRITERION G0 PASS"

got=$(sha256sum < "$TAR" | cut -c1-64)
echo "A1: archive SHA-256 $got"
if [ "$got" != "$ARCHIVE_SHA" ]; then echo "CRITERION A1 FAILED: the archive is not 9e8ff270's"; exit 1; fi
if tar -tf "$TAR" | grep -qE '^/|(^|/)\.\.(/|$)'; then echo "CRITERION A1 FAILED: a member is absolute or climbs out"; exit 1; fi
mkdir -p "$WORK"
if [ ! -d "$TREE" ]; then
  mkdir "$TREE"
  tar -xf "$TAR" -C "$TREE"
  echo "A1: extracted into the work dir's cft-fp256-9e8ff270"
else
  echo "A1: the work dir's cft-fp256-9e8ff270 exists: compared with the archive and reused"
fi
tar --diff -f "$TAR" -C "$TREE" > "$WORK/tar-diff.txt" 2>&1 || true
if grep -vE ': (Mode|Uid|Gid|Mod time) differs$' "$WORK/tar-diff.txt" > "$WORK/tar-diff-content.txt"; then
  echo "CRITERION A1 FAILED: the extracted tree differs from the archive:"; head -20 "$WORK/tar-diff-content.txt"; exit 1
fi
echo "A1: tar --diff: $(wc -l < "$WORK/tar-diff.txt") lines, every one a mode, owner or time"
echo "CRITERION A1 PASS ($(tar -tf "$TAR" | wc -l) members, the tree's contents equal to them)"

M=$(cc -dumpmachine)
echo "B1: cc -dumpmachine: $M"
cc --version | head -1
if [ "$M" != x86_64-linux-gnu ]; then echo "CRITERION B1 FAILED"; exit 1; fi
echo "CRITERION B1 PASS"

echo "B2: make -C <tree>/host HIP=1 HIP_PLATFORM=$HIP_PLATFORM HIP_ROOT=$HIP_ROOT HIP_ARCH=$HIP_ARCH libcft.a"
make -C "$TREE/host" HIP=1 HIP_PLATFORM="$HIP_PLATFORM" HIP_ROOT="$HIP_ROOT" HIP_ARCH="$HIP_ARCH" \
     libcft.a > "$WORK/make-libcft.txt" 2>&1 || { echo "CRITERION B2 FAILED: make:"; tail -30 "$WORK/make-libcft.txt"; exit 1; }
sed "s#$TREE#<tree>#g; s#$WORK#<work>#g" "$WORK/make-libcft.txt" | tail -12
if ! grep -q "^hip-symcheck: .* none in both" "$WORK/make-libcft.txt"; then
  echo "CRITERION B2 FAILED: no passing hip-symcheck line"; exit 1
fi
LIB="$TREE/host/libcft.a"
test -f "$LIB" || { echo "CRITERION B2 FAILED: no libcft.a"; exit 1; }
echo "CRITERION B2 PASS"

echo "B3: libcft.a $(sha256sum < "$LIB" | cut -c1-64)"
echo "B3: include/cft.h $(sha256sum < "$TREE/host/include/cft.h" | cut -c1-64)"
echo "B3: tests/j_run.c $(sha256sum < "$TST/j_run.c" | cut -c1-64)"
echo "CRITERION B3 PASS (the hashes above)"

O2="-std=c11 -O2 -ffp-contract=off -Wall -Wextra"
HIPLIBS="-L$HIP_ROOT/lib -Wl,-rpath,$HIP_ROOT/lib -lamdhip64 -lstdc++"
echo "B4: cc $O2 -I<tree>/host/include -o <work>/j_run tests/j_run.c <tree>/host/libcft.a $HIPLIBS -lm"
cc $O2 -I"$TREE/host/include" -o "$WORK/j_run" "$TST/j_run.c" "$LIB" $HIPLIBS -lm
AMDHIP=$(ldd "$WORK/j_run" | awk '/libamdhip64/ {print $3; exit}')
if [ -z "$AMDHIP" ] || [ "$(dirname "$(readlink -f "$AMDHIP")")" != "$(readlink -f "$HIP_ROOT/lib")" ]; then
  echo "CRITERION B4 FAILED: ldd does not name libamdhip64 from HIP_ROOT's lib:"; ldd "$WORK/j_run"; exit 1
fi
echo "B4: ldd: $(ldd "$WORK/j_run" | grep amdhip64 | sed 's/ (0x[0-9a-f]*)//'), in HIP_ROOT's lib"
echo "B4: j_run $(sha256sum < "$WORK/j_run" | cut -c1-64)"
echo "CRITERION B4 PASS"
echo "BUILD PASS (amd)"
