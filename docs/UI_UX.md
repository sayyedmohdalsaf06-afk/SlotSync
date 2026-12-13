# Booking a workshop

**Design goal** · At every step, a student should know whether the seat is free, temporarily held or confirmed. The sketches below illustrate the booking flow and use UTC for consistency with the [API examples](API_DESIGN.md). The interface formats dates and times for the user's browser locale.

## 1. Browse and sign in

```text
SlotSync                         [Sign in]
──────────────────────────────────────────
Upcoming workshops
Git for Beginners
19 Dec · 11:00 UTC · Lab 2
                              [View seats]
```

Anyone can browse. A signed-out visitor who chooses B12 sees the account form. Preserve the workshop and selection through sign-in, then refresh availability. The student still has to press **Hold B12**.

```text
Sign in to reserve B12
Git for Beginners · No hold yet

[Continue with Google]
             or
Email       [                          ]
Password    [                          ]
[Sign in]             [Create account]
[Forgot password?]
```

Registration adds a name field and a password length hint. Continue with Google opens Google's account picker. Cancel returns to sign-in with the workshop still selected. If the email belongs to another sign-in method, offer that method without merging accounts.

```text
Check your email
Enter the six digits sent to a•••@example.org.
Code         [      ]    04:59 left
[Verify email]          Resend in 60s
[Change email]
```

Allow paste and use a numeric keyboard with one-time-code autofill. After a resend, clear the old code and reset the countdown. Let users return to registration if they refresh and lose the pending form.

**Forgot password** asks for an email, then shows “If this account uses a password, check your email.” Ask for the reset code and new password together. After success, return to sign-in. Recovery for Google accounts stays with Google.

Show errors next to the relevant field and keep the email filled in. Signed-in navigation offers **Workshops**, **My bookings** and **Sign out**. Clear personal data from the screen on sign-out.

## 2. Choose a seat

```text
‹ Workshops                    My bookings
Git for Beginners
19 Dec · 11:00 UTC · Lab 2

Choose a seat                    [Refresh]
( ) B11   Booked
(●) B12   Available

One seat per student.
[Hold B12]
```

Only available seats can be selected. Selection alone has no effect on the database. While the request runs, show “Holding B12…” and disable repeat clicks. Open review only when the server returns a hold.

| What happened | What the student sees |
| --- | --- |
| Kabir selected B12 just before Asha got it | “B12 is no longer available.” Refresh the list and clear the selection. |
| All unbooked seats are held | “All remaining seats are on hold. Check again shortly.” Keep Refresh available. |
| Every seat is booked | “Workshop full.” Offer Browse workshops. |
| The student already holds a seat | “You’re holding B12.” Offer Resume review. |
| The student already booked | Show View booking instead of a second hold button. |

## 3. Review the hold

```text
Git for Beginners                   B12
19 Dec · 11:00 UTC · Lab 2

On hold · 02:00 left
Confirm before 10:05 UTC.
A confirmed booking can be cancelled.

[Confirm booking]        [Release seat]
```

Start with the time returned by the server. A hold can be shorter than five minutes near the workshop start. On refresh or return from a background tab, reload active holds and bookings. Never restart the timer from five minutes. Leaving the page keeps the hold until its deadline.

At zero, disable confirmation and check the saved result. If confirmation is still pending, show “Checking your booking…” until it resolves. If the hold expired, say “Your hold expired. Choose an available seat.” Release returns to a refreshed seat list.

## 4. Show the receipt

```text
Booking confirmed
Git for Beginners · Seat B12
19 Dec · 11:00 UTC · Lab 2
Reference
0c098c99-a8ad-4818-8839-12cc0ab50e24
[Copy reference]          [My bookings]
```

**My bookings** lists these receipts by confirmation time, newest first, and lets users cancel a confirmed booking. When empty, show “You haven’t booked a workshop yet” and a Browse workshops link. If a confirmation response is lost, retry with the same hold ID. Never ask the student to reserve again while the result is unknown.

## Small screens and accessibility

- Keep the reading order shown above. On phones, stack actions and wrap long references. On wider screens, place review beside the seat list.
- Use labeled radio buttons for seats and real buttons for actions. Keep keyboard focus visible and move it to the new heading after a screen change.
- Pair colors with status words. Announce the last minute and expiry to screen readers, keeping per-second changes silent.
- Distinguish loading, an empty result and a failed request. A failed read shows Retry and keeps the current workshop in view.
