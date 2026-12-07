Verified on the merge, `bbc23b501f` (engine built from it), against `3d5e1a514c`. Temurin 25 with compact object headers and Temurin 21 give the same answers:

- TsFirstPoint, one series of 200,000 samples committed every 1,000: after `COMPACT TIMESERIES TYPE`, `ORDER BY ts ASC LIMIT 1`, a bare `LIMIT 1`, and the first row of `LIMIT 2` return 1700000480463, the oldest sample (were 1700000630715).
- TsDiff, 20 hosts and 200,000 samples with late arrivals and repeated timestamps: 34 of 34 checks right before and after COMPACT (3 were wrong after it), and for one host `LIMIT 1` to 50 all right.

Thank you, and good to know the directory now stays in time order across a restart too.
