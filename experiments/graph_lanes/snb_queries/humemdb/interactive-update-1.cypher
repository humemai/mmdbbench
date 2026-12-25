// From ldbc_snb_interactive_v1_impls cypher/queries (Apache-2.0, see ../NOTICE.txt), changed.
// rewrite: a write ends its statement, so the person and each list are statements of one transaction; `speaks` and `WORK_AT` as the loader and IC1 name them; a list property cannot be written in Cypher, so one statement is SQL; a value from a nested list has no fixed type, so `studyAt` and `workAt` are passed as lists of maps
MATCH (c:City {id: $cityId})
CREATE (p:Person {
    id: $personId,
    firstName: $personFirstName,
    lastName: $personLastName,
    gender: $gender,
    birthday: $birthday,
    creationDate: $creationDate,
    locationIP: $locationIP,
    browserUsed: $browserUsed
  })-[:IS_LOCATED_IN]->(c);
UPDATE Person SET speaks = $languages, email = $emails WHERE id = $personId;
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
