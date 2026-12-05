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
| Cache-aside, TTL 30 s | 1,000 | 2 | 999 | 2.4 ms | 2.7 ms |

S1 asks for p95 ≤ 1 second: both runs meet it here (4.9 ms and 2.7 ms), with two rooms and one user.
The cache removes 1,998 of 2,000 database queries and roughly halves the time per search; with 40 rooms
it would remove 39,960 of 40,000.

Output of the "No cache" run (the database held P07's R101 Cancelled and R102 Confirmed, so the answer was R8 only):

```
1000 searches for 2026-11-12 to 2026-11-14
Average: 4.4 ms
p95: 4.9 ms
Total: 4.4 s
GET /stats difference: {"searches":1000,"databaseQueries":2000,"cacheHits":0,"cacheMisses":0}
```

A second run right after it gave 4.3 ms average, 4.8 ms p95, 4.3 s total and the same counts.
One search costs exactly 2 database queries: `has_overlap` for R7 and for R8.

Output of the "Cache-aside, TTL 30 s" run, right after `docker compose exec cache redis-cli FLUSHALL` → `OK`:

```
1000 searches for 2026-11-12 to 2026-11-14
Average: 2.4 ms
p95: 2.7 ms
Total: 2.4 s
GET /stats difference: {"searches":1000,"databaseQueries":2,"cacheHits":999,"cacheMisses":1}
```

A second FLUSHALL + run gave 2.3 ms average, 2.6 ms p95, 2.3 s total and the same counts. Only the first
search missed (2 queries: R7 and R8); the other 999 came within the 30 seconds and stopped at Redis.
What is left of the 2.3–2.4 ms is mostly HTTP and FastAPI plus two Redis round trips (GET of the version, GET of the copy).
