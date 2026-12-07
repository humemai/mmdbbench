# Queue archive tooling (2026-11-08)

Status: built and rehearsed on copies only. No live queue file, marker, runner or live tool was touched. Figures below are generated from the rehearsal outputs by script. Plan and parse rules: `research/notes-and-queue-reorg-proposal-20261108.md` (sections 3.1, 3.3, 4.1, 4.2).

## What was built

| file | what |
|---|---|
| `tools/queue_archive.py` | moves finished and retired lines, with their comment blocks, verbatim into a dated archive next to the queue file |
| `tools/queue_archive_rehearse.sh` | rehearsal on copies, prints PASS/FAIL rows, exit code = number of FAIL rows |
| `tools/queue_archive_rehearse_check.py` | helper of the rehearsal; also `probe` (one JSON of what the tools say) and `compare` (live swap check) |
| `tools/queue_status.py.new`, `.patch` | archive-aware `queue_status.py`, and `--pending` never prints nothing on an error |
| `tools/hygiene.py.new`, `.patch` | adds `archive_audit()` (archived lines whose marker is gone) to the audit text |
| `research/own-vector-results-digest-20261107.py.new`, `.patch` | the queue-state table also reads `MEASURE-QUEUE.archive-*.txt`; `OWNVEC_MQ` and `OWNVEC_RES` env overrides for rehearsals |

The `.new` files are complete files, built from these live files (sha256 prefix): `queue_status.py` 36fe6a720f22, `hygiene.py` 475cc25c1049, the digest generator dab621d5fdd9. If a live file has another hash now, do not swap its `.new`: apply the `.patch` with `patch -p0 --dry-run` first.

## Usage

Run from `.notes/bench`. Default is a dry run: counts, the inserted lines, the self-checks, and the sha256 of the file it read.

```
uv run --no-project python -I tools/queue_archive.py MEASURE-QUEUE.txt
uv run --no-project python -I tools/queue_archive.py repros/laptop-night-queue-20261022/queue.txt --archive-skipped
uv run --no-project python -I tools/queue_archive.py FILE ... --apply --expect-sha256 PREFIX
uv run --no-project python -I tools/queue_archive.py FILE --audit
```

- State comes from markers only. Heavy lane: `~/build-scratch/measure-queue/<name>.done|fail|stale` (`--marks DIR`). Timed lane: `state/<id>.DONE` and `skip/<id>` next to the file (`--state-dir`, `--skip-dir`). `DONE` wins over `skip`.
- Default moves `done` lines. `--archive-fail`, `--archive-stale` (heavy lane) and `--archive-skipped` (timed lane) add the others. `--keep-name NAME` never moves a line. These are judged decisions, never defaults. DECISIONS #266 B: the 26 skipped timed rows are held by skip markers (re-pin), not retired, so do not use `--archive-skipped` before the paper.
- The archive is `MEASURE-QUEUE.archive-YYYYMMDD.txt` or `queue.archive-YYYYMMDD.txt` next to the file (`--date`). Each run appends one section with its own dated header (`# ... archive DATE (appended HH:MM:SS by tools/queue_archive.py): N data lines moved ...`, source sha256, `--why` text). A section holds the blocks verbatim, in file order.
- Kept in the live file, byte for byte: pending lines and their blocks in the same order, the final newline, the mode, the file header (leading comments up to the last `name | MEASURE`, `MEASURE-QUEUE.txt:`, group or `# archive:` line), and every `# group N` comment (`regression_watch.py` anchors on `# group 2`). A kept line is also copied into the archive with its block.
- `--pointer-line '# archive: ...'` puts one pointer comment after the header (once; later runs keep it, because the line starts with `# archive:`). The text must hold no `N h` figure.
- Priority tags: `hygiene.py` gives a pending line the priority of the nearest preceding comment with P1 to P4 in its first 130 characters. Where archiving would change that for a pending line (timed lane: a skipped line that stays counts too, as hygiene counts it), the tool inserts one line `# Pn (group of NAME, DATE): ...` at the top of that line's own comment block, with the priority of the old nearest tagged comment. At the top, so that `verify_on_merge.sh` still climbs over it and the last two comment lines, which `queue_status.py` reads for an estimate, are unchanged. The inserted text has no `N h` figure, checked in code.
- Exit codes: 0 ok or nothing to move, 2 usage or unreadable or no final newline or `FILE.new` exists, 3 hash mismatch, 4 a self-check failed (nothing written).

## The compare-and-swap rule

1. Read the live bytes, hash them (H0), build everything in memory, run the self-checks (pending lines and order byte-identical, every pending priority identical by the hygiene rule, every data line in exactly one file, no line lost or invented as a multiset, final newline). Any failure: exit 4, nothing written.
2. `--expect-sha256` is checked first, even when there is nothing to move: a hash that differs from the dry run you read exits 3.
3. Write `FILE.new` (exclusive create, fsync). Hash the live file again: not H0, exit 3, `FILE.new` removed, nothing changed.
4. Append the section to the archive (fsync). Hash the live file once more: not H0, the appended section is cut off again (or the new archive removed), exit 3.
5. `chmod` of `FILE.new` to the live mode, then `os.replace(FILE.new, FILE)` (atomic; a runner keeps reading the old inode until its next pass).

The window between step 4's check and the `replace` is microseconds. Nothing locks the file: `verify_on_merge.sh`, `regression_watch.py` and one-off scripts write it without a lock.

## What it deliberately does not do

- It never touches a marker, `STATUS.txt`, a runner, a timer or a unit.
- It does not edit or shorten any comment, does not reorder lines, and does not decide fail or stale lines.
- A group header comment above a moved line moves with it, except `# group N` lines. It is not rebuilt: only a missing priority tag is replaced (one line), and the pointer line is optional.
- It does not read the archives for gating. The runners read only the live file. A line whose marker is deleted after archiving (re-armed) would never run: `--audit` and the patched `hygiene.py` list such lines, but only in sections this tool wrote (the manual 2026-11-06 archive holds lines that never ran and have no marker).
- It does not write `QUEUE.md`, does not move lines back, and does not add a lock.
- It refuses a file without a final newline (the runners skip the last line silently).

## Tool patches

- `queue_status.py`: `script_of` and `est_of_script` also read `queue.archive-*.txt` (so the "same script" estimate rules see archived siblings and archived skipped blocks, while only the live file makes rows; a comment block never crosses a file boundary); `prepared_not_queued()` also searches the archives (without this the unpatched tool lists archived studies as "prepared but not queued" for 3 days after their folder changes); the heavy-lane section of `QUEUE.md` gets one line with the number of archived lines.
- `queue_status.py --pending`: any exception prints `QUEUE-STATUS-ERROR <where> <exception type>` on stdout, the full message on stderr, and exits 1. The line is sanitized so that the gate's `grep -v -E 'vector-quant|bindings-ab|jvector-call'` cannot erase it (a failing line named `vector-quant-...` prints as `vector_quant-...`). The old tool printed nothing, which opens the `after=timed-deciding` gate.
- `hygiene.py`: `archive_audit()` plus one line in the audit text when archives exist. `queue_audit()` is unchanged: it needs no history, only the P tags that this tool keeps. Timed lane: hygiene counts skipped lines as pending, so the tool treats skipped lines that stay like pending ones for the tag rule; after `--archive-skipped` hygiene's pending and inversion counts drop.
- Digest generator: the "armed in MEASURE-QUEUE.txt" test reads the live file plus the archives.
- Not done here (not asked): the proposal's "Lane order" table in `QUEUE.md`.

## Rehearsal result

Rehearsal: queue_archive rehearsal 2026-11-08 01:30:16 KST archive date 2026-11-08, flags: heavy '' timed ''. Heavy lane, all done lines moved: 602 data lines, 52 pending, 543 moved ({done: 543}), kept without a flag: {fail: 6, stale: 1}; live file 934 to 96 lines and 325296 to 43611 bytes; 4 lines inserted (the pointer line plus the tag lines). With `--archive-fail --archive-stale` (550 moved): 86 lines, 39189 bytes. The proposal's 549 was the sum of done, fail and stale.

Timed lane, default flags (done only, the held skipped rows stay, DECISIONS #266 B): 159 data lines, 7 pending (the held skipped rows stay), 126 moved ({done: 126}); 362 to 99 lines and 71543 to 22356 bytes; 3 group comment lines kept and copied. Variant `--archive-skipped`, not for use before the paper: 152 moved, 30 lines, 8608 bytes. Estimates: digest `262f094f3629` and 58.83 h before and after, the same values as the proposal's re-measurement base.

The rehearsal printed 38 PASS, 0 FAIL (2 INFO rows). Criteria: syntax of every file under test, heavy pending names, order, bytes and priorities, untagged and inversion counts, final newline and mode, no line lost, the 2026-11-06 archive untouched, timed `--pending` identical, estimates identical, the group anchors, prepared-not-queued (the unpatched tool lists dozens of archived studies, the patched one none), old tool equals patched tool on unarchived files (rows, digest, pending, audit, `QUEUE.md`, digest table), the digest table after archiving, the gate with a broken input, `--audit` and `archive_audit` on a deleted marker, parity of the priority rule between `queue_archive.py` and `hygiene.py`, idempotence, same-day append, the pointer line, and the three compare-and-swap failure paths.

Run it again right before the live swap: `bash tools/queue_archive_rehearse.sh`. It copies the live files at that moment into `~/build-scratch/queue-archive-rehearsal` and ends with `TOTAL FAIL rows: 0`.

## Live swap procedure

Run from `.notes/bench`. Every step stops at the first failed check. Windows: not within 5 minutes of 09:30 KST (`regression-watch`), not Monday 10:00 KST (`hygiene.timer`).

0. One line to every session or agent that edits a queue file (`ListAgents`, `SendMessage`): which file, the window, re-read after. The hash check catches the writers you miss.
1. Save rollback copies and the baseline:
   ```
   D=$HOME/build-scratch/queue-swap-$(date +%Y%m%d-%H%M); mkdir -p $D
   cp -p MEASURE-QUEUE.txt MEASURE-QUEUE.archive-*.txt tools/queue_status.py tools/hygiene.py research/own-vector-results-digest-20261107.py repros/laptop-night-queue-20261022/queue.txt $D/
   { find . -maxdepth 1 -name 'MEASURE-QUEUE.archive-*.txt' -printf '%s %p\n'; find repros/laptop-night-queue-20261022 -maxdepth 1 -name 'queue.archive-*.txt' -printf '%s %p\n'; } > $D/archive-sizes.txt
   python3 -I tools/queue_status.py --pending > $D/pending-before.txt
   uv run --no-project python -I tools/queue_archive_rehearse_check.py probe $PWD > $D/probe-before.json
   ```
2. `bash tools/queue_archive_rehearse.sh` must end with `TOTAL FAIL rows: 0`.
3. Tool patches (the runner calls `python3 -I tools/queue_status.py --pending` every 600 s while a line waits on `after=timed-deciding`; `mv` is atomic, and you check the output at once):
   ```
   for f in tools/queue_status.py tools/hygiene.py research/own-vector-results-digest-20261107.py; do
     python3 -I -c 'import sys; compile(open(sys.argv[1]).read(), sys.argv[1], "exec")' $f.new && chmod --reference=$f $f.new && mv $f.new $f || break
   done
   python3 -I tools/queue_status.py --pending | diff - $D/pending-before.txt && echo pending-equal
   ```
   The compile uses the system `python3` on purpose: the runner uses it, and the rehearsal ran under the uv python. Then `uv run --no-project python -I tools/queue_archive_rehearse_check.py probe $PWD > $D/probe-tools.json` and `... compare $D/probe-before.json $D/probe-tools.json` (all PASS). If anything fails: roll back the tools (below).
4. Timed lane first (done rows only). `systemctl --user is-active regression-watch.service` must say inactive. Dry run, read it, apply with the hash it printed:
   ```
   F=repros/laptop-night-queue-20261022/queue.txt; ARGS="--pointer-line '# archive: finished studies are in queue.archive-*.txt (tools/queue_archive.py), skipped rows stay here; order and gates: CORES.md' --why 'notes and queue reorganization step 3'"
   eval uv run --no-project python -I tools/queue_archive.py $F $ARGS
   eval uv run --no-project python -I tools/queue_archive.py $F $ARGS --apply --expect-sha256 PREFIX
   ```
   Exit 3 means the file changed: dry-run again, apply again. Checks after: `uv run --no-project python -I tools/queue_archive_rehearse_check.py probe $PWD > $D/probe-queue.json`, then `compare $D/probe-before.json $D/probe-queue.json` (all PASS); `grep -c '^#[[:space:]]*group 2' $F` is 1; `tail -c1 $F | od -c` shows `\n`; `stat -c %a $F` equals the saved copy's; `queue_archive.py $F --audit` exit 0.
5. Heavy lane, the same way, `MEASURE-QUEUE.txt`, default flags (done only; add `--archive-stale` or `--archive-fail` only after you judged those lines, `ownvec-sift128-tier-p99` failed with rc=2 and is not archived by any rule). Preconditions: `systemctl --user is-active measure-queue` is active, the runner is inside a job (the last `measure-queue.out` line is a `start`, not an `end`), no `verify_on_merge` or insert script is running (`systemctl --user list-units --state=running | grep -i -E 'verify|insert'`). The file changes by itself every few minutes today: if the apply exits 3, dry-run and apply again. After: `compare` again (heavy pending names, order and priorities identical), `systemctl --user is-active measure-queue` still active, and no "an earlier line is pending again" in the runner log within the next 10 minutes.
6. Commit in `.notes`, explicit paths only: the two queue files, the new archives, the three tools, their `.patch` files, the digest generator, this note. `git show --stat`, and `git show --summary HEAD | grep 'mode change'` must print nothing (the pre-commit hook refuses 100755 to 100644). Remove the `.new` and `.patch` files of the tools you swapped.

Rollback (per file; keep the saved copies until the next day):

- Tools: `cp -p $D/queue_status.py tools/queue_status.py.new && chmod --reference=tools/queue_status.py tools/queue_status.py.new && mv tools/queue_status.py.new tools/queue_status.py` (same for the other two).
- A queue file: `cp -p $D/queue.txt $F.new && chmod --reference=$F $F.new && mv $F.new $F`, then cut the archive back to the size in `$D/archive-sizes.txt` (`truncate -s SIZE FILE`, or `rm` if the archive did not exist before). Lines other writers added after the swap are lost by the restore: `diff` the saved copy against the live file first and add them back.

## What the live swap must do by hand

- Choose the header and pointer wording, and whether fail and stale lines move.
- Swap the three tool files (step 3); the digest generator crashed once during the rehearsal on a live result row with `fresh_hit_rate` null (the running tier job), before any patch: unrelated to this work, but the generator cannot be re-run while such a row exists.
- Update the docs that state the old format (CORES.md "Scheduling rule", the proposal's step 3 and 4 counts, CHECKS.md row for the new tool and rehearsal).
- The runners need no restart. The other `.new` files in `tools/` (`openitems_compact.py.new`, `test_openitems_compact.py.new`) belong to another work package.

## Not verified

- The patched tools under the system `python3` the runner uses (3.14.4): the rehearsal ran under the uv python (3.12.13). Step 3 compiles them with `python3`.
- The real runner with the real gate: the gate was emulated with the runner's own pipeline (`python3`-style call, `grep -v -E`, `grep -q .`), not run by `measure_queue.sh`.
- A real concurrent writer (`verify_on_merge.sh`, `regression_watch.py`) during the swap: the two failure paths of the compare-and-swap were tested by forcing the hash check, not by a race.
- A running `night_queue.sh` pass across a swap (old inode behavior is taken from the proposal).
- Pins column and `--mini` ssh output of `QUEUE.md` (the Mini block is ignored in the comparison; no `repros/` study folders exist in the scratch trees, so pins read `none`).
- The digest generator: only the queue-state table (section 4) is compared, because the live result files keep changing under sections 1 to 3.
