One change to the rules above before the run: the host. Nothing has run yet.

The study runs first on my laptop instead of my benchmark host: Core Ultra X9 388H with 30 GiB, the two pinned E cores `6,7` of one compare lane, `powersave` governor, turbo on. This replaces the sentence about the i9-12900HK. The kit is the same byte for byte (the `SHA256SUMS` checksum above still holds), so the arms, wheel, sizes, figures, verdict, validity, stopping, and rerun rules are unchanged.

| what the host changes | on the laptop |
|---|---|
| maximum heap | still the package default of 50% of the visible memory; the lane puts no memory cap on the process, so it is about half of the 30 GiB; recorded in every cell and one value for all of them |
| memory declared to the lane | 4 GB, used to admit the job, not a limit on the process |
| my desktop | editor, browser, and agent sessions are held on cores `0-3` for the whole run, as when the laptop's lanes were qualified (that qualification covers compute-bound cells, and this study runs on one lane only) |
| other timed or heavy work | I queue none while the study runs; the A/A control is the check for anything else |
| my own use | the study runs while I am away from the laptop; if I come back before it ends, I stop it before I release the desktop, and it resumes later with finished units kept and the interrupted unit run again |

The laptop figures are relative only. If I later run the same kit on the benchmark host, that is a separate replication, reported beside this one and never pooled with it. It neither replaces this verdict nor counts as the rerun.
