#!/usr/bin/env bash
# More correctness repetitions (ConcCheck) while the laptop is loaded; stops at 14:45Z.
cd "$(dirname "$0")"
export HEAP=2g
./run.sh src/ConcCheck.java 98a1 21 conccheck-98a1-jdk21-t2 2 2000
./run.sh src/ConcCheck.java 98a1 25 conccheck-98a1-jdk25-t3 3 2000
./run.sh src/ConcCheck.java 98a1 21 conccheck-98a1-jdk21-t3 3 2000
