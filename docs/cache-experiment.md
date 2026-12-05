# Cache experiment: the free-room search

PostgreSQL is the source of truth. Redis keeps copies of search answers for 30 seconds.

## Measurements

1,000 searches for 12–14 Nov, one after another, with the measurement tool
(`.venv/bin/python tools/measure.py`, one HTTP connection, app on http://localhost:5080,
PostgreSQL 18 in Docker on host port 15432). Times from this laptop (Linux, Python 3.14,
uvicorn); yours will differ.

| Run | Searches | Database queries | Cache hits | Average | p95 |
|---|---|---|---|---|---|
| No cache | 1,000 | 2,000 | 0 | 4.4 ms | 4.9 ms |

Output of the run (the database held P07's R101 Cancelled and R102 Confirmed, so the answer was R8 only):

```
1000 searches for 2026-11-12 to 2026-11-14
Average: 4.4 ms
p95: 4.9 ms
Total: 4.4 s
GET /stats difference: {"searches":1000,"databaseQueries":2000,"cacheHits":0,"cacheMisses":0}
```

A second run right after it gave 4.3 ms average, 4.8 ms p95, 4.3 s total and the same counts.
One search costs exactly 2 database queries: `has_overlap` for R7 and for R8.
