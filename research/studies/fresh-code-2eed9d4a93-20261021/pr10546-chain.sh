#!/usr/bin/env bash
# REMOVE WHEN: the #10546 verification comment of 2026-10-22 is posted. Probe on both JDKs, then the PR's tests.
cd "$(dirname "$0")"; ./run.sh da2d782a97 25 IdxOperand; ./run.sh da2d782a97 21 IdxOperand; ./pr10546-tests.sh da2d782a97
echo CHAIN-DONE
