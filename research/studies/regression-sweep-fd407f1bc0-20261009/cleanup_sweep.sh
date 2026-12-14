#!/usr/bin/env bash
# cleanup_sweep.sh: remove leftover containers of this sweep (names sweep-fd40-*), each by its literal name.
for n in $(docker ps -a --filter 'name=sweep-fd40-' --format '{{.Names}}'); do docker rm -f -v "$n" >/dev/null 2>&1 && echo "cleanup: removed $n"; done
exit 0
