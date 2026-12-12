import subprocess

R = "$BUILD_SCRATCH/release-rehearsal-26101"
D = "865ec86eda251e9fb38a7e6a1c8bc94e4e45e70f"
P = subprocess.run(["sha256sum", f"{R}/release-edits.patch"], capture_output=True, text=True).stdout[:12]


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
        ("`a73ce4649439decdcf57f480a0f321d0ddc0a893`", f"`{D}`"),
        ("`e528027c9e5d27042ff6da3b646640874b0af859`", "`57733affc4d0998bf40c33c9506b937dc3c4c0b8`"),
        ("peels to `e528027c9e`", "peels to `57733affc4`"),
        ("`c22341d6771f919fa1dfb967fcd1f77958fc3df7`", "`314cbf4bd2e63d77cd4d95a6d6a330b0b01e5386`"),
        ("`1a48fd9355e352bef235698b32b07cd51350af6d`", "`4bd3dc06e6c56c4bcf7e707f6e987c483387f33f`"),
        ("sha256 `af0da66f12c5...`", f"sha256 `{P}...`"),
    ],
)
sub(
    "checklist-part8.md", [("(commit `e528027c9e`, `pr-lane-fix.patch`)", "(commit `57733affc4`, `pr-lane-fix.patch`)")]
)
sub(
    "checklist-part6.md",
    [
        (
            "All four checks must print. If the second pair fails, `git tag -d 26.10.1` and find out why before anything else. Then:",
            "Every `echo` above must print. If one of the three checks after tagging fails, `git tag -d 26.10.1` and find out why before anything else. A tag message given with `-F` loses its lines that start with `#`: our 26.9.1 tag message has no `##` headings while its release body has them; add `--cleanup=verbatim` to `git tag -a` if you want them identical. Then:",
        ),
    ],
)
