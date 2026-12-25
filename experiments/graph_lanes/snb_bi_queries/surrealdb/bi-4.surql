-- rewrite: SurrealQL port: the top 100 forums, then the messages of their threads (recursive reply arrows) grouped by author
LET $perCountry = (SELECT forum, country, count() AS n FROM (
    SELECT in AS forum, (out->is_located_in->city->is_part_of->country)[0] AS country FROM has_member WHERE in.creationDate > $date
) GROUP BY forum, country);
LET $top = (SELECT VALUE forum FROM (
    SELECT forum, record::id(forum) AS fid, math::max(n) AS n FROM $perCountry GROUP BY forum, fid ORDER BY n DESC, fid LIMIT 100));
LET $members = array::distinct(array::flatten($top->has_member->person));
LET $messages = array::flatten(SELECT VALUE @.{..+collect+inclusive}<-reply_of<-comment FROM array::flatten($top->container_of->post));
LET $rows = array::flatten([
    (SELECT (->has_creator->person)[0] AS p, 1 AS n, 0 AS member FROM $messages),
    (SELECT id AS p, 0 AS n, 1 AS member FROM $members)]);
RETURN SELECT VALUE [pid, firstName, lastName, created, n] FROM (
    SELECT record::id(p) AS pid, p.firstName AS firstName, p.lastName AS lastName, p.creationDate AS created, n FROM (
        SELECT p, math::sum(n) AS n, math::max(member) AS member FROM $rows GROUP BY p
    ) WHERE member = 1
) ORDER BY n DESC, pid LIMIT 100;
