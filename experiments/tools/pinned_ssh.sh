#!/usr/bin/env bash
# The ssh program of `scp -S`, for the landing tools that read the bench host (land_stage.py, merge_fourarm_rows.py --pull). A plain scp
# starts the host's SFTP server on any core at normal priority, so a copy during a timed cell takes CPU from it. scp calls this as
# `<ssh options> -s -- HOST sftp`; this runs ssh with the same options and starts the same server on cores 18,19 at nice 19 instead.
# Anything else is refused: a call this script does not recognise never runs unpinned (humemai/mmdbbench#230).
set -euo pipefail
args=("$@")
n=${#args[@]}
if ((n < 4)) || [ "${args[n - 4]}" != -s ] || [ "${args[n - 3]}" != -- ] || [ "${args[n - 1]}" != sftp ]; then
    echo "pinned_ssh: not scp's request for the SFTP server (... -s -- HOST sftp), refusing to run unpinned: $*" >&2
    exit 255
fi
exec ssh "${args[@]:0:n-4}" -- "${args[n - 2]}" "exec taskset -c 18,19 nice -n 19 /usr/lib/openssh/sftp-server"
