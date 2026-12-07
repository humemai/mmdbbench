#!/usr/bin/env bash
# REMOVE WHEN: the bulk-update-delete-ab-laptop study is finished. pin.sh: regenerate SHA256SUMS atomically (tmp + mv): the two wheel copies (their pinned hashes, whether or not the copy exists yet), the pinned scripts and, when they exist, the two template pins.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
{ echo "$JVM_SHA  $JVM_FILE"; echo "$NATIVE_SHA  $NATIVE_FILE"
  ( cd "$H" && for f in bulk_ab.py bulk_gen.py tpl_build.py run_one.sh env.sh prep.sh template-jvm.sha256 template-native.sha256; do if [ -e "$f" ]; then sha256sum "$H/$f"; fi; done ); } > "$H/SHA256SUMS.tmp" && mv "$H/SHA256SUMS.tmp" "$H/SHA256SUMS" && echo "SHA256SUMS written ($(wc -l < "$H/SHA256SUMS") lines)"
