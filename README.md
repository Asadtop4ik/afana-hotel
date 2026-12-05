# afana-hotel

A hotel room booking app, built step by step over the course practices P03 → P12. Guests search for free
rooms, book a room for a stay, look at their booking and cancel it. Every practice took the same app one
step further, from a few classes in memory to a web API that writes to a primary PostgreSQL and reads from a
streaming replica.

The repository root is the lesson's `hotel-booking/` folder. Language: Python 3.10+ (tested on 3.14).

## What it is today (end of P12)

- **A modular monolith** (P06, ADR-001): four modules - Rooms, Reservations, Payments, Notifications - under
  `hotel_booking/`, each with a public contract (`__init__.py`) and private internals (`internal.py`); the
  borders are checked by import-linter (3 contracts).
- **An HTTP API** (P07, FastAPI on http://localhost:5080, contract `docs/openapi.yaml` 1.4.0):
  `GET /rooms/availability`, `POST /reservations`, `GET /reservations/{id}`, `DELETE /reservations/{id}`,
  `GET /stats`, `GET /openapi.yaml`. Errors are problem details (RFC 9457).
- **PostgreSQL** holds rooms, reservations and idempotency keys (P07, `db/init.sql`).
- **The booking rule holds under concurrency** (P09, ADR-003): the exclusion constraint `reservations_no_overlap`
  refuses a second Confirmed reservation for the same room and night (409), with any number of app instances;
  ids come from the sequence `reservation_ids`.
- **Search is cached in Redis** (P08, ADR-002): cache-aside, TTL 30 s, a version raised by every booking and cancel.
- **Confirmation emails leave the request** (P10, ADR-004): a bounded in-memory queue (10) with a worker; when it
  is full a confirmation is refused and counted, never waited for; Ctrl+C drains it.
- **A booking can be retried safely** (P11, ADR-005): an optional `Idempotency-Key` header is claimed in the
  booking's transaction; a repeat answers the first 201 again, a key reused for another request answers 422.
  `hotel_booking/api_retry.py` retries with backoff, full jitter and a deadline.
- **A read replica with read-your-writes** (P12, ADR-006): a second PostgreSQL streams every change from the
  primary. The booking page and the search on a cache miss read the replica; every write (and every read inside
  a write) stays on the primary. A booking or cancel sets the cookie `hotel-wrote-at`, and for 5 seconds that
  client's reads go to the primary, so a guest always sees her own booking. If the replica does not answer, the
  read falls back to the primary. `Hotel-Read-From: primary|replica` says who answered.

```
guest ──HTTP──► app :5080 ──► cache  (Redis 8,          host port 16379)   search answers
                    │   └───► db     (PostgreSQL 18,    host port 15432)   every write + her own reads
                    └───────► replica (PostgreSQL 18,   host port 5433)    other reads, a few ms behind
                                db ══ WAL stream (async, slot "replica") ══► replica
```

## Run

```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt   # once

docker compose up -d --wait                # db (PostgreSQL 18, localhost:15432), replica (localhost:5433), cache (Redis 8, localhost:16379)
export HOTEL_DB_PORT=15432                 # 5432 is taken on this laptop; without it the app uses 5432
export HOTEL_REDIS_PORT=16379              # 6379 is taken on this laptop; without it the app uses 6379
                                           # HOTEL_REPLICA_PORT defaults to 5433, the replica's port here
.venv/bin/python main.py                   # the API on http://localhost:5080
```

First time, or after changing `db/init.sql`: `docker compose down -v && docker compose up -d --wait`
(init.sql only runs on an empty volume, and it creates the replication slot the replica needs).

Environment variables of `main.py`:

| Variable | Default | Practice | What it does |
| --- | --- | --- | --- |
| `HOTEL_PORT` | 5080 | P09 | the API's port (a second instance: 5081) |
| `HOTEL_DB_PORT` | 5432 | P07 | the primary PostgreSQL (here 15432) |
| `HOTEL_REDIS_PORT` | 6379 | P08 | Redis (here 16379) |
| `HOTEL_REPLICA_PORT` | 5433 | P12 | the replica PostgreSQL |
| `HOTEL_READ_YOUR_WRITES_SECONDS` | 5 | P12 | how long a client's reads go to the primary after it wrote |
| `HOTEL_SLOW_STEP` | 0 | P09 | seconds between the overlap check and the save, to aim at the race |
| `HOTEL_EMAIL_SECONDS` | 0 | P10 | a slow mail server |
| `HOTEL_QUEUE_CAPACITY` / `HOTEL_WORKERS` | 10 / 1 | P10 | the confirmation queue |

Try it:

```
curl -s "http://localhost:5080/rooms/availability?checkIn=2026-11-12&checkOut=2026-11-14"
curl -s -c jar.txt -X POST -H "Content-Type: application/json" --data @docs/requests/maya-r7.json http://localhost:5080/reservations
curl -s -i -b jar.txt http://localhost:5080/reservations/R101      # within 5 s: Hotel-Read-From: primary
curl -s -i http://localhost:5080/reservations/R101                 # no cookie:  Hotel-Read-From: replica
curl -s -X DELETE http://localhost:5080/reservations/R101           # 204, then 404
curl -s -X POST -H "Content-Type: application/json" -H "Idempotency-Key: k-7f3a" \
     --data @docs/requests/maya-r7.json http://localhost:5080/reservations   # send twice -> one booking
curl -s http://localhost:5080/stats
```

The replica, by hand:

```
docker compose exec db psql -U hotel -d hotel -c "SELECT client_addr, state, sync_state FROM pg_stat_replication;"   # streaming | async
docker compose exec replica psql -U hotel -d hotel -c "SELECT pg_wal_replay_pause();"    # make the replica fall behind
docker compose exec replica psql -U hotel -d hotel -c "SELECT pg_wal_replay_resume();"
```

Tools and demos:

```
HOTEL_SLOW_STEP=1 .venv/bin/python main.py   # then:
.venv/bin/python tools/race_http.py [http://localhost:5081]   # Maya and Omar book R7 12-14 Nov at once -> one 201, one 409
.venv/bin/python tools/measure.py            # 1,000 searches: average, p95, GET /stats difference
.venv/bin/python tools/burst.py              # 30 bookings (R7/R8, 1-15 Dec) as fast as possible, then GET /stats
.venv/bin/python main.py --demo              # the P06 console demo (lists in memory)
.venv/bin/python main.py --race              # two guests book R7 at the same moment (list store) -> "Only one guest has R7."
```

Checks:

```
.venv/bin/python -m unittest -v              # 27 tests: test_booking_service.py (8) + test_api.py (19)
.venv/bin/lint-imports                       # "Contracts: 3 kept, 0 broken."
```

## Practices

| Practice | What it added | Tag | Main docs |
| --- | --- | --- | --- |
| P03 | Requirements R1-R6, use cases, class and activity design, the first code with proof lines; the double-booking race seen in memory | `p03-done` | [requirements](docs/requirements.md), [design notes](docs/design-notes.md) |
| P04 | Refactoring with SOLID: same behaviour, dependencies behind interfaces (store, notification sender); the 8 behaviour tests | `p04-done` | [design notes](docs/design-notes.md) |
| P05 | Bounded contexts Rooms, Reservations, Payments, Notifications; quality scenarios (design only) | `p05-done` | [contexts](docs/contexts.md), [quality scenarios](docs/quality-scenarios.md) |
| P06 | The contexts become modules with checked borders (import-linter, 3 contracts) | `p06-done` | [ADR-001](docs/adr-001-modular-monolith.md) |
| P07 | Capacity estimate, OpenAPI contract, FastAPI app, PostgreSQL stores in Docker | `p07-done` | [capacity](docs/capacity.md), [L04 notes](docs/l04-notes.md), [API check](docs/api-check.md), [openapi.yaml](docs/openapi.yaml) |
| P08 | Search measured, then cached in Redis (cache-aside, TTL + version); the stale result seen; GET /stats | `p08-done` | [cache experiment](docs/cache-experiment.md), [ADR-002](docs/adr-002-cache-availability.md) |
| P09 | Double booking reproduced over HTTP, four repairs compared, the exclusion constraint kept; ids from a sequence | `p09-done` | [interleaving](docs/interleaving.md), [ADR-003](docs/adr-003-booking-concurrency.md) |
| P10 | The confirmation email out of the request: a bounded queue, backpressure, drain on shutdown | `p10-done` | [queue trace](docs/queue-trace.md), [ADR-004](docs/adr-004-notification-concurrency.md) |
| P11 | The lost reply reproduced; Idempotency-Key in the booking's transaction; deadlock retry; backoff with jitter and deadline | `p11-done` | [ADR-005](docs/adr-005-idempotent-booking.md) |
| P12 | A streaming read replica, its lag measured, the empty refresh reproduced, read-your-writes by cookie, the replica stopped twice | `p12-done` | [replica lag](docs/replica-lag.md), [ADR-006](docs/adr-006-read-replica.md) |

Every practice's step-by-step answers and evidence are in [docs/design-notes.md](docs/design-notes.md).
The diagrams (use cases, classes, sequences, activity, context map, modules, read replica) are the 9 pages of
[docs/diagrams.drawio](docs/diagrams.drawio) (open in app.diagrams.net).

## Layout

```
docker-compose.yml           db (PostgreSQL 18, volume hotel-data, pg_hba.conf, max_slot_wal_keep_size=1GB),
                             replica (pg_basebackup on first start, then hot standby; volume replica-data), cache (Redis 8)
db/init.sql                  btree_gist, rooms + reservations (constraint reservations_no_overlap), sequence reservation_ids,
                             idempotency_keys, the physical replication slot 'replica'; seeds R7, R8
db/pg_hba.conf               who may connect to the primary, including the replica's replication connection
main.py                      the wiring (the only app file that names internal classes): engines for primary and replica,
                             Redis, the notification queue, unit_of_work (one transaction per write request), reads (replica
                             with fallback), ReadYourWrites; also --demo and --race
hotel_booking/
  api.py                     the HTTP endpoints, Stats, CountingReservationStore, problem details
  api_cache.py               KeyValueStore, RedisKeyValueStore, AvailabilityCache (P08)
  api_retry.py               with_backoff (P11)
  api_reads.py               ReadFrom, ReadAnswer, ReadWork, ReadYourWrites (P12)
  rooms/                     Room, RoomCatalog | InMemoryRoomCatalog, PostgresRoomCatalog
  reservations/              domain.py, booking.py (BookingService, ReservationStore), idempotency.py
                             | in-memory and PostgreSQL stores for reservations and idempotency keys
  payments/                  PaymentStatus, PaymentService | SimulatedPaymentService
  notifications/             Confirmation, NotificationSender | Email/Sms senders, QueuedNotificationSender
tools/                       race_http.py (P09), measure.py (P08), burst.py (P10)
test_booking_service.py      the 8 behaviour tests (P04)
test_api.py                  API tests (list store, cache in a dictionary, replica that can be behind), queue tests,
                             safe-retry tests, read-replica tests
pyproject.toml               import-linter contracts
requirements.txt             fastapi, uvicorn, sqlalchemy, psycopg[binary], httpx, redis, import-linter (pinned)
docs/                        requirements, design notes, contexts, quality scenarios, capacity, API contract, experiments
                             (api-check, cache-experiment, interleaving, queue-trace, replica-lag), ADR-001..006,
                             diagrams.drawio, requests/ (the JSON bodies curl sends)
```
