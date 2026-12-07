**Results.** On the laptop, keep today's two lanes: every wider or fuller layout throttled the package (up to 99 C). On the mini, no layout gets more A-against-B work done without moving the answers, so today's three lanes stay for paired timing. For pure computing, six one-core lanes (`S6`), three lanes using both threads (`W3t`), and an extra lane on efficiency cores (`E`) each do more work. Six compare lanes on the mini are possible for pure computing only.

**Mini** (11 rounds, bar 3%). Today's layout, run alone against beside: compute pass, paired_ab pass, cache undecided, memory fail.

| Layout | Compute | A against B | Cache | Memory | Heat |
| --- | --- | --- | --- | --- | --- |
| `S6`: six lanes of one P core each, one thread, sibling idle (`0 / 2 / 4 / 6 / 8 / 10`) | worth it (1-cpu 2.00x, all-cpu 1.00x) | fails the bar | undecided | fails (information) | fine |
| `SIB6`: six lanes: today's three, and three more on their sibling threads (`0,2 / 1,3 / 4,6 / 5,7 / 8,10 / 9,11`) | fails the bar | fails the bar | fails the bar | fails (information) | fine |
| `W3t`: three wider lanes: two P cores with both threads each (`0-3 / 4-7 / 8-11`) | worth it (1-cpu 1.00x, all-cpu 1.48x) | timings unchanged, no more work | undecided | fails (information) | fine |
| `S12`: twelve lanes of one thread each: two lanes share every P core (`0 / 1 / 2 / 3 / 4 / 5 / 6 / 7 / 8 / 9 / 10 / 11`) | fails the bar | fails the bar | undecided | fails (information) | fine |
| `W2x3`: two wider lanes of three P cores, one thread each (`0,2,4 / 6,8,10`) | less work (0.67x) | less work (0.67x) | less work (0.66x) | fails (information) | fine |
| `E`: today's three lanes and a fourth lane on four E cores, for paired A/B only (`0,2 / 4,6 / 8,10 / 12-15`) | worth it (1-cpu 1.20x, all-cpu 1.40x) | fails the bar | undecided | fails (information) | fine |

**Laptop** (11 rounds, bar 4%). Today's layout, run alone against beside: compute pass, paired_ab pass, cache pass, memory pass.

| Layout | Compute | A against B | Cache | Memory | Heat |
| --- | --- | --- | --- | --- | --- |
| `W`: wider: two lanes of four E cores, one whole L2 cluster each (`4-7 / 8-11`) | fails the bar | fails the bar | fails the bar | fails (information) | throttled, up to 13% of a run |
| `M`: more: four lanes of two E cores, two in each L2 cluster (`4,5 / 6,7 / 8,9 / 10,11`) | fails the bar | fails the bar | fails the bar | fails (information) | throttled, up to 42% of a run |
| `X`: most: eight lanes of one E core each (`4 / 5 / 6 / 7 / 8 / 9 / 10 / 11`) | fails the bar | fails the bar | fails the bar | fails (information) | throttled, up to 53% of a run |

I change nothing before the `26.12.1` release runs and their publishing are done, and a new layout needs a new qualification record first.

<details><summary>What the study cannot say</summary>

- The cells are synthetic, and two lanes per layout are judged.
- The sustained runs last 6 to 8 minutes with no bulk work beside them.
- `cache` is undecided in several layouts because a control or interval was not tight enough.
- Verdicts per cell, noise, throttle, and counters: `analysis.txt` of each run (sealed kits, checksums in the rules above). The mini ran as `lanes599-mini-20261128@main` and `@main-b`, the laptop as a hand start on 2026-11-28 with the desktop confined to cores 0-3.

</details>
