-- Written for mmdbbench from the query's definition (LDBC SNB Interactive v1): LDBC publishes no SurrealQL.
LET $f1 = array::distinct(array::concat($p->KNOWS->person, $p<-KNOWS<-person));
LET $f2 = array::concat(array::flatten($f1->KNOWS->person), array::flatten($f1<-KNOWS<-person));
LET $friends = array::complement(array::distinct(array::concat($f1, $f2)), [$p]);
LET $joined = (SELECT VALUE {forum: in, member: out} FROM array::flatten($friends<-HAS_MEMBER) WHERE joinDate > $minDate);
LET $forums = (SELECT forum, array::group(member) AS members FROM $joined GROUP BY forum);
LET $counted = (SELECT forum.title AS forumTitle, forum.key AS forumId,
  array::len((SELECT VALUE id FROM $parent.forum->CONTAINER_OF->message WHERE array::first(->HAS_CREATOR->person) IN $parent.members)) AS postCount FROM $forums);
RETURN SELECT forumTitle, forumId, postCount FROM $counted ORDER BY postCount DESC, forumId LIMIT 20;
