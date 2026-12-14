#!/usr/bin/env bash
# Stage 1 of the probe (host side; run through quiet_build.sh NEED_GB=16 JOB_MEM_GB=17): builds the ArcadeDB native SERVER binary twice with the NIK from build.sh
# (--gc=serial control, --gc=parallel), same sources, same container, then wraps each binary in an ubuntu image (dynamic glibc build, entrypoint as the released image).
# Sources: ARCADEDB_REF (default: the commit that was HEAD when this probe was written), archived with git archive, so both arms and any rerun build the same tree.
# Last line: "NIK-PROBE-BUILD-DONE rc=N"
set -u; A=$(cd "$(dirname "$0")" && pwd); W=${NIK_WORK:-$HOME/build-scratch/nik/work-pgc-20261025}; IMG=nik-pgc-build:20261025
REPO=$HOME/repos/humemai/arcadedb-embedded-python; REF=arcadedata/arcadedb@sha256:fa4a4aa353986c5260a293ce1862842ea9a653d53336daed04f04c59b54e5dd1
SRC_REF=${ARCADEDB_REF:-cec5eb8a195778594b4cfd993558280ec185451a}
BASE=ubuntu:24.04@sha256:33ceb71981b602c1a7443a53469e4dba065f7503eab3078a2d7a57a2ab987517
fail() { echo "NIK-PROBE-BUILD-DONE rc=$1 ($2)"; exit "$1"; }
[ -f "$W/out/nik.ok" ] && [ -f "$W/out/smoke.ok" ] || fail 2 "toolchain stage (build.sh) not finished"
rm -rf "$W/arcadedb-src"; mkdir -p "$W/arcadedb-src"; git -C "$REPO" archive "$SRC_REF" | tar -x -C "$W/arcadedb-src" || fail 3 "git archive $SRC_REF"
git -C "$REPO" rev-parse "$SRC_REF" > "$W/out/arcadedb-src.sha"
docker run --rm --name nik-pgc-probe-build-$$ -m 19g --memory-swap 19g --cpuset-cpus 4,5,8-15 --user "$(id -u):$(id -g)" \
  -e HOME=/work/home -e W=/work -v "$W":/work -v "$A":/scripts:ro "$IMG" bash /scripts/probe_build_inner.sh || fail 4 "server native build ($(cat "$W/out/last_step" 2>/dev/null))"
# 2026-10-25: no `COPY --chmod` (this docker has no BuildKit; the probe died on it at 09:21): chmod on the host copy instead, as in ../graal-g1-20261024.
for arm in serial parallel; do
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
  docker build -q -t arcadedb:nikpgc-$arm "$C" >/dev/null || fail 6 "image $arm"
done
echo "NIK-PROBE-BUILD-DONE rc=0"
