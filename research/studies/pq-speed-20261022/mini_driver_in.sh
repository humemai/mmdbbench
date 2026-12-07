#!/usr/bin/env bash
# REMOVE WHEN: the pq-speed study is fetched and scored. PQ-IN job: lane 3 (E cores 12,13). Started by ~/ab-2610/lanes/lane_queue.sh after jvm-aot (mini_driver.sh has the phases).
PQ_JOB=in exec bash "$(dirname "$0")/mini_driver.sh"
