#!/usr/bin/env bash
# build.sh <new folder>: assembles the study folder of the new lane pilot of #164 as <new folder>/pilot164b-lanes-20261127: the files of study/ and, from the
# built study folder of the comparator rerun (the harness of the solo selection data), cell_driver.py, image_check.py, lane_runner.py, config.env and the frozen
# repo/. CMP_BUILT overrides that folder. Copies nothing to any other host.
set -euo pipefail
NOTES="$(cd "$(dirname "$0")" && pwd)"
CMP="${CMP_BUILT:-$HOME/build-scratch/cmp-rerun-b4/cmp-small-2612-s-20261125-b4}"
W="${1:?usage: build.sh <new folder>}"
D="$W/pilot164b-lanes-20261127"
test ! -e "$D"
(cd "$CMP" && sha256sum --quiet -c SHA256SUMS)
grep -qx 'COMMIT=e7ddfe6548b8acc020d476ad0053e1787cba54c4' "$CMP/config.env"
mkdir -p "$D"
for f in pilot_run.py cell_run.py probes.py judge.py targets.json order-smoke.json order.json run_ab.sh preflight.sh; do cp "$NOTES/study/$f" "$D/$f"; done
for f in cell_driver.py image_check.py lane_runner.py config.env; do cp "$CMP/$f" "$D/$f"; done
cp -a "$CMP/repo" "$D/repo"
find "$D" -name __pycache__ -type d -prune -exec rm -rf {} +
(cd "$D" && find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum >SHA256SUMS && sha256sum --quiet -c SHA256SUMS)
echo "built $D: $(wc -l <"$D/SHA256SUMS") files, sha256 of its SHA256SUMS $(sha256sum "$D/SHA256SUMS" | cut -c1-64)"
