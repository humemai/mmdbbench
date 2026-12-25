-- rewrite: SurrealQL port: the two passes (total, then groups) are a LET and a grouped subquery; Message is the tables post and comment
LET $total = (SELECT count() AS c FROM post, comment WHERE creationDate < $datetime GROUP ALL)[0].c;
RETURN SELECT VALUE [y, isComment, cat, c, avgLength, sumLength, <float>c / $total] FROM (
    SELECT y, isComment, cat, count() AS c, math::mean(length) AS avgLength, math::sum(length) AS sumLength FROM (
        SELECT time::year(creationDate) AS y, record::tb(id) = 'comment' AS isComment,
               IF length < 40 { 0 } ELSE IF length < 80 { 1 } ELSE IF length < 160 { 2 } ELSE { 3 } AS cat, length
        FROM post, comment WHERE creationDate < $datetime AND content != NONE
    ) GROUP BY y, isComment, cat
) ORDER BY y DESC, isComment, cat;
