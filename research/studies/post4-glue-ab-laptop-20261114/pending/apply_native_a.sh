#!/usr/bin/env bash
# REMOVE WHEN: README amendment 6 is applied and the study is finished.
# apply_native_a.sh [apply | --check | --revert]: README amendment 6, the native A arm = the CI-built post3 wheel (pending/native_a.patch for env.sh, prep.sh, run_ab.sh, PINS; pending/README-amendment6.md appended to README.md; SHA256SUMS refreshed).
# NEVER apply while a run of this kit is active: run_one.sh sources env.sh for every run, so a changed env.sh would change the A wheel of a study that is running. The script refuses (exit 1) when a process of this folder runs run_ab.sh, run_one.sh or post4_ab.py.
# Everything is built in a temporary folder first (patch -p1, sed, bash -n); each target is written as FILE.new next to it, checked with bash -n (scripts) and moved over (modes kept); nothing in the kit is touched when a step fails.
# --check: do all that in the temporary folder and report. --revert: the reverse patch on the current files, the README block removed by its markers, SHA256SUMS refreshed (README edits made after the apply stay).
set -euo pipefail
P=$(cd "$(dirname "$0")" && pwd); H=$(dirname "$P"); MODE=${1:-apply}
die() { echo "apply_native_a.sh: $*" >&2; exit 1; }
active() { local d c; for d in /proc/[0-9]*; do c=$({ tr '\0' ' ' < "$d/cmdline"; } 2> /dev/null) || continue; case $c in *"$H/"*) case $c in *run_ab.sh*|*run_one.sh*|*post4_ab.py*) echo "  active: $(printf '%s' "$c" | cut -c1-180)"; return 0;; esac;; esac; done; return 1; }
case $MODE in apply|--check|--revert) ;; *) die "usage: apply_native_a.sh [apply|--check|--revert]";; esac
if active; then die "a run of this kit is active (above): apply after the A/A study has finished"; fi
W=$(mktemp -d "$P/.work.XXXXXX"); trap 'rm -rf "$W"' EXIT
for f in env.sh prep.sh run_ab.sh PINS README.md; do cp -a "$H/$f" "$W/$f"; done
MARK=$(grep -c 'AMENDMENT6-BEGIN' "$H/README.md" || true)
if [ "$MODE" = --revert ]; then
  [ "$MARK" = 1 ] || die "amendment 6 is not in README.md: nothing to revert"
  (cd "$W" && patch -R -p1 -s < "$P/native_a.patch") || die "the reverse patch does not apply (the files changed after the apply)"
  n=$(grep -n 'AMENDMENT6-BEGIN' "$W/README.md" | cut -d: -f1); m=$(grep -n 'AMENDMENT6-END' "$W/README.md" | cut -d: -f1); [ -n "$n" ] && [ -n "$m" ] && [ "$n" -le "$m" ] || die "README.md: the amendment 6 markers are not in order"
  [ -z "$(sed -n "$((n - 1))p" "$W/README.md")" ] && n=$((n - 1))   # the blank line the apply put before the block
  sed -i "${n},${m}d" "$W/README.md"
  sed -i 's/^A and Z are the PyPI files (the NATIVE A and Z are the CI-built post3 wheel since Amendment 6, below);/A and Z are the PyPI files;/' "$W/README.md"
else
  [ "$MARK" = 0 ] || die "amendment 6 is already in README.md"
  (cd "$H" && sha256sum -c --quiet "$P/native_a.base.sha256") || die "env.sh, prep.sh, run_ab.sh or PINS changed since the patch was made: regenerate pending/native_a.patch"
  (cd "$W" && patch -p1 -s < "$P/native_a.patch") || die "the patch does not apply"
  [ "$(grep -c '^A and Z are the PyPI files;' "$W/README.md")" = 1 ] || die "README.md: the sentence of section 1 to extend was not found exactly once"
  sed -i 's/^A and Z are the PyPI files;/A and Z are the PyPI files (the NATIVE A and Z are the CI-built post3 wheel since Amendment 6, below);/' "$W/README.md"
  cat "$P/README-amendment6.md" >> "$W/README.md"   # the file starts with the blank line that separates it from the last amendment
fi
for f in env.sh prep.sh run_ab.sh; do bash -n "$W/$f" || die "bash -n $f failed on the result"; done
( . "$W/env.sh" 2> /dev/null; echo "result: native A = $A_NATIVE_NOTE; sha256 $SHA_A_native" ) 2> /dev/null || true
[ "$MODE" != --check ] || { echo "apply_native_a.sh --check: ok (nothing changed)"; exit 0; }
if [ "$MODE" = apply ]; then mkdir -p "$P/backup"; for f in env.sh prep.sh run_ab.sh PINS README.md SHA256SUMS; do [ -e "$P/backup/$f" ] || cp -a "$H/$f" "$P/backup/$f"; done; fi
for f in env.sh prep.sh run_ab.sh PINS README.md; do cp "$W/$f" "$H/$f.new"; chmod --reference="$H/$f" "$H/$f.new"; done
for f in env.sh prep.sh run_ab.sh; do bash -n "$H/$f.new" || { rm -f "$H"/*.new; die "bash -n $f.new failed"; }; done
for f in env.sh prep.sh run_ab.sh PINS README.md; do mv "$H/$f.new" "$H/$f"; done
( cd "$H" && sha256sum $(awk '{print $2}' SHA256SUMS) > SHA256SUMS.new && mv SHA256SUMS.new SHA256SUMS && sha256sum -c --quiet SHA256SUMS )
echo "apply_native_a.sh $MODE: done at $(date '+%F %T'); SHA256SUMS refreshed. Next: bash prep.sh A (unpacks the native A tree again, the sha256 marker sees the new wheel)."
