-- Read-only fingerprint of a LoopCloser database, used to prove that a restored
-- database matches its source (docs/project/BACKUP_AND_RECOVERY.md).
-- Run it against both databases and compare the output line by line.
-- It only reads: no table, row or setting is changed.

-- One line per table: name, row count, checksum of every row's content.
SELECT 'table' AS kind,
       t.table_name AS name,
       (xpath('/row/n/text()', query_to_xml(
           format('SELECT count(*) AS n FROM public.%I', t.table_name),
           false, true, '')))[1]::text AS rows,
       (xpath('/row/h/text()', query_to_xml(
           format('SELECT md5(coalesce(string_agg(r::text, %L ORDER BY r::text), %L)) AS h FROM public.%I r',
                  E'\n', '', t.table_name),
           false, true, '')))[1]::text AS checksum
FROM information_schema.tables t
WHERE t.table_schema = 'public' AND t.table_type = 'BASE TABLE'
UNION ALL
-- Structure that protects the data: constraints, triggers, indexes.
SELECT 'schema', 'constraints', count(*)::text, md5(string_agg(c.conname, ',' ORDER BY c.conname))
FROM pg_constraint c JOIN pg_namespace n ON n.oid = c.connamespace
WHERE n.nspname = 'public'
UNION ALL
SELECT 'schema', 'triggers', count(*)::text, md5(string_agg(tg.tgname, ',' ORDER BY tg.tgname))
FROM pg_trigger tg JOIN pg_class cl ON cl.oid = tg.tgrelid
JOIN pg_namespace n ON n.oid = cl.relnamespace
WHERE n.nspname = 'public' AND NOT tg.tgisinternal
UNION ALL
SELECT 'schema', 'indexes', count(*)::text, md5(string_agg(indexname, ',' ORDER BY indexname))
FROM pg_indexes WHERE schemaname = 'public'
ORDER BY 1, 2;
