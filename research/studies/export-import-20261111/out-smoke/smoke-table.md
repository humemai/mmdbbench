| wheel | cell | phase | wall s | peak VmHWM MiB | VmHWM after open MiB |
|---|---|---|---:|---:|---:|
| native | doc:mix | gen | 0.979 | 150.0 | 98.2 |
| native | doc:mix | export:sql | 0.292 | 141.4 | 90.6 |
| native | doc:mix | export:py | 0.296 | 140.8 | 90.6 |
| native | doc:mix | import | 0.343 | 148.8 | 89.7 |
| native | doc:mix | backup | 0.034 | 108.8 | 90.7 |
| native | doc:mix | restore | 0.011 | 19.9 | 19.5 |
| native | graph:mix | gen | 0.891 | 199.1 | 100.1 |
| native | graph:mix | export:sql | 0.476 | 147.5 | 90.9 |
| native | graph:mix | export:py | 0.494 | 146.9 | 90.9 |
| native | graph:mix | import | 1.263 | 172.3 | 89.7 |
| native | graph:mix | backup | 0.073 | 112.2 | 90.9 |
| native | graph:mix | restore | 0.023 | 19.9 | 19.5 |
| native | vec:mix | gen | 7.231 | 634.9 | 100.2 |
| native | vec:mix | export:sql | 8.928 | 185.4 | 90.7 |
| native | vec:mix | export:py | 8.883 | 184.3 | 90.9 |
| native | vec:mix | import | 4.520 | 411.9 | 89.7 |
| native | vec:mix | backup | 0.557 | 113.3 | 90.8 |
| native | vec:mix | restore | 0.188 | 19.9 | 19.4 |
| jvm | doc:mix | gen | 2.051 | 259.7 | 166.1 |
| jvm | doc:mix | export:sql | 0.690 | 254.9 | 156.5 |
| jvm | doc:mix | export:py | 0.756 | 319.5 | 154.5 |
| jvm | doc:mix | import | 1.535 | 309.1 | 155.5 |
| jvm | doc:mix | backup | 0.094 | 170.0 | 151.2 |
| jvm | doc:mix | restore | 0.010 | 19.8 | 19.4 |
| jvm | graph:mix | gen | 3.008 | 387.1 | 169.3 |
| jvm | graph:mix | export:sql | 1.169 | 347.1 | 159.8 |
| jvm | graph:mix | export:py | 1.172 | 347.8 | 151.2 |
| jvm | graph:mix | import | 2.917 | 380.7 | 139.9 |
| jvm | graph:mix | backup | 0.117 | 173.8 | 153.6 |
| jvm | graph:mix | restore | 0.023 | 20.1 | 19.5 |
| jvm | vec:mix | gen | 5.327 | 866.6 | 165.8 |
| jvm | vec:mix | export:sql | 10.246 | 369.4 | 152.4 |
| jvm | vec:mix | export:py | 10.207 | 326.0 | 153.2 |
| jvm | vec:mix | import | 4.994 | 707.8 | 158.3 |
| jvm | vec:mix | backup | 0.636 | 173.6 | 152.3 |
| jvm | vec:mix | restore | 0.180 | 19.9 | 19.4 |

| wheel | shape | export file bytes (compressed) | plain JSONL bytes | plain / compressed |
|---|---|---:|---:|---:|
| native | doc | 1161218 | 5157335 | 4.44 |
| native | graph | 1789949 | 10249670 | 5.73 |
| native | vec | 38357996 | 95940229 | 2.50 |
| jvm | doc | 1139567 | 4068321 | 3.57 |
| jvm | graph | 1788372 | 10249293 | 5.73 |
| jvm | vec | 38350359 | 95940229 | 2.50 |
