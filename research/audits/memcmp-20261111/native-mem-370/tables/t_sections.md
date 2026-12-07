| ELF section | size on disk, MiB | resident after `import arcadedb`, MiB | after the library and isolate load, MiB | after `create_database`, MiB | after the workload, MiB | of which private copies (copy-on-write) after the workload, MiB |
|---|---:|---:|---:|---:|---:|---:|
| `.text` | 110.33 | 0.00 | 3.38 | 16.23 | 26.64 | 0.00 |
| `.rodata` | 0.10 | 0.00 | 0.10 | 0.10 | 0.10 | 0.00 |
| `.svm_heap` | 49.62 | 0.00 | 3.76 | 17.18 | 21.14 | 0.57 |
| alignment gaps between sections | 0.00 | 0.00 | 0.16 | 0.16 | 0.16 | 0.00 |
| 21 other small sections (.note.gnu.build-id, .gnu.hash, .dynsym, .dynstr, .gnu.version, .gnu.version_r, .rela.dyn, .rela.plt, .init, .plt, .fini, .eh_frame_hdr, .eh_frame, .init_array, .fini_array, .data.rel.ro, .dynamic, .got, .got.plt, .data, .bss) | 0.13 | 0.00 | 0.14 | 0.14 | 0.14 | 0.02 |
| **all pages of the library** (the file is 160.5 MiB) | 160.50 | 0.00 | 7.54 | 33.80 | 48.19 | 0.59 |
| cross-check: `Rss` summed over the library's mappings in `smaps` |  | 0.00 | 7.54 | 33.80 | 48.19 |  |
