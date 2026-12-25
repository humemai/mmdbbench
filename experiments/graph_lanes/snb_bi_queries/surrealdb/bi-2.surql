-- rewrite: SurrealQL port: the two windows are filters over the dates of each tag's messages, read through the graph arrows
LET $mid = $date + 100d;
LET $end = $date + 200d;
RETURN SELECT VALUE [name, c1, c2, diff] FROM (
    SELECT name, c1, c2, math::abs(c1 - c2) AS diff FROM (
        SELECT name,
               array::len(array::filter(dates, |$d| $d >= $date AND $d < $mid)) AS c1,
               array::len(array::filter(dates, |$d| $d >= $mid AND $d < $end)) AS c2
        FROM (SELECT name, array::flatten([<-has_tag<-post.creationDate, <-has_tag<-comment.creationDate]) AS dates
              FROM array::flatten(SELECT VALUE <-has_type<-tag FROM tagclass WHERE name = $tagClass))
    )
) ORDER BY diff DESC, name LIMIT 100;
