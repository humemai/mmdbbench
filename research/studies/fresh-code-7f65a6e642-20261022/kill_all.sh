#!/usr/bin/env bash
# REMOVE WHEN: see run.sh. Runs kill.sh for INT8, BINARY, PRODUCT in turn (each behind quiet_build.sh), then touches out/kill.done.
cd "$(dirname "$0")"; for Q in INT8 BINARY PRODUCT; do ./kill.sh $Q 150000 64 "2 6 10 14 20 26"; done; touch out/kill.done
