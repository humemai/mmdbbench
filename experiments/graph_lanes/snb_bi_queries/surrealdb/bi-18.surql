-- rewrite: SurrealQL port: the second friend hops of each interested person, one row per mutual friend, then grouped by the pair
LET $interested = array::flatten(SELECT VALUE <-has_interest<-person FROM tag WHERE name = $tag);
LET $rows = (SELECT id AS p1, array::filter(array::flatten(->knows->person->knows->person),
        |$q| $q != $parent.id AND $q IN $interested AND $q NOTINSIDE $parent.id->knows->person) AS p2
    FROM $interested);
RETURN SELECT VALUE [a, b, n] FROM (
    SELECT record::id(p1) AS a, record::id(p2) AS b, n FROM (
        SELECT p1, p2, count() AS n FROM (SELECT p1, p2 FROM $rows SPLIT p2) WHERE type::is_record(p2) GROUP BY p1, p2
    )
) ORDER BY n DESC, a, b LIMIT 20;
