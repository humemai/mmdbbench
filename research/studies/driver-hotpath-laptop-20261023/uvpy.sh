#!/bin/bash
# the one place the client environment is named: the audit's pins for the shared libraries, arcadedb-driver 0.2.0 from PyPI (the shipped arm),
# plus the optional accelerators and profilers. DRIVER_SRC=<path to python/packages/driver> overlays the fork clone's source instead of the PyPI wheel.
DRV="--with-editable $DRIVER_SRC"
exec uv run --no-project --no-config --python 3.14 --with requests==2.34.2 --with httpx==0.28.1 --with httpcore==1.0.9 --with h11==0.16.0 --with attrs==26.1.0 $DRV --with numpy --with scipy --with orjson --with msgspec --with pyinstrument python "$@"
