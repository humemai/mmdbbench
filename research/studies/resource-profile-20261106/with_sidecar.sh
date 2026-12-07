#!/usr/bin/env bash
# REMOVE WHEN: the resource-profile standard (PROPOSAL.md) is adopted and moved into tools/, or dropped.
# with_sidecar.sh OUTDIR DBDIR -- COMMAND...
# Runs COMMAND exactly as given (same stdin, stdout, stderr, environment, exit status), starts resource_sidecar.py on its pid, lets the
# sidecar end when the command's process tree has gone, and writes OUTDIR/sidecar.jsonl, OUTDIR/sidecar.summary (one SIDECAR line),
# OUTDIR/sidecar.err and OUTDIR/command.rc. The summary line also goes to stderr as `SIDECAR ...` unless SIDECAR_QUIET=1 (it starts with
# SIDECAR, never RESULT or CHECK, so no study parser reads it). DBDIR may be "-" for no disk walk.
# Env: SIDECAR_CPU (default 15; the sidecar pins itself, so this script never calls taskset), SIDECAR_INTERVAL (default 1),
#      SIDECAR_JCMD=1 (heap via jcmd, untimed profile runs only), SIDECAR_PY (default "uv run --no-project python -I").
# Put it AROUND the study's own launcher, outside any timing: `with_sidecar.sh "$f.sc" "$dbdir" -- "$H/run_one.sh" "$u" "$s" > "$f.txt" 2>&1`.
set -u
[ $# -ge 4 ] && [ "$3" = "--" ] || { echo "usage: with_sidecar.sh OUTDIR DBDIR -- COMMAND..." >&2; exit 64; }
OUT=$1; DB=$2; shift 3
H=$(cd "$(dirname "$0")" && pwd); mkdir -p "$OUT" || exit 65
PY=${SIDECAR_PY:-"uv run --no-project python -I"}
"$@" 0<&0 &            # explicit stdin: a background job of a non-interactive shell would get /dev/null
CMD=$!
ARGS=(--out "$OUT/sidecar.jsonl" --interval "${SIDECAR_INTERVAL:-1}" --cpu "${SIDECAR_CPU:-15}")
[ "$DB" != "-" ] && ARGS+=(--dbdir "$DB")
[ "${SIDECAR_JCMD:-0}" = 1 ] && ARGS+=(--jcmd)
# cd /tmp: uv reads the working directory's config; the sidecar needs none
( cd /tmp && exec $PY "$H/resource_sidecar.py" "$CMD" "${ARGS[@]}" ) 2> "$OUT/sidecar.err" &
SC=$!
trap 'kill -TERM "$CMD" 2>/dev/null' INT TERM
wait "$CMD"; RC=$?
echo "$RC" > "$OUT/command.rc"
# the sidecar sees the command's pid gone and ends by itself after its final disk reading; the deadline is only a safety net
for _ in $(seq 1 150); do kill -0 "$SC" 2>/dev/null || break; sleep 0.1; done
kill -0 "$SC" 2>/dev/null && { kill -TERM "$SC" 2>/dev/null; sleep 1; kill -KILL "$SC" 2>/dev/null; }
wait "$SC" 2>/dev/null
if [ -s "$OUT/sidecar.jsonl" ]; then ( cd /tmp && $PY "$H/resource_sidecar.py" --summarize "$OUT/sidecar.jsonl" --csv "$OUT/sidecar.csv" ) > "$OUT/sidecar.summary" 2>> "$OUT/sidecar.err"; else echo "SIDECAR samples=0" > "$OUT/sidecar.summary"; fi
[ "${SIDECAR_QUIET:-0}" = 1 ] || cat "$OUT/sidecar.summary" >&2
exit "$RC"
