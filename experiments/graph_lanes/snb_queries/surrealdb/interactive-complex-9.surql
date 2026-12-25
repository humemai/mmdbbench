-- Written for mmdbbench from the query's definition (LDBC SNB Interactive v1): LDBC publishes no SurrealQL.
LET $f1 = array::distinct(array::concat($p->KNOWS->person, $p<-KNOWS<-person));
LET $f2 = array::concat(array::flatten($f1->KNOWS->person), array::flatten($f1<-KNOWS<-person));
LET $friends = array::complement(array::distinct(array::concat($f1, $f2)), [$p]);
LET $msgs = array::flatten($friends<-HAS_CREATOR<-message);
RETURN SELECT array::first(->HAS_CREATOR->person.key) AS personId, array::first(->HAS_CREATOR->person.firstName) AS personFirstName, array::first(->HAS_CREATOR->person.lastName) AS personLastName, key AS messageId, content ?? imageFile AS messageContent, creationDate AS messageCreationDate
  FROM $msgs WHERE creationDate < $maxDate ORDER BY messageCreationDate DESC, messageId LIMIT 20;
