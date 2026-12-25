-- rewrite: SurrealQL port: replies and likes are the lengths of the incoming arrows of each message
LET $messages = array::flatten(SELECT VALUE array::flatten([<-has_tag<-post, <-has_tag<-comment]) FROM tag WHERE name = $tag);
RETURN SELECT VALUE [pid, replies, likes, messages, score] FROM (
    SELECT record::id(p) AS pid, replies, likes, messages, messages + 2 * replies + 10 * likes AS score FROM (
        SELECT p, math::sum(r) AS replies, math::sum(l) AS likes, count() AS messages FROM (
            SELECT (->has_creator->person)[0] AS p, array::len(<-reply_of) AS r, array::len(<-likes) AS l FROM $messages
        ) GROUP BY p
    )
) ORDER BY score DESC, pid LIMIT 100;
