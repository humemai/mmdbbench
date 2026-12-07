#!/usr/bin/env bash
# REMOVE WHEN: the jvm-crossings-concurrency-ab-laptop-20261104 study is finished. pin.sh: the IDENTITY proof that this study still stands on TA-3's pins; read-only, untimed, no JVM, no database. Prints "identity ok" or exits 1.
#  (1) pinned.env here is byte-equal to ../jvm-readpath-glue-ab-laptop-20261103/pinned.env (the study reuses TA-3's pins, it does not make its own);
#  (2) the two wheels (TA-3's dl/a and dl/b) have the pinned sha256;
#  (3) PR 214's head on GitHub (gh pr view, read only) is still PR_HEAD: a moved head means BOTH this study and TA-3 need a re-pin, and this script stops instead of pinning another head. GitHub unreachable: says so and goes on (pin_check.py does the same).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
cmp -s "$H/pinned.env" "$H/../jvm-readpath-glue-ab-laptop-20261103/pinned.env" || { echo "pin.sh: pinned.env differs from TA-3's: stop (TA-3 re-pinned? then re-pin this study too)"; exit 1; }
[ "$(sha "$WHEEL_A")" = "$SHA_WHEEL_A" ] && [ "$(sha "$WHEEL_B")" = "$SHA_WHEEL_B" ] || { echo "pin.sh: a wheel is missing or changed: stop"; exit 1; }
head=$(gh pr view "$PR_NUM" -R "$PR_REPO" --json headRefOid -q .headRefOid 2> /dev/null)
if [ -z "$head" ]; then echo "pin.sh: GitHub unreachable: PR head not checked"
elif [ "$head" != "$PR_HEAD" ]; then echo "pin.sh: PR $PR_NUM head is $head, not the pinned $PR_HEAD: stop (TA-3's study and this one both need a re-pin; nothing is pinned to another head here)"; exit 1; fi
echo "identity ok: pinned.env equals TA-3's; wheels $SHA_WHEEL_A (A, main ${MAIN_SHA:0:10}) and $SHA_WHEEL_B (B, PR $PR_NUM head ${PR_HEAD:0:10}); PR head ${head:-unchecked}"
