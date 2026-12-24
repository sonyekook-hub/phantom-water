#!/bin/bash
# Usage: tests/run_tests.sh /path/to/EPANET-source [patch]
# Builds the original and the repaired engine and compares them.
#   1. The three-pipe loop must give the age by hand and a mass balance of 1.0000 at every time step:
#      as it is, with a chlorine booster in the loop, and with a house that draws 1,500 times less than the pump turns.
#   2. Networks without loops must give the same numbers to the last digit.
#   3. Networks with loops: one-hour steps against five-minute steps. In EXNET every node must agree.
#   4. The ledger: age that leaves + growth of the stored age = volume x time, kept from outside the engine.
#   5. Random networks with pumps that push water round, against linear equations (needs Python with NumPy).
set -e
cd "$(dirname "$0")/.."
src=$(cd "$1" && pwd); patch=${2:-patch/phantom-water-2.2.patch}; W=$(mktemp -d)
cp -r "$src/src" "$src/include" "$W/" && mkdir "$W/fixed" && cp -r "$src/src" "$src/include" "$W/fixed/"
(cd "$W/fixed" && patch -p1 --binary -s) < "$patch"
build() { gcc -O2 -w -I"$1/include" -I"$1/src" -o "$W/$2" "tests/$3.c" "$1"/src/*.c -lm; }
build "$W" old ages; build "$W/fixed" new ages; build "$W" oldbooks ledger; build "$W/fixed" newbooks ledger
run() { "$W/$1" "${5:-networks/$2.inp}" "$3" "$4" "$W/$1.rpt" 2>"$W/check" >"$W/$1.$2.$3"; }      # engine network step hours [file]
house() { tail -n 2 "$W/$1.$2.$3" | head -n 1; }
mean() { tail -n $(( $4 * 24 )) "$W/$1.$2.$3" | awk '{s+=$1} END{printf "%.3f", s/NR}'; }
fail=0
echo "1. Three-pipe loop, water age at the house"
sed 's/^\[TIMES\]/[SOURCES]\nB MASS 50\n[TIMES]/' networks/ring.inp > "$W/booster.inp"
sed 's/^H 0 2$/H 0 0.02/' networks/ring.inp > "$W/slow.inp"
for x in "ring 0.22907 networks/ring.inp" "booster 0.22907 $W/booster.inp" "slow 22.9074 $W/slow.inp"; do set -- $x
  echo "   $1, by hand $2 h"
  for q in 3600 900 300 60; do
    run old $1 $q 240 "$3"; ca=$(cat "$W/check"); run new $1 $q 240 "$3"; cb=$(cat "$W/check")
    awk -v q=$q -v h="$2" -v a="$(house old $1 $q)" -v b="$(house new $1 $q)" -v ca="$ca" -v cb="$cb" 'BEGIN{d=b/h-1; ok=(d<0.001&&d>-0.001&&cb>0.9999&&cb<1.0001); printf "   step %4d s   original %8.4f h, own check %.4f   repaired %7.4f h, own check %.4f   %s\n", q, a, ca, b, cb, ok?"ok":"FAIL"; exit !ok}' || fail=1
  done
done
echo "2. Networks without loops: every node, every hour, 17 digits"
for n in Net1 Net2 Net3 Richmond D-Town ky7; do for q in 3600 900; do
  run old $n $q 96; run new $n $q 96
  if cmp -s "$W/old.$n.$q" "$W/new.$n.$q"; then echo "   $n, step $q s   identical"; else echo "   $n, step $q s   DIFFERENT"; fail=1; fi
done; done
echo "3. Networks with loops: average age over all nodes and the last 24 hours"
for x in "KL_half_empty 936" "ky5 427" "EXNET 1893"; do set -- $x
  run old $1 3600 240; run new $1 3600 240; run new $1 300 240
  echo "   $1   one-hour steps: original $(mean old $1 3600 $2) h, repaired $(mean new $1 3600 $2) h   five-minute steps, repaired: $(mean new $1 300 $2) h"
done
paste <(tail -n 1893 "$W/new.EXNET.3600") <(tail -n 1893 "$W/new.EXNET.300") | awk '{d=$1-$2; if(d<0)d=-d; if(d>m)m=d} END{ok=(m<0.0001); printf "   EXNET, repaired: largest difference at any of %d nodes %.6f h   %s\n", NR, m, ok?"ok":"FAIL"; exit !ok}' || fail=1
echo "4. The ledger with one-hour steps"
for n in ring KL_half_empty EXNET; do
  a=$("$W/oldbooks" networks/$n.inp 3600); b=$("$W/newbooks" networks/$n.inp 3600)
  echo "$b" | awk '{x=$2; sub("%","",x); x+=0; exit !(x<0.01&&x>-0.01)}' && r=ok || { r=FAIL; fail=1; }
  echo "   $n   original: $a   repaired: $b   $r"
done
echo "5. Random networks with pumps that push water round, one-hour steps"
if python3 -c "import numpy" 2>/dev/null; then
  for e in "" fixed/; do gcc -O2 -w -fPIC -shared -I"$W/${e}include" -I"$W/${e}src" -o "$W/${e}epanet.so" "$W/${e}src"/*.c -lm; done
  echo "   original: $(python3 tests/random_loops.py 100 3600 "$W/epanet.so" | tail -n 1)"
  if b=$(python3 tests/random_loops.py 100 3600 "$W/fixed/epanet.so"); then r=ok; else r=FAIL; fail=1; fi
  echo "   repaired: $(echo "$b" | tail -n 1)   $r"
else echo "   left out: Python with NumPy not found"; fi
rm -r "$W"; [ $fail = 0 ] && echo "all tests passed" || { echo "some tests failed"; exit 1; }
