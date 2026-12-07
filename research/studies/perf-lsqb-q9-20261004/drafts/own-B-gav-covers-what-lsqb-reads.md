# DRAFT (own repo, not opened). Issue: the analytics lane's Graph Analytical View covers Person and KNOWS only, so it cannot serve any LSQB query; ArcadeDB's docs and its own LSQB runner build the view over every type the queries read

## Body (one line per paragraph when posted)

`l2_graph.ArcadeGraphEmbedded.post_build` (and the served arm's) creates `l2gav` over `VERTEX TYPES (Person) EDGE TYPES (KNOWS)`. The comment says this is deliberate: "the five projection questions traverse nothing else, and LSQB's nine reach labels the view does not carry." ArcadeDB's planner uses a view only when "the GAV covers the required vertex and edge types" (docs, `how-to/data-modeling/graph-olap.adoc`, Query Planner Integration), so on the lane's view every LSQB query that touches Tag, HAS_INTEREST, the message half, or the places runs on the records. Upstream's own LSQB runner builds its view over all eight vertex types and all eleven edge types.

Measured on the laptop (ratios only), the lane's slice loaded the lane's way, LSQB's node inequality (see the companion issue on the `.id` rewrite), lane view against a view over every type of the corpus:

Seconds, median of the timed runs, Temurin 25, LSQB's texts (q5 and q8 with `tag1 <> tag2`, q6 and q9 with `person1 <> person3`):

| slice | query | engine | lane view (Person, KNOWS) | view over every type | gain |
|---|---|---|---|---|---|
| 1,000 persons, 20,000 messages | q5 | pin / main | 0.215 / 0.160 | 0.0060 / 0.0040 | 36x / 40x |
| | q6 | pin / main | 0.0605 / 0.0325 | 0.0105 / 0.0060 | 5.8x / 5.4x |
| | q8 | pin / main | 0.158 / 0.111 | 0.0040 / 0.0030 | 40x / 37x |
| | q9 | pin / main | 0.0105 / 0.0065 | 0.0085 / 0.0055 | 1.2x / 1.2x |
| all 9,892 persons, 30,000 messages | q5 | pin / main | 0.323 / 0.239 | 0.0070 / 0.0070 | 46x / 34x |
| | q6 | pin / main | 8.88 / 5.92 | 0.033 / 0.038 | 270x / 156x |
| | q8 | pin / main | 0.237 / 0.168 | 0.0030 / 0.0030 | 79x / 56x |
| | q9 | pin / main | 1.63 / 1.91 | 1.40 / 2.11 | none |

Below 10 ms the laptop's 1 ms output resolution makes the gain a rough figure; the direction is not in doubt. Answers are identical with either view (DuckDB reference for all four at both slices).

The view over every type took 0.20 to 0.30 s at 1,000 persons and 0.81 to 1.42 s on all 9,892 persons to build on these slices against 0.14 to 0.18 s and 0.45 to 0.48 s for the lane's view; the row already prices the view (`gav_build_s` inside the build time), so a wider view costs ArcadeDB build time and memory on the row, which is the honest trade.

## What changes

`post_build` (both ArcadeDB arms): `VERTEX TYPES` and `EDGE TYPES` list every type the corpus holds at the analytics tier (Person plus `ldbc_snb.MSG_VERTEX_LABELS`; KNOWS plus `MSG_EDGE_TYPES`), with the same `PROPERTIES (id, name, age, city) EDGE PROPERTIES (since)` the five questions read. At the tiers with no message half (`micro`, `sf1`, `sf10` projections) the lists are what is loaded, which is the current view.

## Fairness (for the user)

- Parity: the view is ArcadeDB's documented analytics mode, which the lane already builds on every analytics cell and prices on the row (`gav`, `gav_build_s`); the change makes it cover the queries the lane asks. Every comparator already answers LSQB from whatever structures it builds on load.
- Cost on the row: build time and peak memory rise at `sf1full` (3.16M vertices, 13.6M edges). That needs a mini measurement before the re-pin; the laptop cannot hold the full network.
- Order with the companion issue: q5 gains nothing from the node inequality without this view (at 1,000 persons the lane's q5 text takes 0.262 s (pin) and 0.138 s (main) against 0.215 s and 0.160 s with the node inequality on the lane's view), and most of q6 and q8's gain comes with it, so the two land together or not at all.
