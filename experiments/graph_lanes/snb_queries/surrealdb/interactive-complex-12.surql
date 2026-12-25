-- Written for mmdbbench from the query's definition (LDBC SNB Interactive v1): LDBC publishes no SurrealQL.
LET $f1 = array::distinct(array::concat($p->KNOWS->person, $p<-KNOWS<-person));
LET $base = (SELECT VALUE id FROM tagclass WHERE name = $tagClassName);
LET $c1 = array::flatten($base<-IS_SUBCLASS_OF<-tagclass);
LET $c2 = array::flatten($c1<-IS_SUBCLASS_OF<-tagclass);
LET $c3 = array::flatten($c2<-IS_SUBCLASS_OF<-tagclass);
LET $c4 = array::flatten($c3<-IS_SUBCLASS_OF<-tagclass);
LET $c5 = array::flatten($c4<-IS_SUBCLASS_OF<-tagclass);
LET $c6 = array::flatten($c5<-IS_SUBCLASS_OF<-tagclass);
LET $c7 = array::flatten($c6<-IS_SUBCLASS_OF<-tagclass);
LET $c8 = array::flatten($c7<-IS_SUBCLASS_OF<-tagclass);
LET $classes = array::distinct(array::concat($base, $c1, $c2, $c3, $c4, $c5, $c6, $c7, $c8));
LET $wanted = array::distinct(array::concat(array::flatten($classes<-HAS_TYPE<-tag), (SELECT VALUE id FROM tag WHERE name = $tagClassName)));
LET $replies = (SELECT id AS comment, array::first(->HAS_CREATOR->person) AS friend,
  array::intersect(array::flatten(->REPLY_OF->(message WHERE label = "Post")->HAS_TAG->tag), $wanted) AS tags
  FROM array::flatten($f1<-HAS_CREATOR<-message) WHERE label = "Comment");
LET $per = (SELECT friend, count() AS replyCount, array::group(tags) AS tags FROM $replies WHERE array::len(tags) > 0 GROUP BY friend);
LET $rows = (SELECT friend.key AS personId, friend.firstName AS personFirstName, friend.lastName AS personLastName, array::distinct(array::flatten(tags)).name AS tagNames, replyCount FROM $per);
RETURN SELECT * FROM $rows ORDER BY replyCount DESC, personId LIMIT 20;
