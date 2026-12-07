#!/usr/bin/env bash
# laptop_srvrun.py = srvrun.py with ONE changed line: the planted top-1 recall floor 0.95 -> 0.70 (full size gives 0.83-0.85 on both arms, README "Laptop run"); the mini file is untouched. REMOVE WHEN: the server-jvm-native-ab study is finished. laptop_run_one.sh ARM[:insub]: LAPTOP version of mini_run_one.sh (README "Laptop run"). ONE fresh container (A JVM image defaults, B native image), driven by srvrun.py;
# stdout = its RESULT/INFO/CHECK/FAIL lines. Called only by laptop_run_ab.sh, which holds the shared timed lock and has run night_gate. Env (all required, no defaults here): CPUS = the container's cpuset, HELPERS = the client's cores,
# REF_JVM, REF_NATIVE, MEM, CACHE, SRVAB_OWNER (the runner's pid, the label that cleans up).
set -u
D=$(cd "$(dirname "$0")" && pwd); ARG=$1; ARM=${ARG%%:*}; MODE=; [ "${ARG#*:}" = insub ] && MODE=--insub
: "${CPUS:?}" "${HELPERS:?}" "${REF_JVM:?}" "${REF_NATIVE:?}" "${MEM:?}" "${CACHE:?}" "${SRVAB_OWNER:?}"
trap 'exit 143' TERM INT HUP
trap 'docker rm -f -v $(docker ps -aq --filter "label=srvab.owner=$SRVAB_OWNER") > /dev/null 2>&1' EXIT   # a container left behind would hold cores 6,7
export CPUS HELPERS REF_JVM REF_NATIVE MEM CACHE SRVAB_OWNER VER INSUB_CAP_S
taskset -c "$HELPERS" nice -n 0 python3 -I "$D/laptop_srvrun.py" "$ARM" $MODE 2>&1
