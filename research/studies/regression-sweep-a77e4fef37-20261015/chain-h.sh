#!/usr/bin/env bash
# list-h (TsFresh with LONG nulls written as 0) on both arms, JDK 25. Then the upgrade check: TsUpgrade write on O, verify on copies with O and N (JDK 25 and 21). Run under taskset -c 10-11.
S=$(cd "$(dirname "$0")" && pwd); H=$HOME/build-scratch
declare -A LIB=([base]=$H/jars-af98f36528/arcadedb-lib [new]=$H/jars-a77e4fef37/arcadedb-lib)
for ARM in base new; do "$S/queue.sh" "$S/list-h.txt" "${LIB[$ARM]}" $ARM 25; done
mkdir -p "$S/out/ts-upgrade"; W=$H/sweep-af98-w/upg; rm -rf "$W"; mkdir -p "$W"
for J in 25 21; do
  rm -rf "$W/src-$J"; mkdir -p "$W/src-$J"
  XMX=1g MEM=2g DATA="$W/src-$J" "$S/run1-data.sh" "$S/src/TsUpgrade.java" "${LIB[base]}" $J "$S/out/ts-upgrade/TsUpgrade.write.base-$J" write @D@
  for ARM in base new; do
    rm -rf "$W/v-$ARM-$J"; cp -r "$W/src-$J" "$W/v-$ARM-$J"
    XMX=1g MEM=2g DATA="$W/v-$ARM-$J" "$S/run1-data.sh" "$S/src/TsUpgrade.java" "${LIB[$ARM]}" $J "$S/out/ts-upgrade/TsUpgrade.verify.$ARM-$J" verify @D@
  done
done
rm -rf "$W"
echo CHAIN-H-DONE
