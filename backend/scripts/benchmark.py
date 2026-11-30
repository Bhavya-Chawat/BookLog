"""
Speed test: the same queries with and without indexes, and against a
materialized view, on a large number of ratings.

It creates its own temporary schema (bench) with generated ratings, measures
with EXPLAIN ANALYZE and drops the schema again. Real tables are not touched.

    backend/venv/Scripts/python.exe backend/scripts/benchmark.py              # 2,000,000 ratings
    backend/venv/Scripts/python.exe backend/scripts/benchmark.py --ratings 5000000

Needs a role that may create a schema. Pass --url, or set DATABASE_ADMIN_URL.
Results are written to backend/benchmarks/results.md.
"""
import argparse
import os
import statistics
from datetime import date

import psycopg2

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "benchmarks", "results.md")
USERS, BOOKS = 20_000, 25_000

QUERIES = [
    ("One reader's latest 20 diary entries",
     "SELECT * FROM bench.rating WHERE user_id = 4242 ORDER BY created_at DESC LIMIT 20"),
    ("Average and count for one book",
     "SELECT count(*), avg(rating) FROM bench.rating WHERE book_id = 137"),
    ("Newest 50 ratings (activity feed)",
     "SELECT * FROM bench.rating ORDER BY created_at DESC LIMIT 50"),
]
INDEXES = [
    "CREATE INDEX ON bench.rating (user_id, created_at DESC)",
    "CREATE INDEX ON bench.rating (book_id) INCLUDE (rating)",
    "CREATE INDEX ON bench.rating (created_at DESC)",
]
TOP_LIVE = """SELECT book_id, count(*) AS n, count(DISTINCT user_id) AS readers, avg(rating) AS avg
              FROM bench.rating GROUP BY book_id ORDER BY readers DESC, n DESC LIMIT 10"""
TOP_VIEW = "SELECT * FROM bench.mv_top ORDER BY readers DESC, n DESC LIMIT 10"


def timed(cur, sql, runs):
    """Median execution time in ms over several runs (after one warm-up), plus the main scan type."""
    times, plan = [], None
    for i in range(runs + 1):
        cur.execute("EXPLAIN (ANALYZE, FORMAT JSON) " + sql)
        result = cur.fetchone()[0][0]
        if i:
            times.append(result["Execution Time"])
        plan = result["Plan"]
    scans = []

    def walk(node):
        if "Scan" in node["Node Type"]:
            scans.append(node["Node Type"])
        for child in node.get("Plans", []):
            walk(child)
    walk(plan)
    return statistics.median(times), ", ".join(dict.fromkeys(scans))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ratings", type=int, default=2_000_000)
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--url", default=os.getenv("DATABASE_ADMIN_URL"))
    parser.add_argument("--out", default=OUT)
    args = parser.parse_args()
    if not args.url:
        from dotenv import load_dotenv
        load_dotenv(os.path.join(os.path.dirname(HERE), ".env"))
        args.url = os.getenv("DATABASE_ADMIN_URL") or os.getenv("DATABASE_URL")

    conn = psycopg2.connect(args.url)
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute("SELECT has_database_privilege(current_database(), 'CREATE')")
    if not cur.fetchone()[0]:
        raise SystemExit("This role can't create a schema. Run with --url postgresql://postgres:PASSWORD@localhost:5432/booklog")
    cur.execute("SELECT 1 FROM pg_namespace WHERE nspname = 'bench'")
    if cur.fetchone():
        raise SystemExit("A schema called bench already exists. Check it and drop it first.")
    try:
        cur.execute("CREATE SCHEMA bench")
        print(f"Generating {args.ratings:,} ratings...", flush=True)
        cur.execute("SELECT setseed(0.42)")
        cur.execute(
            """CREATE TABLE bench.rating AS
               SELECT g AS entry_id,
                      1 + floor(random() * %s)::int AS user_id,
                      1 + floor(power(random(), 2) * %s)::int AS book_id,   -- some books are far more popular
                      (1 + floor(random() * 10)) / 2.0 AS rating,
                      timestamptz '2024-01-01' + random() * interval '900 days' AS created_at
               FROM generate_series(1, %s) g""",
            (USERS, BOOKS, args.ratings),
        )
        cur.execute("VACUUM ANALYZE bench.rating")

        before = [timed(cur, q, args.runs) for _, q in QUERIES]
        print("Building indexes...", flush=True)
        for sql in INDEXES:
            cur.execute(sql)
        cur.execute("VACUUM ANALYZE bench.rating")
        after = [timed(cur, q, args.runs) for _, q in QUERIES]

        print("Measuring the materialized view...", flush=True)
        live = timed(cur, TOP_LIVE, args.runs)
        cur.execute("CREATE MATERIALIZED VIEW bench.mv_top AS " + TOP_LIVE.split("ORDER BY")[0])
        cur.execute("ANALYZE bench.mv_top")
        view = timed(cur, TOP_VIEW, args.runs)
        cur.execute("SELECT clock_timestamp()")
        t0 = cur.fetchone()[0]
        cur.execute("REFRESH MATERIALIZED VIEW bench.mv_top")
        cur.execute("SELECT clock_timestamp()")
        refresh_ms = (cur.fetchone()[0] - t0).total_seconds() * 1000
        cur.execute("SELECT current_setting('server_version')")
        version = cur.fetchone()[0]
    finally:
        cur.execute("DROP SCHEMA IF EXISTS bench CASCADE")
        conn.close()

    lines = [
        "# Speed test",
        "",
        f"{args.ratings:,} generated ratings, {USERS:,} readers, {BOOKS:,} books. PostgreSQL {version}. "
        f"Median `EXPLAIN ANALYZE` execution time of {args.runs} runs after a warm-up. Run on {date.today()}.",
        "The ratings are generated, so these numbers measure the database, not real reader behaviour.",
        "",
        "## Indexes",
        "",
        "| Query | Without index (ms) | With index (ms) | Speed-up | Plan with index |",
        "|---|---:|---:|---:|---|",
    ]
    for (name, _), (a, _plan), (b, plan) in zip(QUERIES, before, after):
        lines.append(f"| {name} | {a:.2f} | {b:.2f} | {a / max(b, 0.001):,.0f}x | {plan} |")
    lines += [
        "",
        "## Materialized view (top 10 most read books)",
        "",
        "| Method | Time (ms) |", "|---|---:|",
        f"| Computed live from all ratings (with indexes) | {live[0]:.2f} |",
        f"| Read from the materialized view | {view[0]:.2f} |",
        f"| Cost of one refresh | {refresh_ms:.0f} |",
        "",
        f"Reading the view is {live[0] / max(view[0], 0.001):,.0f}x faster. The price: it is only as fresh as the "
        "last refresh, and each refresh costs about as much as the live query.",
        "",
    ]
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
