#!/usr/bin/env bash
# cmp.sh CLASS: diff every out/CLASS-LIB-jdkNN.txt against cecb/jdk25, ignoring line 1 (version banner),
# identity hashes ([B@6fa590ba) and generated index names (Person_0_3594154529938262); prints "same" or the diff
cd "$(dirname "$0")"; C=$1
norm() { sed 1d "$1" | sed -E 's/\[([BI])@[0-9a-f]+/[\1@HASH/g; s/(_0_)[0-9]{10,}/\1STAMP/g'; }
for L in cecb oct 2691; do for J in 25 21; do
  f=out/$C-$L-jdk$J.txt
  d=$(diff <(norm out/$C-cecb-jdk25.txt) <(norm $f))
  if [ -z "$d" ]; then echo "$L jdk$J: same as cecb jdk25 (line 1, hashes, index names aside)"; else echo "$L jdk$J: DIFFERS"; echo "$d"; fi
done; done
