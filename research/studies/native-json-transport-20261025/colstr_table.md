| arm | n | load s | rows/s | spread % | rows (tolist, dict) | serialize+utf8 | pack (transpose, layout) | crossing call | commit | other | young GCs | GC pause s | alloc GB | copied GB | RSS MB | checks |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| n-json-mixed-i0 | 2 | 34.6 | 28921 | 0 | 2.5 | 14.3 | 0.00 | 17.1 | 0.28 | 0.4 | 164 | 3.1 | 8.4 | 3.3 | 960 | ok |
| c-json-mixed-i0 | 2 | 34.2 | 29230 | 0 | 2.6 | 14.1 | 0.00 | 16.9 | 0.27 | 0.4 | 164 | 3.1 | 8.4 | 3.3 | 963 | ok |
| c-rows-mixed-i0 | 2 | 10.0 | 99904 | 1 | 2.6 | 0.0 | 1.04 | 5.5 | 0.49 | 0.4 | 49 | 1.1 | 2.5 | 1.8 | 904 | ok |
| c-cols-mixed-i0 | 2 | 6.1 | 163304 | 0 | 0.0 | 0.0 | 0.10 | 6.0 | 0.00 | 0.0 | 49 | 1.1 | 2.5 | 1.8 | 771 | ok |
| n-json-mixed-i1 | 2 | 43.5 | 22991 | 0 | 2.5 | 14.3 | 0.00 | 19.3 | 7.01 | 0.4 | 296 | 6.4 | 15.2 | 5.6 | 985 | ok |
| c-json-mixed-i1 | 2 | 42.9 | 23286 | 1 | 2.5 | 14.2 | 0.00 | 19.0 | 6.83 | 0.4 | 300 | 6.1 | 15.2 | 5.7 | 988 | ok |
| c-rows-mixed-i1 | 2 | 19.0 | 52670 | 1 | 2.5 | 0.0 | 1.04 | 7.5 | 7.56 | 0.4 | 166 | 4.6 | 9.4 | 4.1 | 956 | ok |
| c-cols-mixed-i1 | 2 | 15.1 | 66380 | 2 | 0.0 | 0.0 | 0.10 | 15.0 | 0.00 | 0.0 | 169 | 4.4 | 9.4 | 4.0 | 816 | ok |
| n-cols-numvec-i1 | 2 | 13.6 | 73584 | 0 | 0.0 | 0.0 | 0.14 | 13.5 | 0.00 | 0.0 | 165 | 3.5 | 9.0 | 3.6 | 903 | ok |
| c-cols-numvec-i1 | 2 | 13.6 | 73671 | 0 | 0.0 | 0.0 | 0.00 | 13.6 | 0.00 | 0.0 | 177 | 3.9 | 9.0 | 3.8 | 590 | ok |

- c-rows-mixed-i0: 10.0 s against 34.6 s for the dev1 JSON arm (0.29x of dev1; 0.29x of the JSON control inside the prototype image, 34.2 s); in-image allocation 2.5 GB against 8.4 GB, copied 1.8 GB against 3.3 GB.
- c-cols-mixed-i0: 6.1 s against 34.6 s for the dev1 JSON arm (0.18x of dev1; 0.18x of the JSON control inside the prototype image, 34.2 s); in-image allocation 2.5 GB against 8.4 GB, copied 1.8 GB against 3.3 GB.
- c-rows-mixed-i1: 19.0 s against 43.5 s for the dev1 JSON arm (0.44x of dev1; 0.44x of the JSON control inside the prototype image, 42.9 s); in-image allocation 9.4 GB against 15.2 GB, copied 4.1 GB against 5.6 GB.
- c-cols-mixed-i1: 15.1 s against 43.5 s for the dev1 JSON arm (0.35x of dev1; 0.35x of the JSON control inside the prototype image, 42.9 s); in-image allocation 9.4 GB against 15.2 GB, copied 4.0 GB against 5.6 GB.
