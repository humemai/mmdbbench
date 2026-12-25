-- rewrite: SurrealQL port: the scores are rows grouped by person; each scored person's score is sent to the friends and grouped again
LET $t = (SELECT VALUE id FROM tag WHERE name = $tag)[0];
LET $messages = array::flatten([
    $t<-has_tag<-(post WHERE creationDate > $startDate AND creationDate < $endDate),
    $t<-has_tag<-(comment WHERE creationDate > $startDate AND creationDate < $endDate)]);
LET $scores = (SELECT p, math::sum(s) AS score FROM array::flatten([
    (SELECT id AS p, 100 AS s FROM $t<-has_interest<-person),
    (SELECT (->has_creator->person)[0] AS p, 1 AS s FROM $messages)]) GROUP BY p);
LET $fromFriends = (SELECT p, 0 AS own, fs, 0 AS scored FROM (SELECT p->knows->person AS p, score AS fs FROM $scores SPLIT p) WHERE type::is_record(p));
LET $rows = array::flatten([(SELECT p, score AS own, 0 AS fs, 1 AS scored FROM $scores), $fromFriends]);
RETURN SELECT VALUE [pid, score, friends] FROM (
    SELECT record::id(p) AS pid, score, friends, score + friends AS total FROM (
        SELECT p, math::sum(own) AS score, math::sum(fs) AS friends, math::max(scored) AS scored FROM $rows GROUP BY p
    ) WHERE scored = 1
) ORDER BY total DESC, pid LIMIT 100;
