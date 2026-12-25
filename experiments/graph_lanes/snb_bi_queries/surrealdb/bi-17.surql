-- rewrite: SurrealQL port: the forum of a message is found up the reply arrows; the first message of each person and forum is enough for the time test
LET $t = (SELECT VALUE id FROM tag WHERE name = $tag)[0];
LET $delay = <duration>(<string>$delta + 'h');
LET $tagged = (SELECT id, creationDate AS at, (->has_creator->person)[0] AS p,
        ((IF record::tb(id) = 'post' { [id] } ELSE { @.{..}(->reply_of->(post, comment)) })[0]<-container_of<-forum)[0] AS forum
    FROM array::flatten([$t<-has_tag<-post, $t<-has_tag<-comment]));
LET $seconds = (SELECT id AS m2, at, p AS p3, forum AS f2, forum->has_member->person AS members2,
        array::flatten(SELECT VALUE ->has_creator->person FROM $parent.id<-reply_of<-comment WHERE $t IN ->has_tag->tag) AS repliers
    FROM $tagged);
LET $second = (SELECT * FROM $seconds WHERE array::len(repliers) > 0);
LET $first = (SELECT p, forum, time::min(at) AS at FROM $tagged GROUP BY p, forum);
LET $found = array::flatten(SELECT VALUE (
        SELECT $parent.p AS p, m2 FROM $second
        WHERE at > $parent.at + $delay AND f2 != $parent.forum AND p3 IN $parent.members AND $parent.p NOTINSIDE members2
            AND array::len(array::complement(array::intersect(repliers, $parent.members), [p3])) > 0
    ) FROM (SELECT p, at, forum, forum->has_member->person AS members FROM $first));
RETURN SELECT VALUE [pid, n] FROM (
    SELECT record::id(p) AS pid, n FROM (SELECT p, count() AS n FROM (SELECT p, m2 FROM $found GROUP BY p, m2) GROUP BY p)
) ORDER BY n DESC, pid LIMIT 10;
