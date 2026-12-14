#!/usr/bin/env bash
# Stage 1 of the Shenandoah probe (host side; the MEASURE-QUEUE line wraps it in quiet_build with NEED_GB=19 JOB_MEM_GB=19): builds the ArcadeDB native SERVER
# binary with the Shenandoah toolchain from build.sh, from the SAME ArcadeDB source commit as the G1 study (its out/arcadedb-src.sha, archived from that commit,
# not from HEAD), then wraps the binary in an ubuntu image `arcadedb:g1probe-shenandoah` (dynamic glibc build, like g1probe-serial / g1probe-g1).
# Last line: "SHEN-PROBE-BUILD-DONE rc=N"
set -u; A=$(cd "$(dirname "$0")" && pwd); P=$(cd "$A/.." && pwd); W=${SHEN_WORK:-$HOME/build-scratch/graal-shen/work}; G1W=${G1_WORK:-$HOME/build-scratch/graal-g1/work}; IMG=graal-shen-build:20261026
REPO=$HOME/repos/humemai/arcadedb-embedded-python; REF=arcadedata/arcadedb@sha256:fa4a4aa353986c5260a293ce1862842ea9a653d53336daed04f04c59b54e5dd1
BASE=ubuntu:24.04@sha256:33ceb71981b602c1a7443a53469e4dba065f7503eab3078a2d7a57a2ab987517
fail() { echo "SHEN-PROBE-BUILD-DONE rc=$1 ($2)"; exit "$1"; }
[ -f "$W/out/graalce.ok" ] && [ -f "$W/out/smoke.ok" ] && [ -f "$W/out/trufflepre.ok" ] && [ -f "$W/out/macro.ok" ] && [ -f "$W/out/shenlibs.ok" ] || fail 2 "toolchain build not finished (graalce/smoke/macro/trufflepre/shenlibs stamps in $W/out)"
SRC=$(cat "$G1W/out/arcadedb-src.sha" 2>/dev/null) && [ -n "$SRC" ] || fail 3 "no $G1W/out/arcadedb-src.sha (the G1 study's ArcadeDB source commit)"
git -C "$REPO" cat-file -e "$SRC^{commit}" || fail 3 "commit $SRC is not in $REPO"
# The Truffle mode must be the one the serial and G1 images were built with, else the arms differ in the ArcadeDB build itself.
G1MODE=$(cat "$G1W/out/polyglot-mode" 2>/dev/null) && [ -n "$G1MODE" ] || fail 3 "no $G1W/out/polyglot-mode"
[ "$G1MODE" = "$(cat "$W/out/polyglot-mode")" ] || echo "NOTE: truffle-precheck verdict of this toolchain ($(cat "$W/out/polyglot-mode")) differs from the G1 study ($G1MODE); building with $G1MODE like the G1 arms"
rm -rf "$W/arcadedb-src"; mkdir -p "$W/arcadedb-src"; git -C "$REPO" archive "$SRC" | tar -x -C "$W/arcadedb-src" || fail 3 "git archive $SRC"
echo "$SRC" > "$W/out/arcadedb-src.sha"
docker run --rm --name graal-shen-probe-build-$$ -m 19g --memory-swap 19g --cpuset-cpus 4,5,8-15 --user "$(id -u):$(id -g)" \
  -e HOME=/work/home -e W=/work -e SHEN_POLYGLOT="$G1MODE" -e SHEN_MODE=satb -v "$W":/work -v "$A":/scripts:ro -v "$P":/g1study:ro "$IMG" bash /scripts/probe_build_inner.sh || fail 4 "server native build ($(cat "$W/out/last_step" 2>/dev/null))"
arm=shenandoah; C=$W/ctx-$arm; rm -rf "$C"; mkdir -p "$C"; cp "$W/out/arcadedb-$arm" "$C/arcadedb"; chmod 0755 "$C/arcadedb"
cid=$(docker create "$REF") && docker cp "$cid:/home/arcadedb/config" "$C/config" && docker rm -v "$cid" >/dev/null || fail 5 "config extract"
cat > "$C/Dockerfile" <<DEOF
FROM $BASE
RUN mkdir -p /home/arcadedb/bin /home/arcadedb/databases /home/arcadedb/backups /home/arcadedb/replication /home/arcadedb/log && chown -R 1000:1000 /home/arcadedb
COPY --chown=1000:1000 config /home/arcadedb/config
COPY --chown=1000:1000 arcadedb /home/arcadedb/bin/arcadedb
WORKDIR /home/arcadedb
USER 1000:1000
ENTRYPOINT ["/home/arcadedb/bin/arcadedb", "-Duser.home=/home/arcadedb", "-Dorg.jline.terminal.dumb=true", "-Djava.util.logging.config.file=/home/arcadedb/config/arcadedb-log.properties"]
DEOF
docker build -q -t arcadedb:g1probe-$arm "$C" >/dev/null || fail 6 "image $arm"
echo "SHEN-PROBE-BUILD-DONE rc=0"
