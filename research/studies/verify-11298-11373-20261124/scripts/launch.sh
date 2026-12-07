#!/usr/bin/env bash
# usage: launch.sh <script-name> <logname>  (runs a script from /tmp/v3s/ on the mini, detached)
set -e
ssh mini "mkdir -p /tmp/v3s ~/build-scratch/arcadedb-13096/v3/logs"
scp -q "$1" mini:/tmp/v3s/
ssh mini "cd /tmp/v3s && nohup setsid bash $(basename "$1") > ~/build-scratch/arcadedb-13096/v3/logs/$2 2>&1 < /dev/null & echo launched"
