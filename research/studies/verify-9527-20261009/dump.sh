#!/usr/bin/env bash
# dump.sh LABEL JDK OUT: the full answers of the checked queries (CPUS as in run.sh)
cd "$(dirname "$0")"; ./run.sh "$1" "$2" dump /w/db q1 top_parts q6 ship_mode q1_nofilter tp_cnt q1_sums_plain ${ALL:+tp_all tp_all_lim} ${SEQ:+q1_seq tp_seq} > "$3"
