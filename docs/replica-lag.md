# How far behind the replica runs

Measured on my laptop (Linux, Docker), PostgreSQL 18 in Docker, one replica on the same machine
(`db` on host port 15432, `replica` on host port 5433). Measured in psql on the primary with
`SELECT replay_lag, pg_wal_lsn_diff(pg_current_wal_lsn(), replay_lsn) AS bytes_behind FROM pg_stat_replication;`
and a burst of `INSERT INTO lag_test SELECT g, repeat('x', 100) FROM generate_series(1, 200000) g;`.

| Moment | replay_lag | bytes_behind |
| --- | --- | --- |
| Nothing happening | 2 ms (13 ms, 12 ms on other quiet readings) | 0 |
| Straight after inserting 200 000 rows | 55 ms (old) | 27 865 064 |
| One second later | 130 ms | 0 |

The burst twice more (straight after → one second later):

| Burst | replay_lag straight after | bytes_behind straight after | replay_lag one second later | bytes_behind one second later |
| --- | --- | --- | --- | --- |
| 2 | 159 ms (old) | 17 202 456 | 94 ms | 0 |
| 3 | 54 ms (old) | 30 027 880 | 2 ms | 0 |

Three bursts, timed from the primary's COMMIT until a query on the replica found row 200 000
(a Python script polling the replica every millisecond): **161, 144 and 169 ms**.

Straight after the burst, replay_lag still showed an older measurement: it is the lag of the last
change the replica confirmed, not of the change it is still applying - at that moment the replica
had 17-30 MB of log left to replay, and replay_lag said nothing about it. bytes_behind is the honest
number at that moment. (Burst 3's "one second later" of 2 ms is the same effect the other way round:
by then the last thing confirmed was a small change.)

So a read sent to the replica within about 150-170 ms of a large write can miss it, and a read within
a millisecond or two of a single booking can too.

**Which number to trust right after a large write: bytes_behind** - it is the distance between the
primary's current log position and what the replica has replayed, measured now; replay_lag is a
timing of the past and still shows a small number while megabytes are waiting.
