# afana-hotel

Hotel room booking app, built step by step over the course practices P03 → P12.
The repository root is the lesson's `hotel-booking/` folder. Language: Python 3.10+ (no dependencies yet).

## Run

```
python3 hotel_booking.py          # demo: search, book, refuse a clash, invalid dates, cancel
python3 hotel_booking.py --race   # two guests book R7 at the same moment -> double booking (fixed in P09)
```

## Layout

```
docs/
  requirements.md   requirements R1–R5 with checks, examples and proof lines
  design-notes.md   short answers from each lesson step (incl. the race)
  diagrams.drawio   5 UML pages: Use cases, Classes, Sequence - book,
                    Sequence - cancel, Activity - book (open in app.diagrams.net)
hotel_booking.py    version 1: one file, reservations kept in memory
```

## Practices

- P03 — from requirements to the first code: done (tag `p03-done`)
