# Speed test

2,000,000 generated ratings, 20,000 readers, 25,000 books. PostgreSQL 18.6. Median `EXPLAIN ANALYZE` execution time of 5 runs after a warm-up. Run on 2026-11-30.
The ratings are generated, so these numbers measure the database, not real reader behaviour.

## Indexes

| Query | Without index (ms) | With index (ms) | Speed-up | Plan with index |
|---|---:|---:|---:|---|
| One reader's latest 20 diary entries | 105.91 | 0.01 | 7,061x | Index Scan |
| Average and count for one book | 128.97 | 0.07 | 1,816x | Index Only Scan |
| Newest 50 ratings (activity feed) | 149.16 | 0.02 | 7,458x | Index Scan |

## Materialized view (top 10 most read books)

| Method | Time (ms) |
|---|---:|
| Computed live from all ratings (with indexes) | 2531.47 |
| Read from the materialized view | 1.88 |
| Cost of one refresh | 2252 |

Reading the view is 1,348x faster. The price: it is only as fresh as the last refresh, and each refresh costs about as much as the live query.
