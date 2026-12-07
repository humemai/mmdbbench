#!/usr/bin/env bash
# finalize.sh: after both native builds: reclassify with the Maven classpath, redo the JRE pair and the JPype RSS runs with the final classes, probe both native
# libraries, write README.md, commit it in the .notes repo
R=$(cd "$(dirname "$0")" && pwd); S=$HOME/build-scratch/native-lib/server-size; W=$HOME/build-scratch/server-size-wheel
WHL=$HOME/repos/humemai/arcadedb-embedded-python/bindings/python/dist/arcadedb_embedded-26.11.1.dev0-cp312-cp312-manylinux_2_34_x86_64.whl
python3 $R/classify.py $R/wheel-dist.json $R/classes-dist.json $S/build-without.log
python3 $R/jre_pair.py $WHL $R/classes-dist.json $W $R/jre-pair.json > /dev/null 2>&1
unzip -q -o $WHL 'arcadedb_embedded/jre/*' -d $W/pkg-full; ln -sfn $W/pkg-full/arcadedb_embedded/jre $W/pkg-core/arcadedb_embedded/jre
bash $R/rss_run.sh $W $R/rss-dist.jsonl
for t in with without; do
  L=$S/$t/libarcadedb.so; [ -f "$L" ] || continue
  python3 $R/native_symbols.py $L $R/native-symbols-$t.json > /dev/null
  : > $R/native-probe-$t.jsonl
  modes="db"; [ $t = with ] && modes="db http plugins"
  for m in $modes; do for i in 1 2 3; do taskset -c 4-7 nice -n 10 python3 -I $R/native_probe.py $L $m 2>/dev/null | tail -1 >> $R/native-probe-$t.jsonl; done; done
done
python3 $R/native_symbols.py $HOME/build-scratch/native-lib/p7perf/img1/libarcadedb.so $R/native-symbols-img1.json > /dev/null
python3 $R/make_readme.py
cd $R && git -C $HOME/repos/humemai/arcadedb-embedded-python/.notes add -f ${R#$HOME/repos/humemai/arcadedb-embedded-python/.notes/}/README.md ${R#$HOME/repos/humemai/arcadedb-embedded-python/.notes/}/*.py ${R#$HOME/repos/humemai/arcadedb-embedded-python/.notes/}/*.sh ${R#$HOME/repos/humemai/arcadedb-embedded-python/.notes/}/*.json ${R#$HOME/repos/humemai/arcadedb-embedded-python/.notes/}/*.jsonl && git -C $HOME/repos/humemai/arcadedb-embedded-python/.notes commit -q -m "bench/repros: server mode size in the JPype wheel and the native library (2026-10-22)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && echo committed
