#!/usr/bin/env bash
# Game-free by default. Local translation has its own output, ID and signing key.
set -euo pipefail
umask 077
src=$(cd "$(dirname "$0")" && pwd)
cd "$src/.."
source "$src/game.env"
abi=arm64-v8a
flavor=preview
renderer=
shared=
translations=
args=()
while (($#)); do
    case "$1" in
        --emulator) abi=x86_64; shift ;;
        --shared) shared=$(realpath -e "${2:?missing shared Android source directory}"); shift 2 ;;
        --renderer) renderer=$(realpath -e "${2:?missing shared Android source directory}"); shared=$renderer; shift 2 ;;
        --translations) translations=$(realpath -e "${2:?missing private input directory}"); shift 2 ;;
        --iso)
            if [[ ${GITHUB_ACTIONS:-} == true ]]; then echo "Local preparation only." >&2; exit 2; fi
            args=(--iso "$(realpath -e "${2:?missing ISO}")" --boot "$boot" --sha "$elf_sha")
            flavor=personal
            shift 2 ;;
        *) echo "Usage: bash android/build.sh [--emulator] [--shared DIR | --renderer DIR] [--iso FILE | --translations DIR]" >&2; exit 2 ;;
    esac
done
if [[ -n $translations ]]; then
    if [[ -z $renderer || $abi != arm64-v8a || $flavor != preview ]]; then
        echo "Private translations require --renderer and ARM64, without --iso." >&2; exit 2
    fi
    if [[ ${GITHUB_ACTIONS:-} == true ]]; then
        [[ ${RUNNER_ENVIRONMENT:-} == self-hosted && ${GITHUB_EVENT_NAME:-} == workflow_dispatch &&
           ${GITHUB_REF:-} == refs/heads/main && ${GITHUB_ACTOR:-} == "${GITHUB_REPOSITORY_OWNER:?}" ]] || exit 2
    fi
    flavor=personal
fi
# The touch controls live with the other shared Android sources in wrc-rally-evolved/android.
if [[ -z $shared ]]; then shared=$(realpath -e "${ANDROID_SHARED:-../wrc-rally-evolved/android}"); fi
test -s "$shared/touch/android.hpp"
test -s "$shared/disc/open.hpp"
sdk=${ANDROID_HOME:?Set ANDROID_HOME}
ndk=${ANDROID_NDK_HOME:-$sdk/ndk/27.2.12479018}
grep -q '^Pkg.Revision = 27.2.12479018' "$ndk/source.properties"
jar=${ANDROID_JAR:-$sdk/platforms/android-35/android.jar}
test -s "$jar"
export PATH="${ANDROID_BUILD_TOOLS:-$sdk/build-tools/35.0.0}:$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin:$PATH"
host_cxx=${CXX_HOST:-/usr/bin/clang++-18}
jobs=${JOBS:-4}
cache=${ANDROID_CACHE:-$PWD/local/android-build/cache}
out=$PWD/local/android-build/$flavor/$abi
if [[ -n $translations && ${GITHUB_ACTIONS:-} == true ]]; then
    out=$HOME/toca-android/builds/$package/$GITHUB_SHA/$abi
fi
mkdir -p "$out" "$cache"
work=$(mktemp -d "$out/work.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
export TMPDIR=$work
engine=$work/engine
python3 -B "$src/prepare.py" "$work" "$cache" "$archive" "${args[@]}"
if [[ $abi == arm64-v8a ]]; then
    target=aarch64
    digest=721741f1b05a20c1738166bedf7a5efb2ba4b382da689526d3fc33de22bdd573
else
    target=x86_64
    digest=ef16fc0644bf0e308a39ac4516742da8e22d8c201d3a542cc5baf533d272c491
fi
wgpu="$cache/wgpu-$target.zip"
if [[ ! -s $wgpu ]]; then
    curl -fsSL --retry 3 "https://github.com/gfx-rs/wgpu-native/releases/download/v29.0.1.1/wgpu-android-$target-release.zip" -o "$wgpu"
fi
echo "$digest  $wgpu" | sha256sum -c -
unzip -q "$wgpu" -d "$work/wgpu"
extra=()
libs=()
defines=()
if [[ ${#args[@]} -gt 0 || ${CHECK_PAD:-0} == 1 ]]; then
    cmake -G Ninja -S "$engine" -B "$work/host" -DCMAKE_CXX_COMPILER="$host_cxx" -DCMAKE_BUILD_TYPE=Release
fi
if [[ ${CHECK_PAD:-0} == 1 ]]; then
    ninja -C "$work/host" -j "$jobs" ps2runtime
    "$host_cxx" -std=c++20 -O2 -I"$engine/runtime/include" -I"$engine/runtime/src" \
        "$src/pad_test.cpp" "$work/host/libps2runtime.a" -lpthread -ldl -o "$work/check-pad"
    "$work/check-pad"
fi
if [[ ${#args[@]} -gt 0 ]]; then
    ninja -C "$work/host" -j "$jobs" eerecomp
    entries=()
    if [[ $archive == RDH ]]; then entries=(--entries "$engine"/games/*/entries.txt); fi
    "$work/host/eerecomp" "$work/boot.elf" "${entries[@]}" --out "$work/generated"
    test -s "$work/generated/table.cpp"
    extra=(-DPS2_GENERATED="$work/generated")
    libs=("$work/native/libps2game.a")
    defines=(-DPERSONAL)
fi
if [[ -n $renderer ]]; then
    python3 -B "$src/ordered.py" "$work" "$renderer" "$archive" "$translations"
    defines+=(-DORDERED_RENDERER -I"$renderer/interactive")
    if [[ -n $translations ]]; then
        defines+=(-DPERSONAL -DOFFLINE_VU)
        ordered=$work/ordered
        libs=("$ordered/libps2game.a")
        if [[ $archive == RD2 ]]; then
            libs+=("$ordered/leaf.o" "$ordered/arm64-v8a-toca2-vu.a")
        else
            libs+=("$ordered/arm64-v8a-toca3-vu-joint.a")
        fi
    fi
fi
cmake -G Ninja -S "$engine" -B "$work/native" \
    -DCMAKE_TOOLCHAIN_FILE="$ndk/build/cmake/android.toolchain.cmake" \
    -DANDROID_ABI="$abi" -DANDROID_PLATFORM=android-28 -DANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON \
    -DPS2_WGPU_DIR="$work/wgpu" -DCMAKE_BUILD_TYPE=Release -DCMAKE_POSITION_INDEPENDENT_CODE=ON \
    -DCMAKE_CXX_FLAGS_RELEASE="-O3 -DNDEBUG -ffp-contract=off" "${extra[@]}"
targets=(ps2runtime)
if [[ ${#args[@]} -gt 0 ]]; then targets+=(ps2game); fi
ninja -C "$work/native" -j "$jobs" "${targets[@]}"
chdr=$work/libchdr
source "$shared/disc/build.sh"
"$target-linux-android28-clang++" -std=c++20 -O2 -fPIC -shared -static-libstdc++ \
    -Wl,-z,max-page-size=16384,-z,defs,-s,-soname,libdriver.so \
    "${defines[@]}" -I"$engine/runtime/include" -I"$engine/runtime/src" -DPS2_GPU \
    "-DBOOT_FILE=\"$boot\"" "-DARCHIVE_NAME=\"$archive\"" "-DPAL_DISC=$pal" \
    -I"$shared" -I"$shared/touch" -I"$shared/touch/gt3" -I"$chdr/include" \
    "$src/driver.cpp" "$work/chdr.o" "$shared"/touch/gt3/input/*.cpp "$shared"/touch/gt3/base/*.cpp "${libs[@]}" "$work/native/libps2runtime.a" \
    "$work/wgpu/lib/libwgpu_native.a" -laaudio -landroid -llog -ldl -o "$work/libdriver.so"
source "$src/package.sh"
