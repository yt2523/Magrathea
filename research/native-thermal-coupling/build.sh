#!/usr/bin/env bash
set -euo pipefail

taskdir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo="$(cd "$taskdir/../.." && pwd)"

if [ $# -ne 1 ]; then
    echo "Usage: $0 <output_directory>"
    exit 1
fi

dest="$1"

# Must be absolute path starting with /mnt/d/
if [[ "$dest" != /mnt/d/* ]]; then
    echo "Error: Output directory must be an absolute path under /mnt/d/"
    exit 1
fi

# Resolve to canonical path (following symlinks)
dest_abs="$(realpath -m -- "$dest")"

# Verify resolved path is still under /mnt/d/
if [[ "$dest_abs" != /mnt/d/* ]]; then
    echo "Error: Resolved path escapes /mnt/d/ root"
    exit 1
fi

# Reject if exists
if [ -e "$dest_abs" ]; then
    echo "Error: Output path already exists: $dest_abs"
    exit 1
fi

# Reject root
if [ "$dest_abs" = "/" ]; then
    echo "Error: Cannot use root directory as output"
    exit 1
fi

# Create all new directories explicitly (D before mkdir)
mkdir -p "$dest_abs/source" "$dest_abs/backend/tabulated" "$dest_abs/results"

# Extract source archive
tar -xzf "$taskdir/source-used.tar.gz" -C "$dest_abs/source"

# Symlink tabulated files (excluding AQUA.txt)
for file in "$repo"/tabulated/*; do
    base=$(basename "$file")
    if [ "$base" != "AQUA.txt" ]; then
        ln -s "$file" "$dest_abs/backend/tabulated/$base"
    fi
done

# Decompress AQUA.txt using python3 with separate args
python3 -c 'import gzip, shutil, sys; shutil.copyfileobj(gzip.open(sys.argv[1], "rb"), open(sys.argv[2], "wb"))' "$repo/input/toi732c-test/aqua-commonaxis.txt.gz" "$dest_abs/backend/tabulated/AQUA.txt"

# Copy input files
cp "$taskdir/inputs/uniform-profile.csv" "$dest_abs/profile.csv"
cp "$taskdir/inputs/uniform-curve.csv" "$dest_abs/deep.csv"

# Build
cd "$dest_abs/source"
g++ -std=c++11 -O2 -Isrc -I. \
    tests/test_gradient.cpp \
    tests/globals.cpp \
    src/EOS.cpp \
    src/EOSlist.cpp \
    src/phase.cpp \
    src/hydro.cpp \
    src/tp_profile.cpp \
    src/tp_stepper.cpp \
    src/tp_diagnostics.cpp \
    -lgsl -lgslcblas \
    -o "$dest_abs/coupled_planet"

echo "Build complete. No planet run performed."
