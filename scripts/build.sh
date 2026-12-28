#!/usr/bin/env bash
# BILRESA / Sonos S1: reproducible ARMv6 Matter lighting app build.
set -euo pipefail

SDK_COMMIT="5f09245a407676355d40b956fbe2a728a9904782"
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
: "${MATTER_SDK:?Set MATTER_SDK to a separate Matter SDK checkout}"
: "${RPI_SYSROOT:?Set RPI_SYSROOT to the ARM hard-float sysroot}"
SDK_DIR="$(cd "$MATTER_SDK" && pwd -P)"
SYSROOT_DIR="$(cd "$RPI_SYSROOT" && pwd -P)"
BUILD_DIR="out/linux-armv6-sonos"
BINARY="$SDK_DIR/$BUILD_DIR/chip-lighting-app"
ARM_PATCH="$REPO_DIR/matter/patches/armv6.patch"
SONOS_PATCH="$REPO_DIR/matter/patches/bilresa-sonos.patch"

fail() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

printf '=== BILRESA Sonos S1 Matter Build ===\n'
for tool in git gn ninja clang++ file readelf; do
    command -v "$tool" >/dev/null 2>&1 || fail "Missing tool: $tool"
done
[[ -f "$ARM_PATCH" && -f "$SONOS_PATCH" ]] || fail 'Patch files missing in repository.'
[[ "$(git -C "$SDK_DIR" rev-parse --show-toplevel)" == "$SDK_DIR" ]] || fail 'MATTER_SDK must be the checkout root.'
[[ "$(git -C "$SDK_DIR" rev-parse HEAD)" == "$SDK_COMMIT" ]] || fail "Wrong SDK commit (expected $SDK_COMMIT)."
for header in \
  "$SYSROOT_DIR/usr/include/c++/14/limits" \
  "$SYSROOT_DIR/usr/include/arm-linux-gnueabihf/c++/14/bits/c++config.h"; do
    [[ -f "$header" ]] || fail "Missing sysroot header: $header"
done
[[ -f "$SDK_DIR/build_overrides/pigweed_environment.gni" ]] || fail 'Missing SDK Pigweed config. In the SDK checkout, run: source scripts/activate.sh (bootstrap if necessary).'
[[ -n "${_PW_ACTUAL_ENVIRONMENT_ROOT:-}" ]] || fail 'Pigweed environment not active. Source SDK scripts/activate.sh first.'
[[ -f "$_PW_ACTUAL_ENVIRONMENT_ROOT/build_overrides/pigweed_environment.gni" ]] || fail 'Missing generated Pigweed environment config.'
[[ "$(clang++ --version | head -n 1)" == *'clang version 21.'* ]] || fail 'Clang 21 required. Put /usr/lib/llvm-21/bin first in PATH.'

# Do not accept unexpected modifications or a partially applied patch set.
cd "$SDK_DIR"
if git apply --reverse --check "$ARM_PATCH" && git apply --reverse --check "$SONOS_PATCH"; then
    echo 'Both patches are already applied.'
    expected=(
      'build/config/compiler/BUILD.gn'
      'examples/lighting-app/linux/main.cpp'
      'src/app/clusters/color-control-server/codegen/color-control-server.cpp'
      'src/app/clusters/level-control/codegen/level-control.cpp'
    )
    mapfile -t changed < <(git diff --name-only)
    [[ ${#changed[@]} -eq ${#expected[@]} ]] || fail 'Unexpected number of modified SDK files.'
    for path in "${changed[@]}"; do
        allowed=false
        for candidate in "${expected[@]}"; do
            if [[ "$path" == "$candidate" ]]; then allowed=true; break; fi
        done
        [[ "$allowed" == true ]] || fail "Unexpected modification: $path"
    done
    [[ -z "$(git diff --cached --name-only)" ]] || fail 'Staged SDK changes detected.'
    [[ -z "$(git status --porcelain --untracked-files=no | grep -v '^ M ' || true)" ]] || fail 'Unexpected SDK status.'
elif [[ -z "$(git status --porcelain)" ]]; then
    echo 'Checking and applying both patches...'
    git apply --check "$ARM_PATCH" "$SONOS_PATCH" || fail 'Patch check failed.'
    git apply "$ARM_PATCH" "$SONOS_PATCH" || fail 'Patch application failed.'
else
    fail 'SDK is neither clean nor fully patched. Inspect git status; no files were reset.'
fi
git diff --check || fail 'Patch whitespace errors.'

mkdir -p "$BUILD_DIR"
cp "$REPO_DIR/matter/build/args.gn.example" "$BUILD_DIR/args.gn"
export RPI_SYSROOT="$SYSROOT_DIR"
echo 'Generating GN configuration...'
gn gen "$BUILD_DIR" --root=examples/lighting-app/linux
echo 'Building chip-lighting-app...'
ninja -C "$BUILD_DIR" -j "${BUILD_JOBS:-2}" chip-lighting-app
[[ -s "$BINARY" ]] || fail 'Binary missing or empty.'
file "$BINARY"
readelf -h "$BINARY" | grep -E 'Class:|Machine:|Flags:'
readelf -A "$BINARY" | grep -E 'Tag_CPU_arch:|Tag_FP_arch:|Tag_ABI_VFP_args:'
readelf -h "$BINARY" | grep -q 'Machine:.*ARM' || fail 'Not ARM.'
readelf -h "$BINARY" | grep -q 'hard-float ABI' || fail 'Not hard-float ABI.'
readelf -A "$BINARY" | grep -q 'Tag_CPU_arch: v6' || fail 'Not ARMv6.'
printf 'Build completed: %s\n' "$BINARY"
