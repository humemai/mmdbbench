#!/usr/bin/env bash
cd $(dirname $0) && uv run --no-project --offline --python 3.12 --with numpy==2.5.4 python -I regex_variants.py $BUILD_SCRATCH/bindings-post1-glue-ab-20261109/x/B-jvm
