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

## Why an unbounded queue is not the answer

Terminal 1: `HOTEL_EMAIL_SECONDS=1 HOTEL_QUEUE_CAPACITY=10000 .venv/bin/python main.py` (a queue so big
that nothing is ever refused). Terminal 2: `.venv/bin/python tools/burst.py`.

```
Sending 30 bookings, one after another...

Accepted: 30
Rejected: 0
Slowest booking: 53 ms
Total: 0.3 s

GET /stats
{"searches":0,"databaseQueries":90,"cacheHits":0,"cacheMisses":0,"notificationsAccepted":30,"notificationsRejected":0,"notificationsCompleted":0,"notificationsQueued":29}
```

Ten seconds later: `"notificationsAccepted":30,"notificationsRejected":0,"notificationsCompleted":10,"notificationsQueued":19`.

My three numbers: **accepted 30, rejected 0, queued 29** (the 30th was in the worker's hands, neither
queued nor completed). Every guest was answered at once, and 29 emails sat in memory waiting for a worker
that sends one a second. Nothing refused them.

How far that goes: the same queue driven in-process (scratch script, `capacity=10_000_000`, one-second
sender, `tracemalloc` around the offers):

```
burst      30: offered in 0.00 s, accepted=30 rejected=0 queued=30, held in memory 0.0 MiB, time to send them all with 1 worker: 0.0 h
burst  30,000: offered in 0.33 s, accepted=30000 rejected=0 queued=29999, held in memory 8.4 MiB, time to send them all with 1 worker: 8.3 h
burst 300,000: offered in 3.24 s, accepted=300000 rejected=0 queued=299996, held in memory 84.5 MiB, time to send them all with 1 worker: 83.3 h
peak RSS of this process: 254 MiB
```

A burst of thirty thousand would have been accepted just as happily: about 8 MiB of memory, and the last
guest's confirmation sent more than 8 hours later. Nothing would have refused it, and the growth only
stops when the process runs out of memory and takes the bookings down with the emails.
