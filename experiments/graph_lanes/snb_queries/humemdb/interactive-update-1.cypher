// From ldbc_snb_interactive_v1_impls cypher/queries (Apache-2.0, see ../NOTICE.txt), changed.
// rewrite: no `CALL { }` subquery, so the person and each list are statements of one transaction; a value from a nested list has no fixed type (`write.create.rel`), so `studyAt` and `workAt` are passed as lists of maps; `speaks` and `WORK_AT` as the loader and IC1 name them
MATCH (c:City {id: $cityId})
CREATE (p:Person {
    id: $personId,
    firstName: $personFirstName,
    lastName: $personLastName,
    gender: $gender,
    birthday: $birthday,
    creationDate: $creationDate,
    locationIP: $locationIP,
    browserUsed: $browserUsed,
    speaks: $languages,
    email: $emails
  })-[:IS_LOCATED_IN]->(c);
MATCH (p:Person {id: $personId})
UNWIND $tagIds AS tagId
MATCH (t:Tag {id: tagId})
CREATE (p)-[:HAS_INTEREST]->(t);
MATCH (p:Person {id: $personId})
UNWIND $studyAt AS s
MATCH (u:University {id: s.id})
CREATE (p)-[:STUDY_AT {classYear: s.year}]->(u);
MATCH (p:Person {id: $personId})
UNWIND $workAt AS w
MATCH (comp:Company {id: w.id})
CREATE (p)-[:WORK_AT {workFrom: w.year}]->(comp)
