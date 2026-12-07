<!-- REMOVE WHEN: the JPype glue A/B is read and its figures are in the guide. -->
# jpype-glue-ab-laptop (2026-10-23)
Laptop night-queue wrapper of `../jpype-glue-ab-20261022` (README there: arms, figures, protocol). cp314 wheel pair in `SHA256SUMS`; the original `run_ab.sh` gained the `NIGHT_LIB` hooks and the empty-run guard. Lock per round, cores 6,7, exit 75 = paused, 4 = no results. Estimate 0.75-1.5 h.

## Result (2026-10-24 14:46, laptop, 10 clean pairs per figure; A = main bindings, B = branch jpype-glue-crossings ad4e8a394e; ratio B/A)
- create_vertices: 0.300  95% CI [0.289, 0.315], B better by 68 to 71 percent
- filtered_search: 0.246  95% CI [0.235, 0.257], B better by 74 to 76 percent
- insert_columns: 0.862  95% CI [0.833, 0.947], B better by 5 to 17 percent
- insert_many: 0.185  95% CI [0.180, 0.191], B better by 81 to 82 percent
- total: 0.232  95% CI [0.230, 0.236], B better by 76 to 77 percent
Prediction held for insert_many, create_vertices and filtered_search; insert_columns (predicted about equal) is 5 to 17% faster. PR: rebase of ad4e8a394e onto main in progress (agent).
