-- rewrite: SurrealQL has no weighted shortest path: Bellman-Ford over the frontier as an array::fold, one per person of the first city (128 rounds at most, an error if more are needed)
LET $starts = array::flatten(SELECT VALUE <-is_located_in<-person FROM type::record('city', $city1Id));
LET $goals = array::flatten(SELECT VALUE <-is_located_in<-person FROM type::record('city', $city2Id));
LET $found = array::flatten(SELECT VALUE {
    LET $src = $this.id;
    LET $out = array::fold(array::range(0..128), { r: [{ k: $src, v: 0 }], f: [{ k: $src, v: 0 }] }, |$s, $i| {
        IF array::len($s.f) = 0 { RETURN $s };
        LET $c = array::flatten(SELECT VALUE (SELECT out AS k, $parent.v + w AS v, 1000000000 AS o FROM $parent.k->bi19_weight) FROM $s.f);
        LET $m = (SELECT k, math::min(v) AS v, math::min(o) AS o FROM array::flatten([(SELECT k, v, v AS o FROM $s.r), $c]) GROUP BY k);
        LET $goal = math::min(array::flatten([[1000000000], (SELECT VALUE v FROM $m WHERE k IN $goals)]));
        RETURN { r: (SELECT k, v FROM $m), f: (SELECT k, v FROM $m WHERE v < o AND v <= $goal) };
    });
    IF array::len($out.f) > 0 { THROW 'BI19: a shortest path needs more than 128 rounds' };
    RETURN (SELECT record::id($src) AS a, record::id(k) AS b, v FROM $out.r WHERE k IN $goals);
} FROM $starts);
LET $best = math::min(array::flatten([[1000000000], $found.v]));
RETURN SELECT VALUE [a, b, v] FROM $found WHERE v = $best ORDER BY a, b;
