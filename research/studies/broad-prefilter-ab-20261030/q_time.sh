#!/usr/bin/env bash
# q_time.sh: laptop night-queue entry (the queue runs scripts without arguments): parent f107a15d8e (A) vs merge 9b171025bb (B) of PR #10957. REMOVE WHEN run_ab.sh is removed.
exec bash "$(cd "$(dirname "$0")" && pwd)/run_ab.sh" f107a15d8e 9b171025bb
