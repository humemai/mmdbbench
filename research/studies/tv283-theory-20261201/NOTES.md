# tv283 theory, 2026-12-01 (no new runs)

Issue: https://github.com/humemai/tiervec/issues/318 (body = body.md, printed by tables.py from body.tpl.md).
Source read: tiervec origin/main 61b9550 (worktree, removed afterwards).

- age.py -> age.txt: per arm of step 1 / S29 / S30: lost rate by age, by age x in-degree, base rows per checkpoint, recall.
- tables.py: the markdown tables of the issue (pooled over the three dispatches, and per dispatch).
- check.py: every prose figure of body.md must be in a table row (or in results/297/s28.txt).

Findings (detail in the issue):
- Extra losses of INSERT sit in rows older than the last merge, at equal in-degree (1.68 to 1.97 x REBUILD per band of 9+ in-links, pooled).
- Rows of the last merge: fewer in-links (12.11 vs 14.88; 14.71 vs 17.70), same loss at equal in-degree.
- Base rows: no gap at checkpoint 1 (1.00, 1.09), 1.86 and 2.83 at checkpoint 10; degree flat from checkpoint 1.
- REBUILD's recall at ef 10 is 0.004 to 0.011 below INSERT's: bar 2 of S29 cannot be met by a rebuild-like graph.
- Proposed S31: replace only deleted entries (heir = nearest live entry of the deleted row), keep live entries, no select/fill.

Not done: no measurement of edges (files hold none); degree balance of the patch repair is an estimate; alpha 1.2 for the repair not analysed;
SCREEN-IDEAS rows S2/S5/S9/S12/S17/S22/S23/S25 read as table rows only, their results sections not re-read; SealedGraph.java not read.
REPAIR `before` counts deleted entries too (s29 patch line 104); README's "live entries before" = (before - dead) / lists.
