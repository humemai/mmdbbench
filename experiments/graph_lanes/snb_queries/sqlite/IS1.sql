-- From ldbc_snb_interactive_v1_impls postgres/queries (Apache-2.0, see ../NOTICE.txt), ported to SQLite.
-- rewrite: ids and times are integers (epoch milliseconds), so no timestamp casts
select p_firstname, p_lastname, p_birthday, p_locationip, p_browserused, p_placeid, p_gender, p_creationdate from person where p_personid = :personId
