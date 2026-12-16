# Stage MR — market readiness

Stage MR (2026-12-16) is a pass over the application from two seats at once: the people who
would choose and use a hotel system day to day — a front-office manager, a revenue manager, an
owner — and the engineer who has to keep it correct. It fills the gaps that would stop a hotel
from running a normal day in it. It also reopens three closed decisions, because the reasons
they were closed have changed.

It adds **no paid dependency**. Email works without a provider (the console backend), and any
SMTP server can be used. The copilot keeps the local Ollama default and gains OpenRouter, whose
default model is one offered at no cost.

> This is still a portfolio project. Nothing here is a claim that the system is ready for
> production; the [gaps that remain](#what-this-does-not-do) are listed at the end.

## What a hotel could not do before, and can now

| Gap | Before | Now |
| --- | --- | --- |
| Take a reservation | A booking could be created only through the API | **New booking**: dates and party → a priced choice of free rooms → find or add the guest → source, status, requests → one request. The server prices every night. |
| Run the day | Nothing showed who arrives or leaves today | **Front desk**: today's arrivals, departures and in-house guests, in the hotel's own time zone, with confirm, check in and check out |
| Go from "is it free?" to a booking | Availability answered and stopped there | Each free room type shows **what the stay costs** and a **Book** button that opens New booking with the stay already searched |
| Price a Saturday differently from a Tuesday | One base price per room type, every night of the year | A **rate calendar**: set or clear a rate for any range of nights, or only some weekdays |
| Know when to change a price | Nothing | **Rate suggestions**: five plain occupancy rules on what is already booked, each with its reason, each applied with one click |
| Find a guest or a booking | Paging through lists | **Search** on guests (name, email, phone) and bookings (guest name or email, reference, channel reference) |
| Recover a forgotten password | Ask an administrator, who had no tool for it | **Forgot your password?** → an emailed, single-use, 30-minute link |
| Use the copilot without a local GPU or a paid key | Ollama on the same machine, or Anthropic's paid API | **OpenRouter** as a third provider, defaulting to a model offered at no cost |

## Reopened decisions

### R1.2 — password reset and email (closed 2026-12-01, reopened)

**Before:** not built for the portfolio target ([closure audit §3.4](project-closure-audit.md)).
`is_active` was set directly, and an operator had no way to give someone a new password.

**Now:** self-service reset is built. Deactivation is unchanged: `is_active` is still set
directly, and still enforced at login, refresh and session lookup.

- Asking for a link (`POST /auth/password-reset`, 202) answers the same way for every
  address. Whether the address has an account, whether that account is disabled, and whether
  an email went out are all invisible. The email is sent after the response, so timing does
  not give it away either.
- The link carries a random secret, and only its SHA-256 is stored
  (`password_reset_tokens.token_hash`, CHECK-constrained to 64 hex characters). A link works
  once and expires after `PASSWORD_RESET_TTL_MINUTES` (30). Asking again retires every earlier
  link for that account.
- One email per account per `PASSWORD_RESET_COOLDOWN_SECONDS` (180). While the account's newest
  link still works and is younger than that, asking again sends nothing, because that link is
  still good. The rate limit counts per client address, so without this anyone with a few
  addresses to send from could fill one person's inbox. An expired or used link holds nothing
  back, and the answer is the same either way.
- The secret travels in the link's fragment (`/reset-password#token=...`), which a browser
  never sends in any request: it reaches no web-server access log, proxy or `Referer` header.
  The page reads it once on arrival and then clears it from the address bar and the history.
- Using a link (`POST /auth/password-reset/confirm`, 204) is a password change in every way
  that matters:
  - `password_changed_at` moves, so every earlier access token stops working;
  - every cookie session of the account is revoked in the same transaction;
  - the change is audited as `auth.password_changed`.

  An unknown, used or expired link, or one for a disabled account, all get one validation error
  with one message.
- Both routes share one rate limit per client address (5 requests per 15 minutes) and need
  no session.
- **Email** is `EMAIL_BACKEND=console` by default. Each message is written to the API's log,
  link included, outside production. In production the log records only that a message was
  sent. `EMAIL_BACKEND=smtp` sends through any SMTP server, so no email provider account is
  required. A delivery failure is logged and never reaches the person asking.
- **SMTP checks who it is talking to.** STARTTLS gets a verifying context, so the server's
  certificate must chain to a trusted authority and name the host. Python's `smtplib` checks
  neither by default, so anyone on the path could have read the login and every reset link. A
  username with `SMTP_STARTTLS=false` is refused at start-up: the login would cross the network
  unencrypted.

### R2.3 — the copilot's provider (closed "local Ollama only", reopened in part)

**Before:** the copilot ran on a local Ollama model or on Anthropic's paid API. The live
evaluation was closed as "local Ollama only".

**Now:** `LLM_PROVIDER=openrouter` is a third adapter (`app/llm/providers/openrouter_provider.py`).

- It is built like the Ollama adapter:
  - plain `urllib.request`, with no SDK;
  - an opener with **no proxy handler** and a handler that **refuses redirects**, so the key
    in the `Authorization` header can only go to `openrouter.ai`;
  - deterministic settings (`temperature 0`, a fixed seed, `stream false`, reasoning off);
  - failures are translated into the same error types every provider raises.
- The default model, `nvidia/nemotron-3.5-super-vl:free`, is offered at no cost and can call
  tools, which the copilot needs. `LLM_MODEL` overrides it.
- It is lazily imported by the factory, so it is not in the application's import closure
  unless selected.

**What did not change:** the live evaluation has still not been run, on any hosted model. It
needs the owner's OpenRouter key, and no key passed through this work. Stage 7.15 stays
untriggered. Two cautions apply before real guest data goes to a free model:

- free models on OpenRouter can be changed or withdrawn without notice;
- their providers may keep, and may train on, what is sent to them.

The copilot sends tool results — booking and guest facts — so a property should read the
chosen model's data policy first.

### R5 — product reach (decided 2026-11-25: Academic / Professional Portfolio, reframed)

The decision stands: this is a portfolio project. What changes is what the portfolio shows. It
now covers the workflows a hotel would check first — taking a booking, running the desk,
setting prices, recovering an account — rather than analytics around data that could only be
entered through the API. The README still claims nothing about production readiness.

## Design notes

### The rate calendar

`room_type_daily_rates` (migration `0024_market_readiness`) holds one row per room type per
night that is priced differently from the base price:

- `UNIQUE (room_type_id, stay_date)`;
- `rate NUMERIC(14, 2)` with `CHECK (rate >= 0)`;
- a composite foreign key `(room_type_id, hotel_id)` to `room_types`, so a rate can never
  belong to another hotel's room type;
- `ON DELETE CASCADE`, so a room type's calendar goes with it.

The calendar is wired into pricing like this:

- **Quoting:** the availability answer's `stay_total` and `average_nightly_rate` are computed
  from the calendar.
- **Booking:** a booking prices each night from the calendar when it is created, when its
  stay is modified and when it is extended. Nights with no row get the base price.
- **Sold rates:** a booking already made keeps the rates it was sold at. Changing the calendar
  never reprices a stay.

The API:

- `GET /hotels/{h}/rates?date_from&date_to` returns at most 92 nights.
- `POST /hotels/{h}/rates/updates` sets, or with `rate: null` clears, a range of at most 366
  nights, optionally only on some weekdays (Monday 0 … Sunday 6). It answers 200 with the
  changed window. Only a **manager or owner** may change rates; staff may read them.

### Rate suggestions

`GET /hotels/{h}/rates/suggestions` applies `RatePolicy` (`app/services/rate.py`) to each future
night's on-the-books occupancy. The policy is pure: no session and no clock. The first rule
that applies wins:

| Rule | When | Change to the base price |
| --- | --- | --- |
| Nearly sold out | occupancy ≥ 90% | +20% |
| Strong demand | occupancy ≥ 75% | +10% |
| Last minute | arrival within 3 days, occupancy < 50% | −15% |
| Slow pickup | arrival within 14 days, occupancy < 30% | −10% |
| Weekend | a Friday or Saturday night, occupancy ≥ 50% | +5% |

Three limits keep the suggestions sensible:

- a suggestion stays within 70%–150% of the base price, in whole currency units;
- a raise is never suggested below the current rate, and a cut never above it;
- a night already priced past the rule's target gets no suggestion.

These are rules, not a model, by choice. Each one can be explained in the sentence the
suggestion carries, and none can act on its own: "Apply" sets the one night it names.

### Front desk and New booking

The front desk is three server queries on the existing booking list, dated by the property's
own today:

- check-in today and pending, confirmed or already checked in;
- check-out today and checked in or already checked out;
- every stay checked in now, whatever its dates.

It offers only the next ordinary step for each booking, and the server judges each move under
the booking's row lock. An early departure reprices the stay, so it stays on the booking page.

**Arrivals wait for their day.** A confirmed booking is checked in, or recorded as a no-show,
on its arrival day or after it, in the property's own calendar. The server refuses both
earlier with a 409, as it already refused a plain check-out before the planned day (Issue H2).
Checked in early, a stay would show as in house while its room may still be another guest's
that night; marked a no-show early, a guest who may yet arrive would lose the room. The booking
page shows both buttons disabled until then and says when they open. A guest who arrives early
is given earlier dates first. Creating a booking with a status is unchanged, so a past stay can
still be recorded as it happened.

New booking sends a request that **carries no price**. The quotes on screen come from the
availability answer; the booking is charged what the server prices when it is saved.

- A confirmed booking on a room taken since the search is refused with a 409 by the database's
  exclusion constraint, and the page says to search again.
- The status defaults to confirmed. A pending booking does not hold its room, which is the
  rule the constraint and the availability search already share
  (`INVENTORY_HOLDING_STATUSES`), and the form says so.
- A new guest is created first. If the booking then fails, a retry reuses that guest rather
  than creating them twice.
- The guest search shows each match masked, as every booking screen does
  (`a••••••@example.com · ••• 0142`), with the day the guest was added: that is what tells two
  guests of the same name apart.

### Found in a real browser

Each screen was used end to end in a browser, at desktop and phone widths, and what looked
wrong there was fixed:

- The front desk's three lists share one set of columns (CSS subgrid), so guest, room and
  action line up down each list and from one list to the next. On a phone each row stacks.
- The search box no longer grows tall in a column layout. On the Guests page its 260px flex
  basis had become a 260px height, leaving a gap under the box.
- The sign-in, forgot-password and reset screens no longer show the brand on top of the card
  while they load at desktop widths. The entrance rise was on the panel, which made the panel
  the containing block of the brand placed over the left half. Only the card rises now.
- An applied rate suggestion says which room type and night it changed, not only the night.
- **The screens speak to hotel staff, not to developers.** About sixty sentences explained the
  implementation: a count was "counted by the server across every page", a refused delete was
  what "the database" would not do, a read-only code was "not something the API allows". Each
  now says what it means for the person using the screen. A source test
  (`frontend/src/pages/wording.node.test.ts`) keeps the API, endpoints, the database and the
  server's bookkeeping out of screen text; a network failure may still say the server could
  not be reached.

### Found in review

A security read of the new backend code, after the browser pass, found one bug and two gaps,
all in the reset email and all fixed here:

- **STARTTLS did not verify the server.** `smtplib`'s default context checks neither the
  certificate nor the host name (confirmed on the project's Python 3.14), so the SMTP backend
  would have handed its login and every reset link to anyone on the path. It now passes a
  verifying context.
- **A login could be sent unencrypted** with `SMTP_STARTTLS=false`. That pair is now refused at
  start-up.
- **One inbox could be flooded** from many client addresses, each staying inside its own rate
  limit. The per-account cooldown above allows one email per window.

## How it is held

- **Unit tests** state each suggestion rule with its exact numbers, the band, the
  calendar-aware pricing engine, both mail backends and the OpenRouter adapter. The adapter is
  tested without a network: a canned transport, plus a real `urllib` opener that is shown to
  ignore proxy variables and refuse a redirect.
- **Integration tests** against PostgreSQL cover the rate calendar's API, its role rule, the
  calendar pricing new bookings and availability quotes, the suggestions, booking and guest
  search, the arrival-day rule, and the reset flow end to end: one link per request, its token
  kept out of the query string, single use, expiry, the hash at rest, the per-account cooldown,
  the sign-out, the audit row and the rate limit.
- **Vitest and axe-core** cover the front desk, New booking, Rates, the reset screens and the
  search boxes, and check each screen for accessibility violations.
- **Mutation stage MR** (`tests/mutation/inventory.py`) takes back 63 of these guarantees one at
  a time. CI requires a named test to fail for each.

## What this does not do

These are still out of scope:

- **Guests cannot book themselves.** There is no public booking engine.
- **No channel manager.** OTA bookings are recorded with their source and channel reference,
  but nothing connects to Booking.com, Expedia or another channel.
- **No payment processing.** Payments are recorded, not taken.
- **No housekeeping board, no folio or night audit, no rate plans or restrictions.** That rules
  out minimum stay, closed to arrival and derived rates.
- **No hosted live copilot evaluation**, and so no measured answer quality on any hosted model
  (G11).
- **No account deactivation flow** beyond setting `is_active` directly.
- **No email delivery guarantees:** no queue, no retry, no bounce handling. A failed send is
  logged and dropped.
- **Rate changes leave no history.** The calendar keeps each night's current rate, not who set
  it or what it was before, and room-type base prices are not audited either. A rate history
  needs a new audit action, left for a later pass.
- **Some everyday views are missing.** Rooms are listed one room type at a time, with no
  property-wide room list. Staff cannot change their own name or email address. A refund form
  does not show how much of a charge is still refundable; an over-refund is refused when it is
  recorded.
