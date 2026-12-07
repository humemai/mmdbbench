# Launcher load length in the bulk cases (found 2026-11-19 by the matrix-mode agent, humem-ops#260)

The launcher's existing neighbor load runs for its own probe's box plus 30 s. Consequences for the pilots in progress (plans 1b62305a8e21 mini compute, 1fd0c539d23d laptop, mini first pilot):

- `all-compare+bulk-cpu` beside an `ab` victim (120 s) stops after 90 s.
- Loads of `membw` or `cpu` (60 s + 30 s) beside an `io` victim (90 s) end at the same time as the victim.

So the `ab` and `io` figures of those cases are measured with a load that does not cover the whole victim box. The compute-only pilot (cpu probes only) is not affected. Not changed on purpose while the pilots run (rounds must stay consistent). The matrix mode (feat/qual-matrix-260) makes the load cover the victim's whole box.

Read the `ab` and `io` cells of the earlier pilots with this in mind when analysing; state it in the analysis text.
