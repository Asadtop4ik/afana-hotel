# The confirmation email, taken out of the request

P10 measurements. Every run: PostgreSQL 18 on localhost:15432 and Redis 8 on localhost:16379 (Docker),
the app on http://localhost:5080 with `HOTEL_DB_PORT=15432 HOTEL_REDIS_PORT=16379`, December reservations
deleted before each run so all 30 burst bookings are legal (R7 and R8, one night each, 1-15 December).
Commands: terminal 1 `HOTEL_EMAIL_SECONDS=1 .venv/bin/python main.py`, terminal 2 `.venv/bin/python tools/burst.py`.

## What the email was costing the guest

The sender is still called inside `BookingService.reserve`, so inside the request.
`HOTEL_EMAIL_SECONDS=1` makes it wait one second, like a slow mail server.

One booking, in-process (`BookingService` on the list store, timed around `reserve`):

```
send_seconds=0: BookingService.reserve(Maya, R7, 1-2 December) -> Accepted in 0.11 ms
send_seconds=1: BookingService.reserve(Maya, R7, 1-2 December) -> Accepted in 1000.58 ms
```

One booking over HTTP (`curl -w "%{time_total}"`, Maya R7 20-21 Dec): `201 in 0.039 s` with
`HOTEL_EMAIL_SECONDS=0`, `201 in 1.040 s` with `HOTEL_EMAIL_SECONDS=1`.

The burst, with `HOTEL_EMAIL_SECONDS=1` (GET /stats still has only the four P08 cache counters):

```
Sending 30 bookings, one after another...

Accepted: 30
Rejected: 0
Slowest booking: 1.03 s
Total: 30.4 s

GET /stats
{"searches":0,"databaseQueries":93,"cacheHits":0,"cacheMisses":0}
```

For comparison, the same burst with `HOTEL_EMAIL_SECONDS=0`: `Slowest booking: 26 ms`, `Total: 0.3 s`.

Thirty seconds to do about 0.3 seconds of work. Every guest waited a full second for a room that was
already theirs: of the 1.03 s, the booking (three database questions: the pre-check, `nextval`, the INSERT)
is a few milliseconds and the rest is the mail server.

## With a queue in front of the sender

`QueuedNotificationSender` wraps the same one-second `EmailNotificationSender`; a worker thread
(`notifications-0`) sends the emails. `BookingService` did not change: it still calls
`send_confirmation`, which now only puts the confirmation on the queue.

One booking, in-process, same one-second sender:

```
queued sender, send_seconds=1: BookingService.reserve(Maya, R7, 1-2 December) -> Accepted in 0.12 ms
  accepted=1 completed=0 queued=1 email.sent=0
  1.2 s later: accepted=1 completed=1 queued=0 email.sent=1
```

Over HTTP (`HOTEL_EMAIL_SECONDS=1`, three bookings with curl, Maya R7 21-22, 22-23, 23-24 Dec):

```
{"id":"R166","status":"Confirmed","notificationFailed":false}  -> 201 in 0.040515s
{"id":"R167","status":"Confirmed","notificationFailed":false}  -> 201 in 0.012528s
{"id":"R168","status":"Confirmed","notificationFailed":false}  -> 201 in 0.011976s
```

1.040 s before, 12-40 ms now (the first request also opens the database connection). The email has not
been sent when the guest gets the 201: it is on the queue, and the worker sends it a second later.
The request time is HTTP and PostgreSQL, nothing to do with the email any more.
