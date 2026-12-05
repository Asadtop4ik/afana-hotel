# P03 design notes

## Why design before code
Low-level design decides which classes the app has (DateRange, Guest, Room, Reservation, ReservationStore, BookingService, EmailSender), what data each one keeps and which methods it offers, and who calls whom during a request — for example that BookingService asks ReservationStore whether a room is already booked before it saves anything. Because the "does this stay share a night?" rule then has exactly one home (DateRange.overlaps), the website and the reception desk both call the same method, and a rule change is made once instead of in two copies that can drift apart. Changing a box or an arrow in a diagram is cheap; changing the same decision after the code is written is expensive.
