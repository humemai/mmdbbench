-- From ldbc_snb_interactive_v1_impls postgres/queries (Apache-2.0, see ../NOTICE.txt), ported to SQLite.
-- rewrite: ids and times are integers (epoch milliseconds), so no timestamp casts
select p_personid, p_firstname, p_lastname, m_messageid, coalesce(m_ps_imagefile, m_content), m_creationdate
from person, message, knows
where p_personid = m_creatorid and m_creationdate <= :maxDate and k_person1id = :personId and k_person2id = p_personid
order by m_creationdate desc, m_messageid asc
limit 20
