# Hotel contexts

## Words

The hotel's ubiquitous language: one meaning per word, and the name it has in our Python code
(package `hotel_booking/`).

| Word | Meaning here | Name in our code |
|---|---|---|
| Stay | Check-in to check-out, half-open: 12–14 Nov = the nights of the 12th and 13th | DateRange (check_in, check_out) |
| Reservation | Guest + room + stay + status, with an id such as R101 | Reservation (id, guest, room, stay, status) |
| Confirmed | The room is promised to this guest for these nights | ReservationStatus.CONFIRMED |
| Guest | The person who books and stays, known by name and email (Maya, maya@example.com) | Guest (name, email) |
| Room | One room the hotel sells, known by its number (R7, R8) | Room (number, type) |
| Room type | The kind of room, which sets what it offers and costs: R7 is Standard, R8 is Deluxe | Room.type |
| Nightly price | What one night in a room costs; Deluxe costs more than Standard | not in code yet |
| Out of service | A room taken off sale, e.g. R8 closed next week for repairs; it is not offered to guests | not in code yet |
| Cancelled | The promise is withdrawn; the reservation is kept, but its nights are free again | ReservationStatus.CANCELLED |
| Book | Ask for a room for a stay; the answer is Accepted R101, Unavailable or InvalidDates | BookingService.reserve(guest, room, stay) |
| Cancel | Withdraw a reservation by its id: Maya cancels R101 and R7 is free again for 12–14 Nov | BookingService.cancel(reservation_id) |
| Free rooms | The rooms with no Confirmed reservation sharing a night of the stay: 12–14 Nov → R7, R8 | BookingService.find_free_rooms(stay) |
| Deposit | 30% of the stay's price, taken when the guest books | not in code yet |
| Paid | The deposit was taken successfully | not in code yet |
| Declined | The payment provider refused the deposit | not in code yet |
| Confirmation message | The email or SMS telling the guest the booking is confirmed: "R101 is confirmed: room R7, 12–14 November" | NotificationSender.send_confirmation(reservation) |
| Sent | The message reached the email or SMS provider | not in code yet |
| Failed | The message could not be sent (provider down); it never changes the reservation (R6) | not in code yet (today only BookingResult.notification_failed reports it) |
