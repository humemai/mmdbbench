#!/usr/bin/env bash
# feas.sh WHEEL : feasibility script under taskset cores 4,5,8-15 ; stderr kept
exec taskset -c 4,5,8-15 uv run --no-project --offline --python 3.12 --with numpy==2.5.0 --with JPype1==1.7.1 --with "$1" python -I "$(dirname "$0")/feas.py" 2>&1
