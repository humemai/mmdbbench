-- rewrite: SurrealQL has no weighted shortest path: Bellman-Ford over the frontier as an array::fold from person2, the weights being symmetric (128 rounds at most)
LET $src = type::record('person', $person2Id);
LET $goals = array::complement(array::flatten(SELECT VALUE <-work_at<-person FROM company WHERE name = $company), [$src]);
LET $out = array::fold(array::range(0..128), { r: [{ k: $src, v: 0 }], f: [{ k: $src, v: 0 }] }, |$s, $i| {
    IF array::len($s.f) = 0 { RETURN $s };
    LET $c = array::flatten(SELECT VALUE (SELECT out AS k, $parent.v + w AS v, 1000000000 AS o FROM $parent.k->bi20_weight) FROM $s.f);
    LET $m = (SELECT k, math::min(v) AS v, math::min(o) AS o FROM array::flatten([(SELECT k, v, v AS o FROM $s.r), $c]) GROUP BY k);
    LET $goal = math::min(array::flatten([[1000000000], (SELECT VALUE v FROM $m WHERE k IN $goals)]));
    RETURN { r: (SELECT k, v FROM $m), f: (SELECT k, v FROM $m WHERE v < o AND v <= $goal) };
});
IF array::len($out.f) > 0 { THROW 'BI20: a shortest path needs more than 128 rounds' };
LET $found = (SELECT record::id(k) AS a, v FROM $out.r WHERE k IN $goals);
LET $best = math::min(array::flatten([[1000000000], $found.v]));
RETURN SELECT VALUE [a, v] FROM $found WHERE v = $best ORDER BY a LIMIT 20;
