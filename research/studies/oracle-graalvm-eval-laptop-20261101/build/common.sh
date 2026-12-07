# sourced by build/02-oracle-image.sh. The engine/glue pin and the build container are those of native-e353330c5c (same as native-opt's build/02-arm.sh).
. $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/native-opt-ab-laptop-20261025/build/native-e353330c5c/common.sh   # B (native-e353330c5c dir), NWT, WANT_ENGINE, WANT_PY, ENGINE_VER, IMAGE, G (CE, overridden below)
H=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/oracle-graalvm-eval-laptop-20261101
. "$H/env.sh"
# Amendment 2026-11-01 (oracle/graal#14860): the bindings' pom initializes FfmKernels (a static final unbound downcall MethodHandle) at build time, which Oracle 25.0.4 cannot analyse.
# rt_init_pom WORKTREE writes WORKTREE/native/pom-rtinit.xml = native/pom.xml with FfmKernels moved from --initialize-at-build-time to --initialize-at-run-time (FastMode stays at build time: its value, the builder's
# -J-Dfastops.mode=1, is then frozen into the image as in the shipped wheel, so no isolate argument is needed). The anchor must be in pom.xml exactly once; the copy must differ by exactly one removed and two added lines.
RT_FFM=io.github.jbellis.jvector.vector.cnative.FfmKernels; RT_FAST=io.github.jbellis.jvector.vector.cnative.FastMode
rt_init_pom() {
  local src=$1/native/pom.xml dst=$1/native/pom-rtinit.xml old new c
  old="<buildArg>--initialize-at-build-time=$RT_FAST,$RT_FFM</buildArg>"
  new="<buildArg>--initialize-at-build-time=$RT_FAST</buildArg>"$'\n'"            <buildArg>--initialize-at-run-time=$RT_FFM</buildArg>"
  [ "$(grep -c -F -e "$old" "$src")" = 1 ] || { echo "anchor '$old' is not exactly once in $src" >&2; return 1; }
  c=$(<"$src"); printf '%s\n' "${c/"$old"/"$new"}" > "$dst"
  [ "$(grep -c -F -e "$old" "$dst")" = 0 ] && [ "$(grep -c -F -e "--initialize-at-run-time=$RT_FFM<" "$dst")" = 1 ] && [ "$(grep -c -F -e "--initialize-at-build-time=$RT_FAST<" "$dst")" = 1 ] \
    && [ "$(grep -c 'FfmKernels' "$dst")" = "$(grep -c 'FfmKernels' "$src")" ] && [ "$(diff "$src" "$dst" | grep -c '^[<>]')" = 3 ] || { echo "patched pom $dst failed its check" >&2; return 1; }
}
