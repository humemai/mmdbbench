-- Written for mmdbbench from the query's definition (LDBC SNB Interactive v1): LDBC publishes no SurrealQL.
LET $f1 = array::distinct(array::concat($p->KNOWS->person, $p<-KNOWS<-person));
LET $likes = (SELECT in AS liker, creationDate AS at, out AS message, out.key AS messageKey FROM array::flatten($p<-HAS_CREATOR<-message<-LIKES));
LET $sorted = (SELECT liker, at, message, messageKey FROM $likes ORDER BY at DESC, messageKey);
LET $firsts = (SELECT liker, array::group({at: at, message: message}) AS given FROM $sorted GROUP BY liker);
LET $last = (SELECT liker, liker.key AS personId, array::first((SELECT at, message, message.key AS k FROM $parent.given ORDER BY at DESC, k LIMIT 1)) AS best FROM $firsts);
LET $top = (SELECT liker, personId, best, best.at AS likeCreationDate FROM $last ORDER BY likeCreationDate DESC, personId LIMIT 20);
RETURN SELECT personId, liker.firstName AS personFirstName, liker.lastName AS personLastName, likeCreationDate, best.message.key AS messageId,
  best.message.content ?? best.message.imageFile AS messageContent, math::floor(math::floor((best.at - best.message.creationDate) / 1000) / 60) AS minutesLatency,
  liker NOT IN $f1 AS isNew FROM $top ORDER BY likeCreationDate DESC, personId;
