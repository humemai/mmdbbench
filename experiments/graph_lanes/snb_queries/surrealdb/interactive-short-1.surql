-- Written for mmdbbench from the query's definition (LDBC SNB Interactive v1): LDBC publishes no SurrealQL.
RETURN SELECT firstName, lastName, birthday, locationIP AS locationIp, browserUsed, array::first(->IS_LOCATED_IN->place.key) AS cityId, gender, creationDate FROM $p;
