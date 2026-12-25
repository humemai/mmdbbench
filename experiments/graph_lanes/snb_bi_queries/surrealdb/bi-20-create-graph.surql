-- rewrite: the official precomputation (weight = min |classYear difference| + 1 between friends of one university) as a relation table, built once after the load
DEFINE TABLE bi20_weight TYPE RELATION IN person OUT person SCHEMALESS;
LET $study = (SELECT in AS p, out AS u, classYear AS y, in->knows->person AS friends FROM study_at);
LET $rows = array::flatten(SELECT VALUE (
    SELECT $parent.p AS a, in AS b, math::abs(classYear - $parent.y) AS d FROM $parent.u<-study_at WHERE in IN $parent.friends
) FROM $study);
LET $edges = (SELECT a AS in, b AS out, math::min(d) + 1 AS w FROM $rows GROUP BY a, b);
INSERT RELATION INTO bi20_weight (SELECT in, out, w FROM $edges) RETURN NONE;
