#!/usr/bin/env bash
# wait_done.sh [TAG]: block until <TAG>/ALL_DONE exists (the long run is TAG=run), print one line, exit. Poll: 60 s, no output until then.
HERE=$(cd "$(dirname "$0")" && pwd); T=${1:-run}
until [ -e "$HERE/$T/ALL_DONE" ]; do sleep 60; done
echo "native-soak $T finished: $(cat "$HERE/$T/ALL_DONE")"
