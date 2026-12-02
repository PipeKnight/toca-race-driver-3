#!/usr/bin/env bash
set -euo pipefail

if (($# != 2 && $# != 4)); then
    printf '%s\n' 'Usage: bash scripts/Package-LinuxPreview.sh APPDIR OUTPUT_DIR [APPIMAGETOOL X64_RUNTIME]' >&2
    exit 2
fi
appdir=$(realpath -e -- "$1")
mkdir -p -- "$2"
out=$(realpath -e -- "$2")
[[ $out != "$appdir" && $out != "$appdir/"* ]] || { echo 'Choose an output directory outside the AppDir.' >&2; exit 2; }
source "$appdir/support/game.env"
base="$release_name-v$release_version-Linux-x64"
stage=$(mktemp -d -- "$out/.package.XXXXXXXX")
trap 'if [[ $stage == "$out"/.package.* && -d $stage && ! -L $stage ]]; then rm -rf -- "$stage"; fi' EXIT

# Explicitly select release files so a previously tested AppDir cannot leak a save or build cache.
files=(AppRun recomplauncher.json toca-recomp.desktop toca-recomp.png support)
chmod +x -- "$appdir/AppRun"
assets=("$base.tar.gz")
tar -czf "$stage/${assets[0]}" -C "$appdir" -- "${files[@]}"
if [[ $# == 4 ]]; then
    image_tool=$(realpath -e -- "$3")
    runtime=$(realpath -e -- "$4")
    image_dir="$stage/AppDir"
    mkdir -- "$image_dir"
    for file in "${files[@]}"; do cp -a -- "$appdir/$file" "$image_dir/"; done
    assets+=("$base.AppImage")
    ARCH=x86_64 APPIMAGE_EXTRACT_AND_RUN=1 "$image_tool" --runtime-file "$runtime" "$image_dir" "$stage/$base.AppImage"
fi
(
    cd -- "$stage"
    for asset in "${assets[@]}"; do sha256sum -- "$asset" > "$asset.sha256"; done
)
for asset in "${assets[@]}"; do mv -f -- "$stage/$asset" "$stage/$asset.sha256" "$out/"; done
