# afana-hotel

Hotel room booking app, built step by step over the course practices P03 → P12.
The repository root is the lesson's `hotel-booking/` folder. Language: Python 3.10+ (no dependencies yet).

## Run

```
python3 main.py              # demo: search, book, refuse a clash, invalid dates, cancel
python3 main.py --race       # two guests book R7 at the same moment -> double booking (fixed in P09)
python3 -m unittest -v       # 8 tests (test_booking_service.py)
```

## Layout

```
docs/
  requirements.md            requirements R1–R6 with checks and proof lines
  design-notes.md            answers from each lesson step (P03 race, P04 refactoring, SOLID, proof)
  quality-scenarios.md       stakeholders and quality scenarios S1–S6, each with a measure
  contexts.md                bounded contexts Rooms, Reservations, Payments, Notifications:
                             words, rules and rule owners, what crosses each border
  diagrams.drawio            7 pages: Use cases, Classes, Sequence - book, Sequence - cancel,
                             Activity - book, Classes - after, Context map (open in app.diagrams.net)
hotel_booking/
  domain.py                  DateRange, Guest, Room, ReservationStatus, Reservation
  stores.py                  ReservationStore protocol + InMemoryReservationStore
  notifications.py           NotificationSender protocol + Email/Sms senders (simulated)
  booking.py                 BookingResult, BookingService (depends only on the two protocols)
main.py                      composition root: picks the real store and sender, runs demo / race
test_booking_service.py      characterization tests + R6 (failed message) + SMS sender
```

## Practices

- P03 — from requirements to the first code: done (tag `p03-done`)
- P04 — refactoring with SOLID, same behaviour, dependencies behind interfaces: done (tag `p04-done`)
- P05 — split the hotel into bounded contexts (design only, code unchanged, same 8 tests): done (tag `p05-done`)
