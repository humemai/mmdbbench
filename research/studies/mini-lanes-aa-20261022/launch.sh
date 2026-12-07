#!/usr/bin/env bash
# REMOVE WHEN: the mini lanes A/A result is read. Run on the laptop: copies this folder to mini and installs + starts the queued calibration (see README.md).
# `launch.sh --check` copies and checks on mini, changes nothing else.
set -eu
D=$(cd "$(dirname "$0")" && pwd); R=ab-2610/repros/mini-lanes-aa-20261022
ssh mini "mkdir -p ~/$R"
rsync -a --exclude results --exclude __pycache__ "$D/" "mini:$R/"
ssh mini "bash ~/$R/install_hold.sh ${1:-}"
