#!/usr/bin/env bash
# chain.sh: wait for wave 1 to finish, then run the other waves one after another
cd "$(dirname "$0")"
while [ "$(grep -c 'QUEUE DONE' out/queue.log)" -lt 1 ]; do sleep 5; done
for w in 2 4 3 5; do
  python3 queue.py jobs-wave$w.txt 2
done
