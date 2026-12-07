#!/usr/bin/env bash
# build-jars.sh: CI jars for main 33e4747899 (after all four) and the parents of the #10819 and #10815 merges (staggered so jars.sh finds its own CI run).
set -u
export SSH_AUTH_SOCK=/run/user/1000/gcr/.ssh
H=$(cd "$(dirname "$0")" && pwd)
bash "$H/jars.sh" 33e4747899 33e47478991a11ca471cc8ed7039b52896129bc9 > "$H/jars-33e4747899.log" 2>&1 &
sleep 240
bash "$H/jars.sh" ae5482570c ae5482570c2f9e10c9e60855262aceab7a639259 > "$H/jars-ae5482570c.log" 2>&1 &
sleep 240
bash "$H/jars.sh" 714a30ff1d 714a30ff1d2ed927f5e5cac94df3b6048d4e8997 > "$H/jars-714a30ff1d.log" 2>&1 &
wait
echo done > "$H/jars-done"
