#!/usr/bin/env bash
# verify.sh NAME...: runs repro/NAME.java on lib {cecb, oct, 2691} x JDK {25, 21}; raw output to out/repro/NAME-LIB-JDK.txt
for name in "$@"; do
  for lib in cecb oct 2691; do
    for jdk in 25 21; do
      ./run.sh repro/$name.java $lib $jdk > out/repro/$name-$lib-$jdk.txt 2>&1
    done
  done
  echo "verified $name"
done
