#!/bin/bash
# usage: jfr_top.sh out/main-doc-jfr.jfr  -> out/<name>.top.txt (top frames, and top com.arcadedb frames)
F=$(cd "$(dirname "$0")"; pwd); j=$(basename $1 .jfr)
docker run --rm --name sch-jfrtop --cpuset-cpus 12-13 -m 3g --user "$(id -u):$(id -g)" -e HOME=/tmp -v $F/out:/out:ro eclipse-temurin:25-jdk jfr print --events jdk.ExecutionSample --stack-depth 30 /out/$j.jfr > $F/out/$j.samples.txt
python3 -I - "$F/out/$j.samples.txt" > $F/out/$j.top.txt <<'PY'
import sys, re, collections
txt = open(sys.argv[1]).read().split('jdk.ExecutionSample')
top, ark, inclusive, n = collections.Counter(), collections.Counter(), collections.Counter(), 0
for ev in txt:
    fr = re.findall(r'^\s+([\w.$<>]+)\(.*?\)\s+line:', ev, re.M)
    if not fr: continue
    n += 1; top[fr[0]] += 1
    a = next((f for f in fr if f.startswith('com.arcadedb')), None)
    if a: ark[a] += 1
    for f in set(fr): inclusive[f] += 1
print('samples', n)
for title, c in (('TOP FRAME', top), ('FIRST com.arcadedb FRAME', ark), ('INCLUSIVE (any depth)', inclusive)):
    print('\n' + title)
    for k, v in c.most_common(15): print('%6d %5.1f%%  %s' % (v, 100 * v / n, k))
PY
cat $F/out/$j.top.txt
