A follow-up to one finding above: the native import of the graph cell grew 16.0x for 10 times the vertices (the JVM wheel 5.2x), and I did not find the reason. I am writing the rules down before the run. Nothing has run yet.

My guess, which is not a finding: the serial collector of the native image keeps a small young generation (oracle/graal#14758), so a long import collects very often, and a larger initial heap would change that.

**Question:** does `ARCADEDB_NATIVE_ISOLATE_ARGS=-Xms1g` make `IMPORT DATABASE` faster at 400,000 vertices without making it slower at 100,000?

**Wheel:** `arcadedb==26.11.1.post4` (sha256 `8ae8e1a1037521667cbea60dd29ccc041cf245fb9b545cd56d0d4a4dd2224fd1`), `numpy==2.5.4`, Python 3.12, on two pinned cores of my benchmark host (i9-12900HK).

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

Kit checksum (sha256 of its `SHA256SUMS`): `2ca1d2575cf25f52d1ab9939364e2e4947b4c5ea52835acdc8c93add39d747fb`
