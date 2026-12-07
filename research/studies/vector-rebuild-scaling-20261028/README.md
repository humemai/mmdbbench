# vector-rebuild-scaling-20261028

How LSM_VECTOR's async graph rebuild scales on upstream main: seconds of one rebuild per run, information for a scaling table and not an A/B claim.

JVM flags: measured with default object headers, without `-XX:+UseCompactObjectHeaders`; 2026-10-28, the rule dates from 2026-10-27; all arms ran with the same JVM flags, so ratios and directions hold; absolute rebuild seconds could differ with -XX:+UseCompactObjectHeaders (caveat added 2026-11-02).
