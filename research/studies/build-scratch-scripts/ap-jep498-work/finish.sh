#!/usr/bin/env bash
# finish.sh: wait for the temporary Windows loop run, write the "Windows proof" section of PR #94 from the numbers in the job logs,
# and delete the temporary branch when every fixed leg ran with 0 failures. Everything it prints also goes to final-report.txt.
set -u
R=ArcadeData/arcadedb-python; PR=94; LOOP=40301549781; NATIVE=40301477031; JVM=40301476995
W=$BUILD_SCRATCH/ap-jep498-work; WT=$BUILD_SCRATCH/ap-native-jep498
st() { gh run view "$1" --repo $R --json status,conclusion -q '.status+" "+(.conclusion//"-")' 2>/dev/null; }
until [[ "$(st $LOOP)" == completed* ]]; do sleep 120; done
for i in $(seq 1 90); do [[ "$(st $NATIVE)" == completed* && "$(st $JVM)" == completed* ]] && break; sleep 120; done
: > $W/loop-results.txt
for j in $(gh run view $LOOP --repo $R --json jobs -q '.jobs[] | select(.name|startswith("Loop")) | .databaseId'); do
    name=$(gh run view $LOOP --repo $R --json jobs -q ".jobs[] | select(.databaseId==$j) | .name + \" (job $j, \" + (.conclusion//\"-\") + \")\"")
    line=$(gh run view --job $j --repo $R --log 2> /dev/null | grep -a 'RESULT' | sed 's/^.*RESULT/RESULT/' | tail -1)
    echo "$name | ${line:-no RESULT line}" >> $W/loop-results.txt
done
{
    echo "loop run $LOOP: $(st $LOOP)"; echo "Test native run $NATIVE: $(st $NATIVE)"; echo "Test JVM run $JVM: $(st $JVM)"
    gh run view $LOOP --repo $R --json jobs -q '.jobs[] | "\(.databaseId) \(.name) \(.status) \(.conclusion)"'
    cat $W/loop-results.txt
} > $W/final-report.txt
python3 - "$W" "$LOOP" "$NATIVE" "$JVM" "$(st $NATIVE)" "$(st $JVM)" > $W/section.md 2> $W/section.err <<'PY'
import re, sys
w, loop, native, jvm, nst, jst = sys.argv[1:7]
rows = []
for line in open(f"{w}/loop-results.txt"):
    m = re.search(r"RESULT (\S+): iterations=(\d+) repeats=(\d+) test_runs=(\d+) failures=(\d+)", line)
    if m:
        rows.append((m.group(1), *map(int, m.groups()[1:])))
fixed = [r for r in rows if r[0].startswith("fixed")]
ctrl = [r for r in rows if r[0].startswith("control")]
if len(fixed) < 4:
    sys.exit("fewer than 4 fixed legs have a RESULT line")
out = [
    f"Temporary workflow on the branch `tmp-native-win-loop` (no PR, deleted after the run), run {loop}: it builds the Windows native image and wheel from this branch (GraalVM CE 25.4.4.1.1, MSVC, engine 26.10.2), installs the wheel with `uv run --with` and loops. Each iteration starts a new pytest process (default fd capture) for `test_redirecting_fd_1_and_2_leaves_the_database_files_clean`, `test_redirect_with_the_console_off_sends_nothing_to_the_redirect_target` and `test_console_log_can_be_turned_off` on Windows, with `ARCADEDB_REDIRECT_REPEATS` repeats of the create, build, close, reopen and query cycle per child.",
    "",
]
for name, it, rep, runs, fail in fixed:
    out.append(f"- {name}: {it} iterations at {rep} repeat(s) per child ({runs} test runs), {fail} failures")
fi = sum(r[1] for r in fixed); fr = sum(r[3] for r in fixed); ff = sum(r[4] for r in fixed)
out += ["", f"With the fix: {fi} iterations ({fr} test runs), {ff} failures."]
for name, it, rep, runs, fail in ctrl:
    out.append(f"Control, the Windows wheel of release run 40291551544 (tag 26.11.1.dev1, no fix) under the same tests: {it} iterations at {rep} repeats per child ({runs} test runs), {fail} failures.")
out += ["", f"CI of this PR: Test native run {native}: {nst.split()[-1]}; Test JVM run {jvm}: {jst.split()[-1]}."]
print("\n".join(out))
PY
ok=0
if [ -s $W/section.md ]; then
    gh api repos/$R/pulls/$PR --jq .body > $W/body-cur.md
    python3 - "$W" <<'PY'
import sys
w = sys.argv[1]
cur = open(f"{w}/body-cur.md").read()
ph = "Filled in below when the Windows loop has run."
assert ph in cur
open(f"{w}/body-new.md", "w").write(cur.replace(ph, open(f"{w}/section.md").read().strip()))
PY
    gh api -X PATCH repos/$R/pulls/$PR -F body=@$W/body-new.md > /dev/null && echo "PR body updated" >> $W/final-report.txt
    grep -q 'With the fix: .* 0 failures' $W/section.md && [[ "$(st $LOOP)" == "completed success" ]] && ok=1
else
    echo "PR body NOT updated: $(cat $W/section.err)" >> $W/final-report.txt
fi
if [ $ok = 1 ]; then
    git -C $WT checkout -q native-jep498-warning && git -C $WT push -q origin --delete tmp-native-win-loop && git -C $WT branch -q -D tmp-native-win-loop && echo "temp branch tmp-native-win-loop deleted (remote and local)" >> $W/final-report.txt
else
    echo "temp branch tmp-native-win-loop NOT deleted (a leg failed, was missing, or the run did not succeed)" >> $W/final-report.txt
fi
echo "PR head: $(gh api repos/$R/pulls/$PR --jq .head.sha)" >> $W/final-report.txt
echo DONE >> $W/final-report.txt
