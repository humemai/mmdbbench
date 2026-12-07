"""Build the datastax/jvector#863 comment from r21.tsv and r25.tsv (parse863.py output); prints checks to stderr, the body to stdout."""
import csv
import sys

BASE, HEAD = "c87c4a84", "cc08c2b4"
RUN25, RUN21 = "46530534587", "46530651088"
PROGRAM = "https://github.com/humemai/tiervec/blob/e14f7327267b498433f6fa1f7145f96bb853cf1d/research/250-jvector-lost-rows/JvLostRows.java"


def load():
    rows = {}
    for f in ("r21.tsv", "r25.tsv"):
        with open(f) as fh:
            for r in csv.DictReader(fh, delimiter="\t"):
                jdk = r["jdk"].split(".")[0]
                rows[(jdk, r["jvector"], r["seed"], r["cleanupArg"], r["label"])] = r
    return rows


def n(x):
    return f"{int(x):,}"


def main():
    rows = load()
    assert len(rows) == 36, len(rows)
    assert all(r["summaryCheck"] == "ok" for r in rows.values())
    assert all(r["checkpoints"] == "16" for r in rows.values())
    seeds = ["1", "2", "3"]
    after = lambda jdk, c, s: rows[(jdk, c, s, "true", "CLEANUP")]
    plain = lambda jdk, c, s: rows[(jdk, c, s, "false", "CHECKPOINT")]
    worst_keys = ["lostWorst", "recallLowest", "allUnreachMost", "l0UnreachMost", "upperUnreachMost"]
    # checks behind each sentence of the comment
    for s in seeds:
        for c in (BASE, HEAD):
            for k in worst_keys:
                assert after("21", c, s)[k] == after("25", c, s)[k], (s, c, k)
            for k in ("lostWorst", "recallLowest"):
                assert plain("21", c, s)[k] == plain("25", c, s)[k], (s, c, k)
    sum_diff = max(abs(int(r21["lostSum"]) - int(rows[("25",) + key[1:]]["lostSum"]))
                   for key, r21 in rows.items() if key[0] == "21")
    head_unreach = [int(after(j, HEAD, s)["allUnreachMost"]) for j in ("21", "25") for s in seeds]
    assert head_unreach == [0] * 6, head_unreach
    for s in seeds:
        for j in ("21", "25"):
            for k in ("lostWorst", "recallLowest", "worstAt"):
                assert plain(j, BASE, s)[k] == plain(j, HEAD, s)[k], (s, j, k)
    # the PR's churn table, "this PR" rows (copied from the PR body): seeds 1 and 3 exact, seed 2 inside the ranges for lost and recall
    pr_table = {"1": ("376", "0.9480", "1690"), "3": ("249", "0.9560", "1528")}
    for jj in ("21", "25"):
        for s, (lw, rl, ls) in pr_table.items():
            r = after(jj, HEAD, s)
            assert (r["lostWorst"], r["recallLowest"], r["lostSum"]) == (lw, rl, ls), (jj, s, r)
        r = after(jj, HEAD, "2")
        assert 627 <= int(r["lostWorst"]) <= 702 and int(r["lostWorst"]) == 702, r
        assert 0.910 <= float(r["recallLowest"]) <= 0.915 and r["recallLowest"] == "0.9100", r
    plain_sum_diff = max(abs(int(plain(j, BASE, s)["lostSum"]) - int(plain(j, HEAD, s)["lostSum"])) for j in ("21", "25") for s in seeds)
    print(f"checks ok: worst figures equal on JDK 21 and 25; max lostSum diff between JDKs {sum_diff}; head after-cleanup unreachable all 0;"
          f" no-cleanup worst equal between commits; max no-cleanup lostSum diff between commits {plain_sum_diff}", file=sys.stderr)

    j = "25"
    out = []
    out.append("Thank you for this PR, and for building on my churn program. I ran it on this PR's head `cc08c2b4` and on its merge base with "
               "`main`, `c87c4a84`, with the same seeds (1, 2, and 3), JVector built from source (`jvector-base` and `jvector-twenty`, Panama "
               "provider), Temurin 21.0.13.1 and 25.0.5.1 on GitHub's `ubuntu-latest` runners, one run per seed and JDK. Program: "
               f"[JvLostRows.java]({PROGRAM}), with `--cleanup true` and without.")
    out.append("")
    out.append("**With `cleanup()` at every checkpoint**, measured right after it, worst of the 16 checkpoints, `c87c4a84` → `cc08c2b4` "
               "(JDK 25):")
    out.append("")
    out.append("| Seed | Unreachable nodes, all layers | Rows that do not return themselves | Lowest mean recall@10 | Lost rows, summed over 16 checkpoints |")
    out.append("|---|---|---|---|---|")
    for s in seeds:
        b, h = after(j, BASE, s), after(j, HEAD, s)
        out.append(f"| {s} | {n(b['allUnreachMost'])} → {n(h['allUnreachMost'])} | {n(b['lostWorst'])} → {n(h['lostWorst'])} | "
                   f"{float(b['recallLowest']):.3f} → {float(h['recallLowest']):.3f} | {n(b['lostSum'])} → {n(h['lostSum'])} |")
    out.append("")
    h2 = after(j, HEAD, "2")
    out.append("After `cleanup()`, every checkpoint on this PR's head had 0 unreachable nodes in every layer, on both JDKs. JDK 21 gives the same "
               f"worst figures; the sums differ by at most {sum_diff} rows. On the final head, seeds 1 and 3 give the same figures as your churn "
               f"table (measured on `da1829d7f`), and seed 2 lands at the edge of your ranges ({n(h2['lostWorst'])} rows, "
               f"{float(h2['recallLowest']):.3f}).")
    out.append("")
    p = [plain(j, HEAD, s) for s in seeds]
    out.append("**Without `cleanup()`** (the delete path in my comment on #804): not covered, as your Scope section says. Both commits lose the "
               f"same number of rows at the worst checkpoint on both JDKs: {n(p[0]['lostWorst'])}, {n(p[1]['lostWorst'])}, and {n(p[2]['lostWorst'])} "
               f"of 10,000 (seeds 1 to 3), with mean recall@10 {float(p[0]['recallLowest']):.3f}, {float(p[1]['recallLowest']):.3f}, and "
               f"{float(p[2]['recallLowest']):.3f}.")
    out.append("")
    out.append(f"Runs, with every output file attached: [JDK 25](https://github.com/humemai/tiervec/actions/runs/{RUN25}) and "
               f"[JDK 21](https://github.com/humemai/tiervec/actions/runs/{RUN21}). I am happy to run it again on a later commit or send "
               "anything that helps.")
    out.append("")
    out.append("<details><summary>Both JDKs, both modes, and what I did not measure</summary>")
    out.append("")
    out.append("Worst of the 16 checkpoints; where JDK 21 and 25 differ, the cell shows JDK 21 / JDK 25.")
    out.append("")
    out.append("| Seed | Commit | `cleanup()` | Unreachable, layer 0 | Unreachable, upper layers | Rows that do not return themselves "
               "| Lowest mean recall@10 | Lost rows, summed |")
    out.append("|---|---|---|---|---|---|---|---|")

    def cell(get, c, s, k, fmt):
        a, b = fmt(get("21", c, s)[k]), fmt(get("25", c, s)[k])
        return a if a == b else f"{a} / {b}"

    for s in seeds:
        for get, mode in ((after, "every checkpoint"), (plain, "never")):
            for c in (BASE, HEAD):
                out.append(f"| {s} | `{c}` | {mode} | {cell(get, c, s, 'l0UnreachMost', n)} | {cell(get, c, s, 'upperUnreachMost', n)} | "
                           f"{cell(get, c, s, 'lostWorst', n)} | {cell(get, c, s, 'recallLowest', lambda x: f'{float(x):.3f}')} | "
                           f"{cell(get, c, s, 'lostSum', n)} |")
    out.append("")
    out.append("- \"Rows that do not return themselves\": live rows that a search for their own vector (`k` 10, `rerankK` 100, exact scores) "
               "does not return. Unreachable: live nodes of a layer that the layer's edges do not reach from the entry node.")
    out.append("- JVector was compiled on JDK 25 for both runs (its poms set release 11 and 20) and run on each JDK.")
    out.append("- I did not time `cleanup()`; my program does not measure it, and these runners are shared.")
    out.append("- One run per seed and JDK, not medians. Generated data only (8 tight clusters far apart), x64 only, no native provider.")
    out.append("")
    out.append("</details>")
    print("\n".join(out))


if __name__ == "__main__":
    main()
