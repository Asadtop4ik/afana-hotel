# P03 design notes

## Why design before code
Low-level design decides which classes the app has (DateRange, Guest, Room, Reservation, ReservationStore, BookingService, EmailSender), what data each one keeps and which methods it offers, and who calls whom during a request — for example that BookingService asks ReservationStore whether a room is already booked before it saves anything. Because the "does this stay share a night?" rule then has exactly one home (DateRange.overlaps), the website and the reception desk both call the same method, and a rule change is made once instead of in two copies that can drift apart. Changing a box or an arrow in a diagram is cheap; changing the same decision after the code is written is expensive.

## Where the methods live
- **Cancel()** lives in **Reservation**, because cancelling only changes the reservation's own status (Confirmed → Cancelled); the reservation is kept, not deleted, so it no longer blocks the room but stays as history. BookingService.Cancel(id) just finds the reservation in the store and asks it to cancel itself.
- **HasOverlap(room, stay)** lives in **ReservationStore**, because only the store can see all the reservations; it asks each one `Blocks(room, stay)`, and each reservation in turn uses `DateRange.Overlaps(other)`, so the night-sharing rule is written in exactly one place.
