#!/usr/bin/env bash
# Host driver (stage 0): makes sure the Liberica NIK tarball is on disk and matches its published sha1, builds the toolchain image, and runs build_inner.sh in a
# container (own -m 4g, cores 4,5,8-15, never 6,7): extracts the NIK as data, prints its version, smoke-tests --gc=serial and --gc=parallel with a HelloWorld GC loop.
# Launch (through the heavy-job wrapper): NEED_GB=4 JOB_MEM_GB=5 bash .../tools/quiet_build.sh bash .../nik-parallel-gc-20261025/build.sh > $W/logs/build.out 2>&1
# Last line: "NIK-BUILD-DONE rc=N step=..."
# The tarball is untrusted data: nothing from it runs on the host; inside the container only bin/javac and bin/native-image (and the images they produce) are executed.
set -u; A=$(cd "$(dirname "$0")" && pwd); W=${NIK_WORK:-$HOME/build-scratch/nik/work-pgc-20261025}; DL=${NIK_DL:-$HOME/build-scratch/nik/dl-25.0.2}
IMG=nik-pgc-build:20261025; NAME=nik-pgc-build-$$
# Liberica NIK 25.0.2+1 "standard" (JDK 25.0.2+13, GraalVM 25.0.2 = the native.graalvm.version pin of native/pom.xml), from the BellSoft release API (api.bell-sw.com/v1/nik/releases), 2026-10-25
NIK_URL='https://github.com/bell-sw/LibericaNIK/releases/download/25.0.2+1-25.0.2+13/bellsoft-liberica-vm-openjdk25.0.2+13-25.0.2+1-linux-amd64.tar.gz'
NIK_SHA1=84d00a3ce6e3990af631d7a94a2f7887b41849ce; NIK_SIZE=345583110
fail() { echo "NIK-BUILD-DONE rc=$1 step=$2"; exit "$1"; }
mkdir -p "$W/home" "$W/out" "$W/logs" "$DL"
if [ -e "$DL/nik.tar.gz" ]; then
  echo "$NIK_SHA1  $DL/nik.tar.gz" | sha1sum -c - >/dev/null 2>&1 || fail 2 "tarball-sha1-mismatch (not overwritten: $DL/nik.tar.gz)"
else
  [ -z "$(ls -A "$DL")" ] || fail 3 "download dir $DL is not empty"
  curl -fL --retry 3 -o "$DL/nik.tar.gz" "$NIK_URL" || fail 4 "download"
  [ "$(stat -c %s "$DL/nik.tar.gz")" = "$NIK_SIZE" ] && echo "$NIK_SHA1  $DL/nik.tar.gz" | sha1sum -c - >/dev/null 2>&1 || fail 5 "download-size-or-sha1"
fi
docker build -q -t "$IMG" "$A" || fail 1 "docker-build"
docker run --rm --name "$NAME" -m 4g --memory-swap 4g --cpuset-cpus 4,5,8-15 --user "$(id -u):$(id -g)" \
  -e HOME=/work/home -e W=/work -v "$W":/work -v "$DL":/dl:ro -v "$A":/scripts:ro "$IMG" bash /scripts/build_inner.sh
rc=$?
echo "NIK-BUILD-DONE rc=$rc step=$(cat "$W/out/last_step" 2>/dev/null)"; exit $rc
