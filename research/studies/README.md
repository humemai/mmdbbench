# Study kits

Each directory is one study: the rules (`README.txt`), the scripts that run it, and the small tables it fixes in advance. Raw run directories, logs, and files over a few hundred kilobytes are left out.

| kit | what it holds |
|---|---|
| `small-pass-20270102` | The kit of the next small-size run (#794, #993, #1065): every lane, with 1, 2, and 4 clients. |
| `small-pass-20261227` | The sealed kit before it, with the checksums of its expected answers. Not run again. |
| `cross-model-small-data-20261222` | Builds the small cross-model data (cases and citations). |
| `data-ldbc-20261204` | Builds the LDBC data. |
| `data-text-vector-20261204` | Builds the text and vector data. |
| `data-tpc-tsbs-20261204` | Builds the TPC and TSBS data. |
| `openalex-small-20261204` | The sampling of the small OpenAlex data. |
| `e2-recall-point-20261025` | The recall point of the cross-model vector step. |
| `surrealdb-delete-4x-20261218c` | The delete check behind the SurrealDB server pin. |

The other study kits (the earlier harness and the Python bindings) are no longer on `main`. They are at commit [`a407ee24`](https://github.com/humemai/mmdbbench/tree/a407ee24/research/studies).
