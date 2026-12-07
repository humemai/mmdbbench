# Pins of study s245-save-medium (ArcadeData/arcadedb-python #245). In SHA256SUMS: a change is a new kit.
# One base wheel (the CI native wheel 26.12.1.dev0, sha256 dab39a26...), two copies that differ in ONE file, _native/records.py:
# A (and Z) = main c9b8b55's file, B = PR 569 (f3e28dd), both through nativize_sources (make_wheels.py; sources in src/).
CELL=save_medium
PYV=3.12
NUMPY=2.5.4
PYARROW=26.0.0
A_WHEEL=arcadedb-26.12.1.dev0-py3-none-manylinux_2_28_x86_64.whl
A_SHA=dab39a260d90646a6e58e831898a3f36e8d074d2927e2fabad68c03ee779c4c1
B_WHEEL=arcadedb-26.12.1.dev0-py3-none-manylinux_2_28_x86_64.whl
B_SHA=a7ad708f76b9706454680b76baaf008fc280a0d03531e4db91e4d3b2a04a6e93
