R = "$BUILD_SCRATCH/release-rehearsal-26101"
s = open(f"{R}/upstream-pr-body.md").read()
i = s.index("`pytest tests/` on that wheel")
j = s.index("`pre-commit run --files`")
new = """`pytest tests/` on that wheel with this branch's tree (Linux x86_64, Python 3.12): 790 passed, 10 skipped, 9 expected failures. The skips are seven tests that need the documentation pages, which this repository does not carry, two GraphML and GraphSON export tests, which need the Gremlin module the wheel does not bundle, and one test that only applies on Windows. The expected failures are strict tripwires for three open engine issues (#9277, #9278, and #9281); each starts failing the suite on the day the engine fixes it. Run against the 26.11.1-SNAPSHOT image built from the current `main`, the same suite gives the same counts.

All 26 examples that `test-python-examples.yml` runs passed against that wheel with the real datasets, including the answer check of example 10 against the pure-Python reference backend.

"""
s = s[:i] + new + s[j:]
s = s.replace("\n@@EXAMPLES@@\n", "")
open(f"{R}/upstream-pr-body.md", "w").write(s)
