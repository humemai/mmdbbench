"""REMOVE WHEN: the g1 regression (README.md here) is fixed. pr_line.py HEAD_SHA: writes results-final/SUMMARY.txt and ~/build-scratch/bindings-g1-regression-20261110/pr339-body-after.md (the old PR #339 body plus one section), every number read from the cell files of results-final."""
import glob, os, re, statistics, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__))
sha = sys.argv[1]
def vals(mode, tree, key):
    out = []
    for f in sorted(glob.glob(f"{H}/results-final/{mode}/{mode.rstrip('0123456789')}-{tree}*-r*.txt")):
        t = open(f).read()
        if "rc=0" not in t:
            continue
        m = re.search(r"\b" + key + r"=([0-9.]+)", t)
        if m:
            out.append(float(m.group(1)))
    return out
def med(mode, tree, key):
    return statistics.median(vals(mode, tree, key))
def n(mode, tree, key):
    return len(vals(mode, tree, key))
def micro(tree, name):
    out = []
    for f in sorted(glob.glob(f"{H}/results-final/micro/micro-{tree}*-r*.txt")):
        m = re.search(r"^MICRO " + re.escape(name) + r" median_ms=([0-9.]+)", open(f).read(), re.M)
        if m:
            out.append(float(m.group(1)))
    return statistics.median(out)
summ = subprocess.run([sys.executable, f"{H}/summarize.py", f"{H}/results-final/profile", f"{H}/results-final/micro", f"{H}/results-final/mem10", f"{H}/results-final/mem1"], capture_output=True, text=True).stdout
open(f"{H}/results-final/SUMMARY.txt", "w").write(summ)
g = {t: med("profile", t, "g1_per_call_ms") for t in "ABC"}
h10 = {t: med("mem10", t, "hwm_mib") for t in "ABC"}
a10 = {t: med("mem10", t, "hwm_above_base_mib") for t in "ABC"}
b10 = {t: med("mem10", t, "base_rss_mib") for t in "ABC"}
h1 = {t: med("mem1", t, "hwm_mib") for t in "ABC"}
a1 = {t: med("mem1", t, "hwm_above_base_mib") for t in "ABC"}
rx = micro("B", "_INT64_OVERFLOW.search(text)")
dumps_b, dumps_c = micro("B", "json_bulk_dumps(chunk)"), micro("C", "json_bulk_dumps(chunk)")
vet = micro("C", "json_bulk_dumps(chunk, vetted=True)")
body = open(os.path.expanduser("~/build-scratch/bindings-g1-regression-20261110/pr339-body-before.md")).read().rstrip("\n")
tail = "\n\n🤖 Generated with [Claude Code](https://claude.com/claude-code)"
assert body.endswith(tail.strip()), "the old body must end with the attribution line"
body = body[: -len(tail.strip())].rstrip("\n")
sec = f"""

## Update (the post1 glue A/B found a regression and a memory excess in the candidate that contains this PR)

The glue A/B of the released 26.11.1 JVM wheel (A) against candidate 3 (B) found `j_g1_cv`, the l2 Person load (dict rows `{{id, name, age, city}}`, 5,000 rows per `create_vertices` call), 1.307 times slower, and the peak RSS of the Java `float[]` vertex load (`j_l3d_cv`) 1.3 times higher. Cause of the first, from cProfile and a per-piece timing of one 5,000-row chunk: `_dumps_once` of #330 scanned the JSON text of every chunk with `_INT64_OVERFLOW` (a lookbehind and a 20-way alternation tried at every byte, no literal prefix), {rx:.1f} ms of a {g['B']:.0f} ms call, against {micro('B', '26.11.1 per-value loop (json_bulk_scalar_ok)'):.1f} ms for the per-value loop it replaced. This PR's source is the one that candidate ships (I merged #330 `7e81170` here, resolved as the integration branch resolves it), so the fix is on this branch.

Fix (head `{sha}`, Python only, no Java changed):

- The columns decide, in C, and the text is not scanned: `_rows_need_walk` takes the type census and screens each column of exact scalars (int range by `min` and `max`, UTF-8 form of the joined strs); both regexes are gone. The walk `_check_rows` is unchanged and is still the reference, so the first bad row still gives the old error text.
- `create_vertices` screens the whole input once (`screen_vertex_rows`, one chunk or several). A table of exact scalars is `vetted` and its chunks are written by `json_bulk_dumps(chunk, vetted=True)`, which is `json.dumps` and nothing else. A bad scalar anywhere still sends the whole input through the property-matrix path.
- Rows with vector columns cross in blocks of about 1 MiB of floats (`_VECTOR_BLOCK_FLOATS`, at least 512 rows), and the previous chunk's rest rows, text and matrices are released before the next chunk is built.

Measured on this laptop (cores 12-15, JVM 2 cpus and `-Xms480m` as in the glue study, one fresh process per cell, tree order rotated; `A` = 26.11.1, `B` = candidate 3, `C` = `B` with the two changed files; medians over the repetitions, from `repros/bindings-g1-regression-20261110/results-final/SUMMARY.txt` in my notes):

| figure | A | B | C | C / A |
|---|---|---|---|---|
| g1 wall per 5,000-row call (ms, {n('profile','A','g1_per_call_ms')} reps) | {g['A']:.1f} | {g['B']:.1f} | {g['C']:.1f} | {g['C'] / g['A']:.3f} |
| `json_bulk_dumps` of one chunk (ms, micro) | {micro('A', 'json_bulk_dumps(chunk)'):.2f} | {dumps_b:.2f} | {dumps_c:.2f} ({vet:.2f} vetted) | {dumps_c / micro('A', 'json_bulk_dumps(chunk)'):.2f} |
| vector load peak RSS, 10 calls of 10,000 rows (MiB, {n('mem10','A','hwm_mib')} reps) | {h10['A']:.0f} | {h10['B']:.0f} | {h10['C']:.0f} | {h10['C'] / h10['A']:.3f} |
| same, above the pre-load level (MiB) | {a10['A']:.0f} | {a10['B']:.0f} | {a10['C']:.0f} | {a10['C'] / a10['A']:.3f} |
| vector load peak RSS, one call of 10,000 rows (MiB, {n('mem1','A','hwm_mib')} reps) | {h1['A']:.0f} | {h1['B']:.0f} | {h1['C']:.0f} | {h1['C'] / h1['A']:.3f} |

Differential check of the fix against the 26.11.1 validation loop (copied from `tests/test_bulk_single_pass_validation.py`): 36,000 random and scalar-table row lists, same text or same exception as the reference, whole-input verdicts equal to candidate 3 case by case, and a vetted verdict never wrong. New tests: the regex pattern test is now a column-screen test over the same corpus, spies that a vetted table runs neither the census nor the walk per chunk, the block sizes of a vector load, `vector_width`, and the release of the previous chunk. I have not run the new tests that need a database; CI does.
"""
open(os.path.expanduser("~/build-scratch/bindings-g1-regression-20261110/pr339-body-after.md"), "w").write(body + sec + tail + "\n")
print(sec)
