#!/usr/bin/env bash
# Build only. Does not run a planet, grid, or provider. WSL/Ubuntu: g++, GSL, Python3.
set -euo pipefail
taskdir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
repo="$(cd -- "$taskdir/../.." && pwd)"
dest="${1:?Usage: bash build.sh /mnt/d/path/to/NEW-build-directory}"
case "$dest" in /mnt/d/*) ;; *) echo 'Use an absolute D-drive WSL path (/mnt/d/...)' >&2; exit 2;; esac
if [[ -e "$dest" ]]; then echo 'Refusing to overwrite existing build directory' >&2; exit 2; fi
mkdir -p "$dest/source" "$dest/backend/tabulated" "$dest/results"
tar -xzf "$taskdir/source-used.tar.gz" -C "$dest/source"
for f in "$repo"/tabulated/*; do
 name="$(basename -- "$f")"
 if [[ "$name" != 'AQUA.txt' ]]; then ln -s -- "$f" "$dest/backend/tabulated/$name"; fi
done
python3 -c 'import gzip,sys;from pathlib import Path;Path(sys.argv[2]).write_bytes(gzip.decompress(Path(sys.argv[1]).read_bytes()))' "$repo/input/toi732c-test/aqua-commonaxis.txt.gz" "$dest/backend/tabulated/AQUA.txt"
cp -- "$taskdir/inputs/profile-gradient.csv" "$dest/profile.csv"
cd -- "$dest/source"
g++ -std=c++11 -O2 -Isrc -I. tests/test_gradient.cpp tests/globals.cpp src/EOS.cpp src/EOSlist.cpp src/phase.cpp src/hydro.cpp src/tp_profile.cpp src/tp_stepper.cpp src/tp_diagnostics.cpp -lgsl -lgslcblas -o "$dest/gradient_planet"
echo "Build complete. No planet has been run. Binary: $dest/gradient_planet"
