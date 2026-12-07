#!/usr/bin/env bash
# Build the jar outside any timed run and write config.env and data.sha256.
set -euo pipefail
B="$HOME/build-scratch/tv275-20261202"
K="$HOME/repos/humemai/mmdbbench/.notes/bench/repros/tv275-tiersize-20261202"
C=c6cf1d25b510c3da9723f4d91b76d4860caf4613
J="$HOME/build-scratch/tv12b/jdk25"
mkdir -p "$B"
[ -d "$B/src" ] || git -C "$HOME/repos/humemai/tiervec" worktree add -q --detach "$B/src" "$C"
[ "$(git -C "$B/src" rev-parse HEAD)" = "$C" ]
[ -z "$(git -C "$B/src" status --porcelain)" ]
rm -rf "$B/classes"
mkdir -p "$B/classes"
mapfile -t files < <(find "$B/src/src/main/java" "$B/src/src/bench/java" -name '*.java' | sort)
"$J/bin/javac" -J-Xmx1g -d "$B/classes" --add-modules jdk.incubator.vector "${files[@]}" "$K/TierSizes.java"
[ ! -d "$B/src/src/main/resources" ] || cp -r "$B/src/src/main/resources/." "$B/classes/"
"$J/bin/jar" --create --file "$B/tiersizes.jar" -C "$B/classes" .
(cd "$HOME" && sha256sum "$HOME/build-scratch/tv217m/dbpedia768/"{meta.properties,vectors.f32,queries.f32} \
    "$HOME/build-scratch/tv12b/data/dbpedia/"{meta.properties,vectors.f32,queries.f32}) >"$K/data.sha256"
{
    printf '# written by tv275-pin.sh, not by hand\nTS_COMMIT=%s\nTS_JDK=%s\n' "$C" "$J"
    printf 'TS_JAR=%s\nTS_JAR_SHA256=%s\n' "$B/tiersizes.jar" "$(sha256sum "$B/tiersizes.jar" | cut -d' ' -f1)"
    printf 'TS_DB768=%s\nTS_DB1536=%s\n' "$HOME/build-scratch/tv217m/dbpedia768" "$HOME/build-scratch/tv12b/data/dbpedia"
} >"$K/config.env"
cp "$HOME/build-scratch/tv275-pin.sh" "$K/pin.sh"
echo "jar built: $(cat "$K/config.env")"
