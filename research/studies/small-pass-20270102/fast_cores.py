"""The cpus of the fast cores, for the thread audit: prints them, or exit 4 when the claim does not hold all of them."""

import os
import sys


def fast_cores(sysfs="/sys/devices"):
    def cpus(text):
        out = []
        for part in filter(None, text.strip().split(",")):
            lo, _, hi = part.partition("-")
            out += range(int(lo), int(hi or lo) + 1)
        return sorted(set(out))

    def listed(path):
        try:
            with open(path, encoding="ascii") as f:
                return cpus(f.read())
        except FileNotFoundError:
            return None

    fast = listed(f"{sysfs}/cpu_core/cpus") or listed(f"{sysfs}/system/cpu/online")
    cores = {tuple(listed(f"{sysfs}/system/cpu/cpu{c}/topology/thread_siblings_list")) for c in fast}
    held = cpus(os.environ.get("HUMEM_HOST_CPUS", ""))
    claimed = os.environ.get("HUMEM_HOST_CPU", "")
    text = ",".join(map(str, fast))
    if not set(fast) <= set(held) or not (claimed == "all" or (claimed and float(claimed) >= len(cores))):
        print(
            f"refused: the claim does not hold all fast cores (cpus {text}, {len(cores)} physical): "
            f"HUMEM_HOST_CPUS='{os.environ.get('HUMEM_HOST_CPUS', '')}' HUMEM_HOST_CPU='{claimed}'",
            file=sys.stderr,
        )
        return 4
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(fast_cores())
