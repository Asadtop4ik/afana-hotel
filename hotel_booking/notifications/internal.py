# hotel_booking/notifications/internal.py
from __future__ import annotations

import threading

from hotel_booking.notifications import Confirmation


class EmailNotificationSender:
    """Simulated: counts the emails it would send and needs no network.

    send_seconds makes it as slow as a real mail server. P10 Step 1 turns it up to one second,
    which is how a 4 ms booking becomes a one-second request.
    """

    def __init__(self, send_seconds: float = 0) -> None:
        self.sent = 0
        self._send_seconds = send_seconds
        self._lock = threading.Lock()

    def send_confirmation(self, confirmation: Confirmation) -> None:
        if self._send_seconds:
            threading.Event().wait(self._send_seconds)
        with self._lock:
            self.sent += 1


class SmsNotificationSender:
    """Simulated, like the email sender."""

    def __init__(self) -> None:
        self.sent = 0

    def send_confirmation(self, confirmation: Confirmation) -> None:
        self.sent += 1
