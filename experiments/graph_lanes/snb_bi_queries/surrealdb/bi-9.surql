-- rewrite: SurrealQL port: each post's thread is the recursive path over the reply arrows, the dates filtered on the collected messages
LET $threads = (SELECT (->has_creator->person)[0] AS p,
        array::len(array::filter((@.{..+collect+inclusive}<-reply_of<-comment).creationDate, |$d| $d >= $startDate AND $d <= $endDate)) AS n
    FROM post WHERE creationDate >= $startDate AND creationDate <= $endDate);
RETURN SELECT VALUE [pid, firstName, lastName, threads, messages] FROM (
    SELECT record::id(p) AS pid, p.firstName AS firstName, p.lastName AS lastName, threads, messages FROM (
        SELECT p, count() AS threads, math::sum(n) AS messages FROM $threads GROUP BY p
    )
) ORDER BY messages DESC, pid LIMIT 100;
