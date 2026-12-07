#!/bin/bash
# Bounded (3 h) watchdog: re-pins every task of the examples scope to cores 4-5 every 15 s.
CG=/sys/fs/cgroup/user.slice/user-1000.slice/user@1000.service/app.slice/rehearsal26101-examples.scope/cgroup.procs
end=$((SECONDS+10800))
while [ $SECONDS -lt $end ] && [ -r "$CG" ]; do
  for p in $(cat "$CG" 2>/dev/null); do taskset -a -cp 4-5 "$p" >/dev/null 2>&1; done
  sleep 15
done
