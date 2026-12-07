#!/usr/bin/env bash
# runall.sh JAVA_FILE [LIBS...]: runs the file on each lib (default cecb oct 2691) x JDK 25 and 21; saves out/CLASS-LIB-jdkNN.txt (stdout) and .err
cd "$(dirname "$0")"; F=$1; shift; C=$(basename "$F" .java); LIBS=${*:-cecb oct 2691}
for L in $LIBS; do for J in 25 21; do
  ERRFILE=out/$C-$L-jdk$J.err ./run.sh "$F" $L $J > out/$C-$L-jdk$J.txt
  echo "== $C $L jdk$J: $(wc -l < out/$C-$L-jdk$J.txt) lines"
done; done
