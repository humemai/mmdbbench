| mapping (permissions, ELF section, file offset) | size, MiB | `Rss`, MiB | `Anonymous`, MiB | `Referenced`, MiB | present pages (pagemap) | 64 KiB windows with a present page | windows fully present | present pages inside fully present windows |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `r--p` .svm_heap at 110.9 MiB | 17.0 | 11.74 | 0.00 | 11.74 | 3006 | 188 | 186 | 99% |
| `rw-p` .svm_heap at 127.9 MiB | 0.2 | 0.23 | 0.00 | 0.23 | 60 | 4 | 3 | 80% |
| `rw-p` .svm_heap at 128.1 MiB | 9.8 | 6.02 | 0.54 | 6.02 | 1542 | 97 | 95 | 99% |
| `r--p` .svm_heap at 138.0 MiB | 22.5 | 3.12 | 0.00 | 3.12 | 798 | 50 | 48 | 96% |
| `r--p` .rela.dyn | 0.1 | 0.09 | 0.00 | 0.09 | 22 | 2 | 1 | 73% |
| `r-xp` .text at 0.1 MiB | 110.4 | 26.71 | 0.00 | 26.71 | 6837 | 431 | 423 | 99% |
| `r--p` .rodata at 110.6 MiB | 0.1 | 0.12 | 0.00 | 0.12 | 32 | 2 | 2 | 100% |
| `r--p` .data.rel.ro at 110.7 MiB | 0.0 | 0.00 | 0.00 | 0.00 | 1 | 1 | 0 | 0% |
| `rw-p` .svm_heap at 110.8 MiB | 49.8 | 0.15 | 0.04 | 0.15 | 38 | 4 | 1 | 42% |
| `rw-p` .bss (anonymous tail) | 0.0 | 0.00 | 0.00 | 0.00 | 1 | 1 | 0 | 0% |
