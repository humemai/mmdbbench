In an untimed run on 26.11.1.post2, the native `IMPORT DATABASE` of vertices with edges took 16.0x as long for 10 times the vertices (the JVM wheel 5.2x), and I did not find the reason. These are the rules for the next study, written down before any run. No action is needed.

**Question:** does `ARCADEDB_NATIVE_ISOLATE_ARGS=-Xms1g` make `IMPORT DATABASE` faster at 400,000 vertices without making it slower at 100,000?

It runs on my laptop: Core Ultra X9 388H with 30 GiB, the two pinned E cores `6,7` of one compare lane, `powersave` governor, turbo on. The laptop figures are relative only.

My guess, which is not a finding: the serial collector of the native image keeps a small young generation (oracle/graal#14758), so a long import collects very often, and a larger initial heap would change that.

<details>
<summary>Rules, host settings, and checksums</summary>

**Wheel:** `arcadedb==26.11.1.post4` (sha256 `8ae8e1a1037521667cbea60dd29ccc041cf245fb9b545cd56d0d4a4dd2224fd1`), `numpy==2.5.4`, Python 3.12.

| point | rule |
|---|---|
| 1. arms | A = package default, B = `-Xms1g`, Z = A again; vertices with 5 edges each, one export file per size imported by every arm; wheel file and every installed file checked by sha256 |
| 2. figures | gating: import wall time at both sizes; control: Python decompressing the export file in the same process; information: CPU, memory, bytes written, growth per record, collector log |
| 3. verdict | B/A, 95% bootstrap interval. Ship the docs advice if the upper end at the large size is below 0.90, the lower end at the small size is at most 1.03, and the control is within [0.97, 1.03]. Drop if a lower end is above 1.03. Otherwise gray, no advice |
| 4. validity | invalid: A/A interval neither contains 1.00 nor lies in [0.97, 1.03], a failed import or an imported database that differs from the data, or B not logging fewer collector lines than A at the large size; weak: fewer than 10 clean pairs, or an interval wider than 0.10 x max(1, median) |
| 5. stopping | 13 rounds (the first is dropped), then 2 more while weak, at most 19 |
| 6. rerun | one, after a gray, invalid, or weak result; it is final and both are reported |
| 7. non-speed adoption | none; the memory ratio is reported next to any advice |
| 8. changes | any change of rule, size, pin, argument, or code after the first run is a new study |
| 9. reporting | every number comes from the scorer; failed, weak, and invalid runs are kept |
| 10. declared up front | the rerun rule above; the smoke run is never a result |

For information, growth counts as reproduced when the time per record in A is more than 1.15 times higher at the large size (lower end of the interval). If it is reproduced and `-Xms1g` does not remove it, the next step is a profile of the import.

| what the host changes | on the laptop |
|---|---|
| maximum heap | still the package default of 50% of the visible memory; the lane puts no memory cap on the process, so it is about half of the 30 GiB; recorded in every cell and one value for all of them |
| memory declared to the lane | 4 GB, used to admit the job, not a limit on the process |
| my desktop | editor, browser, and agent sessions are held on cores `0-3` for the whole run, as when the laptop's lanes were qualified (that qualification covers compute-bound cells, and this study runs on one lane only) |
| other timed or heavy work | I queue none while the study runs; the A/A control is the check for anything else |
| my own use | the study runs while I am away from the laptop; if I come back before it ends, I stop it before I release the desktop, and it resumes later with finished units kept and the interrupted unit run again |

If I later run the same kit on the benchmark host, that is a separate replication, reported beside this one and never pooled with it. It neither replaces this verdict nor counts as the rerun.

Kit checksum (sha256 of its `SHA256SUMS`): `565ddcfc9c8cfae1e4df0951e152e0c48745adae6f9a27513d130494e73b3ce7`

</details>

*Edited 2026-11-25: new study name `eix-import-gc-20261125b` and new kit checksum. The rehearsal stopped in setup, before any measured run; one line of my schema check changed.*
