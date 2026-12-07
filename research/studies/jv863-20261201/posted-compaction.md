@dian-lun-lin Thanks for looking at compaction. I have numbers from a merge benchmark I ran yesterday, in case they save you a step: JVector 4.1.0-rc.1 from Maven Central, `OnDiskGraphIndexCompactor` merging a persisted graph with a graph of the added rows, 1,000,000 rows of 128 dimensions in 64 clusters, degree 32, overflow 1.2, alpha 1.2, 10 merges. Unreachable here means live nodes that a walk on layer 0 from the entry node does not reach.

| merges | compaction, 20% of rows replaced per merge | compaction, 5% replaced | full rebuild of the live rows, 20% |
|---:|---:|---:|---:|
| 0 | 30 | 36 | 32 |
| 1 | 32 | 36 | 34 |
| 5 | 113 | 45 | 35 |
| 10 | 146 | 71 | 25 |

So in this run compaction leaves nodes unreachable, and the count grows with each merge, while a full rebuild stays flat. These runs predate #863 and use the release, not its head. Files: [results/screen/46386831465](https://github.com/humemai/tiervec/tree/main/results/screen/46386831465).
