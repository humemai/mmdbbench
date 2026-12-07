#!/usr/bin/env bash
# chain-i2: the upgrade check only (TsUpgrade write on O, verify on copies with O and N, JDK 25 and 21). The first version put a DATETIME field in the type; O cannot insert into it (#9643). Run under taskset -c 10-11.
export GATE_WAIT=7200
S=$(cd "$(dirname "$0")" && pwd); H=$HOME/build-scratch
declare -A LIB=([base]=$H/jars-a77e4fef37/arcadedb-lib [new]=$H/jars-cdaade99c1/arcadedb-lib)
rm -rf "$S"/out/ts-upgrade; mkdir -p "$S/out/ts-upgrade"; W=$H/sweep-af98-w/upg; rm -rf "$W"; mkdir -p "$W"
for J in 25 21; do
  rm -rf "$W/src-$J"; mkdir -p "$W/src-$J"
  XMX=1g MEM=2g DATA="$W/src-$J" "$S/run1-data.sh" "$S/src/TsUpgrade.java" "${LIB[base]}" $J "$S/out/ts-upgrade/TsUpgrade.write.base-$J" write @D@
  for ARM in base new; do
    rm -rf "$W/v-$ARM-$J"; cp -r "$W/src-$J" "$W/v-$ARM-$J"
    XMX=1g MEM=2g DATA="$W/v-$ARM-$J" "$S/run1-data.sh" "$S/src/TsUpgrade.java" "${LIB[$ARM]}" $J "$S/out/ts-upgrade/TsUpgrade.verify.$ARM-$J" verify @D@
  done
done
rm -rf "$W"
echo CHAIN-I2-DONE
