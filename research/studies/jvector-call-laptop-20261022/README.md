# jvector-call-laptop-20261022

JMH benchmark of the jvector native-call overhead: ns per squareL2 distance call for the arms base, wrapper, head and panama, rotated over fresh forks; see `run_ab.sh` and `ab/ab.txt`.

JVM flags: measured with default object headers, without `-XX:+UseCompactObjectHeaders`; 2026-10-23, before the compact-headers rule of 2026-10-27; all arms ran with the same JVM flags, so ratios and directions hold; absolute ns per call could differ with -XX:+UseCompactObjectHeaders (caveat added 2026-11-02).
