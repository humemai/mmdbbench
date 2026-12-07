#!/usr/bin/env bash
# wrap.sh JAVA_FILE LIBDIR JDK OUT_BASE [args...]: run1.sh, then canon.py on OUT_BASE.txt (the 2026-10-10 additions). Same arguments, exit code and files as run1.sh.
S=$(cd "$(dirname "$0")" && pwd)
"$S/run1.sh" "$@"; rc=$?
python3 -I "$S/canon.py" "$4.txt" 2>/dev/null
exit $rc
