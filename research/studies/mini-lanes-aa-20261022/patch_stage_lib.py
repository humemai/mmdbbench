#!/usr/bin/env python3
"""patch_stage_lib.py PATH: add hold_calib() to a copy of ~/ab-2610/lib/stage_lib.sh and call it in prelude() (the whole change to the stage queue). Idempotent.
REMOVE WHEN: the mini lanes A/A result is read (README.md here, "Queue change and undo"). Writes PATH atomically (tmp + rename) after bash -n passed."""
import os, subprocess, sys, tempfile
p = sys.argv[1]
s = open(p).read()
if "hold_calib" in s:
    print("already patched"); sys.exit(0)
fn = '''hold_calib() { # 2026-10-22: the mini-lanes A/A calibration (repros/mini-lanes-aa-20261022) runs between qMA02 and qMA03. Its driver owns conf/hold-calib-aa (content = its PID);
  # the first stage to reach prelude() waits while that file exists and that PID lives (max 10 h). The driver removes the file in its EXIT trap. Undo: rm conf/hold-calib-aa.
  local h="$AB/conf/hold-calib-aa" t0=$SECONDS
  [ -e "$h" ] || return 0
  say "$ID: held by conf/hold-calib-aa (the mini-lanes A/A calibration runs first; undo: rm the file)"
  while [ -e "$h" ] && [ -d "/proc/$(cat "$h" 2>/dev/null || echo 0)" ] && [ $((SECONDS - t0)) -lt 36000 ]; do sleep 30; done
  say "$ID: hold over after $((SECONDS - t0)) s ($([ -e "$h" ] && echo "file still there: driver gone or timeout" || echo "file removed"))"
}

'''
a = "prelude() { # prelude:"
b = '  deadline_passed && { say "$ID SKIP: AB_DEADLINE passed"; return 1; }\n  wait_alone || return 1\n'
assert s.count(a) == 1 and s.count(b) == 1, "stage_lib.sh is not the expected text"
s = s.replace(a, fn + a).replace(b, b.replace("  wait_alone", "  hold_calib\n  wait_alone"))
tmp = tempfile.NamedTemporaryFile("w", dir=os.path.dirname(os.path.abspath(p)), prefix=".stage_lib.", delete=False)
tmp.write(s); tmp.close()
if subprocess.run(["bash", "-n", tmp.name]).returncode != 0:
    os.unlink(tmp.name); sys.exit("bash -n failed, nothing changed")
os.chmod(tmp.name, os.stat(p).st_mode & 0o777); os.replace(tmp.name, p); print("patched", p)
