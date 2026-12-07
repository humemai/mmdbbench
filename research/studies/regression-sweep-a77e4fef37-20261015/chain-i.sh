#!/usr/bin/env bash
# chain-i: the upgrade check (TsUpgrade write on O, verify on copies with O and N, JDK 25 and 21) and JsonNested on both arms. Run under taskset -c 10-11.
export GATE_WAIT=7200
S=$(cd "$(dirname "$0")" && pwd); H=$HOME/build-scratch
declare -A LIB=([base]=$H/jars-af98f36528/arcadedb-lib [new]=$H/jars-a77e4fef37/arcadedb-lib)
rm -rf "$S"/out/ts-upgrade; mkdir -p "$S/out/ts-upgrade" "$S/out/targeted-i"; W=$H/sweep-af98-w/upg; rm -rf "$W"; mkdir -p "$W"
for J in 25 21; do
  rm -rf "$W/src-$J"; mkdir -p "$W/src-$J"
  XMX=1g MEM=2g DATA="$W/src-$J" "$S/run1-data.sh" "$S/src/TsUpgrade.java" "${LIB[base]}" $J "$S/out/ts-upgrade/TsUpgrade.write.base-$J" write @D@
  for ARM in base new; do
    rm -rf "$W/v-$ARM-$J"; cp -r "$W/src-$J" "$W/v-$ARM-$J"
    XMX=1g MEM=2g DATA="$W/v-$ARM-$J" "$S/run1-data.sh" "$S/src/TsUpgrade.java" "${LIB[$ARM]}" $J "$S/out/ts-upgrade/TsUpgrade.verify.$ARM-$J" verify @D@
  done
done
rm -rf "$W"
for J in 25 21; do for ARM in base new; do
  XMX=512m MEM=1g TMO=300 NODB=1 "$S/run1.sh" "$S/src/JsonNested.java" "${LIB[$ARM]}" $J "$S/out/targeted-i/JsonNested.$ARM-$J" /w/disk/db
done; done
echo CHAIN-I-DONE
