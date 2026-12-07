#!/usr/bin/env bash
# The names of the running docker containers that are NOT this kit's own (cand-*), one per line. lanes.py guard() runs it as its `docker ps` (LANE_DOCKER_PS) so that a
# campaign cell or a foreign build refuses the start, but our own build containers do not refuse our own next stage. Exits with docker's status: the guard fails closed.
out=$(docker ps --format '{{.Names}}') || exit $?
printf '%s\n' "$out" | grep -v '^cand-' || true
