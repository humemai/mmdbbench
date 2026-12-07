#!/usr/bin/env bash
# REMOVE WHEN: the pq-speed study is fetched and scored. PQ-OUT job: lane 2 (P cores 6,8). Started by ~/ab-2610/lanes/lane_queue.sh after jpype-glue (mini_driver.sh has the phases).
PQ_JOB=out exec bash "$(dirname "$0")/mini_driver.sh"
