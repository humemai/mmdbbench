-- Written for mmdbbench from the query's definition (LDBC SNB Interactive v1): LDBC publishes no SurrealQL.
LET $f1 = array::distinct(array::concat($p->KNOWS->person, $p<-KNOWS<-person));
LET $f2 = array::concat(array::flatten($f1->KNOWS->person), array::flatten($f1<-KNOWS<-person));
LET $friends = array::complement(array::distinct(array::concat($f1, $f2)), [$p]);
LET $msgs = array::flatten($friends<-HAS_CREATOR<-message);
LET $names = array::flatten(SELECT VALUE ->HAS_TAG->tag.name FROM $msgs WHERE label = "Post" AND ->HAS_TAG->tag.name CONTAINS $tagName);
RETURN SELECT tagName, count() AS postCount FROM (SELECT $this AS tagName FROM $names) WHERE tagName != $tagName GROUP BY tagName ORDER BY postCount DESC, tagName LIMIT 10;
