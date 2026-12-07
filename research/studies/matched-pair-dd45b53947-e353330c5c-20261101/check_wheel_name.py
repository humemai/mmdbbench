"""check_wheel_name.py WHEEL_FILENAME DIST VERSION: the wheel is DIST-VERSION-py3-none-manylinux_2_28_x86_64 (packaging's parser)."""
import sys

from packaging.utils import parse_wheel_filename

n, v, _b, t = parse_wheel_filename(sys.argv[1].rsplit("/", 1)[-1])
assert str(n) == sys.argv[2] and str(v) == sys.argv[3], (str(n), str(v))
assert any("manylinux_2_28_x86_64" in str(x) for x in t), t
print("wheel", n, v, sorted(map(str, t)))
