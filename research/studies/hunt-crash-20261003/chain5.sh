#!/usr/bin/env bash
cd "$(dirname "$0")"
while kill -0 1025703 2>/dev/null; do sleep 10; done
python3 queue.py jobs-wave12.txt 1
