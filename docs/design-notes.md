# P03 design notes

## Why design before code
Low-level design decides which classes the app has (DateRange, Guest, Room, Reservation, ReservationStore, BookingService, EmailSender), what data each one keeps and which methods it offers, and who calls whom during a request — for example that BookingService asks ReservationStore whether a room is already booked before it saves anything. Because the "does this stay share a night?" rule then has exactly one home (DateRange.overlaps), the website and the reception desk both call the same method, and a rule change is made once instead of in two copies that can drift apart. Changing a box or an arrow in a diagram is cheap; changing the same decision after the code is written is expensive.

## Where the methods live
- **Cancel()** lives in **Reservation**, because cancelling only changes the reservation's own status (Confirmed → Cancelled); the reservation is kept, not deleted, so it no longer blocks the room but stays as history. BookingService.Cancel(id) just finds the reservation in the store and asks it to cancel itself.
- **HasOverlap(room, stay)** lives in **ReservationStore**, because only the store can see all the reservations; it asks each one `Blocks(room, stay)`, and each reservation in turn uses `DateRange.Overlaps(other)`, so the night-sharing rule is written in exactly one place.

## Activity traces
- **Omar, R7, 13–15 November** (Maya has 12–14): First diamond: is check-out after check-in? Yes. Second diamond: does a Confirmed booking share a night? Yes, the 13th. The request ends at “Unavailable · save nothing”.
- **Nora, R7, 14–16 November** (Maya has 12–14): First diamond: is check-out after check-in? Yes. Second diamond: does a Confirmed booking share a night? No — Maya's last night is the 13th and Nora's first night is the 14th. The request goes on to “Save the reservation”, “Send the confirmation email” and ends at “Answer Accepted with the id” (the successful end).
- **Omar, R8, 15–15 November**: First diamond: is check-out after check-in? No — the 15th is not after the 15th, the stay has zero nights. The request ends at “InvalidDates · save nothing”; the second diamond is never reached.

## Prediction
Written before the first run: Nora's line will be `Nora books R7 14-16 Nov: Accepted R102`. She shares no night with Maya (Maya checks out on the 14th, Nora checks in on the 14th), and the id is R102 because ids are `R{101 + number of saved reservations}` and Omar's refused request saved nothing, so only R101 exists when Nora books.

## The race
**Prediction:** every single-request example passed, but if Maya and Omar book R7 for 12–14 November at the same moment, I expect R7 to end up with **2** Confirmed reservations, because nothing stops the second request from checking before the first one has saved.

**What I ran:** `python3 hotel_booking.py --race` (5 runs, every run ≈ 0.66 s, the same output every time):

```
Maya and Omar both book R7 for 12-14 Nov at the same moment...
Maya: Accepted R101
Omar: Accepted R102
Confirmed reservations for R7 on 12-14 Nov: 2
Double booking! Both requests checked before either one saved.
```

**What happened:** both requests called `store.has_overlap(R7, 12–14 Nov)` while the store was still empty (Maya at 0.0 s, Omar at 0.1 s), so both got `False`, and both then saved a Confirmed reservation (R101 at 0.5 s, R102 at 0.6 s), breaking R3 even though each request on its own is correct. The problem lives in `reserve()` between the check `self.store.has_overlap(room, stay)` and the act `self.store.save(reservation)` — the `time.sleep(self.slow_step_seconds)` gap — where another request can change the answer that was already checked (a check-then-act race condition).

Not fixed today on purpose: a lock in the code would only help while the app runs as one process, and real hotels run several copies. P09 fixes it in the database.

# P04 design notes

## Refactoring
A refactoring changes how the code is organised (names, files, which class depends on which) while everything the app does for a guest — every answer, id and printed line — stays exactly the same.

Must stay the same:
- The tests from Step 2: all 6 still pass after every move.
- The demo output: the same nine lines as in P03.
- The race demo: still “Double booking!” — refactoring does not fix bugs.

## What our code breaks
- BookingService asks for exactly ReservationStore (D: dependency inversion).
  In P07 we would have to edit BookingService just to use a database.
- BookingService asks for exactly EmailSender (D and O: dependency inversion, open/closed).
  To send SMS confirmations we would have to open BookingService and change its constructor and `reserve()`,
  and a test can never make the email fail, so we cannot prove that a failed email keeps the booking.
- All nine classes live in one file, `hotel_booking.py` (S: single responsibility).
  Code is hard to find and every change, whether about dates, storage, email or booking steps, touches the same file.
- Noted, not fixed: the demo pause (`time.sleep(self.slow_step_seconds)`) sits inside `reserve()`.
  It is 0 in the normal app and stays on purpose so the race demo still works; it goes when the database arrives.

## Proof
Run after the last refactoring move (P03 output saved from `python3 hotel_booking.py` before the first move, compared with `diff`):
- Tests: `python3 -m unittest -v` → `Ran 6 tests ... OK` — all 6 passed, and they passed after every one of the moves 5.1–5.5; no test body changed, only the import line and `new_service()`.
- Demo: `python3 main.py` → the **same** nine lines as P03 (`diff` shows no difference), from `Free rooms 12-14 Nov: R7, R8` to `Confirmation emails sent: 2`.
- Race: `python3 main.py --race` → **still double-booked**, as intended: `Maya: Accepted R101`, `Omar: Accepted R102`, `Confirmed reservations for R7 on 12-14 Nov: 2`, `Double booking! Both requests checked before either one saved.` (3 runs, ≈ 0.66 s each, identical to P03). P09 fixes it.

# P06 design notes

## Before
Run before any code moved (end of P04/P05 code, `git` tag `p05-done`):
- Tests: `python3 -m unittest -v` → `Ran 8 tests ... OK` — all 8 green.
- Demo: `python3 main.py` → the nine lines from `Free rooms 12-14 Nov: R7, R8` through `Maya books R7 12-14 Nov: Accepted R101`, `Omar books R7 13-15 Nov: Unavailable`, `Nora books R7 14-16 Nov: Accepted R102`, `Omar books R8 15-15 Nov: InvalidDates`, `Free rooms 12-14 Nov: R8`, `Maya cancels R101: True`, `Free rooms 12-14 Nov: R7, R8` to `Confirmation emails sent: 2`.
- Race: `python3 main.py --race` → still double-booked: `Maya: Accepted R101`, `Omar: Accepted R102`, `Confirmed reservations for R7 on 12-14 Nov: 2`, `Double booking! Both requests checked before either one saved.` (≈ 0.67 s). P09 fixes it.

## Modules
| Module | Public contract (others may use) | Internal code (only the module, the wiring and the tests) |
|---|---|---|
| Rooms | Room, the room catalog promise (RoomCatalog) | InMemoryRoomCatalog |
| Reservations | BookingService, BookingResult, Reservation, DateRange, Guest, ReservationStatus, the store promise (ReservationStore) | InMemoryReservationStore |
| Payments | PaymentStatus, the payment service promise (PaymentService) | SimulatedPaymentService |
| Notifications | Confirmation, the notification sender promise (NotificationSender) | EmailNotificationSender, SmsNotificationSender |

In Python each module is a package (`hotel_booking/rooms/`, `reservations/`, `payments/`, `notifications/`):
its `__init__.py` (and for Rooms `catalog.py`, for Reservations `booking.py` and `domain.py`) is the contract,
`internal.py` holds the internal classes. Python itself does not stop anyone importing `internal.py`;
the import-linter contracts from Step 6 keep the border.

Note from Step 2: an empty `hotel_booking/notifications/__init__.py` would hide the P04 file
`hotel_booking/notifications.py` (Python finds the package before the module with the same name), and
the tests would go red. So the P04 file moved, unchanged, into the package as its `__init__.py`;
Step 3 turns it into the Notifications contract. Tests after Step 2: still 8 passing.

## Architecture rules
Checked by import-linter (`lint-imports`, contracts in `pyproject.toml`, tool pinned in `requirements-dev.txt`):
1. Reservations uses only the public contracts of other modules: BookingService may use the Notifications contract
   (Confirmation, NotificationSender), never the email sender; it never imports any `internal.py` of Rooms, Payments or Notifications.
   Why: Notifications can change how it sends without touching booking.
2. Rooms does not depend on any other module: Rooms knows nothing about reservations, money or messages.
   Why: Rooms is the base everything else builds on.
3. Payments and Notifications do not depend on Reservations: the arrows point one way, from Reservations outwards.
   Why: no dependency circle, ever.

First run: `python -m unittest` → `Ran 8 tests ... OK`, then `lint-imports` → `Analyzed 12 files, 12 dependencies`,
all three contracts `KEPT`, `Contracts: 3 kept, 0 broken.`

## Broken on purpose
Added `from hotel_booking.notifications.internal import EmailNotificationSender` to `hotel_booking/reservations/booking.py`.
Prediction: rule 1 fails and names `booking` and `notifications.internal`. It did: the 8 tests stayed green (the app still works),
but `lint-imports` exited with 1 — `Reservations uses only the public contracts of other modules BROKEN`,
`hotel_booking.reservations is not allowed to import hotel_booking.notifications.internal:
hotel_booking.reservations.booking -> hotel_booking.notifications.internal (l.8)`, `Contracts: 2 kept, 1 broken.`
Removed the line: `Contracts: 3 kept, 0 broken.` again, tests 8 OK.

## After
Run after the last move (four modules, wiring in `main.py`, the three border checks):
- Tests: `python -m unittest -v` → `Ran 8 tests ... OK` (the same 8 test methods; only the imports and the fake sender, which now receives a `Confirmation`, changed), plus `lint-imports` → `Contracts: 3 kept, 0 broken.` — 11 green checks.
- Demo: `python3 main.py` → the **same** nine lines as in Before (`diff` against the output saved in Step 1 shows no difference), from `Free rooms 12-14 Nov: R7, R8` to `Confirmation emails sent: 2`.
- Race: `python3 main.py --race` → **still double-booked**, as intended: `Maya: Accepted R101`, `Omar: Accepted R102`, `Confirmed reservations for R7 on 12-14 Nov: 2`, `Double booking! ...` (3 runs, 0.66–0.67 s, identical to Before). P09 fixes it.

Before and After match: the refactoring changed where the code lives and what each module may import, not what the app does.

# P07 design notes

## PostgreSQL in Docker
`docker compose up -d` started `afana-hotel-db-1` (postgres:18). Port 5432 was already taken on this laptop by a local
PostgreSQL, so docker-compose.yml publishes the container on **15432** (`"15432:5432"`) and the app reads
`HOTEL_DB_PORT=15432`, as the lesson's "port already taken" note says.
- `docker compose ps` → `afana-hotel-db-1 ... Up ... 0.0.0.0:15432->5432/tcp`
- `docker compose exec db psql -U hotel -d hotel -c "SELECT * FROM rooms;"` → `R7 | Standard`, `R8 | Deluxe`, `(2 rows)`
- The database keeps two rules by itself: a second `R101` → `duplicate key value violates unique constraint "reservations_pkey"`;
  a 15–15 Nov stay → `violates check constraint "reservations_check"` (tried inside a rolled-back transaction, table still empty).
  The booking rule (no overlapping Confirmed stays) is still BookingService's job until P09.

## API decisions
The contract is docs/openapi.yaml (OpenAPI 3.1, written by hand before the code). Checked with `openapi-spec-validator`
(the same check as the Swagger editor): `docs/openapi.yaml: OK` - three operations (GET /rooms/availability,
POST /reservations, DELETE /reservations/{id}) and five error titles in the Problem schema.
1. Order of the free rooms: always sorted by the room number as text, so "R10" comes before "R7". The `after` cursor
   compares text in the same way, so a client that continues with `after=R10` gets R11, R12 ... and later R7 without gaps or repeats.
2. What a client compares: only `title` (Unavailable, InvalidDates, UnknownRoom, InvalidRequest, NotFound). `detail` is a
   sentence for people and may be reworded at any time without breaking a client.
3. Room type: not a fixed enum in the contract. It is catalog data that comes from the rooms table (Standard, Deluxe today),
   so the hotel can add a new type with an INSERT and no new API version.

## Endpoints (Step 5, still the list store)
Checked with curl after each endpoint (`curl -s -w "\n%{http_code}\n" ...`; curl.exe on Windows, curl on Linux):
- Search 12–14 Nov → `200 {"checkIn":"2026-11-12","checkOut":"2026-11-14","rooms":[{"number":"R7","type":"Standard"},{"number":"R8","type":"Deluxe"}],"next":null}`;
  dates the wrong way round → `400 InvalidDates` ("checkOut must be after checkIn."); checkOut missing → `400 InvalidDates`
  ("checkIn and checkOut must be dates such as 2026-11-12."); `limit=0` → `400 InvalidRequest`.
- Book Maya twice with docs/requests/maya-r7.json → `201 {"id":"R101","status":"Confirmed","notificationFailed":false}`, then
  `409 {"title":"Unavailable",...}`. omar-r8.json (15–15 Nov) → `400 InvalidDates`; room R99 → `400 UnknownRoom` ("There is no room R99.");
  no guestEmail, a body that is not JSON, or a body sent without `Content-Type: application/json` → `400 InvalidRequest`.
- Cancel R101 twice → `204` (no body), then `404 {"title":"NotFound","status":404,"detail":"There is no confirmed reservation R101."}`.
- Search with `&limit=1` → one room and `"next":"R7"`; `&limit=1&after=R7` → `R8` and `"next":null`.
- `lint-imports` → `Contracts: 3 kept, 0 broken.`: api.py lives outside the four modules and imports only their public contracts.

## API tests
test_api.py builds the web app with the list store and sends requests through FastAPI's TestClient (no server, no database):
- Search: `GET /rooms/availability?checkIn=2026-11-12&checkOut=2026-11-14` → 200 and exactly `{"checkIn":"2026-11-12","checkOut":"2026-11-14","rooms":[{"number":"R7","type":"Standard"},{"number":"R8","type":"Deluxe"}],"next":null}`.
- Book, then book again: POST Maya R7 12–14 Nov → 201 `{"id":"R101","status":"Confirmed","notificationFailed":false}`; POST Omar R7 13–15 Nov → 409, title `Unavailable`.
- Wrong dates: POST Omar R8 15–15 Nov → 400, `application/problem+json`, `{"title":"InvalidDates","status":400,"detail":"checkOut must be after checkIn."}`.
- Cancel twice: POST Maya, then `DELETE /reservations/R101` → 204, again → 404, title `NotFound`.

Result: `python -m unittest -v` → `Ran 12 tests ... OK` (8 behaviour + 4 API), `lint-imports` → `Contracts: 3 kept, 0 broken.`: 15 green.
Broken on purpose: expected 201 instead of 409 for Omar → `FAIL: test_booking_answers_201_then_409_for_a_shared_night ... AssertionError: 201 != 409`; changed back, green again.
(The pinned Starlette prints a `StarletteDeprecationWarning` about httpx in the TestClient; it is only a warning, the tests pass.)

## PostgreSQL stores (Step 7)
- `PostgresRoomCatalog` (rooms/internal.py) reads the rooms table: `[Room('R7', 'Standard'), Room('R8', 'Deluxe')]`.
- `PostgresReservationStore` and `ReservationRow` (reservations/internal.py) keep the same five promises as the list store, with SQL;
  `save_changes` copies each found reservation's status to its row and commits (the unit of work). BookingService is unchanged.
- Tried once against the database inside a session that was rolled back: count 0, no overlap → save R101 → count 1, overlap True,
  count_confirmed 1 → find R101 Confirmed, cancel True → find R999 None; after the rollback the table is empty again.
- Checks: `Ran 12 tests ... OK` and `Contracts: 3 kept, 0 broken.` - the new classes are internal code, only main.py will name them.

## After
- Checks: `python -m unittest -v` → `Ran 12 tests ... OK` (8 behaviour + 4 API) and `lint-imports` → `Analyzed 13 files, 14 dependencies`, `Contracts: 3 kept, 0 broken.`: 15 green. `--demo` prints the same nine P06 lines; `--race` still double-books (`Maya: Accepted R101`, `Omar: Accepted R102`, `Confirmed reservations for R7 on 12-14 Nov: 2`), as intended until P09.
- The seven answers: against PostgreSQL, from an empty database, all seven requests in docs/api-check.md answered exactly as the contract's examples (200, 201 R101, 409 Unavailable, 400 InvalidDates, 200 only R8, 204, 404 NotFound).
- The restart check: Maya booked again (201 R102), the app was stopped and started, the search still showed only R8; the table holds `R101 Cancelled` and `R102 Confirmed`.

PostgreSQL is left running (`afana-hotel-db-1`, host port 15432, volume `afana-hotel_hotel-data`) without `down -v`, so P08 starts from this data.

# P08 design notes

Starting point: P07 green (`docker compose up -d`, `Ran 12 tests ... OK`, `Contracts: 3 kept, 0 broken.`). Today answers the two open lines of docs/capacity.md "To measure later": the p95 of 1,000 searches and the database queries per search.

## Measure without a cache (Step 1)
- `GET /stats` answers four counters (`Stats` in api.py, a lock around every `+= 1`, since uvicorn runs sync endpoints on a thread pool).
- `CountingReservationStore` wraps the PostgreSQL store inside the unit of work (the P04 decorator idea): each call of the five store promises is one question to PostgreSQL. BookingService did not change.
- After the app started: `{"searches":0,...}`; one curl search → `{"searches":1,"databaseQueries":2,"cacheHits":0,"cacheMisses":0}`.
- `tools/measure.py`: 1,000 searches → average 4.4 ms, p95 4.9 ms, total 4.4 s, `{"searches":1000,"databaseQueries":2000,"cacheHits":0,"cacheMisses":0}` (docs/cache-experiment.md). Checks still `Ran 12 tests ... OK` and `Contracts: 3 kept`.

## Start Redis (Step 2)
- docker-compose.yml gets the service `cache` (`redis:8`, no volume: it holds only copies of search answers).
- Port 6379 is taken on this laptop by a local redis-server, so Redis is published on **16379** (`"16379:6379"`), like PostgreSQL on 15432 in P07; the app reads `HOTEL_REDIS_PORT=16379`.
- `docker compose ps`: `afana-hotel-db-1` and `afana-hotel-cache-1` both Up; `docker compose exec cache redis-cli ping` → `PONG` (Redis server v=8.12.1).

## Cache-aside for the search (Step 3)
- `hotel_booking/api_cache.py`: `KeyValueStore` (GET, SET … EX, INCR), `RedisKeyValueStore` (redis-py 8.1.0, `decode_responses=True`), `AvailabilityCache` with the key `availability:v{version}:{checkIn}:{checkOut}`, the value "R7,R8" (free room numbers in text order) and a TTL of 30 s.
- The search builds the key, reads Redis first; on a hit it builds the rooms from the room list it already has (no unit of work, no database connection); on a miss it runs `find_free_rooms` and keeps a copy. Paging (limit/after) runs on the copy.
- The wiring connects to Redis (`HOTEL_REDIS_PORT`, 16379 here) and `redis.ping()`s at start; test_api.py gives the cache a dictionary, so the tests need no Redis. Checks: `Ran 12 tests ... OK`, `Contracts: 3 kept`.
- Two curl searches for 12–14 Nov → the same body twice, `GET /stats` → `{"searches":2,"databaseQueries":2,"cacheHits":1,"cacheMisses":1}`; `redis-cli KEYS "availability:*"` → one key `availability:v0:2026-11-12:2026-11-14` (value `R8`, TTL 30).

## Measure with the cache (Step 4)
- `redis-cli FLUSHALL` → `OK`, then the same 1,000 searches → `{"searches":1000,"databaseQueries":2,"cacheHits":999,"cacheMisses":1}`, average 2.4 ms, p95 2.7 ms (no cache: 4.4 ms, 4.9 ms). Both meet S1 (p95 ≤ 1 s); the cache removes 1,998 of 2,000 queries.

## Cache rule
Booking never reads the cache: POST /reservations and DELETE /reservations/{id} always ask PostgreSQL, the source of truth. Seen in Step 5: a stale search still listed R7 after Maya booked it, and Omar's request for R7 still got 409 (docs/cache-experiment.md, "Stale result").

## Invalidate on every change (Step 6)
- POST (only 201) and DELETE (only 204) call `cache.invalidate()` (`INCR availability:version`) after the unit of work, when PostgreSQL already has the change; raised earlier, a search in between could store the old answer under the new version.
- One number instead of deleting keys: every stay that overlaps a booking would have to go; the version makes all old copies unreachable at once and their TTL removes them.
- Checks: 14 tests (8 behaviour + 6 API) + 3 contracts = 17 green. Without the POST invalidate line the fresh-search test fails at its second search.
- The four requests again: the third answer is R8 only (docs/cache-experiment.md, "After invalidation").

## After
- Checks: `python -m unittest -v` → `Ran 14 tests ... OK` (8 behaviour + 6 API) and `lint-imports` → `Analyzed 14 files, 15 dependencies`, `Contracts: 3 kept, 0 broken.`: 17 green. `--demo` prints the same nine lines; `--race` still double-books (`Maya: Accepted R101`, `Omar: Accepted R102`, `Confirmed reservations for R7 on 12-14 Nov: 2`), as intended until P09.
- The two measurements (1,000 searches for 12–14 Nov): no cache 2,000 database queries, average 4.4 ms, p95 4.9 ms; cache-aside with TTL 30 s 2 queries (999 hits, 1 miss), average 2.4 ms, p95 2.7 ms. Final re-run with everything in place: 2.3 ms / 2.6 ms, same counts.
- The stale result and its fix: before invalidation a search right after Maya booked R7 still listed R7 (a hit on the old copy, until its 30 s TTL ended) while Omar's request still got 409 from PostgreSQL; after invalidation (INCR availability:version on 201/204) the same third search answers R8 only.

Containers left running: `afana-hotel-db-1` (PostgreSQL 18, host port 15432, volume `afana-hotel_hotel-data`, holds R101 Maya R7 12–14 Nov and R102 Nora R8 31 Dec–2 Jan, both Confirmed) and `afana-hotel-cache-1` (Redis 8, host port 16379, no volume).

# P09 design notes

## Start
- `docker compose up -d`: `afana-hotel-db-1` (PostgreSQL 18, host port 15432) and `afana-hotel-cache-1` (Redis 8, host port 16379) Up.
- P08 checks before touching anything: `Ran 14 tests ... OK` and `Contracts: 3 kept, 0 broken.` = 17 green.
- There is no docs/l05-notes.md in this repo (L05 notes were not part of the practices committed here). The repair this practice keeps is the one the lesson builds in Step 7: the exclusion constraint.
- Why the app is still wrong: every one of the 17 checks sends one request at a time. `BookingService.reserve` checks for a clash and then saves; two requests can both check before either saves.

## Step 1 · Reproduce the double booking
- 1.1 The id sequence: `CREATE SEQUENCE reservation_ids START 101;` added to db/init.sql (after the reservations table) and run in the running database, followed by `SELECT setval('reservation_ids', GREATEST(101, (SELECT count(*) FROM reservations) + 101), false);` → `103` (P08 left two rows, R101 and R102, so the next id would be R103). Why: ids were "R" + the row count, so two requests that count before either saves both get R101 and the second INSERT fails on the primary key - a second race hiding the one this practice is about.
- 1.2 The store hands out the id: `ReservationStore.next_reservation_id()` added to the contract; `PostgresReservationStore` answers `R` + `nextval('reservation_ids')`, `InMemoryReservationStore` counts its rows under a `threading.Lock`; `CountingReservationStore` passes it on (one database question). `reserve` uses it instead of `R{101 + count()}`. Checks still 14 tests OK + 3 contracts kept.
- 1.3 The wiring reads `HOTEL_SLOW_STEP` (seconds to wait between the check and the save, default 0, passed to `BookingService(slow_step_seconds=...)`) and `HOTEL_PORT` (default 5080; Step 4 starts a second instance on 5081). `--demo` still prints the same nine lines.
- 1.4 `tools/race_http.py`: a warm-up `GET /stats`, then Maya's POST and, 500 ms later, Omar's POST for R7 12-14 Nov; prints both answers and how many were accepted. Optional argument: the base URL for Omar's request (Step 4).
- Run (after a reset of the P08 rows: `DELETE FROM reservations; SELECT setval('reservation_ids', 101, false);` and `redis-cli FLUSHALL`, so the ids match the slides and R7 is free): terminal 1 `HOTEL_DB_PORT=15432 HOTEL_REDIS_PORT=16379 HOTEL_SLOW_STEP=1 .venv/bin/python main.py`, terminal 3 `.venv/bin/python tools/race_http.py`:

```
Two bookings for R7, 2026-11-12 to 2026-11-14, sent at the same moment.

Maya -> 201 Created   {"id":"R101","status":"Confirmed","notificationFailed":false}
Omar -> 201 Created   {"id":"R102","status":"Confirmed","notificationFailed":false}

Confirmed reservations for R7 on 12-14 Nov: 2
DOUBLE BOOKED: the room has two confirmed reservations for the same nights.
```

- psql (`SELECT id, room, check_in, check_out, status FROM reservations WHERE room = 'R7' AND status = 'Confirmed' ORDER BY id;`):

```
  id  | room |  check_in  | check_out  |  status
------+------+------------+------------+-----------
 R101 | R7   | 2026-11-12 | 2026-11-14 | Confirmed
 R102 | R7   | 2026-11-12 | 2026-11-14 | Confirmed
(2 rows)
```

- Two Confirmed rows for one room and the same nights, and both ids came from the sequence (no primary-key error hides the real race any more). Nothing has been repaired yet; the checks are still 17 green. The double booking stays in the table on purpose: Step 7 needs it.

## Step 2 · Write the interleaving down
- docs/interleaving.md: my own race output, the eight-row trace taken from PostgreSQL's statement log of a second race run (`log_statement = 'all'` for the run only, then reset; R7 rows deleted and the sequence set back to 101 first, so it gave R101 and R102 again), the anomaly (write skew; Repeatable Read does not stop it, Serializable does), the invariant, and why `FOR UPDATE` on the reservations cannot help (no row to lock at check time).
- What my log showed that the slide does not: with Omar 500 ms behind and a 1 s slow step, Maya committed before Omar inserted. It still double-booked, because Omar's check (23.628) ran before Maya's insert (24.130) and is never repeated.

## Step 3 · A lock inside the app
- The list store's `save` now checks for an overlap and appends while holding its `threading.Lock`, and raises `OverlapRejected` (new, in booking.py, exported from `hotel_booking.reservations`) instead of appending a clash. `reserve` catches it and answers `Unavailable`, the same answer as the pre-check.
- `python main.py --race` before: `Maya: Accepted R101`, `Omar: Accepted R102`, `Confirmed reservations for R7 on 12-14 Nov: 2`, `Double booking!`. After: `Maya: Accepted R101`, `Omar: Unavailable`, `Confirmed reservations for R7 on 12-14 Nov: 1`, `Only one guest has R7.`
- A real lock is needed in Python: FastAPI/uvicorn serve sync endpoints on several threads at once, and `time.sleep` in the slow step lets another thread run between the check and the append.
- What it protects: one process's own threads. What it knows about a second copy of the app: nothing. Checks: 14 tests OK + 3 contracts kept.

## Step 4 · A second instance
- Second instance on port **5081** (`HOTEL_PORT=5081`; 5080 and 5081 were both free on this laptop), both with `HOTEL_SLOW_STEP=1`, `HOTEL_DB_PORT=15432`, `HOTEL_REDIS_PORT=16379`. Both `/stats` answered.
- `python tools/race_http.py http://localhost:5081` (reservations reset first): Maya -> 5080 `201 R101`, Omar -> 5081 `201 R102`, `DOUBLE BOOKED`; psql: 2 Confirmed rows for R7. The app logs show one `POST /reservations ... 201 Created` in each instance.
- Where does a rule have to live if several processes must obey it? In the thing they share: the database. Recorded in docs/interleaving.md.

## Step 5 · SELECT … FOR UPDATE on a guard row
- `room_booking_guard (room text PRIMARY KEY, version integer NOT NULL DEFAULT 0)` created in psql with rows R7 and R8 (only in the running database, not in db/init.sql: it is an experiment, and Step 7 drops it). Reservations were cleared first, so R7 was free.
- Terminal A / B run as two PostgreSQL sessions (psycopg, the lesson's SQL, A holding for 1 s): Omar's `FOR UPDATE` waited **0.91 s**; `pg_stat_activity` showed him with `wait_event_type = Lock`; afterwards his overlap check saw 1 and he inserted nothing. Repeated with two real psql sessions: B's `FOR UPDATE` took 701 ms, then saw 1.
- Why a guard row: `FOR UPDATE` on the overlapping reservations would lock nothing (none exist at check time); a row per room always exists, so the lock always has a target.

## Step 6 · Optimistic version checking
- Reset (`UPDATE room_booking_guard SET version = 0;`, Step 5's R101 deleted). Two sessions, no lock: both read version 0, Omar's `UPDATE ... WHERE version = 0` matched 1 row and he inserted R102; Maya's matched **0 rows** (no error), she rolled back, re-read version 1 and overlap 1, and was refused. Nobody waited (slowest statement 1.9 ms); the loser did its work twice. Repeated in plain psql: A printed `UPDATE 0`, then 1 and 1 after the retry.
- The retry re-reads everything, including the overlap check, and is limited (3 attempts in my script): an unlimited retry loop turns a busy moment into an outage.

## Step 7 · Teach the database the rule
- The table no longer held a double booking (Steps 5 and 6 had cleared it), so I re-created Step 1's state first: reservations reset, both instances with `HOTEL_SLOW_STEP=1`, `race_http.py http://localhost:5081` → R101 and R102 both `201`, both Confirmed.
- 7.3 first, before btree_gist: `ERROR:  data type text has no default operator class for access method "gist"`. After `CREATE EXTENSION IF NOT EXISTS btree_gist;`: `ERROR:  could not create exclusion constraint "reservations_no_overlap"` / `DETAIL:  Key (room, daterange(check_in, check_out, '[)'::text))=(R7, [2026-11-12,2026-11-14)) conflicts with key (room, daterange(check_in, check_out, '[)'::text))=(R7, [2026-11-12,2026-11-14)).`
- 7.2 `UPDATE reservations SET status = 'Cancelled' WHERE id = 'R102';` → `UPDATE 1`; the same ALTER TABLE → `ALTER TABLE`. `\d reservations` lists `"reservations_no_overlap" EXCLUDE USING gist (room WITH =, daterange(check_in, check_out, '[)'::text) WITH &&) WHERE (status = 'Confirmed'::text)`.
- `DROP TABLE room_booking_guard;` → `DROP TABLE` (the constraint needs no row to lock).
- 7.4 db/init.sql: btree_gist first, the named constraint inside `CREATE TABLE reservations`, the sequence. Checked on a throwaway database (`CREATE DATABASE init_check`, `psql -v ON_ERROR_STOP=1 < db/init.sql`, then dropped): the table has the constraint and `nextval` gives 101.
- 7.5 `PostgresReservationStore.save` inserts inside a SAVEPOINT (`session.begin_nested()`) and turns an `IntegrityError` into `OverlapRejected` only when it is SQLSTATE `23P01` on `reservations_no_overlap`; anything else (a duplicate id is 23505) is re-raised. Checked directly against the running database: saving an R7 13-15 Nov reservation without the pre-check → `OverlapRejected: R7 already has a confirmed reservation for these nights.` (cause sqlstate `23P01`), and the request's transaction still commits afterwards.
- 7.6 `reserve` already turns `OverlapRejected` into `Unavailable` (added in Step 3 for the list store), so the PostgreSQL refusal becomes the same readable 409.
- 7.7 Two tests in test_api.py (`new_app(slow_step_seconds)` now returns the app and its list store): two threads POST Maya and Omar with a 0.3 s slow step → `[201, 409]` and 1 confirmed row; and `save` called directly with an overlapping reservation → `OverlapRejected`, 1 row. Checks: `Ran 16 tests ... OK` + `Contracts: 3 kept, 0 broken.` = 19 green. With the check under the lock removed from the list store (tried, then restored) both fail: `[201, 409] != [201, 201]` and `OverlapRejected not raised`.
- Direct INSERT of R999 (R7, 13-15 Nov) in psql → `ERROR:  conflicting key value violates exclusion constraint "reservations_no_overlap"`.
- Race again (reservations reset, constraint kept): two instances → Maya `201 R101`, Omar `409 Unavailable`, `CORRECT`; Omar's instance `/stats` showed 3 database queries (pre-check, nextval, the refused INSERT), so the 409 came from the constraint. One instance → the same. psql: one Confirmed row for R7 (R101); `reservation_ids` last value 102 (Omar's id is not given back).
- docs/interleaving.md: the exclusion-constraint row, what it took to turn it on, the direct INSERT, the repaired race, what I kept.

## Step 8 · ADR-003
- docs/adr-003-booking-concurrency.md: Context (rule, race, write skew, pointer to docs/interleaving.md), Decision (the constraint and its SQL, pre-check kept, 23P01 mapped to 409, the sequence), Alternatives (in-process lock: fails with two instances; FOR UPDATE: loser waited 0.91 s; optimistic: nobody waited, loser redid its work; Serializable), Consequences (including that the constraint would not switch on until R102 was cancelled), When to revisit.

## Check
- `python -m unittest -v` → `Ran 16 tests ... OK` and `lint-imports` → `Contracts: 3 kept, 0 broken.`: 19 green.
- `--race` → `Maya: Accepted R101`, `Omar: Unavailable`, `Only one guest has R7.` (it used to say "Double booking!"). `--demo` prints the same nine lines.
- Race tool, one instance and two instances (5080 + 5081): one `201 Created`, one `409 Conflict`; psql: exactly one Confirmed row for R7.
- Direct INSERT in psql → `conflicting key value violates exclusion constraint "reservations_no_overlap"`.
- Through the API afterwards (no slow step): `DELETE /reservations/R101` → 204, Maya books R7 12-14 Nov again → `201 R103` (a Cancelled row blocks nothing: the constraint's `WHERE (status = 'Confirmed')`), Omar for 13-15 → 409. `tools/measure.py` still works: 1,000 searches, average 2.3 ms, p95 2.6 ms.
- docs/interleaving.md has the trace and all four repairs with their costs; docs/adr-003-booking-concurrency.md the decision; db/init.sql btree_gist, the named constraint and the sequence.
- Not done: docs/l05-notes.md does not exist in this repo, so there was no L05 answer to re-read.
- Database left with R101 (Cancelled) and R103 (Confirmed), both R7 12-14 Nov; `room_booking_guard` dropped; Redis cache as the last searches left it.

# P10 design notes

## Start
- `docker compose up -d`: afana-hotel-db-1 (PostgreSQL 18, localhost:15432) and afana-hotel-cache-1 (Redis 8, localhost:16379) already running.
- P09 checks: `python -m unittest` → `Ran 16 tests ... OK`, `lint-imports` → `Contracts: 3 kept, 0 broken.` = 19 green.
- Re-read ADR-003's Consequences: the booking rule is now in the database. Nothing in P10 changes it; P10 is about what the request does after the reservation is saved.

## Step 1-3 · Measure, queue, burst (evidence in docs/queue-trace.md)
- `EmailNotificationSender(send_seconds)` from `HOTEL_EMAIL_SECONDS` (default 0, so tests and the demo are unchanged). With 1 s: one booking 0.039 s → 1.040 s, a burst of 30 took 30.4 s.
- `QueuedNotificationSender` (same `NotificationSender` promise, so `BookingService` did not change) with one worker thread: the booking answers in 12-40 ms.
- Unbounded (`HOTEL_QUEUE_CAPACITY=10000`): accepted 30, rejected 0, queued 29. 30,000 in-process: 8.4 MiB held and 8.3 h of sending, nothing refuses.
- I added the four counters to GET /stats already in Step 3 (the lesson lists it in Step 4), because without them the burst could not show where the emails went.

## Step 4 · The bound
- The wiring's default is now `HOTEL_QUEUE_CAPACITY=10` (it was 10000 while I watched the unbounded queue), `HOTEL_WORKERS=1`. `send_confirmation` uses `put_nowait` and counts `queue.Full` as rejected: it never waits and never raises.
- docs/openapi.yaml 1.2.0: the Stats schema has notificationsAccepted, notificationsRejected, notificationsCompleted, notificationsQueued.
- Fresh start: `GET /stats` → `{"searches":0,"databaseQueries":0,"cacheHits":0,"cacheMisses":0,"notificationsAccepted":0,"notificationsRejected":0,"notificationsCompleted":0,"notificationsQueued":0}`. Checks: 16 tests OK + 3 contracts kept = 19 green.

## Step 5 · Backpressure
- Bounded burst: `Accepted: 30`, `notificationsAccepted 11, notificationsRejected 19, notificationsCompleted 0, notificationsQueued 10`; 11 s later `11 / 19 / 11 / 0`. 30 confirmed rows in psql.
- Three tests in test_api.py (`QueueTests`): 19 tests OK + 3 contracts = 22 green. The tests call `close`, so I added `close(drain)` to the queued sender just before them (the lesson's Step 6 code); Step 6 wires it into shutdown.
- Rejected above zero in normal running = the bound, the worker count or the sender is wrong.

## Step 6 · Shutdown
- `main.py`: `try: uvicorn.run(...) finally: notifications.close(drain=True)` plus what it owed. Ctrl+C after a burst: `Draining the notification queue: 8 to go` → `accepted=11  completed=11  queued=0`, `Nobody was owed an email.` (8.8 s to exit).
- Without the drain: `accepted=10  completed=4  queued=6` - still balanced, and lost a moment later with the process. `kill -9`: 30 reservations in PostgreSQL, the queued confirmations gone with no trace. The fix is the transactional outbox (P17).

## Step 7 · Choose a concurrency model
The four questions, answered for the confirmation email: the request does not own it (it only causes it;
the guest's answer is already decided); it has one stage (send one email); it needs a limit (the burst showed
what happens without one); it shares no mutable state with anything except the queue itself.

- Rejected - **actor per room**: the work is per booking, not per room, and serialising bookings per room in an actor would move the booking rule out of the database, which ADR-003 just put there.
- Rejected - **reactive pipeline**: there is only one stage, so protocol-level backpressure across stages has nothing to connect.
- Rejected - **fork-join**: nobody waits for this work, and it is not a part of the booking that has to be joined back.
- Rejected - **structured concurrency**: this work must outlive the request that caused it, which is exactly what structured concurrency forbids.
- Rejected - **software transactional memory**: there is no shared state to compose; the only shared thing is the queue, and it is already thread-safe.
- Kept - **a bounded queue with one worker and counted rejections**: one stage of work that nobody waits for and that needs a limit, so the simplest shape that has a limit is the right size.
- What it still cannot do: survive the process dying - the queue is in memory, so `kill -9` loses every queued confirmation without a trace (the transactional outbox, P17).

## Step 8 · ADR-004
- docs/adr-004-notification-concurrency.md: Context (1.04 s per booking, the unbounded queue's 29 → 30,000), Decision (bound 10, 1 worker, refuse and count, four counters, drain), the six lines above moved into Decision and Alternatives considered (plus "no queue" and "unbounded queue"), Consequences with the two uncomfortable ones written down (19 of 30 guests got no email in the burst; `kill -9` lost 9 promised emails with no trace), When to revisit (outbox in P17, rejected above zero, a second background job).

## Check
- `python -m unittest` → `Ran 19 tests ... OK`, `lint-imports` → `Contracts: 3 kept, 0 broken.` = 22 green. `--demo` unchanged (`Confirmation emails sent: 2`), `--race` → `Only one guest has R7.`
- `HOTEL_EMAIL_SECONDS=1`: a booking answers 201 in 12-40 ms (1.04 s before). Burst: `Accepted: 30`, slowest 31 ms, `notificationsAccepted 11, Rejected 19, Completed 0, Queued 10` (11 + 19 = 30, queued not above 10); 12 s later `Completed 11, Queued 0`.
- GET /stats has the four notification counters next to the four cache counters. Ctrl+C → `Draining the notification queue: ...`, `accepted=11  completed=11  queued=0`, `Nobody was owed an email.`
- P09 still holds with the queue: R103 cancelled (204), `race_http.py` with `HOTEL_SLOW_STEP=1` → Maya `201 R349`, Omar `409`, `CORRECT`. `tools/measure.py`: average 2.3 ms, p95 2.6 ms, 2 database queries per 1,000 searches.
- December burst rows deleted at the end; the database holds R101, R103 (Cancelled) and R349 (Confirmed), R7 12-14 Nov.

# P11 design notes

Start of P11: `docker compose up -d` (db and cache already running), `python -m unittest` → `Ran 19 tests ... OK`,
`lint-imports` → `Contracts: 3 kept, 0 broken.` = 22 green. ADR-004's Consequences end on the counters being per
instance; today adds ADR-005 beside it.

## Step 1 · Make the bug real
- Test `test_the_same_key_twice_makes_one_booking_and_returns_the_same_id` (test_api.py, `SafeRetryTests`): two identical
  POSTs with `Idempotency-Key: k-7f3a` must both answer 201 with the same body and leave 1 reservation. Today the retry gets
  `AssertionError: 201 != 409` - 409 Unavailable for Maya's own room (`Ran 20 tests ... FAILED (failures=1)`, the other 19 green).
- The same thing against the real P10 app (PostgreSQL, `HOTEL_SLOW_STEP=2`), with the lost reply made real: `curl --max-time 1`
  gives up after 1 s (`curl exit 28`, no answer), the app finishes the booking anyway; the retry with the same key gets
  `HTTP/1.1 409 Conflict {"title":"Unavailable",...}`, and psql shows exactly one Confirmed row, `R351 | Maya | R7 | 2026-11-12 | 2026-11-14`.
  Maya's phone says no room; the hotel holds R351 for her.

## Step 2 · A table for the keys
- `db/init.sql` gains `idempotency_keys (key text PRIMARY KEY, request_hash text NOT NULL, reservation_id text, created_at timestamptz DEFAULT now())`,
  after the `reservation_ids` sequence (before the two room rows, which stay last).
- `docker compose down -v` (volume `afana-hotel_hotel-data` removed), `docker compose up -d`; `\d idempotency_keys` shows the four
  columns and `"idempotency_keys_pkey" PRIMARY KEY, btree (key)`. The reservations table is empty again (R101, R103, R349, R351 gone).
- Checks: 19 green tests + 3 contracts, and the Step 1 test still fails (`201 != 409`) - nothing uses the table yet.

## Step 3 · Claim the key with the booking
- `hotel_booking/reservations/idempotency.py`: `KeyClaim`, `IdempotencyStore` (claim, complete, release), exported by the module.
  `internal.py`: `InMemoryIdempotencyStore` (a dictionary under one lock) and `PostgresIdempotencyStore` (an `IdempotencyKeyRow`
  on the SAME session as `PostgresReservationStore`, INSERT in a savepoint). `save_changes` now flushes; it does not commit.
- `main.py`: `unit_of_work(work)` opens `session.begin()`, gives `work` a BookingService and the key store on that one transaction,
  and commits only when the answer is a 2xx; otherwise it rolls back. `api.py`: every handler (search, book, cancel) returns its answer
  to the unit of work; POST reads `Idempotency-Key`, claims the key, books, then `complete` (201) or `release` (refused).
  The hash is md5 of `guestName|guestEmail|room|checkIn|checkOut` - for Maya `99c8ae707a99eb75c0e74a65960b1c56`, equal to PostgreSQL's
  `md5('Maya|maya@example.com|R7|2026-11-12|2026-11-14')` (`same_as_sql_md5 = t`).
- Against PostgreSQL: Maya with `k-7f3a` → 201 R101 and the key row `k-7f3a | ... | R101`; the retry → `500 Internal Server Error`
  (`psycopg.errors.UniqueViolation: duplicate key value violates unique constraint "idempotency_keys_pkey"`) - the key collides, nothing is
  booked twice; Omar with `k-omar` on overlapping nights → 409 and NO key row left (rolled back); a booking without the header → 201 R102
  as in P10; search, cancel 204, cancel again 404 unchanged.
- Checks: 19 tests OK + 3 contracts; the Step 1 test now fails on the duplicate key (`KeyError: 'duplicate key value violates unique
  constraint "idempotency_keys_pkey": k-7f3a'`) rather than on a 409.

## Step 4 · Answer the retry
- The duplicate-key error (SQLSTATE `23505`, and only that) now means "this request has been seen before": roll back to the savepoint,
  read `request_hash` and `reservation_id` under the key, and answer 201 with that reservation - book nothing.
- Checks: `Ran 20 tests ... OK` (the Step 1 test is green), `Contracts: 3 kept, 0 broken.`
- The lost reply again, against PostgreSQL (tables emptied, sequence restarted at 101, `HOTEL_SLOW_STEP=2`): attempt 1 with
  `curl --max-time 1` → `curl exit 28`, no answer; the retry with `Idempotency-Key: k-7f3a` → `HTTP/1.1 201 Created
  {"id":"R101","status":"Confirmed","notificationFailed":false}`, and a third attempt the same, byte for byte (`content-length: 61`).
  psql: one reservation `R101 | Maya | R7 | 2026-11-12 | 2026-11-14 | Confirmed`, one key `k-7f3a | R101`. In Step 1 the same
  sequence ended in 409.
- A retry that arrives while the first attempt is still working: Omar R8 13-15 Nov with `k-omar-r8`, the second request sent 0.5 s
  after the first. First `201 {"id":"R102",...}` after 2.02 s; the retry `201 {"id":"R102",...}` after 1.52 s - it waited on the
  primary key for the first transaction to commit, then found the key taken. One row R102, one key.
- Once the booking and the key share one transaction, a deadlock inside the reservation INSERT would throw the claimed key away
  with the guest's answer (a 500 instead of a 201 or a 409). `PostgresReservationStore.save` now retries a deadlocked INSERT
  (SQLSTATE `40P01`) once, from its savepoint. The deadlock does not show up in a storm (40 storms of 15-20 overlapping bookings:
  every one `{201: 1, 409: N-1}`), so I made one on purpose against the real database (a scratch script, not in the repo): another
  transaction inserts R7 10-12 Jun 2027 and keeps it open, the store inserts R7 11-13 Jun and waits for it, the other then inserts
  R7 12-14 Jun and waits for the store. Before the change: `OperationalError: (psycopg.errors.DeadlockDetected) deadlock detected`
  after 1.03 s. After it: `OverlapRejected: R7 already has a confirmed reservation for these nights.` after 1.04 s - the 409 the
  guest should get.

## Step 5 · The same key, a different request
- On a collision the stored `request_hash` is compared with this request's: the same → the stored booking (Step 4); different →
  `422 IdempotencyKeyReused` "This key was used for a different request." Nothing is booked under a reused key.
- Test `test_the_same_key_for_a_different_room_is_refused_with_422`: k-7f3a for R7, then k-7f3a for R8 → 422 with the problem body,
  1 reservation. `Ran 21 tests ... OK`, `Contracts: 3 kept, 0 broken.`
- Against PostgreSQL: `k-7f3a` (stored for Maya R7, R101) sent with Maya R8 → `HTTP/1.1 422 Unprocessable Content`,
  `content-type: application/problem+json`, `{"title":"IdempotencyKeyReused","status":422,"detail":"This key was used for a different request."}`;
  still two reservations (R101, R102), and the key still names R101.
- docs/openapi.yaml 1.3.0: the optional `Idempotency-Key` header and the `422` on POST /reservations; `IdempotencyKeyReused`
  added to the Problem title enum (GET /openapi.yaml serves it).

## Step 6 · Retry without a storm
- `hotel_booking/api_retry.py`: `with_backoff(operation, deadline_ms, wait, sleep, now)` - ceiling from `BASE_MS = 100` doubling to
  `CEILING_MS = 3200`, each wait `random.randint(0, ceiling)` (full jitter), the clock (`time.monotonic`) started before the first
  attempt, and it stops - re-raising the last failure - when the next wait would end past the deadline.
- Test `test_the_retry_helper_stops_at_its_deadline` (fake clock, waits fixed at the ceiling): deadline 1000 ms → 4 attempts,
  700 ms slept; with attempts that take 300 ms to fail → 3 attempts, 300 ms slept. `Ran 22 tests ... OK`, `Contracts: 3 kept, 0 broken.`
- Used for real (a scratch client, not in the repo): Lina books R7 20-22 Nov with `k-lina-r7`, httpx timeout 1.5 s per attempt,
  deadline 10 s, app with `HOTEL_SLOW_STEP=2`:
  `attempt 1 at 0.00 s: no answer in 1.5 s (timeout)`, `waiting 62 ms (full jitter)`,
  `attempt 2 at 1.61 s: 201 {"id":"R103",...} (answered at 2.10 s)` - the retry waited on the key for the first attempt's transaction
  and got its booking. psql: one R103 for Lina, key `k-lina-r7 | R103`. A blind retry without the key would have been 409.
- With the app stopped, deadline 2000 ms: `gave up after 6 attempts and 1592 ms with ConnectError: [Errno 111] Connection refused` -
  it stops instead of retrying forever.
- Three clients' first four waits with full jitter: A `[60, 82, 352, 722]`, B `[74, 173, 203, 191]`, C `[24, 44, 259, 799]` - no two
  come back together, which is the whole point; without jitter all three would arrive at 100, 300, 700 and 1500 ms.
- Only the caller retries: the app itself never retries a request, and httpx does not retry by default, so one logical booking is at most
  the attempts `with_backoff` makes - no layer multiplies them. The one retry inside the app is the deadlocked INSERT (once, Step 4).

## Step 7 · ADR-005
- docs/adr-005-idempotent-booking.md: Context (the three cases a client cannot tell apart, and the 409 for R351 we reproduced),
  Decision (header, key made once per intention, one transaction, 23505 → stored hash compared → 201 or 422, the concurrent case,
  the deadlock retry, `with_backoff`), Consequences (the table, the 24-hour key lifetime and the cleanup DELETE that is not scheduled
  yet, the explicit transaction, one database only, the email still handed over before COMMIT, the constraint still needed) and
  Rejected (check for a matching booking, ask before retrying, key in its own transaction, 200/409 for a repeat, book anyway on a
  different body, retry without jitter or deadline).

## Check
- `python -m unittest` → `Ran 23 tests ... OK` (fourth new test: `test_two_different_keys_make_two_bookings` → R101 and R102),
  `lint-imports` → `Contracts: 3 kept, 0 broken.`
- `--demo` unchanged (`Confirmation emails sent: 2`), `--race` → `Only one guest has R7.`
- Against PostgreSQL: two different keys → `201 R104`, `201 R105`; no header → `201 R106`, the same body again → `409` (P10's behaviour
  for a client that sends no key); `tools/measure.py` → average 2.3 ms, p95 2.6 ms, `databaseQueries: 2` per 1,000 searches;
  `HOTEL_SLOW_STEP=1` + `tools/race_http.py` (after cancelling R101) → Maya `201 R107`, Omar `409`, `CORRECT`.
- What ADR-005 says about cancelled bookings, seen: after R101 was cancelled, the repeat of `k-7f3a` still answers
  `201 {"id":"R101","status":"Confirmed",...}` - the key remembers the answer, not the current state.
- Database at the end: R101 Cancelled; R102 Omar R8 13-15 Nov, R103 Lina R7 20-22 Nov, R104/R105 Nora R8/R7 25-27 Nov,
  R106 Omar R8 28-30 Nov, R107 Maya R7 12-14 Nov all Confirmed; five keys (k-7f3a → R101, k-omar-r8 → R102, k-lina-r7 → R103,
  k-nora-r8-1 → R104, k-nora-r7-1 → R105).

# P12 design notes

Read replica and read-your-writes. Starting point: the P11 project, `python -m unittest` → `Ran 23 tests ... OK`,
`lint-imports` → `Contracts: 3 kept, 0 broken.` (26 green checks). ADR-005's Consequences re-read: every write and
every check inside a write (P09's pre-check, P11's key) stays on one PostgreSQL in one transaction - P12 moves only
the reads that may be a moment old.

## Step 1 · Add the replica
- docker-compose.yml: a `replica` service (postgres:18, `pg_basebackup -R -X stream -S replica` on its first start, then
  `exec postgres`) on host port **5433** (the lesson's port; it is free on this laptop, unlike 5432/6379), and `db` started with
  `-c hba_file=/etc/postgresql/pg_hba.conf -c max_slot_wal_keep_size=1GB`. db/pg_hba.conf (new): local trust, host scram-sha-256,
  and `host replication hotel all scram-sha-256` for the stream. db/init.sql ends with `pg_create_physical_replication_slot('replica')`.
- `docker compose down -v` (the P11 data, R101-R107, is gone: init.sql must run again to create the slot), then `up -d --wait`.
- The three checks, as printed here:
  `pg_stat_replication` on db → `172.20.0.4 | streaming | async`; `SELECT pg_is_in_recovery()` on the replica → `t`;
  `INSERT INTO rooms VALUES ('R9','Suite')` on the replica → `ERROR:  cannot execute INSERT in a read-only transaction`.
- `docker compose logs replica`: three `Connection refused` / `waiting for db...` lines while db was still running init.sql, then
  `LOG:  started streaming WAL from primary at 0/3000000 on timeline 1`.
- Checks unchanged: 23 tests OK, 3 contracts kept.

## Step 2 · Measure how far behind
- docs/replica-lag.md: quiet 2-13 ms and 0 bytes; straight after 200 000 rows replay_lag 54-159 ms (an old figure) while
  bytes_behind was 17-30 MB; one second later 0 bytes. Three bursts timed until the replica had the last row: 161, 144, 169 ms.
- Trust bytes_behind right after a large write. `now() - pg_last_xact_replay_timestamp()` on the replica would keep growing on
  a quiet system while the replica is fully current, so it is not a lag figure either.

## Step 3 · Read from the replica, and see the empty refresh
- Test first: the test app got `replica_is_behind` (a second list store that never receives a write) and two tests.
  `test_a_booking_can_be_read_back` passes (R101 → 200 with the booking, R999 → 404 NotFound);
  `test_a_guest_sees_her_own_booking_while_the_replica_is_behind` fails as the lesson says:
  `AssertionError: 200 != 404 : in Step 3 this is 404: the replica does not have it yet` (`Ran 25 tests ... FAILED (failures=1)`).
- Code: `BookingService.find_reservation`, `hotel_booking/api_reads.py` (ReadFrom, ReadAnswer, ReadWork), `GET /reservations/{id}`
  and the search's cache miss through `reads(ReadFrom.REPLICA, ...)` with a `Hotel-Read-From` header; main.py has a second engine on
  `HOTEL_REPLICA_PORT` (5433) and `reads`/`read_on` (no transaction; OperationalError on the replica → ask the primary).
- Live, against the real replica (replay paused with `SELECT pg_wal_replay_pause();` on the replica):
  ```
  POST /reservations  maya-r7.json      → HTTP/1.1 201 Created  {"id":"R101","status":"Confirmed","notificationFailed":false}
  GET  /reservations/R101               → HTTP/1.1 404 Not Found, hotel-read-from: replica
                                          {"title":"NotFound","status":404,"detail":"There is no reservation R101."}
  SELECT pg_wal_replay_resume();
  GET  /reservations/R101               → HTTP/1.1 200 OK, hotel-read-from: replica
                                          {"id":"R101","room":"R7","checkIn":"2026-11-12","checkOut":"2026-11-14","status":"Confirmed"}
  GET  /rooms/availability 12-14 Nov    → 200, hotel-read-from: replica, only R8 free (a cache miss read through the replica)
  ```
- **Why the refresh said 404 when the booking existed:** the booking was committed on the primary, but the refresh was answered by
  the replica, which had not replayed that commit yet (its replay was paused) - "not found" was the truth about the replica's copy,
  not about the hotel.

## Step 4 · Her own reads go to the primary
- `ReadYourWrites` (api_reads.py): `remember` sets `hotel-wrote-at=<ms since 1970>` (Max-Age = the window, HttpOnly, SameSite=lax)
  after a 201 from POST /reservations and a 204 from DELETE; `choose` answers PRIMARY while the cookie is younger than the window
  (HOTEL_READ_YOUR_WRITES_SECONDS, 5 s), REPLICA otherwise or for a cookie that is not a plain number of milliseconds.
  The booking page and the search's cache miss ask it; nothing inside a booking or a cancel does.
- Why 5 s: the worst lag measured in Step 2 was 169 ms after a 200 000-row burst, a few ms for one booking - about 30 times margin.
- Checks: `Ran 27 tests ... OK` (the Step 3 test now passes; new: someone who has not written reads the replica, the window ends
  after 5 s with a hand-moved clock), `Contracts: 3 kept, 0 broken.` - 30 green.
- Live, replica replay paused:
  ```
  curl -i -c docs/cookies.txt -X POST /reservations --data @docs/requests/maya-r8.json
    → 201 Created, set-cookie: hotel-wrote-at=1796488405791; HttpOnly; Max-Age=5; Path=/; SameSite=lax
      {"id":"R102","status":"Confirmed","notificationFailed":false}
  curl -i -b docs/cookies.txt /reservations/R102   → 200 OK, hotel-read-from: primary  {"id":"R102","room":"R8",...,"status":"Confirmed"}
  curl -i /reservations/R102 (no cookie)           → 404 Not Found, hotel-read-from: replica
  six seconds later, curl -i -b docs/cookies.txt   → 404 Not Found, hotel-read-from: replica (the cookie has expired)
  SELECT pg_wal_replay_resume();
  ```
- The note is a cookie, not a list in the app's memory, because there can be two instances (P09): the cookie arrives at whichever
  instance answers. It ends with the device: Maya on her laptop has no cookie and reads the replica like anybody else.

## Step 5 · When a machine stops
- Two lines in docs/replica-lag.md: (1) replica stopped, asynchronous: reads answered by the primary, a booking 201 in 5 ms - the app
  carried on. (2) remote_apply + replica stopped: Ali's booking waited in `SyncRep` on COMMIT, curl gave up after 10 s with no answer,
  the row was invisible (count 0) until the replica came back, then saved (count 1, R105). Settings reset → `async`.
- Ali's experiment is P11's lost reply again: the server did the work and the client never heard. Had his phone sent an
  Idempotency-Key, the retry would have answered R105 instead of a 409. `statement_timeout` would not have helped: it covers the
  statement, not the wait after COMMIT. A single commit cost ~2.0 ms without waiting and ~2.4 ms with it on one laptop - the wait
  is cheap here, the real cost is that a stopped replica stops every booking.

## Step 6 · ADR-006
- docs/adr-006-read-replica.md: Context (my lag numbers: ~2 ms quiet, 17-30 MB and 144-169 ms after 200 000 rows; the Step 3
  404), Decision (writes and reads inside writes on the primary; search on a miss and the booking page on the replica; the 5 s
  cookie for her own reads; fallback to the primary; async), Consequences (the 30-second stale search in Redis that ends in a
  late 409, the promise belongs to the device, the window is a guess, a frozen replica is not detected, a lost primary loses
  bookings), Rejected (all reads on the primary, remote_apply with Step 5's evidence, the LSN in the cookie, an in-memory list).
- Seen while checking that a cancel sets the cookie too: DELETE R105 → 204 with `set-cookie: hotel-wrote-at=...`, then R105 with
  the cookie → 200 `Cancelled` from the primary. The first cookie-less read after the replica's restart was also answered by the
  primary - the app printed "The replica did not answer (terminating connection due to administrator command)": a pooled
  connection the restart had killed. The next read came from the replica. Written into the ADR's Consequences.

## Check your project
- The replica streams: `pg_stat_replication` → `172.20.0.4 | streaming | async` (also after Step 5's reset).
- A guest sees her own booking: with replay paused, R102 with the booking's cookie → 200 from the primary (Step 4).
- Everybody else reads the replica: the same read with no cookie → 404 from the replica while paused (Steps 3 and 4).
- The window ends: six seconds later the cookie no longer sends the read to the primary (live), and the 4.9 s / 5.1 s test.
- A stopped replica does not stop the app: reads from the primary, booking 201 in 5 ms (Step 5, experiment 1).
- The primary does not wait for the replica: `sync_state = async`, `synchronous_commit = on` (the default) after Step 5.
- docs/replica-lag.md (measurements + the two experiments) and docs/adr-006-read-replica.md (four sections) exist.
- `python -m unittest` → `Ran 27 tests ... OK`; `lint-imports` → `Contracts: 3 kept, 0 broken.` The P09 race tool still answers
  one 201 and one 409 (`CORRECT`), `tools/measure.py` 0.7 ms average with 2 database queries per 1,000 searches, `--demo` and
  `--race` unchanged. diagrams.drawio has a ninth page, "Read replica"; README.md is now the overview of P03-P12.
