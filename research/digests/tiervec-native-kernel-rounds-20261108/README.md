# tiervec native-image kernel rounds (2026-11-08)

Branch `native-perf-experiment` of humemai/tiervec (experiment only, never merged). GitHub-hosted runners (x86: AMD EPYC 9V45 with AVX-512; arm64: ubuntu-24.04-arm Neoverse-N2 VM and macos-15 Apple M1 VM), so ratios are meaningful and absolute times are not laptop times.

- round 2 (run 42451474431): x86, tiervec VKernels vs textbook kernels, native flags. Parsed: round2-x86-parsed.txt.
- round 3 (runs 42452889343, 42452958535): ARM species study (64/128/256/512/preferred). Parsed with parse3.py.
- round 4 (runs 42454804155 x86, 42454804152 ARM, commit 5327a22): fixed-order horizontal sums (L = lane() pairwise tree, A = intoArray then scalar tree) and masked tail (M), dims 128, 100, 768, 770. Parsed: round4-*-parsed.txt; raw logs next to them. No MISMATCH line in either log (the new variants agree with the scalar result).

Read the parsed files with the header line of each table: columns are median ns per call, `xS` is best scalar / variant.
- round 5 (runs 42460854709 x86, 42460854630 ARM, commit 1f44961): SQ8 / int8 / block kernels (dotI8, dotF8, dotF8x4, block16) in the image: `cur` (VKernels form, species fixed), `tx` (textbook), `cv` (wide byte load + convert), against scalar loops. Parsed: round5-*-parsed.txt; compact5.py prints ns per vector and the speedup over the best scalar loop. No MISMATCH, no build failure.
