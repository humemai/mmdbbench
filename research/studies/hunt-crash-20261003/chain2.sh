#!/usr/bin/env bash
cd "$(dirname "$0")"
while kill -0 308812 2>/dev/null; do sleep 10; done
for w in 8 7 6; do
  python3 queue.py jobs-wave$w.txt 2
done
