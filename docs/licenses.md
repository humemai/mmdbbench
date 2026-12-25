# Licenses of the databases

The licenses of the 13 databases on the list of the next timed pass ([The next design, 6.1](next-design.md#61-roster-per-lane)). The question this page answers is whether you can use a database in any product, closed ones included, without conditions on your own code. It states what the license texts say and is not legal advice; read the text before you rely on it.

Each license text was read at the pinned version or tag of the repository (the version column), not from the default branch. The pins are those of the repository at this commit; a database whose pin changes gets its row read again.

**Kind.** *Permissive*: use, change and distribute freely, with notice only (Apache-2.0, MIT, the PostgreSQL License, public domain). *Copyleft*: open source, with sharing duties when you distribute it, and for the AGPL also when you offer a modified version over a network (GPL-3.0, AGPL-3.0). *Source-available*: the source can be read, but the license reserves some uses, so it is not an open source license (BSL 1.1, SSPL, the Timescale License, RSALv2, ELv2).

| Database | Pinned version | License of what we run | Kind | License text |
|---|---|---|---|---|
| ArcadeDB | 26.12.1 | Apache-2.0 | Permissive | [LICENSE](https://github.com/ArcadeData/arcadedb/blob/26.12.1/LICENSE) |
| ArangoDB | 3.12.15 | Source: BSL 1.1 (change license Apache-2.0 four years after the release date). Official builds, which are what we run, have terms of their own: the Community License by the release notes (internal business purposes only, and a dataset of at most 100 GiB in production), and an evaluation agreement in the image's license file | Source-available (the source); the official image is more restricted | [LICENSE](https://github.com/arangodb/arangodb/blob/v3.12.15/LICENSE), [release notes](https://docs.arango.ai/arangodb/3.12/release-notes/version-3.12/incompatible-changes-in-3-12/), [Community License](https://arango.ai/community-license/) |
| SurrealDB | 4.1.4 (server image; the embedded form is Python SDK 3.0.0, core 4.0.0) | BSL 1.1 (the use grant excludes offering it as a database service) | Source-available | [LICENSE of 4.0.2](https://github.com/surrealdb/surrealdb/blob/v4.0.2/LICENSE), the newest tag of the public source repository; 4.1.4 has no tag there (read 2026-12-24) |
| HumemDB | 0.6.0 | Apache-2.0 | Permissive | [LICENSE](https://github.com/humemai/humemdb/blob/0.6.0/LICENSE) |
| PostgreSQL | 19.0 | PostgreSQL License | Permissive | [COPYRIGHT](https://github.com/postgres/postgres/blob/REL_19_0/COPYRIGHT) |
| pgvector | 1.0.0 | PostgreSQL License | Permissive | [LICENSE](https://github.com/pgvector/pgvector/blob/v1.0.0/LICENSE) |
| TimescaleDB | 2.32.3 (image `2.32.3-pg18`) | Apache-2.0 outside the `tsl` directory, Timescale License inside it; the image is not built with `OSS_ONLY`, so it contains the `tsl` code | Source-available (as we run it) | [LICENSE](https://github.com/timescale/timescaledb/blob/2.32.3/LICENSE), [tsl/LICENSE-TIMESCALE](https://github.com/timescale/timescaledb/blob/2.32.3/tsl/LICENSE-TIMESCALE), [image build](https://github.com/timescale/timescaledb-docker/blob/main/Dockerfile) |
| DuckDB | 2.0.1 | MIT | Permissive | [LICENSE](https://github.com/duckdb/duckdb/blob/v2.0.1/LICENSE) |
| SQLite | 3.54.1 (through `sqlean.py` 3.54.1.0, the SQLite inside HumemDB 0.5.1; HumemDB 0.6.0 carries 3.55.0) | Public domain (SQLite); the `sqlean.py` wrapper is zlib/libpng | Permissive | [Copyright](https://sqlite.org/copyright.html) |
| MongoDB Community | 9.0.9 | SSPL 1.0 | Source-available | [LICENSE-Community.txt](https://github.com/mongodb/mongo/blob/r9.0.9/LICENSE-Community.txt) |
| Neo4j Community | 2026.11.0 | GPL-3.0 | Copyleft | [LICENSE.txt](https://github.com/neo4j/neo4j/blob/2026.11.0/LICENSE.txt) |
| LadybugDB | 0.24.0 | MIT | Permissive | [LICENSE](https://github.com/LadybugDB/ladybug/blob/v0.24.0/LICENSE) |
| Qdrant | 1.21.0 | Apache-2.0 | Permissive | [LICENSE](https://github.com/qdrant/qdrant/blob/v1.21.0/LICENSE) |
| Elasticsearch | 9.6.0 | Source: your choice of AGPL-3.0-only, SSPL 1.0, or ELv2, with some code under ELv2 only. The Docker image we run: ELv2 | Source-available (the image we run); the source has an AGPL-3.0 option, which is copyleft | [LICENSE.txt](https://github.com/elastic/elasticsearch/blob/v9.6.0/LICENSE.txt), [image label](https://github.com/elastic/elasticsearch/blob/v9.6.0/distribution/docker/build.gradle) |
| Redis | 8.12.2 | Your choice of RSALv2, SSPL 1.0, or AGPL-3.0 | Source-available (RSALv2, SSPL) or copyleft (AGPL-3.0), by the choice you make | [LICENSE.txt](https://github.com/redis/redis/blob/8.12.2/LICENSE.txt) |

The 15 rows are the 13 databases plus two PostgreSQL extensions, pgvector and TimescaleDB, which have licenses of their own.

**What was read where.**

- The Elasticsearch image: the license file inside the pinned image is the Elastic License 2.0, and its `org.label-schema.license` label says `Elastic-License-2.0`.
- The ArangoDB image: the pinned image reports `license: enterprise`, and its license file (`/usr/share/doc/arangodb3/LICENSE.txt.gz`) is an evaluation agreement that allows internal evaluation only. The release notes of 3.12 say that the official Community Edition binaries are under the ArangoDB Community License. The two texts differ, and this page does not decide which one applies. Neither has a clause on benchmarks or on publishing results. We use the image to evaluate the database, and we publish the ArangoDB results.
- The TimescaleDB image: the image build compiles the `tsl` code unless `OSS_ONLY` is set; the `-oss` image variants are the ones without it, and this pin is not one.
- The Redis image: not read inside the image. It is the official image of the release, and the license is read from the source at tag 8.12.2.
- SQLite: the version is the one pinned in `experiments/sqlite_pin.py` (the SQLite that HumemDB 0.5.1 carried; 0.6.0 carries 3.55.0), and the license is read from the project's own statement; there is no repository tag for it. The `sqlean.py` wrapper is under a zlib/libpng license, read in its repository at tag 3.54.1.0.
- SurrealDB: the public repository has no tag `v4.1.4`, so the license is read at `v4.0.2` (BSL 1.1, Licensed Work SurrealDB 4.0, change date 2030-11-03) and on `main`. The use grant is the same in both.
- The permissive rows were read from the first lines of the license file at the tag; the two BSL rows were read in full as to their parameters (licensor, licensed work, use grant, change license).
