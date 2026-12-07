UNTIMED. arcadedata/arcadedb:26.10.2, -m 8g, -Xmx4g, G1, 400000 documents + query mix, MiB, runs in order (median).

| metric | pinned (-Xms=-Xmx) | unset (-Xmx only) |
|---|---|---|
| idle RSS | 254, 256, 256 (256) | 123, 125, 126 (125) |
| peak RSS (VmHWM) | 2881, 2855, 2886 (2881) | 1135, 1500, 863 (1135) |
| end RSS | 2874, 2844, 2874 (2874) | 700, 558, 629 (629) |
| cgroup peak | 3143, 3045, 3077 (3077) | 1294, 1717, 1041 (1294) |
| heap committed, idle | 4096, 4096, 4096 (4096) | 80, 80, 80 (80) |
| heap committed, end | 4096, 4096, 4096 (4096) | 420, 408, 448 (420) |
| heap committed, max sample | 4096, 4096, 4096 (4096) | 654, 608, 488 (608) |
| heap used, end | 1991, 1863, 1982 (1982) | 161, 349, 330 (330) |

JVM read-back (InitialHeapSize, MaxHeapSize, GC, -Xm flags): {'pinned': [('4294967296', '4294967296', 'G1', '-Xms4g -Xmx4g')], 'unset': [('134217728', '4294967296', 'G1', '-Xmx4g')]}
runs ok 6 of 6
