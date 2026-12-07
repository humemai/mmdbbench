CREATE EXTENSION IF NOT EXISTS age;
LOAD 'age';
SET search_path = ag_catalog, "$user", public;
BEGIN;
SELECT oid AS fam FROM pg_opfamily
 WHERE opfname = 'agtype_ops_btree'
   AND opfmethod = (SELECT oid FROM pg_am WHERE amname = 'btree') \gset
UPDATE pg_amop SET amopstrategy = 6 WHERE amopfamily = :fam AND amopstrategy = 4;
UPDATE pg_amop SET amopstrategy = 4 WHERE amopfamily = :fam AND amopstrategy = 5;
UPDATE pg_amop SET amopstrategy = 5 WHERE amopfamily = :fam AND amopstrategy = 6;
SELECT 'strategies', string_agg(amopstrategy || ' ' || amopopr::regoperator::text, ', ' ORDER BY amopstrategy) FROM pg_amop WHERE amopfamily = :fam AND amoplefttype = 'agtype'::regtype AND amoprighttype = 'agtype'::regtype;
COMMIT;
SELECT 'version', split_part(version(), ' (', 1), (SELECT extversion FROM pg_extension WHERE extname = 'age');
SELECT create_graph('rng');
SELECT * FROM cypher('rng', $$ UNWIND range(1, 1000) AS i CREATE (:P {id: i}) $$) AS (v agtype);
CREATE INDEX p_id ON rng."P" USING btree (agtype_access_operator(properties, '"id"'::agtype));
ANALYZE rng."P";
SET enable_seqscan = off;
SET enable_bitmapscan = off;
SELECT 'index  sql    id >= 995', string_agg(agtype_access_operator(properties, '"id"'::agtype)::text, ',') FROM rng."P" WHERE agtype_access_operator(properties, '"id"'::agtype) >= '995'::agtype;
SELECT 'index  sql    id >  994', string_agg(agtype_access_operator(properties, '"id"'::agtype)::text, ',') FROM rng."P" WHERE agtype_access_operator(properties, '"id"'::agtype) > '994'::agtype;
SELECT 'index  sql    id <= 5', string_agg(agtype_access_operator(properties, '"id"'::agtype)::text, ',') FROM rng."P" WHERE agtype_access_operator(properties, '"id"'::agtype) <= '5'::agtype;
SELECT 'index  sql    id >= 500 AND id <= 510', count(*) FROM rng."P" WHERE agtype_access_operator(properties, '"id"'::agtype) >= '500'::agtype AND agtype_access_operator(properties, '"id"'::agtype) <= '510'::agtype;
SELECT 'index  cypher n.id >= 995', string_agg(v::text, ',') FROM cypher('rng', $$ MATCH (n:P) WHERE n.id >= 995 RETURN n.id $$) AS (v agtype);
RESET enable_seqscan;
RESET enable_bitmapscan;
DROP INDEX rng.p_id;
SELECT 'no idx sql    id >= 995', string_agg(agtype_access_operator(properties, '"id"'::agtype)::text, ',') FROM rng."P" WHERE agtype_access_operator(properties, '"id"'::agtype) >= '995'::agtype;
SELECT 'no idx sql    id >= 500 AND id <= 510', count(*) FROM rng."P" WHERE agtype_access_operator(properties, '"id"'::agtype) >= '500'::agtype AND agtype_access_operator(properties, '"id"'::agtype) <= '510'::agtype;
