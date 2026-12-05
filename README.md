# afana-hotel

Hotel room booking app, built step by step over the course practices P03 → P12.
The repository root is the lesson's `hotel-booking/` folder. Language: Python 3.10+ (runtime deps in requirements.txt, installed into .venv).
Since P06 the app is a modular monolith: four modules with borders checked by import-linter.
Since P07 it is a web app (FastAPI on http://localhost:5080) that keeps its rooms and reservations in PostgreSQL.

## Run

```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt   # once

docker compose up -d                       # PostgreSQL 18 in Docker, published on localhost:15432
export HOTEL_DB_PORT=15432                 # 5432 is taken on this laptop; without it the app uses 5432
.venv/bin/python main.py                   # the API on http://localhost:5080 (contract: GET /openapi.yaml)
.venv/bin/python main.py --demo            # the P06 console demo (lists in memory)
.venv/bin/python main.py --race            # two guests book R7 at the same moment -> double booking (fixed in P09)

.venv/bin/python -m unittest -v            # 12 tests: test_booking_service.py (8) + test_api.py (4)
.venv/bin/lint-imports                     # 3 border contracts -> "Contracts: 3 kept, 0 broken."
```

Try it: `curl -s "http://localhost:5080/rooms/availability?checkIn=2026-11-12&checkOut=2026-11-14"`,
`curl -s -X POST -H "Content-Type: application/json" --data @docs/requests/maya-r7.json http://localhost:5080/reservations`,
`curl -s -X DELETE http://localhost:5080/reservations/R101` (all seven checks: docs/api-check.md).

## Layout

```
docs/
  requirements.md            requirements R1–R6 with checks and proof lines
  design-notes.md            answers from each lesson step (P03 race, P04 refactoring, P06 modules and proof, P07 API and PostgreSQL)
  quality-scenarios.md       stakeholders and quality scenarios S1–S6, each with a measure
  contexts.md                bounded contexts Rooms, Reservations, Payments, Notifications:
                             words, rules and rule owners, what crosses each border
  adr-001-modular-monolith.md  ADR-001: one app with four modules and architecture checks
  l04-notes.md               the three answers from L04 (peak load, why a server and a database, request path)
  capacity.md                capacity estimate: 5 assumptions, 5 results, what P08 measures
  openapi.yaml               the API contract: 3 operations, 5 error titles (problem details)
  api-check.md               seven requests against PostgreSQL + the restart check, with the real answers
  requests/                  the JSON bodies curl sends (maya-r7, omar-r7, omar-r8)
  diagrams.drawio            8 pages: Use cases, Classes, Sequence - book, Sequence - cancel,
                             Activity - book, Classes - after, Context map, Modules (open in app.diagrams.net)
db/init.sql                  the rooms and reservations tables (+ R7, R8); runs on the first start of the container
docker-compose.yml           PostgreSQL 18 (db hotel, user hotel/hotel), volume hotel-data
hotel_booking/               each module: __init__.py (+ named files) = public contract, internal.py = internal code
  api.py                     the HTTP API (outside the modules): GET /rooms/availability, POST /reservations,
                             DELETE /reservations/{id}, GET /openapi.yaml
  rooms/                     Room, RoomCatalog | InMemoryRoomCatalog, PostgresRoomCatalog
  reservations/              domain.py (DateRange, Guest, Reservation, ReservationStatus),
                             booking.py (ReservationStore, BookingResult, BookingService) | InMemoryReservationStore, PostgresReservationStore
  payments/                  PaymentStatus, PaymentService | SimulatedPaymentService (used from P17)
  notifications/             Confirmation, NotificationSender | EmailNotificationSender, SmsNotificationSender
main.py                      the wiring: the only app file that names internal classes; API (PostgreSQL) / demo / race
pyproject.toml               import-linter: the 3 border contracts
requirements.txt             fastapi, uvicorn, sqlalchemy, psycopg[binary], httpx, import-linter (pinned)
test_booking_service.py      the 8 behaviour tests from P04
test_api.py                  the 4 API tests (FastAPI TestClient, list store)
```

## Practices

- P03 — from requirements to the first code: done (tag `p03-done`)
- P04 — refactoring with SOLID, same behaviour, dependencies behind interfaces: done (tag `p04-done`)
- P05 — split the hotel into bounded contexts (design only, code unchanged, same 8 tests): done (tag `p05-done`)
- P06 — four contexts become modules with checked borders (8 tests + 3 import-linter contracts, same demo, race still there): done (tag `p06-done`)
- P07 — capacity estimate, OpenAPI contract, HTTP API with FastAPI and PostgreSQL stores (12 tests + 3 contracts, seven requests checked, booking survives a restart): done (tag `p07-done`)
