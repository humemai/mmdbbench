# REPLACED 2026-10-23 by .notes/bench/tools/night_guard.sh + laptop-night-guard.timer (01:45 KST daily, also stops quiet_build jobs older than 6 h). This one-off is not scheduled and must not be run.
#!/usr/bin/env bash
# At 01:45 KST: keep the laptop's 02:00-09:00 night timed queue clear of NEW heavy jobs.
# Stops the native-alloc chain parent (if unfinished) so it cannot queue its next heavy step, and cancels every quiet_build job
# still WAITING (no ledger entry) via its cancel file. Running heavy jobs are left to finish. Enumerates /proc (no pgrep self-match).
until [ "$(date +%H%M)" = 0145 ]; do sleep 30; done
D=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/native-alloc-20261022
for p in /proc/[0-9]*; do c=$(tr '\0' ' ' < $p/cmdline 2>/dev/null); pid=${p#/proc/}
  case "$c" in *native-alloc-20261022/chain.sh*) [ -e $D/chain.done ] || { kill $pid 2>/dev/null && echo "stopped native-alloc chain parent $pid"; };; esac
done
mkdir -p $HOME/build-scratch/qb-cancel
for p in /proc/[0-9]*; do c=$(tr '\0' ' ' < $p/cmdline 2>/dev/null); pid=${p#/proc/}
  case "$c" in *quiet_build.sh*) [ -e $HOME/build-scratch/qb-ledger/$pid ] || { touch $HOME/build-scratch/qb-cancel/$pid; echo "cancelled waiting heavy job $pid: $(echo "$c" | cut -c1-120)"; };; esac
done
echo "night guard done $(date +%T)"
