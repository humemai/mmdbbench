#!/usr/bin/env bash
# REMOVE WHEN: PR #10456 (lvca: #10376, #10397) is pre-verified and commented. Its head b4de437a32 (42ab02cec3 before lvca's second commit) against today's
# lightweight-edge findings: MergeDel (#10433), TwinDel and MinDel (#10376 comment), UniLightIn, then the declared-type write
# differential (cypher-writes-20261017 run-decl2.sh) on the new jars; cores 12-13 and 14-15.
H=$(cd "$(dirname "$0")" && pwd); cd "$H"; RUN=39450164052; S=b4de437a32; J=~/build-scratch/jars-$S
gh run watch "$RUN" -R humemai/arcadedb-embedded-python --exit-status > /dev/null 2>&1 || { echo "BUILD FAILED $RUN"; exit 1; }
if [ ! -d "$J/arcadedb-lib" ]; then T=$(mktemp -d ~/build-scratch/dl-XXXX); gh run download "$RUN" -R humemai/arcadedb-embedded-python -n arcadedb-lib -D "$T" || exit 1
  mkdir -p "$J/arcadedb-lib"; mv "$T"/BUILD-INFO.txt "$J/" 2>/dev/null; mv "$T"/* "$J/arcadedb-lib/"; rmdir "$T"; fi
NIGHT=$H/../night-20261020.log; quiet() { [ "$(TZ=Asia/Seoul date +%H%M)" \< 0050 ] || grep -q NIGHT-DONE "$NIGHT"; }
until quiet; do sleep 60; done
./run_md.sh $S 25 > /dev/null; ./run_min.sh $S 25 > /dev/null
D=$(mktemp -d ~/build-scratch/view-light-fuzz/td-XXXX); docker run --rm --cpuset-cpus 14-15 -m 2g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v $J/arcadedb-lib:/alib:ro -v "$H:/src:ro" eclipse-temurin:25-jdk java -Xmx1g --add-modules=jdk.incubator.vector -cp '/alib/*' /src/TwinDel.java /d 2>&1 | grep -a "RESULT\|^engine" > out/twindel-$S-25.txt; rm -rf "${D:?}"
echo "MergeDel same as 58e00054b1: $(cmp -s <(grep RESULT out/mergedel-58e00054b1-25.txt) <(grep RESULT out/mergedel-$S-25.txt) && echo yes || echo NO)"
echo "UniLightIn same: $(cmp -s <(grep RESULT out/min-58e00054b1-25.txt) <(grep RESULT out/min-$S-25.txt) && echo yes || echo NO)"
echo "TwinDel same: $(cmp -s <(grep RESULT out/twindel-58e00054b1-25.txt) <(grep RESULT out/twindel-$S-25.txt) && echo yes || echo NO)"
until grep -q NIGHT-DONE "$NIGHT"; do sleep 60; done
cd ../cypher-writes-20261017 && mkdir -p out-decl-$S && sed "s#out-decl/np\.#out-decl-$S/np.#g; s#jars-58e00054b1#jars-$S#; s#TAG=58e00054b1#TAG=$S#g" run-decl2.sh > run-decl2-$S.sh && chmod +x run-decl2-$S.sh && ./run-decl2-$S.sh > /dev/null 2>&1
for v in lw ulw; do sed "s#out-decl/np\.#out-decl-$S/np.#g" classify_decl.py > /tmp/classify_$S.py 2>/dev/null; done
python3 -I - <<PY
import json, re, sys
exec(open('compare_decl.py').read().split('base = {')[0])
C = {c['id']: c for c in map(json.loads, open('out-decl/w1-noprop.jsonl'))}
P = {r['id']: r for r in map(json.loads, open('out-decl-$S/np.plain.arc.jsonl'))}
for v in ('lw', 'ulw'):
    D = {r['id']: r for r in map(json.loads, open(f'out-decl-$S/np.{v}.arc.jsonl'))}
    tm = [C[k]['tmpl'] for k, d in D.items() if (errc(P[k]) != errc(d) or ms(P[k].get('nodes')) != ms(d.get('nodes')) or ms(P[k].get('rels')) != ms(d.get('rels'))) and not ('.w' in C[k]['q'] or '{w:' in C[k]['q'] or 'SET r' in C[k]['q'] or 'q.w' in C[k]['q'] or 'r +=' in C[k]['q'])]
    import collections; print(v, 'non-property differences by template:', dict(collections.Counter(tm)))
PY
echo FRESH-DONE
