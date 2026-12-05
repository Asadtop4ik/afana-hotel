# The interleaving that double-books R7

## What I ran

`tools/race_http.py` sends two `POST /reservations` for room R7, 2026-11-12 to
2026-11-14, at the same moment: one for Maya, one for Omar (Omar 500 ms after
Maya). The app ran with `HOTEL_SLOW_STEP=1` (one second between the check and the
save), against PostgreSQL on port 15432, after the R7 rows were deleted and the
id sequence was set back to 101.

```
Two bookings for R7, 2026-11-12 to 2026-11-14, sent at the same moment.

Maya -> 201 Created   {"id":"R101","status":"Confirmed","notificationFailed":false}
Omar -> 201 Created   {"id":"R102","status":"Confirmed","notificationFailed":false}

Confirmed reservations for R7 on 12-14 Nov: 2
DOUBLE BOOKED: the room has two confirmed reservations for the same nights.
```

## The interleaving, statement by statement

Taken from my own run: PostgreSQL logged every statement for the race
(`ALTER SYSTEM SET log_statement = 'all'`, reset afterwards). Maya's request was
backend 126, Omar's backend 127. Times are 2026-12-05 13:01, seconds.

| # | Time | Maya's request | Omar's request | What the database holds |
|---|---|---|---|---|
| 1 | 23.125 | `BEGIN` | | no confirmed reservation for R7 |
| 2 | 23.126 | `SELECT EXISTS (... room = 'R7' AND status = 'Confirmed' AND overlap)` -> false | | unchanged |
| 3 | 23.627 | | `BEGIN` | unchanged |
| 4 | 23.628 | | `SELECT EXISTS (...)` -> false | unchanged: Maya has inserted nothing yet |
| 5 | 24.128 - 24.130 | `SELECT nextval('reservation_ids')` -> 101, `INSERT R101` | | R101 exists, uncommitted and invisible to Omar |
| 6 | 24.130 | `COMMIT` | | R101 is now visible to everyone |
| 7 | 24.629 - 24.631 | | `SELECT nextval(...)` -> 102, `INSERT R102` | both rows exist; nothing in the table forbids the second |
| 8 | 24.632 | | `COMMIT` | R101 and R102 are both Confirmed for the same nights |

Both requests read "no clash", and both were telling the truth when they read
it. The gap between row 2 and row 5 (and between row 4 and row 7) is the whole
bug: the check and the save are two separate statements, and another
transaction fits between them.

In my run Maya even committed (row 6) before Omar inserted (row 7). That did not
help Omar: his decision was made at row 4, on what was true at row 4, and nothing
re-checks it. The order of the two commits does not matter; only the order of the
checks and the inserts does.

## Which anomaly this is

Write skew. Each transaction reads a set of rows (the confirmed reservations
that overlap the stay), finds it empty, and then **inserts a different row**.
There is no lost update, because neither transaction overwrites the other's
row.

Repeatable Read does not stop it: Repeatable Read guarantees that a row you read
does not change under you, and no row that either transaction read changed.
Serializable does stop it, by detecting the dangerous read-write pattern and
aborting one transaction with a serialization failure.

## The invariant this breaks

> A room never has two Confirmed reservations covering the same night.

## Why locking the reservation rows cannot fix it

`SELECT ... FOR UPDATE` on the overlapping reservations locks the rows the query
returns, and at row 2 and row 4 the query returns **none**. You cannot lock a row
that does not exist yet, so both requests would go straight on to insert. That is
why write skew is its own anomaly, and why Step 5 locks a guard row instead.

## The four repairs, and what each one cost

| Repair | Did it stop the double booking? | What it cost, measured |
|---|---|---|
| In-process lock | With one instance, yes. With two, no. | Nothing, and it is worth nothing once there are two processes. One `threading.Lock` in the list store, held for one overlap check and one append: `python main.py --race` went from "Double booking!" to "Only one guest has R7." Two instances (5080 and 5081) on one PostgreSQL: both 201, R101 and R102 both Confirmed (Step 4 below). |

A rule that several processes must obey has to live in the thing they all share:
the database. A lock lives in one process's memory, and a second process has its
own.

## Step 4: two instances, one database

Instance 1 on http://localhost:5080 and instance 2 on http://localhost:5081
(`HOTEL_PORT=5081`), both with `HOTEL_SLOW_STEP=1`, both on PostgreSQL port 15432
and Redis port 16379. Both answered `GET /stats` with
`{"searches":0,"databaseQueries":0,"cacheHits":0,"cacheMisses":0}`. Then
`python tools/race_http.py http://localhost:5081`:

```
Two bookings for R7, 2026-11-12 to 2026-11-14, sent at the same moment.
Maya -> http://localhost:5080   Omar -> http://localhost:5081

Maya -> 201 Created   {"id":"R101","status":"Confirmed","notificationFailed":false}
Omar -> 201 Created   {"id":"R102","status":"Confirmed","notificationFailed":false}

Confirmed reservations for R7 on 12-14 Nov: 2
DOUBLE BOOKED: the room has two confirmed reservations for the same nights.
```

psql afterwards: R101 and R102, both R7, 2026-11-12 to 2026-11-14, Confirmed
(2 rows). Not one line of code changed between Step 3 and Step 4. On this path
the lock was never involved anyway: the API uses the PostgreSQL store, where
nothing enforces the rule.
