#!/bin/bash
# Runs once, when the database volume is empty. The same steps as setup/normal.ps1.
set -e
run() { psql -v ON_ERROR_STOP=1 -q -U "$POSTGRES_USER" -d booklog "$@"; }
has() { [ "$(run -tAc "$1")" = "t" ]; }
migrate() { echo "applying $1"; run -f "/booklog/migrations/$1" > /dev/null; }

echo "restoring the catalogue..."
pg_restore --no-owner --no-privileges --exit-on-error -U "$POSTGRES_USER" -d booklog /booklog/booklog.dump

# the app's login (not a superuser, so row-level security applies) and the report owner
migrate 003_app_role.sql
migrate 004_report_role.sql
has "SELECT to_regclass('public.mood_rule') IS NOT NULL" || migrate 005_mood_tags.sql
has "SELECT count(*) > 0 FROM information_schema.columns WHERE table_name = 'book' AND column_name = 'rating_sum'" \
    || migrate 006_rating_sum.sql
migrate 007_intelligence.sql

# empty tables start their ids at 1 again
run <<'SQL' > /dev/null
DO $$ DECLARE r record; BEGIN
  FOR r IN SELECT s.oid::regclass AS seq, t.oid::regclass AS tbl, a.attname AS col
           FROM pg_class s JOIN pg_depend d ON d.objid = s.oid AND d.deptype IN ('a', 'i')
           JOIN pg_class t ON t.oid = d.refobjid
           JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = d.refobjsubid
           WHERE s.relkind = 'S' LOOP
    EXECUTE format('SELECT setval(%L, COALESCE((SELECT max(%I) FROM %s), 0) + 1, false)', r.seq, r.col, r.tbl);
  END LOOP;
END $$;
ALTER ROLE booklog_app WITH LOGIN PASSWORD 'booklog-local-app';
SQL
echo "catalogue ready"
