-- rewrite: SurrealQL port: the two subgraphs are two grouped row sets, joined by grouping both on the person
LET $endA = $dateA + 1d;
LET $endB = $dateB + 1d;
LET $a = (SELECT VALUE id FROM tag WHERE name = $tagA)[0];
LET $b = (SELECT VALUE id FROM tag WHERE name = $tagB)[0];
LET $ga = (SELECT p, count() AS n FROM (SELECT (->has_creator->person)[0] AS p FROM array::flatten([
    $a<-has_tag<-(post WHERE creationDate >= $dateA AND creationDate < $endA),
    $a<-has_tag<-(comment WHERE creationDate >= $dateA AND creationDate < $endA)])) GROUP BY p);
LET $gb = (SELECT p, count() AS n FROM (SELECT (->has_creator->person)[0] AS p FROM array::flatten([
    $b<-has_tag<-(post WHERE creationDate >= $dateB AND creationDate < $endB),
    $b<-has_tag<-(comment WHERE creationDate >= $dateB AND creationDate < $endB)])) GROUP BY p);
LET $pa = $ga.p;
LET $pb = $gb.p;
LET $rows = array::flatten([
    (SELECT p, n AS ca, 0 AS cb, 1 AS side FROM $ga WHERE array::len(array::intersect(p->knows->person, $pa)) <= $maxKnowsLimit),
    (SELECT p, 0 AS ca, n AS cb, 1 AS side FROM $gb WHERE array::len(array::intersect(p->knows->person, $pb)) <= $maxKnowsLimit)]);
RETURN SELECT VALUE [pid, ca, cb] FROM (
    SELECT record::id(p) AS pid, ca, cb, ca + cb AS total FROM (
        SELECT p, math::sum(ca) AS ca, math::sum(cb) AS cb, math::sum(side) AS sides FROM $rows GROUP BY p
    ) WHERE sides = 2
) ORDER BY total DESC, pid LIMIT 20;
