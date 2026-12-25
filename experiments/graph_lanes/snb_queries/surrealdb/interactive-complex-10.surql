-- Written for mmdbbench from the query's definition (LDBC SNB Interactive v1): LDBC publishes no SurrealQL.
LET $f1 = array::distinct(array::concat($p->KNOWS->person, $p<-KNOWS<-person));
LET $f2 = array::complement(array::distinct(array::concat(array::flatten($f1->KNOWS->person), array::flatten($f1<-KNOWS<-person))), array::concat($f1, [$p]));
LET $mine = $p->HAS_INTEREST->tag;
LET $born = (SELECT id, time::month(time::from_millis(birthday)) AS month, time::day(time::from_millis(birthday)) AS day FROM $f2);
LET $chosen = (SELECT VALUE id FROM $born WHERE (month = $month AND day >= 21) OR (month = ($month % 12) + 1 AND day < 22));
LET $rows = (SELECT key AS personId, firstName AS personFirstName, lastName AS personLastName, gender AS personGender, array::first(->IS_LOCATED_IN->place.name) AS personCityName,
  (SELECT VALUE array::len(array::intersect(->HAS_TAG->tag, $mine)) > 0 FROM $parent<-HAS_CREATOR<-message WHERE label = "Post") AS posts FROM $chosen);
LET $scored = (SELECT personId, personFirstName, personLastName, personGender, personCityName, 2 * array::len(posts[WHERE $this = true]) - array::len(posts) AS commonInterestScore FROM $rows);
RETURN SELECT * FROM $scored ORDER BY commonInterestScore DESC, personId LIMIT 10;
