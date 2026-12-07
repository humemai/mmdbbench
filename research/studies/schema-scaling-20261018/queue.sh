#!/bin/bash
cd "$(dirname "$0")"
M=~/build-scratch/jars-ffc4de1c4c/arcadedb-lib; R=~/build-scratch/jars-e5040d0339/arcadedb-lib
./run1.sh main-doc-1 $M 25 doc 20000
./run1.sh main-doc-jfr $M 25 doc 20000 jfr
./run1.sh main-vertex-1 $M 25 vertex 20000
./run1.sh rel-doc-1 $R 25 doc 20000
./run1.sh main-doc-2 $M 25 doc 20000
./run1.sh main-doc-3 $M 25 doc 20000
./run1.sh main-doc-jdk21-1 $M 21 doc 20000
./run1.sh main-vertex-2 $M 25 vertex 20000
./run1.sh main-vertex-3 $M 25 vertex 20000
./run1.sh rel-doc-2 $R 25 doc 20000
./run1.sh rel-doc-3 $R 25 doc 20000
./run1.sh rel-vertex-1 $R 25 vertex 20000
echo done > out/QUEUE_DONE
