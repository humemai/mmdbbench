#!/usr/bin/env bash
# REMOVE WHEN: superseded. pv-light.sh <sha10>: on jars-<sha10> (already in place): MergeDel (#10433), TwinDel and MinDel (#10376), UniLightIn,
# MergeDel and TwinDel again on JDK 21, then the declared-type write
# differential (cypher-writes-20261017 run-decl2.sh) on the new jars; cores 12-13 and 14-15.
H=$(cd "$(dirname "$0")" && pwd); cd "$H"; S=$1; J=~/build-scratch/jars-$S
./run_md.sh $S 25 > /dev/null; ./run_min.sh $S 25 > /dev/null
D=$(mktemp -d ~/build-scratch/view-light-fuzz/td-XXXX); docker run --rm --cpuset-cpus ${ARC_CPUS:-14-15} -m 2g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v $J/arcadedb-lib:/alib:ro -v "$H:/src:ro" eclipse-temurin:25-jdk java -Xmx1g --add-modules=jdk.incubator.vector -cp '/alib/*' /src/TwinDel.java /d 2>&1 | grep -a "RESULT\|^engine" > out/twindel-$S-25.txt; rm -rf "${D:?}"
./run_md.sh $S 21 > /dev/null
D=$(mktemp -d ~/build-scratch/view-light-fuzz/td-XXXX); docker run --rm --cpuset-cpus ${ARC_CPUS:-14-15} -m 2g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v $J/arcadedb-lib:/alib:ro -v "$H:/src:ro" eclipse-temurin:21-jdk java -Xmx1g --add-modules=jdk.incubator.vector -cp '/alib/*' /src/TwinDel.java /d 2>&1 | grep -a -E "^engine|RESULT" > out/twindel-$S-21.txt; rm -rf "$D"
echo "JDK 21 = 25: TwinDel $(cmp -s <(grep RESULT out/twindel-$S-25.txt) <(grep RESULT out/twindel-$S-21.txt) && echo yes || echo NO), MergeDel $(cmp -s <(grep RESULT out/mergedel-$S-25.txt) <(grep RESULT out/mergedel-$S-21.txt) && echo yes || echo NO)"
echo "MergeDel same as 58e00054b1: $(cmp -s <(grep RESULT out/mergedel-58e00054b1-25.txt) <(grep RESULT out/mergedel-$S-25.txt) && echo yes || echo NO)"
echo "UniLightIn same: $(cmp -s <(grep RESULT out/min-58e00054b1-25.txt) <(grep RESULT out/min-$S-25.txt) && echo yes || echo NO)"
echo "TwinDel same: $(cmp -s <(grep RESULT out/twindel-58e00054b1-25.txt) <(grep RESULT out/twindel-$S-25.txt) && echo yes || echo NO)"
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
