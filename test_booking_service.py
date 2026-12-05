"""Step 2: tests that describe what the P03 app does today.

They must pass before the refactoring and still pass after it.
"""
import unittest
from datetime import date

from hotel_booking import BookingService, DateRange, EmailSender, Guest, ReservationStore, Room

R7 = Room("R7", "Standard")
R8 = Room("R8", "Deluxe")
MAYA = Guest("Maya", "maya@example.com")
OMAR = Guest("Omar", "omar@example.com")
NORA = Guest("Nora", "nora@example.com")


def nov(check_in: int, check_out: int) -> DateRange:
    return DateRange(date(2026, 11, check_in), date(2026, 11, check_out))


def new_service():
    """The only place that builds the service: a refactoring changes this function, not every test."""
    store = ReservationStore()
    email = EmailSender()
    return BookingService([R7, R8], store, email), store, email


class BookingServiceTests(unittest.TestCase):
    def test_maya_gets_r7_when_it_is_free(self):
        service, _, _ = new_service()
        self.assertEqual("Accepted R101", str(service.reserve(MAYA, R7, nov(12, 14))))


if __name__ == "__main__":
    unittest.main()
