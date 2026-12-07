# Pass 2 (reps 4-5) draft, 2026-10-20

REMOVE WHEN: pass 2 is generated and installed (or dropped).

`pass2_roster.py` on a copy of the 26.10.1 rows (repros/failure-triage-20261020/rows-20261020.jsonl, taken 10:16 KST, before tier 3 finished): `roster.json`. A dry run of `make_2610_stages.py --rep-from 4 --roster roster.json --tiers 2 --id-prefix qT --after qR17` plans 12 stages, about 118 h projected (qT01 graph OLTP ... qT12 restart time series). The prefix must not be qR (taken by the 26.10.2 pass).

Two refusals before it emits, both by design and both for the plan to settle, not to work around:
1. It needs the pinned 26.10.2 wheel: mini's stages check sha256 d42bf5c4...; the laptop's CI copy (rel-wheels-26102) is a different file (604243ba...).
2. It refuses a roster read from rows at d36b4ca3a for stages generated at e854692736: reps 1-3 of the comparators ran with the 26.10.1 client image, reps 4-5 would run with the 26.10.2 one. DECISIONS #189's version-free comparator set (planned at the qR landing) is what makes that mix legitimate; the generator's guard has to learn it then.
Order that fits: qR17 ends about Oct 28 -> #189 split at the qR landing -> generate and install pass 2 -> about Oct 29 to Nov 3 -> the ArcadeDB 26.11.1 pass when it ships (about Nov 5-12) -> the paper pins a release (Nov 13-20).
