"""native_info.py WANT_PY_FULL ENGINE_VER WHEEL_VER: run inside `uv run --no-project --with <native wheel> python -I`. Reports and asserts the bindings _build_info."""
import sys

import arcadedb

want_py, want_eng, want_ver = sys.argv[1:4]
print("package", arcadedb.__version__, "backend", arcadedb.__backend__)
print("SOURCE_COMMIT", arcadedb.SOURCE_COMMIT)
print("ENGINE_VERSION", arcadedb.ENGINE_VERSION)
print("NATIVE_IMAGE", arcadedb.NATIVE_IMAGE)
assert arcadedb.__backend__ == "native", arcadedb.__backend__
assert arcadedb.__version__ == want_ver, arcadedb.__version__
assert arcadedb.SOURCE_COMMIT == want_py, arcadedb.SOURCE_COMMIT  # the full 40 characters of dd45b53947
assert arcadedb.ENGINE_VERSION == want_eng, arcadedb.ENGINE_VERSION
assert "-O3" in arcadedb.NATIVE_IMAGE, arcadedb.NATIVE_IMAGE
print("VERIFY python ok: bindings", want_py[:10], "image", arcadedb.NATIVE_IMAGE)
