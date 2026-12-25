-- rewrite: the official precomputation (weight = max(round(40 - sqrt(replies)), 1) between friends who replied to each other) as a relation table, built once after the load
DEFINE TABLE bi19_weight TYPE RELATION IN person OUT person SCHEMALESS;
LET $replies = (SELECT (->has_creator->person)[0] AS x, (->reply_of->(post, comment)->has_creator->person)[0] AS y FROM comment);
LET $pairs = (SELECT a, b, count() AS n FROM (
    SELECT IF x < y { x } ELSE { y } AS a, IF x < y { y } ELSE { x } AS b FROM $replies WHERE x != y AND y IN x->knows->person
) GROUP BY a, b);
LET $edges = (SELECT a AS in, b AS out, <int>math::max([math::round(40 - math::sqrt(n)), 1]) AS w FROM $pairs);
INSERT RELATION INTO bi19_weight $edges RETURN NONE;
INSERT RELATION INTO bi19_weight (SELECT out AS in, in AS out, w FROM $edges) RETURN NONE;
