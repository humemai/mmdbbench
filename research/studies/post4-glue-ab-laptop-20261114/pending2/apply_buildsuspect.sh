#!/usr/bin/env bash
# REMOVE WHEN: README amendment 7 is applied and the study is finished.
# apply_buildsuspect.sh [apply | --check | --revert]: README amendment 7 (BUILD-SUSPECT in score.py, the canary-only mode in run_ab.sh, n_g_l1 in the unit sets of 394 and 398, get_candidate.sh --rebuild-of, get_published.sh), as PATCH 2: it applies AFTER amendment 6 (pending/apply_native_a.sh).
# Same rules as apply_native_a.sh: refuses while a process of this folder runs run_ab.sh, run_one.sh or post4_ab.py (a changed script under a running study); refuses when run_ab.sh, score.py, get_candidate.sh, estimate.py or dry.sh are not the post-amendment-6 files
# (buildsuspect.base.sha256) or when amendment 6 is not in README.md; builds in a temp folder (patch -p1, bash -n, compile), writes FILE.new next to each target and moves it over (modes kept), keeps the originals in pending2/backup/, refreshes SHA256SUMS (get_published.sh added).
# --check: everything in the temp folder, nothing changes. --revert: the reverse patch, get_published.sh removed, the README block removed by its markers, SHA256SUMS refreshed.
set -euo pipefail
P=$(cd "$(dirname "$0")" && pwd); H=$(dirname "$P"); MODE=${1:-apply}
die() { echo "apply_buildsuspect.sh: $*" >&2; exit 1; }
active() { local d c; for d in /proc/[0-9]*; do c=$({ tr '\0' ' ' < "$d/cmdline"; } 2> /dev/null) || continue; case $c in *"$H/"*) case $c in *run_ab.sh*|*run_one.sh*|*post4_ab.py*) echo "  active: $(printf '%s' "$c" | cut -c1-180)"; return 0;; esac;; esac; done; return 1; }
case $MODE in apply|--check|--revert) ;; *) die "usage: apply_buildsuspect.sh [apply|--check|--revert]";; esac
if active; then die "a run of this kit is active (above): apply after it has finished"; fi
W=$(mktemp -d "$P/.work.XXXXXX"); trap 'rm -rf "${W:?}"' EXIT
FILES="run_ab.sh score.py get_candidate.sh estimate.py dry.sh"
for f in $FILES README.md; do cp -a "$H/$f" "$W/$f"; done
[ "$MODE" != --revert ] || [ ! -f "$H/get_published.sh" ] || cp -a "$H/get_published.sh" "$W/get_published.sh"   # the reverse patch deletes it
[ "$(grep -c 'AMENDMENT6-BEGIN' "$H/README.md" || true)" = 1 ] || die "amendment 6 is not in README.md: apply pending/apply_native_a.sh first"
MARK=$(grep -c 'AMENDMENT7-BEGIN' "$H/README.md" || true)
if [ "$MODE" = --revert ]; then
  [ "$MARK" = 1 ] || die "amendment 7 is not in README.md: nothing to revert"
  (cd "$W" && patch -R -p1 -s < "$P/buildsuspect.patch") || die "the reverse patch does not apply (the files changed after the apply)"
  n=$(grep -n 'AMENDMENT7-BEGIN' "$W/README.md" | cut -d: -f1); m=$(grep -n 'AMENDMENT7-END' "$W/README.md" | cut -d: -f1); [ -n "$n" ] && [ -n "$m" ] && [ "$n" -le "$m" ] || die "README.md: the amendment 7 markers are not in order"
  [ -z "$(sed -n "$((n - 1))p" "$W/README.md")" ] && n=$((n - 1))
  sed -i "${n},${m}d" "$W/README.md"
else
  [ "$MARK" = 0 ] || die "amendment 7 is already in README.md"
  (cd "$H" && sha256sum -c --quiet "$P/buildsuspect.base.sha256") || die "run_ab.sh, score.py, get_candidate.sh, estimate.py or dry.sh are not the post-amendment-6 files (patch 1 not applied, or a file changed since this patch was made)"
  [ ! -e "$H/get_published.sh" ] || die "get_published.sh exists already"
  (cd "$W" && patch -p1 -s < "$P/buildsuspect.patch") || die "the patch does not apply"
  cat "$P/README-amendment7.md" >> "$W/README.md"
fi
for f in run_ab.sh dry.sh get_candidate.sh; do bash -n "$W/$f" || die "bash -n $f failed on the result"; done
[ ! -f "$W/get_published.sh" ] || bash -n "$W/get_published.sh" || die "bash -n get_published.sh failed"
( cd "$W" && uv run --no-project --python 3.12 python -I -c 'import sys
for f in sys.argv[1:]:
    compile(open(f).read(), f, "exec")' score.py estimate.py ) || die "compile() failed on the result"
[ "$MODE" != --check ] || { echo "apply_buildsuspect.sh --check: ok (nothing changed)"; exit 0; }
if [ "$MODE" = apply ]; then mkdir -p "$P/backup"; for f in $FILES README.md SHA256SUMS; do [ -e "$P/backup/$f" ] || cp -a "$H/$f" "$P/backup/$f"; done; fi
for f in $FILES README.md; do cp "$W/$f" "$H/$f.new"; chmod --reference="$H/$f" "$H/$f.new"; done
[ "$MODE" != apply ] || { cp "$W/get_published.sh" "$H/get_published.sh.new"; chmod +x "$H/get_published.sh.new"; }
for f in run_ab.sh dry.sh get_candidate.sh; do bash -n "$H/$f.new" || die "bash -n $f.new failed (the .new files are left for inspection)"; done
for f in $FILES README.md; do mv "$H/$f.new" "$H/$f"; done
if [ "$MODE" = apply ]; then mv "$H/get_published.sh.new" "$H/get_published.sh"; else rm -f "$H/get_published.sh"; fi
( cd "$H" && { awk '{print $2}' SHA256SUMS | grep -v '^get_published.sh$'; [ "$MODE" != apply ] || echo get_published.sh; } > .sums.list && sha256sum $(cat .sums.list) > SHA256SUMS.new && mv SHA256SUMS.new SHA256SUMS && rm -f .sums.list && sha256sum -c --quiet SHA256SUMS )
echo "apply_buildsuspect.sh $MODE: done at $(date '+%F %T'); SHA256SUMS refreshed."
