#!/usr/bin/env bash
# REMOVE WHEN: the study (README.md here) is reported or dropped.
# make_inputs.sh: the generator of inputs/. Copies the protocol-audit round 3 client code (routes, constants, data loader, stubs, proto, the stdlib lean client) out of the archive
# ~/build-scratch/repros-archive/protocol-audit3-20261007.tar.zst into inputs/, after checking the archive's sha256, and writes inputs/INPUTS.sha256. Untimed, no network, no docker.
# The copy is pinned (SHA256SUMS lists it); the study never imports the benchmark harness or its lean_http.py. Re-run only to rebuild inputs/; then run make_sums.sh.
set -eu
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
[ "$(sha256sum < "$AUDIT_ARCHIVE" | cut -d' ' -f1)" = "$AUDIT_ARCHIVE_SHA" ] || { echo "audit archive sha256 differs from the pin: stop"; exit 1; }
rm -rf "$H/inputs.new"; mkdir -p "$H/inputs.new"
zstd -dc "$AUDIT_ARCHIVE" | tar -x -C "$H/inputs.new" --strip-components=1 \
  protocol-audit3-20261007/harness/common.py protocol-audit3-20261007/harness/routes.py protocol-audit3-20261007/harness/lean_http.py \
  protocol-audit3-20261007/harness/setup_data.py protocol-audit3-20261007/stubs protocol-audit3-20261007/proto protocol-audit3-20261007/REPORT.md
( cd "$H/inputs.new" && find . -type f ! -name INPUTS.sha256 | LC_ALL=C sort | xargs sha256sum > INPUTS.sha256 )
for f in harness/common.py harness/routes.py harness/lean_http.py harness/setup_data.py; do [ -s "$H/inputs.new/$f" ] || { echo "missing $f"; exit 1; }; done
rm -rf "$H/inputs"; mv "$H/inputs.new" "$H/inputs"
echo "inputs/ written: $(wc -l < "$H/inputs/INPUTS.sha256") files from audit archive $AUDIT_ARCHIVE_SHA"
