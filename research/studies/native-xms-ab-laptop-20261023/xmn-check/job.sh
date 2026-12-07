#!/usr/bin/env bash
cd ~/build-scratch/xmn-check
for arm in "none:" "xmn512:-Xmn512m" "xms512:-Xms512m"; do
  n=${arm%%:*}; a=${arm#*:}; rm -rf db-$n
  echo "== $n ($a)"
  ARCADEDB_NATIVE_ISOLATE_ARGS="$a -XX:+PrintGC -XX:+VerboseGC" uv run --no-project --python 3.12 --with arcadedb-embedded-native==26.10.2.dev1 python check.py $n > $n.log 2>&1
  echo "rc=$?"; grep -m3 -oE 'Eden: *[0-9.]+[MG]' $n.log | tr '\n' ' '; echo; grep -c -iE 'Incremental|Full GC|GC\(' $n.log; grep RESULT $n.log
done
echo XMN-CHECK-DONE
