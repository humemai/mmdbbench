#!/usr/bin/env bash
cd "$(dirname "$0")"
while kill -0 756640 2>/dev/null; do sleep 10; done
python3 queue.py jobs-wave11.txt 2
