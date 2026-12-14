#!/usr/bin/env bash
# cleanup_sweep.sh: remove leftover containers of this sweep (names sweep-af98-*), each by its literal name.
for n in $(docker ps -a --filter 'name=sweep-af98-' --format '{{.Names}}'); do docker rm -f -v "$n" >/dev/null 2>&1 && echo "cleanup: removed $n"; done
exit 0
