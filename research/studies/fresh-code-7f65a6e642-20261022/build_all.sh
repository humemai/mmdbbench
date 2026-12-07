#!/usr/bin/env bash
cd "$(dirname "$0")"; NEED_GB=8 ~/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh ./build_jars.sh fb6d4c0e68 > out/build-fb6d4c0e68.log 2>&1
