# Laptop run sheet (compare1). Overrides the "Queue (mini ...)" section of README.md. Written 2026-11-25; nothing has run

Not in SHA256SUMS (the kit stays byte for byte, sha256 of SHA256SUMS 565ddcfc9c8cfae1e4df0951e152e0c48745adae6f9a27513d130494e73b3ce7). The wheel is already in wheels/ (copied from ~/build-scratch/post4-verify/dl, pin checked). Post prereg-comment.md (if it is not posted yet) and prereg-addendum-laptop.md before eig-smoke.

## Owner away

Set F, H, and Q in every shell call that uses them (a tool shell keeps no variables).

    F=$REPOS/humemai/mmdbbench/.notes/bench/repros/eix-import-gc-20261125b
    H=$REPOS/tae898/humem-ops
    Q=$REPOS/humemai/mmdbbench/.notes/bench/repros/laptop-night-queue-20261022

1. humem-tower status: laptop timed and compare2 idle. No open laptop claim (a compare2 claim does not show in the queue tool).
2. Preconditions (http 200, because uv resolves numpy online at the start; available memory >= 12 GiB = floor 8 + declared 4):

       (cd "$F" && sha256sum --quiet -c SHA256SUMS && sha256sum SHA256SUMS)
       curl -s -o /dev/null -w '%{http_code}\n' --max-time 15 https://pypi.org/simple/numpy/
       awk '/^MemAvailable/{printf "%.1f GiB\n", $2/1048576}' /proc/meminfo

3. Confine (dry run, then a transient user unit that holds until stopped):

       CONFINE_CPUS=0-3 "$H"/deploy/laptop/confine-desktop.sh --name code --name chrome --name claude
       systemd-run --user --unit=eig-confine --collect --setenv=CONFINE_CPUS=0-3 --setenv=PATH=~/.local/bin:/usr/bin:/bin "$H"/deploy/laptop/confine-desktop.sh --apply --name code --name chrome --name claude
       systemctl --user is-active eig-confine && journalctl --user -u eig-confine -n 15 --no-pager

4. queue_add (it prompts him): study="eix-import-gc-20261125b", out="eig-smoke", issue="ArcadeData/arcadedb-python#369", host="laptop", lane="compare1", cell_class="bw_heavy", memory_gb=4, note="laptop rehearsal, never a result"
5. Wait (background), then read. Smoke passes when STATUS says DONE, no cell failed, and the collector table has fewer lines in B than in A at 10000 vertices:

       timeout 3600 bash -c 'until grep -Eq "(DONE|FAIL|STALE) eix-import-gc-20261125b@eig-smoke" "$0"/STATUS.txt; do sleep 30; done' "$Q"
       grep eix-import-gc "$Q"/STATUS.txt; tail -n 40 "$F"/eig-smoke/analysis.txt

6. queue_add (prompts him again): the same call with out="eig-main", note="laptop timed study after a clean eig-smoke". eig-r2 only after a GRAY, INVALID, or WEAK eig-main.

## Owner back

    tail -n 3 "$F"/eig-main/log.txt; grep eix-import-gc "$Q"/STATUS.txt | tail -n 3

A. eig-main has a DONE or FAIL line (or nothing is queued): release the desktop.

       systemctl --user stop eig-confine
       journalctl --user -u eig-confine -n 15 --no-pager

B. It is still running or queued: stop claiming, stop the job, then release.

       (cd "$H" && uv run humemops worker drive drain)
       systemctl --user list-units 'humem-job-timed-*' --no-legend
       systemctl --user stop "$UNIT"                    # UNIT=<the one unit listed above>; none listed: nothing is running, skip
       systemctl --user stop eig-confine
       journalctl --user -u eig-confine -n 15 --no-pager

   Next away window: steps 1 to 3, `(cd "$H" && uv run humemops worker drive resume)`, delete "$Q"/state/eix-import-gc-20261125b@eig-main.DONE if the stop left one, queue the same out again (finished units are kept). Not tried: what the claim and queue_add say after a hand stop; read the answer.

If the confine unit was killed hard or a line says LEFT CONFINED: `"$H"/deploy/laptop/confine-desktop.sh --restore`, and run the widening command it prints.

## What confinement touches

sched_setaffinity on every thread of his own processes named code, chrome, and claude (to cores 0-3), and a record in ~/.local/state/humemops/confine/. No signal, nice value, sudo, or setting. The stop puts the saved affinities back. A program started from the desktop launcher during the window, and other programs (compositor, bar, terminals), are not moved.

## Estimates

From README.md, scaled from other phase times and not measured on these cores: eig-smoke 8 min, eig-main 125 min (cap 180), eig-r2 the same. The Worker's deadline is 12 h after the pass starts.
