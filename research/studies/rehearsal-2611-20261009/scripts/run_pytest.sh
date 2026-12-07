#!/usr/bin/env bash
# bindings test suite against a wheel, cores 12-15
W=$BUILD_SCRATCH/rehearsal-2611; WHL=$1; TAG=$2
docker run --rm --name rehearsal-pytest-$TAG --cpuset-cpus 12-15 --memory 8g \
  -v $W/wt:/repo:ro -v $(dirname $WHL):/whl:ro python:3.12-slim bash -c "
  set -e; pip install -q uv >/dev/null 2>&1
  mkdir -p /w/bindings && cp -r /repo/bindings/python /w/bindings/python && rm -rf /w/bindings/python/src/arcadedb_embedded
  cp -r /repo/docs /w/docs 2>/dev/null || true
  uv pip install -q --system /whl/$(basename $WHL) 'pytest>=9.0.3' pytest-cov numpy requests 'psycopg[binary]' adbc-driver-postgresql redis neo4j pymongo pyarrow pandas 2>&1 | tail -2
  cd /w/bindings/python && timeout 3000 python -m pytest -p no:cacheprovider tests -q -o addopts='' -rfE 2>&1 | tail -80"
