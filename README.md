# afana-hotel

Hotel room booking app, built step by step over the course practices P03 → P12.
The repository root is the lesson's `hotel-booking/` folder. Language: Python 3.10+.
Since P06 the app is a modular monolith: four modules with borders checked by import-linter.

## Run

```
python3 main.py              # demo: search, book, refuse a clash, invalid dates, cancel
python3 main.py --race       # two guests book R7 at the same moment -> double booking (fixed in P09)
python3 -m unittest -v       # 8 tests (test_booking_service.py)

# border checks (dev tool, once):
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/lint-imports       # 3 contracts from pyproject.toml -> "Contracts: 3 kept, 0 broken."
```

## Layout

```
docs/
  requirements.md            requirements R1–R6 with checks and proof lines
  design-notes.md            answers from each lesson step (P03 race, P04 refactoring, P06 modules and proof)
  quality-scenarios.md       stakeholders and quality scenarios S1–S6, each with a measure
  contexts.md                bounded contexts Rooms, Reservations, Payments, Notifications:
                             words, rules and rule owners, what crosses each border
  adr-001-modular-monolith.md  ADR-001: one app with four modules and architecture checks
  diagrams.drawio            8 pages: Use cases, Classes, Sequence - book, Sequence - cancel,
                             Activity - book, Classes - after, Context map, Modules (open in app.diagrams.net)
hotel_booking/               each module: __init__.py (+ named files) = public contract, internal.py = internal code
  rooms/                     Room, RoomCatalog | InMemoryRoomCatalog
  reservations/              domain.py (DateRange, Guest, Reservation, ReservationStatus),
                             booking.py (ReservationStore, BookingResult, BookingService) | InMemoryReservationStore
  payments/                  PaymentStatus, PaymentService | SimulatedPaymentService (used from P17)
  notifications/             Confirmation, NotificationSender | EmailNotificationSender, SmsNotificationSender
main.py                      the wiring: the only app file that names internal classes; runs demo / race
pyproject.toml               import-linter: the 3 border contracts
requirements-dev.txt         import-linter (dev only; the app itself has no dependencies)
test_booking_service.py      the 8 behaviour tests from P04
```

## Practices

- P03 — from requirements to the first code: done (tag `p03-done`)
- P04 — refactoring with SOLID, same behaviour, dependencies behind interfaces: done (tag `p04-done`)
- P05 — split the hotel into bounded contexts (design only, code unchanged, same 8 tests): done (tag `p05-done`)
- P06 — four contexts become modules with checked borders (8 tests + 3 import-linter contracts, same demo, race still there): done (tag `p06-done`)
