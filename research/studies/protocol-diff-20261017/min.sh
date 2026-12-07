#!/usr/bin/env bash
# REMOVE WHEN: the protocol-diff candidates of 2026-10-17 are filed or dropped.
# Minimal cases twice on JDK 25 (stability) and once on JDK 21, then the full matrix on JDK 21. One run.sh after the other.
cd "$(dirname "$0")"
bash run.sh 25 min-jdk25-a queries-min.json; bash run.sh 25 min-jdk25-b queries-min.json; bash run.sh 21 min-jdk21-a queries-min.json; bash run.sh 21 jdk21-full queries.json
echo chain-done
