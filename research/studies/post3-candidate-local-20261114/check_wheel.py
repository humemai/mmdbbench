"""check_wheel.py WHEEL NAME VERSION PLAT_RE

The wheel gate of test-native.yml ("the wheel is arcadedb, its version equals the requested version, the tag fits the platform"), for
both packages, plus the version rule of this repository (no aN/bN/rcN). Run with:
  uv run --no-project --python 3.12 --with packaging python -I check_wheel.py <wheel> arcadedb 26.11.1.post3.dev0 manylinux_2_28_x86_64
"""

import re
import sys

from packaging.utils import parse_wheel_filename
from packaging.version import Version


def main(argv):
    wheel, name_want, version_want, plat_re = argv
    name, version, _build, tags = parse_wheel_filename(
        wheel.replace("\\", "/").rsplit("/", 1)[-1]
    )
    want = Version(version_want)
    print(f"wheel {name} {version} {sorted(map(str, tags))}; requested {want}")
    assert str(name) == name_want, f"name {name} != {name_want}"
    assert (
        str(want) == version_want
    ), f"{version_want} is not the canonical PEP 440 form {want}"
    assert version == want, f"wheel version {version} != requested {want}"
    assert version.pre is None, f"{version} is a/b/rc: this repository never uses them"
    assert len(tags) == 1, tags
    (tag,) = tags
    assert (tag.interpreter, tag.abi) == ("py3", "none"), tag
    assert re.fullmatch(plat_re, tag.platform), f"tag {tag.platform} !~ {plat_re}"
    print("wheel name, version and tag OK")


if __name__ == "__main__":
    main(sys.argv[1:])
