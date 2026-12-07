#!/bin/bash
cd $(dirname $0)/..
OFF=$HOME/build-scratch/repin-official-26101/lib-official; MAIN=$HOME/build-scratch/validity-graph-20261008/lib-main
N=$HOME/build-scratch/laptop_noise.jsonl
ab(){ python3 prog/abrun.py out/ab-$1.jsonl 14 "$2" "$3"; python3 ~/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/ab.py out/ab-$1.jsonl --noise $N > out/ab-$1.verdict.txt; }
ab dir-vs-und-official-nogav "$OFF:25:0:dir_h3f" "$OFF:25:0:und_h3f"
ab off-vs-main-und-nogav "$OFF:25:0:und_h3f" "$MAIN:25:0:und_h3f"
ab gav-off-vs-on-und-main "$MAIN:25:0:und_h3f" "$MAIN:25:1:und_h3f"
ab und-vs-union8-main-nogav "$MAIN:25:0:und_h3f" "$MAIN:25:0:union8_h3f"
echo done > out/ab_all.done
