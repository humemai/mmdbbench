-- From ldbc_snb_interactive_v1_impls postgres/queries (Apache-2.0, see ../NOTICE.txt), ported to SQLite.
-- rewrite: the latest like of a liker is a window with the smallest message id on a tie (the text's join returns every tied row)
select p_personid, p_firstname, p_lastname, l_creationdate, m_messageid, coalesce(m_ps_imagefile, m_content),
  (l_creationdate - m_creationdate) / 1000 / 60,
  (case when exists (select 1 from knows where k_person1id = :personId and k_person2id = p_personid) then 0 else 1 end)
from (select l_personid, l_creationdate, m_messageid, m_ps_imagefile, m_content, m_creationdate,
        row_number() over (partition by l_personid order by l_creationdate desc, m_messageid asc) as n
      from likes, message where m_messageid = l_messageid and m_creatorid = :personId) l, person
where n = 1 and p_personid = l_personid
order by l_creationdate desc, p_personid asc
limit 20
