#!/bin/bash
# Usage: src/build_wasm.sh /path/to/EPANET-2.2      (pip install ziglang)
set -e
cd "$(dirname "$0")"; W=$(mktemp -d); cp -r "$1/src" "$1/include" "$W/"
patch -d "$W" -p1 --binary -s < instrumented-2.2.patch
rm "$W/src/epanet2.c"
python3 -m ziglang cc -target wasm32-wasi -mexec-model=reactor -O3 -s -w -I"$W/include" -I"$W/src" -o engine.wasm web.c "$W"/src/*.c -lm
rm -r "$W"; ls -l engine.wasm
