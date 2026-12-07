# Research notes

Working notes behind MMDBBench: the rules the benchmark follows, the decisions with their reasoning, audits of the harness and the comparators, and the study kits that produced numbers on the page. They are published as written during the work, so they carry dates and some first-person wording. They are history: the method as it stands today is in [`docs/methodology.md`](../docs/methodology.md) and [`docs/decisions.md`](../docs/decisions.md), and where a note and those pages disagree, the pages win.

Links inside these notes that point to files not listed below refer to working material that is not part of this repository (queues, session ledgers, raw run directories, drafts). Paths such as `$REPOS` and `$BUILD_SCRATCH` stand for the checkout and scratch directories of the machine the work ran on.

## Layout

| path | what it holds |
|---|---|
| [`rules/`](rules/) | The full decisions log (one numbered entry per settled question, with the reasoning and a status line for superseded entries), the list of automated checks, the lane and core-pinning rules for the benchmark hosts, the cap-rule multiplier study, the comparator dialect notes, the vector program, and the harness bug log. |
| [`audits/`](audits/) | Audits that back published numbers or pins: comparator pins, coverage matrix, Python bindings, the crash study of issue 352, the official-driver analyses, lane qualification, and the pre-registration review. |
| [`studies/`](studies/) | Kits (scripts, pre-registered rules, small analysis outputs) of individual studies. Raw run directories, logs, and files over a few hundred kilobytes are left out. |
| [`digests/`](digests/) | Short digests and analyses of single questions (own vector index experiments, bindings write-path audit, official-driver protocol, landing rounds, lane qualification), with the scripts that produced them. |
| [`prereg-drafts/`](prereg-drafts/) | Pre-registration drafts and amendments for studies of the free window of the benchmark host, with their small analysis scripts. |
| [`release-recipe/`](release-recipe/) | The steps and scripts of one engine release as the benchmark's wheels were built from it. |
| [`tools/`](tools/) | Scoring and gating scripts the rules refer to (the A/B scorer, noise gates, pin checks), with their tests. |

## Reading order

1. [`rules/decisions-log.md`](rules/decisions-log.md): read the index table at the top first. Settled questions are there; a superseded entry says by which one.
2. [`rules/checks.md`](rules/checks.md) and [`rules/cores-and-lanes.md`](rules/cores-and-lanes.md): what is checked, and how timed work is kept apart on the benchmark hosts, which is what a reader needs to interpret a timing.
3. [`audits/`](audits/) for the evidence behind a pin, a coverage claim, or a bug finding.
