-- Written for mmdbbench from the query's definition (LDBC SNB Interactive v1): LDBC publishes no SurrealQL.
RETURN SELECT array::first(->HAS_CREATOR->person.key) AS personId, array::first(->HAS_CREATOR->person.firstName) AS firstName, array::first(->HAS_CREATOR->person.lastName) AS lastName FROM $m;
