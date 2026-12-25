-- Written for mmdbbench from the query's definition (LDBC SNB Interactive v1): LDBC publishes no SurrealQL.
CREATE $p SET key = $personId, label = 'Person', firstName = $personFirstName, lastName = $personLastName, gender = $gender, birthday = $birthday, creationDate = $creationDate, locationIP = $locationIP, browserUsed = $browserUsed, speaks = $languages, email = $emails RETURN NONE;
RELATE $p->IS_LOCATED_IN->$city RETURN NONE;
FOR $t IN $tags { RELATE $p->HAS_INTEREST->$t RETURN NONE; };
FOR $s IN $study { LET $o = $s.at; RELATE $p->STUDY_AT->$o SET classYear = $s.year RETURN NONE; };
FOR $w IN $work { LET $o = $w.at; RELATE $p->WORK_AT->$o SET workFrom = $w.year RETURN NONE; };
