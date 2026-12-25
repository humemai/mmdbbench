// From ldbc_snb_interactive_v1_impls cypher/queries (Apache-2.0, see ../NOTICE.txt), changed.
// rewrite: the official text writes `languages` and `WORKS_AT` where the loader, IC1 and IC11 use `speaks` and `WORK_AT`, and an empty tag or university list ended the statement before the later lists were written (LadybugDB has no writing subquery, so each list is a statement of the update's transaction; `Organisation` is `University:Company`)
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
MATCH (u:University {id: CAST(s[1] AS INT64)})
CREATE (p)-[:STUDY_AT {classYear: CAST(s[2] AS INT64)}]->(u);
MATCH (p:Person {id: $personId})
UNWIND $workAt AS w
MATCH (comp:Company {id: CAST(w[1] AS INT64)})
CREATE (p)-[:WORK_AT {workFrom: CAST(w[2] AS INT64)}]->(comp)
