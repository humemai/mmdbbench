Thank you for this PR, and for building on my churn program. I ran it on this PR's head `cc08c2b4` and on its merge base with `main`, `c87c4a84`, with the same seeds (1, 2, and 3), JVector built from source (`jvector-base` and `jvector-twenty`, Panama provider), Temurin 21.0.13.1 and 25.0.5.1 on GitHub's `ubuntu-latest` runners, one run per seed and JDK. Program: [JvLostRows.java](https://github.com/humemai/tiervec/blob/e14f7327267b498433f6fa1f7145f96bb853cf1d/research/250-jvector-lost-rows/JvLostRows.java), with `--cleanup true` and without.

**With `cleanup()` at every checkpoint**, measured right after it, worst of the 16 checkpoints, `c87c4a84` → `cc08c2b4` (JDK 25):

| Seed | Unreachable nodes, all layers | Rows that do not return themselves | Lowest mean recall@10 | Lost rows, summed over 16 checkpoints |
|---|---|---|---|---|
| 1 | 1,917 → 0 | 5,475 → 376 | 0.446 → 0.948 | 11,912 → 1,690 |
| 2 | 996 → 0 | 1,351 → 702 | 0.861 → 0.910 | 6,581 → 1,770 |
| 3 | 1,574 → 0 | 1,042 → 249 | 0.845 → 0.956 | 5,485 → 1,528 |

After `cleanup()`, every checkpoint on this PR's head had 0 unreachable nodes in every layer, on both JDKs. JDK 21 gives the same worst figures; the sums differ by at most 4 rows. On the final head, seeds 1 and 3 give the same figures as your churn table (measured on `da1829d7f`), and seed 2 lands at the edge of your ranges (702 rows, 0.910).

**Without `cleanup()`** (the delete path in my comment on #804): not covered, as your Scope section says. Both commits lose the same number of rows at the worst checkpoint on both JDKs: 6,318, 1,011, and 937 of 10,000 (seeds 1 to 3), with mean recall@10 0.377, 0.899, and 0.869.

Runs, with every output file attached: [JDK 25](https://github.com/humemai/tiervec/actions/runs/46530534587) and [JDK 21](https://github.com/humemai/tiervec/actions/runs/46530651088). I am happy to run it again on a later commit or send anything that helps.

<details><summary>Both JDKs, both modes, and what I did not measure</summary>

Worst of the 16 checkpoints; where JDK 21 and 25 differ, the cell shows JDK 21 / JDK 25.

| Seed | Commit | `cleanup()` | Unreachable, layer 0 | Unreachable, upper layers | Rows that do not return themselves | Lowest mean recall@10 | Lost rows, summed |
|---|---|---|---|---|---|---|---|
| 1 | `c87c4a84` | every checkpoint | 1,849 | 68 | 5,475 | 0.446 | 11,915 / 11,912 |
| 1 | `cc08c2b4` | every checkpoint | 0 | 0 | 376 | 0.948 | 1,690 |
| 1 | `c87c4a84` | never | 6,318 | 201 | 6,318 | 0.377 | 13,972 |
| 1 | `cc08c2b4` | never | 6,318 | 201 | 6,318 | 0.377 | 13,974 / 13,972 |
| 2 | `c87c4a84` | every checkpoint | 962 | 34 | 1,351 | 0.861 | 6,585 / 6,581 |
| 2 | `cc08c2b4` | every checkpoint | 0 | 0 | 702 | 0.910 | 1,771 / 1,770 |
| 2 | `c87c4a84` | never | 1,053 / 1,304 | 34 | 1,011 | 0.899 | 5,044 / 5,046 |
| 2 | `cc08c2b4` | never | 1,053 | 34 | 1,011 | 0.899 | 5,044 / 5,046 |
| 3 | `c87c4a84` | every checkpoint | 1,574 | 23 | 1,042 | 0.845 | 5,485 |
| 3 | `cc08c2b4` | every checkpoint | 0 | 0 | 249 | 0.956 | 1,528 |
| 3 | `c87c4a84` | never | 1,979 | 23 | 937 | 0.869 | 4,344 |
| 3 | `cc08c2b4` | never | 1,979 | 23 | 937 | 0.869 | 4,344 |

- "Rows that do not return themselves": live rows that a search for their own vector (`k` 10, `rerankK` 100, exact scores) does not return. Unreachable: live nodes of a layer that the layer's edges do not reach from the entry node.
- JVector was compiled on JDK 25 for both runs (its poms set release 11 and 20) and run on each JDK.
- I did not time `cleanup()`; my program does not measure it, and these runners are shared.
- One run per seed and JDK, not medians. Generated data only (8 tight clusters far apart), x64 only, no native provider.

</details>


_Added after the head moved: the same JDK 25 run on `1cf211b6e2` (run [46543023367](https://github.com/humemai/tiervec/actions/runs/46543023367)) gives the same worst figures for every seed, 0 unreachable nodes after every `cleanup()`, and summed lost rows within 1 of the table above._
