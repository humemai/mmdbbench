-- Written for mmdbbench from the query's definition (LDBC SNB Interactive v1): LDBC publishes no SurrealQL.
LET $f1 = array::distinct(array::concat($p->KNOWS->person, $p<-KNOWS<-person));
LET $f2 = array::concat(array::flatten($f1->KNOWS->person), array::flatten($f1<-KNOWS<-person));
LET $friends = array::complement(array::distinct(array::concat($f1, $f2)), [$p]);
LET $x = array::first(SELECT VALUE id FROM place WHERE name = $countryXName AND label = "Country");
LET $y = array::first(SELECT VALUE id FROM place WHERE name = $countryYName AND label = "Country");
LET $rows = (SELECT key AS friendId, firstName AS friendFirstName, lastName AS friendLastName,
  (SELECT VALUE array::first(->IS_LOCATED_IN->place) FROM $parent<-HAS_CREATOR<-message WHERE creationDate >= $startDate AND creationDate < $endDate) AS at
  FROM $friends WHERE array::first(->IS_LOCATED_IN->place->IS_PART_OF->place) NOT IN [$x, $y]);
LET $counted = (SELECT friendId, friendFirstName, friendLastName, array::len(at[WHERE $this = $x]) AS xCount, array::len(at[WHERE $this = $y]) AS yCount FROM $rows);
RETURN SELECT friendId, friendFirstName, friendLastName, xCount, yCount, xCount + yCount AS count FROM $counted WHERE xCount > 0 AND yCount > 0 ORDER BY count DESC, friendId LIMIT 20;
