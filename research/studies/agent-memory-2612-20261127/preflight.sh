#!/usr/bin/env bash
# preflight.sh: read-only checks on the IDLE mini, in the study folder, before the claims of humemai/mmdbbench#105 are queued:  bash preflight.sh
# It loads no engine and writes nothing in the study folder. FAIL: do not queue. Exit 0 no FAIL, 1 otherwise.
set -uo pipefail
cd "$(dirname "$0")" || exit 1
export PATH="$HOME/.local/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
set -a
# shellcheck source=config.env
. ./config.env
set +a
fails=0
ok() { echo "PASS $*"; }
warn() { echo "WARN $*"; }
bad() { echo "FAIL $*"; fails=$((fails + 1)); }
if sha256sum --quiet -c SHA256SUMS; then ok "SHA256SUMS ($(sha256sum SHA256SUMS | cut -d' ' -f1): the hash of the posted registration)"; else bad "files differ from SHA256SUMS"; fi
if bash -n run_ab.sh; then ok "bash -n run_ab.sh"; else bad "bash -n run_ab.sh"; fi
if grep -q '=PENDING' config.env; then bad "pins PENDING: $(grep '=PENDING' config.env | cut -d= -f1 | tr '\n' ' ')"; else ok "pins filled: $AM_VERSION engine $AM_ENGINE_BUILD"; fi
if uv run --no-project --python 3.12 python -I -B -c 'import sys
for n in ("study.py", "report.py", "am.py"):
    compile(open(n).read(), n, "exec")'; then ok "study.py report.py am.py compile"; else bad "a script does not compile (or uv is missing)"; fi
if (cd "$AM_BASE/data" 2>/dev/null && sha256sum --quiet -c "$OLDPWD/data.sha256"); then ok "study data in $AM_BASE/data"; else bad "study data missing or different in $AM_BASE/data (copy it from the laptop)"; fi
if (cd "$AM_DATA768" 2>/dev/null && sha256sum --quiet -c "$OLDPWD/base768.sha256"); then ok "base.npy of the 768-d set"; else bad "base.npy missing or different in $AM_DATA768"; fi
for l in smoke-native native smoke-jvm jvm; do [ ! -e "$l/FINAL" ] || bad "output folder $l is finished already"; done
free_gb="$(df -BG --output=avail "$HOME" | tail -1 | tr -dc '0-9')"
if [ "${free_gb:-0}" -ge 30 ]; then ok "free disk $free_gb GB"; else bad "free disk ${free_gb:-?} GB, wanted 30"; fi
[ "$(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2>/dev/null)" = 1 ] && ok "turbo off" || bad "turbo is not off"
[ "$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null)" = powersave ] && ok "governor powersave" || bad "governor is not powersave"
if jobs="$(systemctl --user list-units 'humem-job-*' --state=active --no-legend --plain 2>/dev/null)"; then
    if [ -z "$jobs" ]; then ok "no Worker job runs"; else warn "a Worker job runs (the claims wait behind it)"; fi
else
    warn "the Worker's job units cannot be listed from this shell"
fi
if [ "$fails" = 0 ]; then echo "PREFLIGHT OK"; else echo "PREFLIGHT FAILED: $fails"; exit 1; fi
