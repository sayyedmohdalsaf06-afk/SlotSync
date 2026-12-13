# SlotSync · Product requirements

**Product scope and booking requirements**

## Who needs this?

When a workshop fills up in seconds, students need to know whether they have a guaranteed place or just a few minutes to confirm. The organizer needs every confirmation to correspond to a real seat in the room.

For the first release, we’ll use free college workshops with numbered seats. A **hold** gives a student time to decide. A **booking** means the seat is theirs.

## A booking from start to finish

Imagine a Saturday workshop called *Git for Beginners*. Asha and Kabir both want the last seat, B12.

| Time | What happens |
| --- | --- |
| 10:00 | Asha signs in, opens the workshop and selects B12. SlotSync accepts her request and shows “B12 is on hold. Confirm before 10:05.” |
| 10:01 | Kabir tries to claim B12 from an older copy of the page. He sees “Someone else is holding B12. Check again shortly.” He can refresh the seat list. |
| 10:03 | Asha confirms. She gets a booking reference and can find B12 under **My bookings**. When Kabir refreshes, he sees that the workshop is full. |

**What if Asha closes the tab instead?** Her hold lasts until 10:05. From that moment, Kabir can claim B12. If Asha returns and tries to confirm her old hold, she sees “Your hold expired. Choose an available seat.” Kabir keeps his hold.

## What students can do

| Screen | What it needs to show or do |
| --- | --- |
| Account | Verify an email at registration or continue with Google. Sign in, reset a forgotten password or sign out. Students must sign in to hold a seat. Each student can see only their own bookings. |
| Workshops | Browse upcoming workshops by title, date, time and venue. Open one to see its details. |
| Seats | Show each seat’s label and status in text. Let students refresh availability and select a free seat. Explain when all remaining seats are temporarily held. |
| Review | Show the workshop, seat, time left and the options to confirm or release. Restore the same deadline after a refresh. |
| My bookings | Show the signed-in student’s confirmed seats, workshop details and booking references. |

## Account access

A new student enters a name, email and password and confirms a six-digit code within five minutes. Returning students use their password directly. Google users sign in through Google without a SlotSync password or extra email code. Signing in never reserves a seat automatically.

Forgot password sends a separate email code to eligible password accounts. After a reset, sign in again on every device. SMS and linking two methods to one account are not currently supported. See the [account acceptance tests](TESTING.md#account-access).

## Booking rules

- **One claim per seat.** Within a workshop, a seat can have one active hold or one confirmed booking. Seat B12 at another workshop is independent.
- **One place per student per workshop.** A student with a hold can release it to switch seats. A confirmed booking can be cancelled, after which its seat becomes available.
- **Five minutes by default.** The hold starts when the server accepts it. The server checks the deadline when processing confirmation. At the deadline the hold has expired, even if the browser still shows time left. The duration is configurable.
- **Only the holder can act.** Confirm and release both refer to a specific hold. An expired or released hold gives no rights over a later hold on the same seat.
- **A retry is safe.** If the server saved a booking but the response never arrived, repeating the confirmation returns the original reference, even after the original deadline.

## Seven checks before release

| # | Try this | Expected result |
| --- | --- | --- |
| 1 | Sign in, hold B12, refresh and confirm before the deadline. | The timer keeps its original deadline. My bookings shows one entry for B12. |
| 2 | Have 50 different accounts request the last seat at the same time. | One gets the hold. The other 49 get a clear unavailable response. Only the winner can book it. |
| 3 | Close the tab. At the exact deadline, try to confirm while another student claims the seat. | The old confirmation fails. The new student gets the hold without waiting for a cleanup job. |
| 4 | Release B12 early. Let another student claim it, then retry the old release. | B12 is available immediately after the first release. The retry leaves the new hold intact. |
| 5 | Try to confirm or release someone else’s hold and view their booking. | Access is denied. No booking details leak and the seat stays unchanged. |
| 6 | Double-click confirm. Drop the response, restart the app and retry after the deadline. | The same booking reference comes back. The database contains one booking. |
| 7 | From two tabs, request two seats in one workshop with the same account. Then book a different workshop. | That account gets only one seat in the first workshop. It can still book the second workshop. |

## Scope

SlotSync supports **one seat per student per workshop** because a workshop place usually belongs to the person attending. Group bookings would require a separate decision about what happens when only some requested seats are free.

Sample workshops can be loaded during development. Confirmed bookings can be cancelled. Checkout is simulated; real payment processing, organizer tools, transfers and waiting lists are not implemented.

[See the development plan](DEVELOPMENT_PLAN.md)
