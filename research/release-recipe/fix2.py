R = "$BUILD_SCRATCH/release-rehearsal-26101"


def sub(fn, pairs):
    s = open(f"{R}/{fn}").read()
    for a, b in pairs:
        if a not in s:
            print("NOT FOUND in", fn, ":", a[:70])
        s = s.replace(a, b)
    open(f"{R}/{fn}", "w").write(s)


sub(
    "result-evidence.md",
    [
        (
            "keeps `test_jvm_payload.py` in the fork (the HEAD that was tagged and tested) |",
            "keeps `test_jvm_payload.py` in the fork (the HEAD that was tagged) |",
        ),
        (
            "The clone `repo/` (with worktrees `mainwt/` and `prbranch/`) and the venvs are kept.",
            "The clone `repo/` and the venvs are kept (the two worktrees used for the pre-commit runs were removed).",
        ),
        (
            "Tests: full suite on the official cp312 wheel,",
            "Order note: in the rehearsal the wheel, the suite, and the examples ran at `d5980246fc` (the synced commit), and the two later commits change only `bindings/python/docs/` and `make-upstream-pr-branch.sh` (`git diff --stat d5980246fc HEAD`: 6 files); in the real run section 3 comes before section 4, so the tested HEAD is the tagged HEAD.\n\nTests: full suite on the official cp312 wheel,",
        ),
    ],
)
