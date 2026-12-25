-- rewrite: SurrealQL has no weighted shortest path: the official edge weights, then Bellman-Ford over the frontier as an array::fold (128 rounds at most, an error if more are needed)
LET $posts = array::flatten(SELECT VALUE ->container_of->post FROM forum WHERE creationDate >= $startDate AND creationDate <= $endDate);
LET $comments = array::flatten(SELECT VALUE @.{..+collect}<-reply_of<-comment FROM $posts);
LET $replies = (SELECT (->has_creator->person)[0] AS x, (->reply_of->(post, comment))[0] AS parent FROM $comments);
LET $scored = (SELECT x, (parent->has_creator->person)[0] AS y, IF record::tb(parent) = 'post' { 10 } ELSE { 5 } AS w FROM $replies);
LET $pairs = (SELECT a, b, math::sum(w) AS w FROM (
    SELECT IF x < y { x } ELSE { y } AS a, IF x < y { y } ELSE { x } AS b, w FROM $scored WHERE x != y AND y IN x->knows->person
) GROUP BY a, b);
LET $edges = (SELECT a, b, <float>10 / (math::sum(w) + 10) AS c FROM array::flatten([
    (SELECT in AS a, out AS b, 0 AS w FROM knows), $pairs, (SELECT b AS a, a AS b, w FROM $pairs)]) GROUP BY a, b);
LET $adj = object::from_entries((SELECT VALUE [<string>a, e] FROM (SELECT a, array::group({ k: b, c: c }) AS e FROM $edges GROUP BY a)));
LET $src = type::record('person', $person1Id);
LET $dst = type::record('person', $person2Id);
LET $out = array::fold(array::range(0..128), { r: [{ k: $src, v: 0.0 }], f: [{ k: $src, v: 0.0 }] }, |$s, $i| {
    IF array::len($s.f) = 0 { RETURN $s };
    LET $next = (SELECT v, $adj[<string>k] ?? [] AS n FROM $s.f);
    LET $c = (SELECT n.k AS k, v + n.c AS v, 1e18 AS o FROM (SELECT v, n FROM $next SPLIT n) WHERE type::is_object(n));
    LET $m = (SELECT k, math::min(v) AS v, math::min(o) AS o FROM array::flatten([(SELECT k, v, v AS o FROM $s.r), $c]) GROUP BY k);
    LET $goal = math::min(array::flatten([[1e18], (SELECT VALUE v FROM $m WHERE k = $dst)]));
    RETURN { r: (SELECT k, v FROM $m), f: (SELECT k, v FROM $m WHERE v < o AND v <= $goal) };
});
IF array::len($out.f) > 0 { THROW 'BI15: the shortest path needs more than 128 rounds' };
RETURN [[(SELECT VALUE v FROM $out.r WHERE k = $dst)[0] ?? -1.0]];
