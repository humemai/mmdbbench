#!/usr/bin/env bash
# REMOVE WHEN: the bulk-update-delete-ab-laptop study is finished. prebuild.sh: build both FULL templates (TPL_N = 1,000,000 documents each, untimed, cores 14,15), write the pins template-<wheel>.sha256 into this folder and refresh SHA256SUMS (pin.sh), so that the queue's
# first start finds them and builds nothing. Start it ONLY through quiet_build:
#   NEED_GB=8 JOB_MEM_GB=10 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./prebuild.sh > prebuild.log 2>&1
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs -d '\n' sha256sum | sha256sum | cut -d' ' -f1 ); }
for w in jvm native; do
  [ -s "$TPL_ROOT/$w/manifest.json" ] || bash "$H/build_template.sh" "$w" || { echo "prebuild: $w failed"; exit 1; }
  echo "$(th "$TPL_ROOT/$w/db")" > "$H/template-$w.sha256.tmp" && mv "$H/template-$w.sha256.tmp" "$H/template-$w.sha256" || exit 1
  echo "pin template-$w.sha256 = $(cat "$H/template-$w.sha256")"
done
bash "$H/pin.sh" && echo "prebuild ok"
