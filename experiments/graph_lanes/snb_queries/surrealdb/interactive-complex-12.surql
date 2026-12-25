-- Written for mmdbbench from the query's definition (LDBC SNB Interactive v1): LDBC publishes no SurrealQL.
LET $f1 = array::distinct(array::concat($p->KNOWS->person, $p<-KNOWS<-person));
LET $base = (SELECT VALUE id FROM tagclass WHERE name = $tagClassName);
LET $below = array::flatten($base.map(|$c| $c.{..+collect}<-IS_SUBCLASS_OF<-tagclass ?? []));
LET $classes = array::distinct(array::concat($base, $below));
LET $wanted = array::distinct(array::concat(array::flatten($classes<-HAS_TYPE<-tag), (SELECT VALUE id FROM tag WHERE name = $tagClassName)));
LET $replies = (SELECT id AS comment, array::first(->HAS_CREATOR->person) AS friend,
  array::intersect(array::flatten(->REPLY_OF->(message WHERE label = "Post")->HAS_TAG->tag), $wanted) AS tags
  FROM array::flatten($f1<-HAS_CREATOR<-message) WHERE label = "Comment");
LET $per = (SELECT friend, count() AS replyCount, array::group(tags) AS tags FROM $replies WHERE array::len(tags) > 0 GROUP BY friend);
LET $rows = (SELECT friend.key AS personId, friend.firstName AS personFirstName, friend.lastName AS personLastName, array::distinct(array::flatten(tags)).name AS tagNames, replyCount FROM $per);
RETURN SELECT * FROM $rows ORDER BY replyCount DESC, personId LIMIT 20;
