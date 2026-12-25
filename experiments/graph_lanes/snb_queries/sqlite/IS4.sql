-- From ldbc_snb_interactive_v1_impls postgres/queries (Apache-2.0, see ../NOTICE.txt), ported to SQLite.
-- rewrite: ids and times are integers (epoch milliseconds), so no timestamp casts
select coalesce(m_ps_imagefile, m_content, ''), m_creationdate from message where m_messageid = :messageId
