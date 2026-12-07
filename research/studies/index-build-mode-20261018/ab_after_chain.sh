#!/usr/bin/env bash
# REMOVE WHEN: #10267 is verified on PR #10422's merge 74282bfd9e and commented. Waits for the 13-hunt chain, then the clean A/B
# of the DEFAULT build, main ea180479d7 (A) against the merge (B), 9 rounds, cores 2-3, nothing else running; then ab.py --noise.
cd "$(dirname "$0")"
until grep -q RERUN-6E-DONE ../rerun-6e-ea180479d7.log; do sleep 60; done
./ab_build_sha.sh merge10422-default ea180479d7 74282bfd9e DEFAULT 9
python3 ../../tools/ab.py ab/merge10422-default.jsonl --noise ~/build-scratch/laptop_noise.jsonl
echo AB-MERGE-DONE
