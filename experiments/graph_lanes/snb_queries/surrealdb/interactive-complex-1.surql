-- Written for mmdbbench from the query's definition (LDBC SNB Interactive v1): LDBC publishes no SurrealQL.
LET $d1 = array::complement(array::distinct(array::concat($p->KNOWS->person, $p<-KNOWS<-person)), [$p]);
LET $d2 = array::complement(array::distinct(array::concat(array::flatten($d1->KNOWS->person), array::flatten($d1<-KNOWS<-person))), array::concat($d1, [$p]));
LET $d3 = array::complement(array::distinct(array::concat(array::flatten($d2->KNOWS->person), array::flatten($d2<-KNOWS<-person))), array::concat($d1, $d2, [$p]));
LET $found = array::concat(
  (SELECT id, key, lastName, 1 AS distance FROM $d1 WHERE firstName = $firstName),
  (SELECT id, key, lastName, 2 AS distance FROM $d2 WHERE firstName = $firstName),
  (SELECT id, key, lastName, 3 AS distance FROM $d3 WHERE firstName = $firstName));
LET $top = (SELECT id, key, lastName, distance FROM $found ORDER BY distance, lastName, key LIMIT 20);
RETURN $top.map(|$t| (SELECT key AS friendId, lastName AS friendLastName, $t.distance AS distanceFromPerson, birthday AS friendBirthday, creationDate AS friendCreationDate,
  gender AS friendGender, browserUsed AS friendBrowserUsed, locationIP AS friendLocationIp, email AS friendEmails, speaks AS friendLanguages,
  array::first(->IS_LOCATED_IN->place.name) AS friendCityName,
  (SELECT VALUE [out.name, classYear, array::first(out->IS_LOCATED_IN->place.name)] FROM $parent->STUDY_AT) AS friendUniversities,
  (SELECT VALUE [out.name, workFrom, array::first(out->IS_LOCATED_IN->place.name)] FROM $parent->WORK_AT) AS friendCompanies
  FROM ONLY $t.id));
