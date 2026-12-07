#!/usr/bin/env bash
# Runs build/caller once per mode, each in its own empty directory under out/, then reports every *.iprof written.
# Output: one line per mode:  MODE <m> rc=<n> iprof=<path or none>
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
CALLER=$HERE/build/caller
[ -x "$CALLER" ] && [ -f "$HERE/build/libpgorepro.so" ] || { echo "no build/caller: run build.sh first" >&2; exit 1; }
CPUS=${CPUS:-14,15}
rm -rf "${HERE:?}/out" && mkdir -p "$HERE/out"
START=$HERE/out/.start; : > "$START"
run_mode() {   # label, caller mode, isolate arg (may be empty)
  local label=$1 mode=$2 iso=${3:-} dir stamp rc found
  dir=$HERE/out/$label; mkdir -p "$dir"; stamp=$HERE/out/.stamp-$label; : > "$stamp"
  if [ -n "$iso" ]; then
    ( cd "$dir" && timeout --kill-after=10 300 taskset -c "$CPUS" "$CALLER" "$mode" "$iso" > "$dir/caller.out" 2>&1 ); rc=$?
  else
    ( cd "$dir" && timeout --kill-after=10 300 taskset -c "$CPUS" "$CALLER" "$mode" > "$dir/caller.out" 2>&1 ); rc=$?
  fi
  found=$(find "$dir" -name '*.iprof' -newer "$stamp" 2> /dev/null | head -n 1)
  [ -n "$found" ] || found=$(find "$HOME" /tmp -maxdepth 2 -name '*.iprof' -newer "$stamp" -not -path "$HERE/out/*" 2> /dev/null | head -n 1)
  echo "MODE $label rc=$rc iprof=${found:-none}"
}
run_mode none none
run_mode teardown teardown
run_mode exit exit
# the isolate argument needs the absolute path of the mode directory, which run_mode creates; make it first
mkdir -p "$HERE/out/teardown_dumpfile"
run_mode teardown_dumpfile teardown "-XX:ProfilesDumpFile=$HERE/out/teardown_dumpfile/explicit.iprof"
echo "--- every *.iprof under out/ and in \$HOME (maxdepth 2) newer than the run start:"
{ find "$HERE/out" -name '*.iprof' -newer "$START"; find "$HOME" /tmp -maxdepth 2 -name '*.iprof' -newer "$START" -not -path "$HERE/out/*"; } 2> /dev/null | sort -u
echo "--- caller output per mode: out/<mode>/caller.out"
