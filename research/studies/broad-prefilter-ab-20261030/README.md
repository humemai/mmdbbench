# broad-prefilter-ab-20261030

Timed A/B of the broad `queryNodes` control of ArcadeData/arcadedb#10921 between the merge 9b171025bb and its parent f107a15d8e (BroadPrefilterProbe on JDK 25); see `run_ab.sh` and `comment-10921-broad.md`.

JVM flags: measured with default object headers, without `-XX:+UseCompactObjectHeaders`; 2026-10-30, after the rule of 2026-10-27; `comment-10921-broad.md` compares two arms under the same flags, so its ratio and direction hold; absolute ms would differ with -XX:+UseCompactObjectHeaders (caveat added 2026-11-02).
