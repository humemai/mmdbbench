#!/bin/bash
exec uv run --no-project --no-config --python 3.14 --with requests==2.34.2 --with "psycopg[binary]==3.3.6" --with neo4j --with numpy python "$@"
