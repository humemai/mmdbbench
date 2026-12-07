import subprocess
Q = "$REPOS/humemai/arcadedb-embedded-python/.notes/bench/MEASURE-QUEUE.txt"
B = "$BUILD_SCRATCH/graal-master-e9274fd5f8"
date = subprocess.check_output(["date", "+%Y-%m-%d %H:%M KST"], text=True).strip()
PIN = f"pins={B}/PINS"
def line(name, need, job, cmd):
    return f"{name} | 0 | {need} | {job} | 8-15 | {cmd} | {PIN}"
def step(n, script, variant=""):
    tag = f"-{variant}" if variant else ""
    pre = f"VARIANT={variant} " if variant else ""
    return f"{pre}bash {B}/{script} > {B}/logs/{n}{tag}-queue.out 2>&1"
new = [
 f"# P3, {date}: native Vector API A/B toolchain (oracle/graal#14751, fix PR #14786 merged 2026-10-28 03:09 UTC, no GraalVM release has it yet). MEASUREMENT ONLY, never shipped: GraalVM CE built from oracle/graal master e9274fd5f8 (the #14786 merge, mx 7.88.0, labsjdk-ce jvmci-25.5-b24, built inside manylinux_2_28), then the engine e353330c5c + bindings 4d012f3114 native image WITHOUT -H:-VectorAPISupport in two variants: compat (MARCH=compatibility, the shipped wheel's mode) and v3 (MARCH=x86-64-v3; gergo- on #14751: compatibility is no good mode for SIMD). Scripts and README of each step in {B}/0N-*.sh; 02 is ~40 min (16 GB), each image ~5-10 min (18 GB), chain per variant: image, wheel, verify (untimed vector smoke, wheel vs tonight's native-e353330c5c wheel). Outputs: {B}/dist-compat and dist-v3. Timed 2x2 (Vector API off/on x compat/v3) is NOT queued here: the parent pre-registers it.",
 line("graalmaster-fetch", 2, 3, step("01", "01-fetch.sh")),
 line("graalmaster-build", 16, 17, step("02", "02-build-graalvm.sh")),
 line("graalmaster-image-compat", 18, 19, step("03", "03-native-image.sh", "compat")),
 line("graalmaster-wheel-compat", 2, 4, step("04", "04-wheel.sh", "compat")),
 line("graalmaster-verify-compat", 4, 6, step("05", "05-verify.sh", "compat")),
 line("graalmaster-image-v3", 18, 19, step("03", "03-native-image.sh", "v3")),
 line("graalmaster-wheel-v3", 2, 4, step("04", "04-wheel.sh", "v3")),
 line("graalmaster-verify-v3", 4, 6, step("05", "05-verify.sh", "v3")),
]
lines = open(Q).read().split("\n")
assert lines[-1] == ""
body = lines[:-1]
idx = [i for i, l in enumerate(body) if l.startswith("soak-clean |")]
assert len(idx) == 1
i = idx[0]
assert body[i - 1].startswith("# Native soak, clean"), body[i - 1][:60]
assert not any(l.startswith("graalmaster-") for l in body)
out = body[: i - 1] + new + body[i - 1 :]
assert len(out) == len(body) + len(new) and [l for l in out if l not in new] == body
open(Q + ".new", "w").write("\n".join(out) + "\n")
print("prepared", len(new), "lines before line", i)
