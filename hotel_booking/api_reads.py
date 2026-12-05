"""P12: where a read goes. Writes, and every read inside a write, go to the primary in the request's
transaction (the unit of work). The reads that may be a moment old - the booking page and the search on a
cache miss - can be answered by the replica, which copies the primary a moment later.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Callable

from fastapi.responses import Response

from hotel_booking.reservations import BookingService


class ReadFrom(Enum):
    """The two databases a read can go to. The primary takes every write and always has the latest
    answer; the replica copies the primary a moment later and takes the reads that may be a moment old."""

    REPLICA = "replica"
    PRIMARY = "primary"


@dataclass(frozen=True)
class ReadAnswer:
    """What a read answered, and which database actually answered it: the wiring may send a read to
    the primary when the replica cannot be reached."""

    result: Response
    read_from: ReadFrom


# Runs one read on the database it was asked for. main.py decides what the two databases are.
ReadWork = Callable[[ReadFrom, Callable[[BookingService], Response]], ReadAnswer]
