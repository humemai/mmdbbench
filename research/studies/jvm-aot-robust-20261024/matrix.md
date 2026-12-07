| probe | variant | repetitions | passed | checks per repetition |
|---|---|---|---|---|
| 1-train-then-use | - | 10 | 10 | no_leftovers, one_cache, run1_ok, run1_trained, run2_mapped, run2_ok, run3_mapped, run3_ok |
| 2-race-8 | - | 20 | 20 | after1_ok, after2_ok, all8_ok, cache_mapped_by_after2, no_leftovers, one_cache, trainers< |
| 3-corrupt | truncate-half | 3 | 3 | healed_by_r3, no_leftovers, one_cache, r1_not_using_bad, r1_ok, r2_ok, r3_ok |
| 3-corrupt | zero-length | 3 | 3 | healed_by_r3, no_leftovers, one_cache, r1_not_using_bad, r1_ok, r2_ok, r3_ok |
| 3-corrupt | random-middle-4k | 3 | 3 | healed_by_r3, no_leftovers, one_cache, r1_not_using_bad, r1_ok, r2_ok, r3_ok |
| 3-corrupt | random-whole | 3 | 3 | healed_by_r3, no_leftovers, one_cache, r1_not_using_bad, r1_ok, r2_ok, r3_ok |
| 3-corrupt | header-zeroed | 3 | 3 | healed_by_r3, no_leftovers, one_cache, r1_not_using_bad, r1_ok, r2_ok, r3_ok |
| 3-corrupt | meta-missing | 3 | 3 | healed_by_r3, no_leftovers, one_cache, r1_not_using_bad, r1_ok, r2_ok, r3_ok |
| 3-corrupt | meta-garbage | 3 | 3 | healed_by_r3, no_leftovers, one_cache, r1_not_using_bad, r1_ok, r2_ok, r3_ok |
| 4-stale | jar-touched | 3 | 3 | good_cache_mapped, good_runs_ok, no_leftovers, r1_not_using_old, r1_ok, r2_ok, r3_ok, retrained_and_used_by_r3 |
| 4-stale | jar-replaced | 3 | 3 | good_cache_mapped, good_runs_ok, no_leftovers, r1_not_using_old, r1_ok, r2_ok, r3_ok, retrained_and_used_by_r3 |
| 4-stale | version-changed | 3 | 3 | good_cache_mapped, good_runs_ok, no_leftovers, r1_not_using_old, r1_ok, r2_ok, r3_ok, retrained_and_used_by_r3 |
| 4-stale | jar-touched-fixed-path | 3 | 3 | good_cache_mapped, good_runs_ok, no_leftovers, r1_not_using_old, r1_ok, r2_ok, r3_ok, retrained_and_used_by_r3 |
| 4-stale | jar-replaced-fixed-path | 3 | 3 | good_cache_mapped, good_runs_ok, no_leftovers, r1_not_using_old, r1_ok, r2_ok, r3_ok, retrained_and_used_by_r3 |
| 5-readonly-dir | - | 3 | 3 | all_ok, no_cache_written |
| 5-path-blocked-by-file | - | 3 | 3 | all_ok, not_trained |
| 5-full-disk-tmpfs-1m | - | 3 | 3 | 3_of_3_checks_ok, trained_at_least_once |
| 5-full-disk-tmpfs-20m | - | 3 | 3 | 3_of_3_checks_ok, trained_at_least_once |
| 6-jdk24-fake | - | 3 | 3 | all_ok, no_aot_flags, nothing_written |
| 6-jre-release-unreadable | - | 3 | 3 | all_ok, no_aot_flags |
| 6-jvm-rejects-aot-flag-(documented-limit) | - | 3 | 3 | ArcadeDBError_reported, exits_nonzero_cleanly, jvm_message_unfiltered, lock_released |
| 6-opt-in-off | - | 3 | 3 | no_aot_flags, no_dir, ok |
| 7-trainer-killed | - | 5 | 5 | all_ok, healed, no_leftovers |

Total: 95 of 95 repetitions passed; SUMMARY runs=514 failed_probe_variants=0
