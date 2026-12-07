#!/bin/bash
# Runs the two steps sync-upstream.sh skips when the merge stops on conflicts.
# Reuses the script's own arrays and functions so the lists cannot drift.
set -e
PRE="$1"
eval "$(sed -n '1,/^# Show help/p' ./sync-upstream.sh | sed '$d')"
PROTECTED_SOURCE_REV="$PRE"
restore_protected_paths
prune_foreign_github_files
