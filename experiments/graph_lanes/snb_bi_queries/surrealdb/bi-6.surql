-- rewrite: SurrealQL port: the (poster, liker) pairs are grouped by liker, so each liker's popularity is counted once
LET $messages = array::flatten(SELECT VALUE array::flatten([<-has_tag<-post, <-has_tag<-comment]) FROM tag WHERE name = $tag);
LET $pairs = (SELECT p1, p2 FROM (
    SELECT (->has_creator->person)[0] AS p1, array::flatten([<-likes<-person, [NULL]]) AS p2 FROM $messages SPLIT p2
) GROUP BY p1, p2);
LET $scored = (SELECT p1s, IF p2 = NULL { 0 } ELSE {
        array::len(p2<-has_creator<-post<-likes) + array::len(p2<-has_creator<-comment<-likes)
    } AS s FROM (SELECT p2, array::group(p1) AS p1s FROM $pairs GROUP BY p2));
RETURN SELECT VALUE [pid, score] FROM (
    SELECT record::id(p1s) AS pid, score FROM (
        SELECT p1s, math::sum(s) AS score FROM (SELECT p1s, s FROM $scored SPLIT p1s) GROUP BY p1s
    )
) ORDER BY score DESC, pid LIMIT 100;
