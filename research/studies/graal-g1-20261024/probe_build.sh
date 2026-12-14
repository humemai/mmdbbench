#!/usr/bin/env bash
# Stage 1 of the probe (host side; run through quiet_build.sh NEED_GB=16 JOB_MEM_GB=17): builds the ArcadeDB native SERVER binary twice with the toolchain
# from build.sh (--gc=serial control, --gc=G1), same sources, same container, then wraps each binary in an ubuntu image (dynamic glibc build).
# Last line: "G1-PROBE-BUILD-DONE rc=N"
# 2026-10-25: no `COPY --chmod` in the wrapper Dockerfile (this docker has no BuildKit: the NIK probe died on it at 09:21); chmod on the host, COPY keeps the mode.
set -u; A=$(cd "$(dirname "$0")" && pwd); W=${G1_WORK:-$HOME/build-scratch/graal-g1/work}; IMG=graal-g1-build:20261024
REPO=$HOME/repos/humemai/arcadedb-embedded-python; REF=arcadedata/arcadedb@sha256:fa4a4aa353986c5260a293ce1862842ea9a653d53336daed04f04c59b54e5dd1
BASE=ubuntu:24.04@sha256:33ceb71981b602c1a7443a53469e4dba065f7503eab3078a2d7a57a2ab987517
fail() { echo "G1-PROBE-BUILD-DONE rc=$1 ($2)"; exit "$1"; }
[ -f "$W/out/graalce.ok" ] && [ -f "$W/out/smoke.ok" ] && [ -f "$W/out/trufflepre.ok" ] && [ -f "$W/out/macro.ok" ] || fail 2 "toolchain build not finished (graalce/smoke/macro/trufflepre stamps)"
rm -rf "$W/arcadedb-src"; mkdir -p "$W/arcadedb-src"; git -C "$REPO" archive HEAD | tar -x -C "$W/arcadedb-src" || fail 3 "git archive"
git -C "$REPO" rev-parse HEAD > "$W/out/arcadedb-src.sha"
docker run --rm --name graal-g1-probe-build-$$ -m 19g --memory-swap 19g --cpuset-cpus 4,5,8-15 --user "$(id -u):$(id -g)" \
  -e HOME=/work/home -e W=/work -e G1_POLYGLOT="${G1_POLYGLOT:-}" -v "$W":/work -v "$A":/scripts:ro "$IMG" bash /scripts/probe_build_inner.sh || fail 4 "server native build ($(cat "$W/out/last_step" 2>/dev/null))"
for arm in serial g1; do
  C=$W/ctx-$arm; rm -rf "$C"; mkdir -p "$C"; cp "$W/out/arcadedb-$arm" "$C/arcadedb"; chmod 0755 "$C/arcadedb"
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
done
echo "G1-PROBE-BUILD-DONE rc=0"
