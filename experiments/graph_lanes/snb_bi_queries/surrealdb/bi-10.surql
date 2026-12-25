-- rewrite: SurrealQL port: the 3 to 4 hops are fixed in the text, as in the official SQL, one level of knows arrows at a time
LET $start = type::record('person', $personId);
LET $l1 = $start->knows->person;
LET $ff = array::distinct(array::flatten([$l1, array::flatten($l1->knows->person)]));
LET $three = array::distinct(array::flatten($ff->knows->person));
LET $far = array::complement(array::distinct(array::flatten($three->knows->person)), $ff);
LET $friends = (SELECT VALUE id FROM $far WHERE $country IN ->is_located_in->city->is_part_of->country.name);
LET $messages = array::flatten(SELECT VALUE array::flatten([<-has_creator<-post, <-has_creator<-comment]) FROM $friends);
LET $matching = (SELECT VALUE id FROM $messages WHERE $tagClass IN ->has_tag->tag->has_type->tagclass.name);
RETURN SELECT VALUE [pid, name, n] FROM (
    SELECT record::id(p) AS pid, name, n FROM (
        SELECT p, name, count() AS n FROM (
            SELECT (->has_creator->person)[0] AS p, ->has_tag->tag.name AS name FROM $matching SPLIT name
        ) GROUP BY p, name
    )
) ORDER BY n DESC, name, pid LIMIT 100;
