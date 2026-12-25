-- rewrite: SurrealQL port: the threads of the posts in the wanted languages, their short messages counted per author, every person counted
LET $messages = array::flatten(SELECT VALUE @.{..+collect+inclusive}<-reply_of<-comment FROM post WHERE language IN $languages);
LET $rows = array::flatten([
    (SELECT (->has_creator->person)[0] AS p, 1 AS n FROM $messages WHERE content != NONE AND length < $lengthThreshold AND creationDate > $startDate),
    (SELECT id AS p, 0 AS n FROM person)]);
RETURN SELECT VALUE [messageCount, people] FROM (
    SELECT messageCount, count() AS people FROM (SELECT p, math::sum(n) AS messageCount FROM $rows GROUP BY p) GROUP BY messageCount
) ORDER BY people DESC, messageCount DESC;
