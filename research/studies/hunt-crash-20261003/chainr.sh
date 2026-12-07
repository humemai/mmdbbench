#!/usr/bin/env bash
cd "$(dirname "$0")"
while ps -eo args | grep -q "[q]ueue.py.*jobs-r1"; do sleep 10; done
python3 queue.py jobs-r5.txt 2
