# afana-hotel

Hotel room booking app, built step by step over the course practices P03 → P12.
The repository root is the lesson's `hotel-booking/` folder. Language: Python 3.10+ (runtime deps in requirements.txt, installed into .venv).
Since P06 the app is a modular monolith: four modules with borders checked by import-linter.
Since P07 it is a web app (FastAPI on http://localhost:5080) that keeps its rooms and reservations in PostgreSQL.
Since P08 the free-room search is cached in Redis (cache-aside, TTL 30 s, a version raised by every booking and cancel); booking always reads PostgreSQL.
Since P09 the booking rule holds under concurrency, with any number of instances: PostgreSQL enforces it with the exclusion constraint `reservations_no_overlap` (ADR-003), and ids come from the sequence `reservation_ids`.
Since P10 the confirmation email is sent from a bounded in-memory queue by a background worker (ADR-004): a booking answers in
milliseconds even with a slow mail server; when the queue (10) is full a confirmation is refused and counted, never waited for.
Since P11 a booking can be retried safely (ADR-005): `POST /reservations` takes an optional `Idempotency-Key` header, the key is
claimed in the same transaction as the booking (table `idempotency_keys`), a repeat answers the first 201 again and a key reused for
a different request answers 422; `hotel_booking/api_retry.py` retries with backoff (100 → 3200 ms), full jitter and a deadline.

## Run

```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt   # once

docker compose up -d                       # PostgreSQL 18 on localhost:15432, Redis 8 on localhost:16379
export HOTEL_DB_PORT=15432                 # 5432 is taken on this laptop; without it the app uses 5432
export HOTEL_REDIS_PORT=16379              # 6379 is taken on this laptop; without it the app uses 6379
.venv/bin/python main.py                   # the API on http://localhost:5080 (contract: GET /openapi.yaml, counters: GET /stats)
HOTEL_SLOW_STEP=1 .venv/bin/python main.py # P09: 1 s between the check and the save, so the race is easy to aim at
HOTEL_SLOW_STEP=1 HOTEL_PORT=5081 .venv/bin/python main.py   # a second instance on the same database
.venv/bin/python tools/race_http.py [http://localhost:5081]  # Maya and Omar book R7 12-14 Nov at once -> one 201, one 409
.venv/bin/python tools/measure.py          # in a 2nd terminal: 1,000 searches -> average, p95, GET /stats difference
HOTEL_EMAIL_SECONDS=1 .venv/bin/python main.py   # P10: a mail server that takes 1 s (queue: HOTEL_QUEUE_CAPACITY=10, HOTEL_WORKERS=1)
.venv/bin/python tools/burst.py            # 30 legal bookings (R7/R8, 1-15 Dec) as fast as it can, then GET /stats
                                           # (run it again only after: psql ... -c "DELETE FROM reservations WHERE check_in >= '2026-12-01'")
                                           # Ctrl+C in the app's terminal drains the queue and prints what it owed
.venv/bin/python main.py --demo            # the P06 console demo (lists in memory)
.venv/bin/python main.py --race            # two guests book R7 at the same moment (list store) -> "Only one guest has R7."
curl -s -X POST -H "Content-Type: application/json" -H "Idempotency-Key: k-7f3a" --data @docs/requests/maya-r7.json \
     http://localhost:5080/reservations      # P11: send it twice -> the same 201 twice, one reservation

.venv/bin/python -m unittest -v            # 23 tests: test_booking_service.py (8) + test_api.py (8 API, 2 of them concurrency; 3 queue; 4 safe retry)
.venv/bin/lint-imports                     # 3 border contracts -> "Contracts: 3 kept, 0 broken."
```

Try it: `curl -s "http://localhost:5080/rooms/availability?checkIn=2026-11-12&checkOut=2026-11-14"`,
`curl -s -X POST -H "Content-Type: application/json" --data @docs/requests/maya-r7.json http://localhost:5080/reservations`,
`curl -s -X DELETE http://localhost:5080/reservations/R101` (all seven checks: docs/api-check.md).

## Layout

```
docs/
  requirements.md            requirements R1–R6 with checks and proof lines
  design-notes.md            answers from each lesson step (P03 race, P04 refactoring, P06 modules and proof, P07 API and PostgreSQL, P08 cache, P09 race, P10 queue,
                             P11 lost reply and safe retry, with the evidence)
  quality-scenarios.md       stakeholders and quality scenarios S1–S6, each with a measure
  contexts.md                bounded contexts Rooms, Reservations, Payments, Notifications:
                             words, rules and rule owners, what crosses each border
  adr-001-modular-monolith.md  ADR-001: one app with four modules and architecture checks
  l04-notes.md               the three answers from L04 (peak load, why a server and a database, request path)
  capacity.md                capacity estimate: 5 assumptions, 5 results, answered by P08's measurements
  openapi.yaml               the API contract 1.3.0: 3 operations + GET /stats (4 cache + 4 notification counters), 6 error titles; Idempotency-Key on POST
  cache-experiment.md        P08: measurements without/with the cache, the stale result, after invalidation, the hot key
  adr-002-cache-availability.md  ADR-002: cache-aside in Redis for the search only, TTL 30 s + version
  interleaving.md            P09: the race trace (write skew) and the four repairs with what each cost
  adr-003-booking-concurrency.md  ADR-003: the booking rule as a PostgreSQL exclusion constraint, pre-check kept
  queue-trace.md             P10: the email inside the request (1.04 s), with a queue, unbounded, bounded, shutdown, what it still loses
  adr-004-notification-concurrency.md  ADR-004: confirmations from a bounded queue (10, 1 worker), five other shapes rejected
  adr-005-idempotent-booking.md  ADR-005: Idempotency-Key claimed in the booking's transaction, 201 again or 422; backoff with jitter
  api-check.md               seven requests against PostgreSQL + the restart check, with the real answers
  requests/                  the JSON bodies curl sends (maya-r7, omar-r7, omar-r8)
  diagrams.drawio            8 pages: Use cases, Classes, Sequence - book, Sequence - cancel,
                             Activity - book, Classes - after, Context map, Modules (open in app.diagrams.net)
db/init.sql                  btree_gist, the rooms and reservations tables (+ R7, R8), the constraint reservations_no_overlap,
                             the sequence reservation_ids, the idempotency_keys table (P11); runs on the first start of the container
docker-compose.yml           db: PostgreSQL 18 (db hotel, user hotel/hotel), volume hotel-data; cache: Redis 8 (no volume)
hotel_booking/               each module: __init__.py (+ named files) = public contract, internal.py = internal code
  api.py                     the HTTP API (outside the modules): GET /rooms/availability, POST /reservations,
                             DELETE /reservations/{id}, GET /openapi.yaml, GET /stats; Stats, CountingReservationStore
  api_cache.py               the search cache: KeyValueStore, RedisKeyValueStore, AvailabilityCache
  api_retry.py               P11: with_backoff - retry with backoff (100 ms doubling to 3200 ms), full jitter and a deadline
  rooms/                     Room, RoomCatalog | InMemoryRoomCatalog, PostgresRoomCatalog
  reservations/              domain.py (DateRange, Guest, Reservation, ReservationStatus),
                             booking.py (ReservationStore, BookingResult, BookingService), idempotency.py (KeyClaim, IdempotencyStore)
                             | InMemoryReservationStore, PostgresReservationStore, InMemoryIdempotencyStore, PostgresIdempotencyStore
  payments/                  PaymentStatus, PaymentService | SimulatedPaymentService (used from P17)
  notifications/             Confirmation, NotificationSender, NotificationCounts | EmailNotificationSender (send_seconds),
                             SmsNotificationSender, QueuedNotificationSender (bounded queue, worker threads, counts, close(drain))
tools/burst.py               P10: 30 bookings one after another, then GET /stats
tools/race_http.py           P09: two POST /reservations for the same room and nights at the same moment
main.py                      the wiring: the only app file that names internal classes; API (PostgreSQL + Redis + the notification
                             queue, drained on Ctrl+C; one transaction per request, committed only on a 2xx) / demo / race
tools/measure.py             1,000 searches one after another: average, p95, total, GET /stats difference
pyproject.toml               import-linter: the 3 border contracts
requirements.txt             fastapi, uvicorn, sqlalchemy, psycopg[binary], httpx, redis, import-linter (pinned)
test_booking_service.py      the 8 behaviour tests from P04
test_api.py                  the 8 API tests (FastAPI TestClient, list store, cache in a dictionary; 2 concurrency tests from P09)
                             + QueueTests: the 3 P10 tests of the bounded queue + SafeRetryTests: the 4 P11 tests (same key twice,
                             reused key 422, two keys two bookings, the retry helper stops at its deadline)
```

## Practices

- P03 — from requirements to the first code: done (tag `p03-done`)
- P04 — refactoring with SOLID, same behaviour, dependencies behind interfaces: done (tag `p04-done`)
- P05 — split the hotel into bounded contexts (design only, code unchanged, same 8 tests): done (tag `p05-done`)
- P06 — four contexts become modules with checked borders (8 tests + 3 import-linter contracts, same demo, race still there): done (tag `p06-done`)
- P07 — capacity estimate, OpenAPI contract, HTTP API with FastAPI and PostgreSQL stores (12 tests + 3 contracts, seven requests checked, booking survives a restart): done (tag `p07-done`)
- P08 — measure the search, cache it in Redis (cache-aside, TTL 30 s, version invalidation), see the stale result (14 tests + 3 contracts; 2,000 → 2 database queries per 1,000 searches): done (tag `p08-done`)
- P09 — reproduce the double booking through the API, compare four repairs (in-process lock, FOR UPDATE on a guard row, optimistic version, exclusion constraint) and keep the constraint (16 tests + 3 contracts; race: one 201, one 409 with one or two instances): done (tag `p09-done`)
- P10 — take the confirmation email out of the request: measure it (1.04 s per booking), a bounded queue with one worker and four counters on GET /stats, backpressure (30 bookings 201, 19 emails refused and counted), drain on shutdown, ADR-004 (19 tests + 3 contracts): done (tag `p10-done`)
- P11 — request failure and safe retry: reproduce the lost reply (retry → 409 for the guest's own room), an `Idempotency-Key` claimed in the booking's transaction (`idempotency_keys`), 201 again for a repeat, 422 for a reused key, a deadlocked INSERT retried once, `with_backoff` with full jitter and a deadline, ADR-005 (23 tests + 3 contracts): done (tag `p11-done`)
