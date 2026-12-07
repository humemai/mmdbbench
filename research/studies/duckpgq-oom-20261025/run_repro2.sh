#!/usr/bin/env bash
# both images, synthetic graph then the real SF1 projection; each variant in its own process; 8g cap, cpus 8-15
S=/tmp/claude-1000/-home-tk-repos-humemai/9ddf08ad-d601-495c-934c-07d3adde9144/scratchpad
R=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/duckpgq-oom-20261025
for img in duckdb-bump duckdb; do
  out=$S/repro_$img.out; : > $out
  docker run --rm --cpuset-cpus 8-15 --memory 8g --memory-swap 8g -v $R:/r -v $HOME/bench-data:/data:ro -w /r dbbench:$img bash -c '
D=/data/ldbc/sf1/social_network-sf1-CsvCompositeMergeForeign-LongDateFormatter/dynamic
echo "## synthetic graph"; for v in u1 u2 d3 sql3 u3_noexcl u3; do python repro.py $v --timeout 90; done
echo "## LDBC SF1 projection, start 28587302330792"; for v in d3 sql3 u3; do python repro.py $v --ldbc $D --pid 28587302330792 --timeout 120; done
echo "## plan"; python repro.py explain_u2 | head -50' >> $out 2>&1
  echo "EXIT $? $(date -Is)" >> $out
done
