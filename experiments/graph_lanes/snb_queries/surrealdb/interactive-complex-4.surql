-- Written for mmdbbench from the query's definition (LDBC SNB Interactive v1): LDBC publishes no SurrealQL.
LET $f1 = array::distinct(array::concat($p->KNOWS->person, $p<-KNOWS<-person));
LET $posts = (SELECT creationDate, ->HAS_TAG->tag.name AS names FROM array::flatten($f1<-HAS_CREATOR<-message) WHERE label = "Post" AND creationDate < $endDate);
LET $old = array::distinct(array::flatten($posts[WHERE creationDate < $startDate].names));
LET $new = array::flatten($posts[WHERE creationDate >= $startDate].names);
RETURN SELECT tagName, count() AS postCount FROM (SELECT $this AS tagName FROM $new) WHERE tagName NOT IN $old GROUP BY tagName ORDER BY postCount DESC, tagName LIMIT 10;
