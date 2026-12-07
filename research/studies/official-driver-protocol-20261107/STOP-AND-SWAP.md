<!-- REMOVE WHEN: the v2 rerun (RERUN-v2.md) is reported or dropped. PREPARED 2026-11-08, NOT APPLIED. Paste into bash or zsh. -->
# Stop the invalid ab-jvm run and swap in the v2 lines
Order: queue edit first, stop second. The timer restarts the runner within 15 minutes and the runner reads `queue.txt` at its start; the running pass holds the old file open, so an atomic replace does not touch it.
```bash
Q=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/laptop-night-queue-20261022; S=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/official-driver-protocol-20261107; ID=official-driver-protocol-20261107
```
**0. Look (read-only).** Expect `RUNNER=<pid>`, `JOB=<pid> (run_ab.sh)`, `CONTAINER=odp-jvm`, `pins ok`: `bash $S/find-pids-v2.sh; tail -3 $Q/STATUS.txt; (cd $S && sha256sum -c --quiet SHA256SUMS && echo pins ok)`
**1. (a) Retire the ab-jvm line.** `night_queue.sh` leaves a line out when `skip/<folder>@<OUT>` exists (any content). Step 2 also turns the line into a comment, so a later `release.sh` (it removes this skip file) cannot bring it back.
`printf '%s\n' "RETIRED 2026-11-08: ab-native INVALID (Person.age drift), ab-jvm has the same flaw; replaced by ab-jvm-r2, see $S/RERUN-v2.md" > "$Q/skip/$ID@ab-jvm"`
**2. (c) Insert the three lines** (backup, `queue.txt.new` through `cp -p` so the mode is kept, checks, `mv`; the old line becomes a comment at the same place). Expect from `diff`: one line replaced by one comment plus three added lines; `stat` shows one mode for both files.
```bash
cd $Q && cp -p queue.txt queue.txt.pre-v2 && cp -p queue.txt queue.txt.new && n=$(grep -n -x "$ID OUT=ab-jvm UNIT=jvm" queue.txt | cut -d: -f1) && [ -n "$n" ] && [ "$(echo "$n" | wc -l)" = 1 ] && { head -n $((n-1)) queue.txt; echo "# RETIRED 2026-11-08 (RERUN-v2.md: ab-jvm carries the Person.age drift of ab-native, replaced by the v2 lines below) | $ID OUT=ab-jvm UNIT=jvm"; grep -v -E '^\s*(#|$)' $S/QUEUE-LINES-v2.txt; tail -n +$((n+1)) queue.txt; } > queue.txt.new
diff queue.txt queue.txt.new
test "$(wc -l < queue.txt.new)" = "$(( $(wc -l < queue.txt) + 3 ))" && test "$(tail -c1 queue.txt.new | od -An -c | tr -d ' ')" = '\n' && mv queue.txt.new queue.txt && stat -c '%a %n' queue.txt queue.txt.pre-v2
```
**3. (b) Stop the runner and the job.** TERM goes to the RUNNER pid only. `night_queue.sh` traps it, sends TERM to the job's process group (`kill -TERM -- -<job pgid>`: `run_ab.sh`, `uv`, the client), writes `STOPPED by signal` to `STATUS.txt`, exits 143. It writes no state file, so ab-jvm is not marked DONE. Never `pkill`, never match a process name.
```bash
R=$(bash $S/find-pids-v2.sh | sed -n 's/^RUNNER=//p'); echo "runner=$R"; [ -n "$R" ] && kill -TERM "$R"
for i in {1..60}; do kill -0 "$R" 2>/dev/null || break; sleep 2; done; kill -0 "$R" 2>/dev/null && echo "runner still alive: read STATUS.txt, do not escalate" || echo "runner gone"
tail -2 $Q/STATUS.txt; bash $S/find-pids-v2.sh
```
Expect `laptop-night STOPPED by signal`, then no RUNNER and no JOB. If `CONTAINER=odp-jvm` is still listed: `UNIT=jvm bash $S/server.sh stop` (the v2 legs need a fresh container; `run_ab_v2.sh` reuses a running one).
**4. (d) Check the runner took the first new line.** Start it now or wait for the timer: `systemctl --user start laptop-night-queue.service`
`grep -E ' (START|RUN|DONE|FAIL|STALE|PINCHECK)' $Q/STATUS.txt | tail -4`
Expect `laptop-night START deadline ..., queue N line(s)`, then `laptop-night RUN official-driver-protocol-20261107@ab-native-dry-v2`. `STALE` means `PINS` moved (a skip file was written for that id); `FAIL ... missing` means a typo in a line. After `DONE ...@ab-native-dry-v2` (no speed figure is read, only digests and counters):
```bash
cd $S && grep -a -E '^(answers differ|arm identity)' ab-native-dry-v2/weak.txt; grep -a -h -o '"cy.read1": "[0-9a-f]*"' ab-native-dry-v2/ab/*.txt | sort | uniq -c
grep -a -h -o '"age_reset": {[^}]*}' ab-native-dry-v2/ab/L.0.txt ab-native-dry-v2/ab/B.0.txt
```
Expect: no `answers differ` line, exactly one `cy.read1` digest line (same for `cy.read100`), `start_digest` equal to `seed_digest` with `resets: 0` for L.0, `resets` at least 1 and `end_digest` equal to `seed_digest` for B.0. `run_ab_v2.sh` applies the first check itself: `...@ab-native-r2` and `...@ab-jvm-r2` refuse to start (`FAIL rc=1`, reason in `$S/night.log`) when the dry is missing or invalid; to retry after a fix, `rm $Q/state/<id>.DONE`.
**5. (e) Roll back.** The old job resumes from the rounds on disk (finished runs are skipped). If a v2 line is running, stop it as in step 3 first. The `diff` shows what the restore drops: any other edit made to `queue.txt` since step 2.
```bash
cd $Q && diff queue.txt.pre-v2 queue.txt; cp -p queue.txt.pre-v2 queue.txt.new && mv queue.txt.new queue.txt
rm -f "$Q/skip/$ID@ab-jvm" "$Q/state/$ID@ab-native-dry-v2.DONE" "$Q/state/$ID@ab-native-r2.DONE" "$Q/state/$ID@ab-jvm-r2.DONE"; systemctl --user start laptop-night-queue.service
```
`client-v2/`, `run_ab_v2.sh`, `ab-native-dry-v2/` and any `*-r2` output stay on disk (rule 9).
