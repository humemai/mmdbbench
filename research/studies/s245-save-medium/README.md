# s245-save-medium (arcadedb-python #245)

Question: does native `save()` of a saved medium record with one property changed get faster, or slower, when its UPDATE merges only the changed
values (PR 569) instead of every value (main c9b8b55)? Cell: `study.py save_medium` (value: microseconds per save). Controls timed in the same process
and reported, not scored: save() of a new record (`control_insert_us`) and a point read (`control_read_us`).

Arms: A and Z (A again, the A/A control) = the base wheel with main's records.py; B = the same wheel with PR 569's records.py. Nothing else differs
(wheels/A and wheels/B, same file name, make_wheels.py builds them from src/main and src/pr). The cell probes the UPDATE's parameter map untimed and
fails the run when an arm does not carry what it should (A and Z: every value; B: exactly the changed one).

Rule (owner, issue 245 of 2026-12-01): adopt when no measured shape is harmed and one gains clearly. Harm = B/A interval with its lower end above 1.03;
gain = upper end below 1.00 (the 2026-11-04 study measured medium 0.797 [0.792, 0.802], small 1.002 [0.991, 1.007]); A/A must be clean (score.py).
Run the small and the medium kit; read both analysis.txt files before the merge.

Queue (Tower, never by hand on the mini): queue_add study=s245-save-medium out=smoke issue=245 host=mini lane=compare1 memory_gb=2; after smoke/PASS the same with out=main.
`STUDY_DRY=1 OUT=smoke bash run_ab.sh` is a rehearsal elsewhere. Expected time: about 0.5 h at 12 rounds (estimate).
