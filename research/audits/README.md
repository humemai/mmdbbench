# Audits and analyses

Write-ups and kits behind published pins, coverage claims and findings. Each directory holds the question, the scripts that answer it, and the small outputs. Raw run directories, logs and large files are not included. Dates in names are the day the work was written.

| item | what it answers |
|---|---|
| `comparator-pins-audit-20261125/` | Should every comparator run at its latest stable release for the 26.12.1 small-size pass, and what each hold costs. |
| `comparator-rerun-plan-20261125/` | The plan and cost estimate for rerunning the comparators at the small size. |
| `coverage-matrix-20261125/` | Which lanes, workloads and engines have a result, a declared gap or nothing, computed by script from the registrations. |
| `bindings-audit-20261124/` | Audit of the ArcadeDB Python bindings: costs, semantics and server behaviour, with the probes. |
| `pyapi-fitness-20261125/`, `pyapi-page-20261125/` | Pre-registered study of how well an LLM agent uses the Python API, before and after fixes, with scripts, rules and results. |
| `crash352-20261129/` | Analysis of the Windows JVM crashes behind issue 352 (crash reports, a likely cause, the evidence). |
| `DRIVERS-207-*-analysis-20261128.txt` | Client-only and server-side analyses for the official-driver transport question. |
| `lanes-qualification/`, `lanes599-*` | Qualification of the benchmark hosts' lanes, and the lane layout study with its verdicts. |
| `pilot-permutation-20261124/` | Pre-registration and results of the permuted parallel pilot. |
| `memcmp-20261111/` | Resident memory of an embedded engine for a tiny database. |
| `gav-pr13991-20261201/` | Analysis scripts for a graph-view pull request. |
| `landing-rehearsal-20261127/` | Rehearsal of the landing procedure and its gates. |
| `mmdbbench118-review-20261201.md`, `threshold-review-20261201.md` | Adversarial review of the pre-registration draft, and a review of speed and cost thresholds set earlier. |
| `BENCH-IMPACT-SINCE-FREEZE.md`, `RESCORE-STRICT-20261026.md`, `TRIAGE-held-studies-20261104.md` | What changed since the freeze, a strict re-score of laptop studies, and the triage of held studies. |
| `mini-interference-20261108.md`, `laptop-interference-20261113.md`, `mini-idle-temperature-20261115.md` | Records of interference and temperature on the benchmark hosts. |
