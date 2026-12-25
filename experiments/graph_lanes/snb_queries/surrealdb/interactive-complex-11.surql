-- Written for mmdbbench from the query's definition (LDBC SNB Interactive v1): LDBC publishes no SurrealQL.
LET $f1 = array::distinct(array::concat($p->KNOWS->person, $p<-KNOWS<-person));
LET $f2 = array::concat(array::flatten($f1->KNOWS->person), array::flatten($f1<-KNOWS<-person));
LET $friends = array::complement(array::distinct(array::concat($f1, $f2)), [$p]);
LET $jobs = (SELECT in.key AS personId, in.firstName AS personFirstName, in.lastName AS personLastName, out.name AS organizationName, workFrom AS organizationWorkFromYear
  FROM array::flatten($friends->WORK_AT) WHERE workFrom < $workFromYear AND array::first(out->IS_LOCATED_IN->place.name) = $countryName);
RETURN SELECT * FROM $jobs ORDER BY organizationWorkFromYear, personId, organizationName DESC LIMIT 10;
