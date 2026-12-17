import { useEffect, useId, useMemo, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { AlertTriangle, Building2, Search, UserPlus, WifiOff } from 'lucide-react'
import { useNavigate, useSearchParams } from 'react-router-dom'

import { Badge } from '@/components/ui/Badge'
import { Button } from '@/components/ui/Button'
import form from '@/components/ui/Form.module.css'
import { PageContainer } from '@/components/ui/PageContainer'
import { SearchField } from '@/components/ui/SearchField'
import { SectionHeader } from '@/components/ui/SectionHeader'
import { Skeleton } from '@/components/ui/Skeleton'
import { sourceLabel } from '@/features/bookings/vocabulary'
import { shiftDate, todayInZone } from '@/features/dashboard/period'
import { StateMessage } from '@/features/dashboard/StateMessage'
import {
  bookingRequest,
  isIsoDate,
  nightsOf,
  quoteFor,
  type BookingDetails,
  type GuestChoice,
  type PickedRoom,
} from '@/features/newBooking/stay'
import { sumMoneyStrings } from '@/lib/decimal'
import { formatCount, formatDate, formatMoney, maskEmail, maskPhone } from '@/lib/format'
import { useDebouncedValue } from '@/lib/useDebouncedValue'
import { bookingPath } from '@/router/routes'
import { ApiError } from '@/services/api/ApiError'
import { describeFailure } from '@/services/api/failures'
import { availabilityService } from '@/services/availability/availabilityService'
import { bookingService } from '@/services/bookings/bookingService'
import { guestService } from '@/services/guests/guestService'
import { useHotelContext } from '@/session/HotelProvider'
import type { AvailabilityResult } from '@/types/availability'
import type { BookingSource } from '@/types/booking'
import type { Guest } from '@/types/guest'

import styles from './NewBookingPage.module.css'

const SOURCES: readonly BookingSource[] = [
  'direct',
  'phone',
  'walk_in',
  'website',
  'booking_com',
  'expedia',
  'airbnb',
  'agoda',
  'other',
]

const MAX_PARTY = 20

const SEARCH_FAILURE_COPY = {
  notFound: {
    title: 'Rooms could not be searched',
    detail: 'This property could not be found, or your access to it has been removed.',
    canRetry: false,
  },
  serverFault: {
    title: 'Availability is temporarily unavailable',
    detail: 'The search could not be completed. Nothing is known about which rooms are free.',
    canRetry: true,
  },
} as const

const CREATE_FAILURE_COPY = {
  forbidden: {
    title: 'Nothing was booked',
    detail:
      'Taking a reservation needs the staff role on this property, which this account does not have.',
    canRetry: false,
  },
  conflict: {
    title: 'Nothing was booked',
    detail:
      'A room picked here was taken, or put out of service, after the search. Search again to see what is free now.',
    canRetry: false,
  },
  notFound: {
    title: 'Nothing was booked',
    detail: 'The guest or a picked room could not be found at this property any more.',
    canRetry: false,
  },
  serverFault: {
    title: 'Nothing was booked',
    detail: 'The reservation could not be saved. Nothing was written, so it can be tried again.',
    canRetry: true,
  },
} as const

const GUEST_FAILURE_COPY = {
  ...CREATE_FAILURE_COPY,
  conflict: {
    title: 'Nothing was booked',
    detail:
      'Another guest at this property already uses that email address. Find them with the search instead of adding them again.',
    canRetry: false,
  },
} as const

function dateOrNull(value: string | null): string | null {
  return value !== null && isIsoDate(value) ? value : null
}

function boundedCount(text: string, min: number, max: number): number {
  const value = Number.parseInt(text, 10)
  if (Number.isNaN(value)) {
    return min
  }
  return Math.min(max, Math.max(min, value))
}

/**
 * New booking: take a reservation the way a front desk does -- dates and party, a priced choice
 * of free rooms, the guest, and where the booking came from.
 *
 * ## The server prices it
 *
 * The prices on this screen are the availability answer's quotes: what each room would cost
 * for the stay from the rate calendar. The booking request itself carries no price at all; the
 * server prices every night when it records the booking, and the booking page shows what it
 * charged. A rate changed between the search and the booking is therefore never undercut by a
 * stale figure in a browser.
 *
 * ## Nothing is held until the booking is made
 *
 * A search reserves nothing. If a picked room is taken first, the booking is refused with a
 * 409 and the page says to search again -- the database's exclusion constraint is the only
 * judge of whether two stays overlap.
 */
export function NewBookingPage() {
  const hotelContext = useHotelContext()
  const hotel = hotelContext.selected
  const hotelId = hotel?.public_id ?? null
  const timeZone = hotel?.timezone ?? 'UTC'
  const today = useMemo(() => todayInZone(timeZone), [timeZone])
  const navigate = useNavigate()
  const [params] = useSearchParams()

  // A link is typed by people too: a date that is not one is ignored rather than trusted.
  const prefillIn = dateOrNull(params.get('check_in'))
  const prefillOut = dateOrNull(params.get('check_out'))
  const prefillType = params.get('room_type')
  const prefillAdults = params.get('adults')

  const [checkIn, setCheckIn] = useState(prefillIn ?? today)
  const [checkOut, setCheckOut] = useState(prefillOut ?? shiftDate(prefillIn ?? today, 1))
  const [adults, setAdults] = useState(
    prefillAdults === null ? 2 : boundedCount(prefillAdults, 1, MAX_PARTY),
  )
  const [children, setChildren] = useState(0)

  const [result, setResult] = useState<AvailabilityResult | null>(null)
  const [searching, setSearching] = useState(false)
  const [searchError, setSearchError] = useState<ApiError | null>(null)
  const [picked, setPicked] = useState<readonly PickedRoom[]>([])

  const [guest, setGuest] = useState<GuestChoice | null>(null)
  const [details, setDetails] = useState<BookingDetails>({
    status: 'confirmed',
    source: 'direct',
    channelReference: '',
    specialRequests: '',
  })
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState<{ error: ApiError; guestStep: boolean } | null>(null)
  const [stayError, setStayError] = useState<string | null>(null)
  const autoSearched = useRef(false)

  const nights = nightsOf(checkIn, checkOut).length

  const search = async (preferType: string | null) => {
    if (hotelId === null) {
      return
    }
    if (!isIsoDate(checkIn) || !isIsoDate(checkOut)) {
      setStayError('Enter both the check-in and the check-out day.')
      return
    }
    if (checkOut <= checkIn) {
      setStayError('The check-out day must be after the check-in day.')
      return
    }
    setStayError(null)
    setSearching(true)
    setSearchError(null)
    setPicked([])
    try {
      const answer = await availabilityService.search(hotelId, {
        kind: 'single',
        checkIn,
        checkOut,
      })
      setResult(answer)
      // From an availability link: pick the first free room of the type that was chosen there.
      const type = answer.room_types.find((candidate) => candidate.code === preferType)
      const first = type?.rooms[0]
      if (type !== undefined && first !== undefined) {
        setPicked([
          { roomNumber: first.room_number, roomTypeCode: type.code, adults, children },
        ])
      }
    } catch (cause: unknown) {
      setResult(null)
      setSearchError(
        cause instanceof ApiError
          ? cause
          : new ApiError(0, ApiError.NETWORK_CODE, 'The rooms could not be searched.'),
      )
    } finally {
      setSearching(false)
    }
  }

  // Opened from an availability answer: the stay is already chosen, so ask at once.
  useEffect(() => {
    if (!autoSearched.current && hotelId !== null && prefillIn !== null && prefillOut !== null) {
      autoSearched.current = true
      void search(prefillType)
    }
    // Runs once per opening; the inputs it reads are the prefill itself.
  }, [hotelId])

  // A different property is a different inventory, a different guest list and -- across time
  // zones -- possibly a different today.
  useEffect(() => {
    setResult(null)
    setPicked([])
    setGuest(null)
    setSaveError(null)
    if (prefillIn === null) {
      setCheckIn(today)
      setCheckOut(shiftDate(today, 1))
    }
  }, [hotelId])

  if (hotelContext.status === 'empty') {
    return (
      <Frame>
        <StateMessage
          level={2}
          icon={Building2}
          tone="status"
          title="No hotel is linked to your account"
          detail="Reservations are taken per property, and this account is not yet a member of one."
        />
      </Frame>
    )
  }

  if (hotelContext.status === 'error') {
    return (
      <Frame>
        <StateMessage
          level={2}
          icon={WifiOff}
          tone="alert"
          title="Could not load your hotels"
          detail="The list of properties you have access to could not be retrieved. Check your connection and try again."
          onRetry={hotelContext.retry}
        />
      </Frame>
    )
  }

  if (hotelId === null) {
    return (
      <Frame>
        <div role="status" aria-busy="true">
          <Skeleton height="10rem" label="Loading the property" />
        </div>
      </Frame>
    )
  }

  const togglePick = (roomNumber: string, roomTypeCode: string) => {
    setSaveError(null)
    setPicked((current) =>
      current.some((room) => room.roomNumber === roomNumber)
        ? current.filter((room) => room.roomNumber !== roomNumber)
        : [
            ...current,
            current.length === 0
              ? { roomNumber, roomTypeCode, adults, children }
              : { roomNumber, roomTypeCode, adults: 1, children: 0 },
          ],
    )
  }

  const setOccupants = (roomNumber: string, field: 'adults' | 'children', value: number) => {
    setPicked((current) =>
      current.map((room) => (room.roomNumber === roomNumber ? { ...room, [field]: value } : room)),
    )
  }

  const quotes = result === null ? [] : picked.map((room) => quoteFor(room, result.room_types))
  const currency = quotes.find((quote) => quote !== null)?.currency ?? hotel?.currency ?? 'EUR'
  // Added only within one currency: there is no exchange rate anywhere in this system.
  const total =
    quotes.length > 0 && quotes.every((quote) => quote !== null && quote.currency === currency)
      ? sumMoneyStrings(quotes.map((quote) => quote!.total))
      : null

  const guestReady =
    guest !== null &&
    (guest.kind === 'existing' || (guest.firstName.trim() !== '' && guest.lastName.trim() !== ''))
  const ready = result !== null && picked.length > 0 && guestReady && !saving
  const missing =
    result === null
      ? 'Find rooms for the stay first.'
      : picked.length === 0
        ? 'Pick at least one room.'
        : !guestReady
          ? 'Choose the guest, or enter a new guest’s first and last name.'
          : null

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (!ready || hotelId === null || guest === null || result === null) {
      return
    }
    setSaving(true)
    setSaveError(null)
    let guestId: string
    if (guest.kind === 'existing') {
      guestId = guest.publicId
    } else {
      try {
        const created = await guestService.create(hotelId, {
          first_name: guest.firstName.trim(),
          last_name: guest.lastName.trim(),
          ...(guest.email.trim() === '' ? {} : { email: guest.email.trim() }),
          ...(guest.phone.trim() === '' ? {} : { phone: guest.phone.trim() }),
        })
        guestId = created.public_id
        // From here on the guest exists: a retry must not create them twice.
        setGuest({
          kind: 'existing',
          publicId: created.public_id,
          name: `${created.first_name} ${created.last_name}`,
        })
      } catch (cause: unknown) {
        setSaveError({
          error:
            cause instanceof ApiError
              ? cause
              : new ApiError(0, ApiError.NETWORK_CODE, 'The guest could not be created.'),
          guestStep: true,
        })
        setSaving(false)
        return
      }
    }
    try {
      const booking = await bookingService.create(
        hotelId,
        bookingRequest(guestId, result.check_in, result.check_out, picked, details),
      )
      navigate(bookingPath(booking.public_id))
    } catch (cause: unknown) {
      setSaveError({
        error:
          cause instanceof ApiError
            ? cause
            : new ApiError(0, ApiError.NETWORK_CODE, 'The booking could not be created.'),
        guestStep: false,
      })
      setSaving(false)
    }
  }

  const searchFailure =
    searchError === null ? null : describeFailure(searchError, SEARCH_FAILURE_COPY)
  const saveFailure =
    saveError === null
      ? null
      : describeFailure(saveError.error, saveError.guestStep ? GUEST_FAILURE_COPY : CREATE_FAILURE_COPY)

  return (
    <Frame>
      <section className={styles.step} aria-labelledby="new-booking-stay">
        <h2 className={styles.stepTitle} id="new-booking-stay">
          <span className={styles.stepNumber} aria-hidden="true">
            1
          </span>
          Stay
        </h2>
        <StayForm
          checkIn={checkIn}
          checkOut={checkOut}
          adults={adults}
          childCount={children}
          busy={searching}
          error={stayError}
          onCheckIn={(value) => {
            setCheckIn(value)
            // Keep the stay a stay: a check-in moved past the check-out takes it along.
            if (isIsoDate(value) && (!isIsoDate(checkOut) || checkOut <= value)) {
              setCheckOut(shiftDate(value, 1))
            }
          }}
          onCheckOut={setCheckOut}
          onAdults={setAdults}
          onChildren={setChildren}
          onSearch={() => {
            void search(null)
          }}
        />
        <p className={styles.note}>
          Dates are this property&rsquo;s own calendar ({timeZone}).{' '}
          {nights > 0
            ? `${formatCount(nights)} ${nights === 1 ? 'night' : 'nights'}, leaving on ${formatDate(checkOut)}.`
            : null}
        </p>
      </section>

      <section className={styles.step} aria-labelledby="new-booking-rooms">
        <h2 className={styles.stepTitle} id="new-booking-rooms">
          <span className={styles.stepNumber} aria-hidden="true">
            2
          </span>
          Rooms
        </h2>
        {searchFailure ? (
          <StateMessage
            level={3}
            icon={searchError?.code === ApiError.NETWORK_CODE ? WifiOff : AlertTriangle}
            tone="alert"
            title={searchFailure.title}
            detail={searchFailure.detail}
          />
        ) : searching ? (
          <div role="status" aria-busy="true">
            <Skeleton height="8rem" label="Searching free rooms" />
          </div>
        ) : result === null ? (
          <p className={styles.note}>Choose the stay and find rooms to see what is free and what it costs.</p>
        ) : result.room_types.length === 0 ? (
          <p className={styles.note}>
            Nothing is free for {formatDate(result.check_in)} to {formatDate(result.check_out)}.
            Try other dates.
          </p>
        ) : (
          <RoomPicker
            result={result}
            picked={picked}
            partySize={adults + children}
            onToggle={togglePick}
            onOccupants={setOccupants}
          />
        )}
      </section>

      <form className={styles.form} onSubmit={submit} noValidate>
        <section className={styles.step} aria-labelledby="new-booking-guest">
          <h2 className={styles.stepTitle} id="new-booking-guest">
            <span className={styles.stepNumber} aria-hidden="true">
              3
            </span>
            Guest
          </h2>
          <GuestPicker hotelId={hotelId} choice={guest} onChoose={setGuest} />
        </section>

        <section className={styles.step} aria-labelledby="new-booking-details">
          <h2 className={styles.stepTitle} id="new-booking-details">
            <span className={styles.stepNumber} aria-hidden="true">
              4
            </span>
            Details
          </h2>
          <DetailsForm details={details} onChange={setDetails} />
        </section>

        <section className={styles.summary} aria-labelledby="new-booking-summary">
          <h2 className={styles.summaryTitle} id="new-booking-summary">
            Summary
          </h2>
          <dl className={styles.facts}>
            <div>
              <dt>Stay</dt>
              <dd>
                {result === null
                  ? '—'
                  : `${formatDate(result.check_in)} – ${formatDate(result.check_out)}, ${formatCount(result.nights)} ${result.nights === 1 ? 'night' : 'nights'}`}
              </dd>
            </div>
            <div>
              <dt>Rooms</dt>
              <dd>
                {picked.length === 0 ? 'None picked' : picked.map((room) => room.roomNumber).join(', ')}
              </dd>
            </div>
            <div>
              <dt>Guest</dt>
              <dd>
                {guest === null
                  ? 'Not chosen'
                  : guest.kind === 'existing'
                    ? guest.name
                    : `${guest.firstName} ${guest.lastName}`.trim() || 'New guest'}
              </dd>
            </div>
            <div>
              <dt>Quoted total</dt>
              <dd className={styles.total}>{total === null ? '—' : formatMoney(total, currency)}</dd>
            </div>
          </dl>
          <p className={styles.note}>
            The quote is today&rsquo;s price from the rate calendar. The booking is charged the
            price at the moment it is saved, as the booking page then shows.
          </p>

          {saveFailure ? (
            <div className={styles.failure} role="alert">
              <AlertTriangle size={16} aria-hidden="true" />
              <div>
                <p className={styles.failureTitle}>{saveFailure.title}</p>
                <p className={styles.failureDetail}>{saveFailure.detail}</p>
              </div>
            </div>
          ) : null}

          <div className={form.actions}>
            <Button
              type="submit"
              variant="primary"
              disabled={!ready}
              {...(missing === null || saving ? {} : { 'aria-describedby': 'new-booking-missing' })}
            >
              {saving ? 'Booking…' : 'Create booking'}
            </Button>
            {missing === null || saving ? null : (
              <span className={form.hint} id="new-booking-missing">
                {missing}
              </span>
            )}
          </div>
        </section>
      </form>
    </Frame>
  )
}

interface StayFormProps {
  readonly checkIn: string
  readonly checkOut: string
  readonly adults: number
  readonly childCount: number
  readonly busy: boolean
  readonly error: string | null
  readonly onCheckIn: (value: string) => void
  readonly onCheckOut: (value: string) => void
  readonly onAdults: (value: number) => void
  readonly onChildren: (value: number) => void
  readonly onSearch: () => void
}

function StayForm(props: StayFormProps) {
  const inId = useId()
  const outId = useId()
  const adultsId = useId()
  const childrenId = useId()
  const errorId = useId()
  return (
    <form
      className={form.form}
      noValidate
      onSubmit={(event) => {
        event.preventDefault()
        props.onSearch()
      }}
    >
      <div className={form.grid}>
        <div className={form.field}>
          <label className={form.label} htmlFor={inId}>
            Check-in
          </label>
          <input
            id={inId}
            className={form.input}
            type="date"
            value={props.checkIn}
            required
            onChange={(event) => props.onCheckIn(event.target.value)}
          />
        </div>
        <div className={form.field}>
          <label className={form.label} htmlFor={outId}>
            Check-out
          </label>
          <input
            id={outId}
            className={form.input}
            type="date"
            value={props.checkOut}
            min={props.checkIn}
            required
            aria-invalid={props.error === null ? undefined : true}
            aria-describedby={props.error === null ? undefined : errorId}
            onChange={(event) => props.onCheckOut(event.target.value)}
          />
        </div>
        <div className={form.field}>
          <label className={form.label} htmlFor={adultsId}>
            Adults
          </label>
          <input
            id={adultsId}
            className={`${form.input} ${form.short}`}
            type="number"
            inputMode="numeric"
            min={1}
            max={MAX_PARTY}
            value={props.adults}
            onChange={(event) => props.onAdults(boundedCount(event.target.value, 1, MAX_PARTY))}
          />
        </div>
        <div className={form.field}>
          <label className={form.label} htmlFor={childrenId}>
            Children
          </label>
          <input
            id={childrenId}
            className={`${form.input} ${form.short}`}
            type="number"
            inputMode="numeric"
            min={0}
            max={MAX_PARTY}
            value={props.childCount}
            onChange={(event) => props.onChildren(boundedCount(event.target.value, 0, MAX_PARTY))}
          />
        </div>
      </div>
      {props.error === null ? null : (
        <p className={form.error} id={errorId} role="alert">
          {props.error}
        </p>
      )}
      <div className={form.actions}>
        <Button type="submit" variant="secondary" disabled={props.busy}>
          <Search size={16} aria-hidden="true" />
          {props.busy ? 'Searching…' : 'Find rooms'}
        </Button>
      </div>
    </form>
  )
}

interface RoomPickerProps {
  readonly result: AvailabilityResult
  readonly picked: readonly PickedRoom[]
  readonly partySize: number
  readonly onToggle: (roomNumber: string, roomTypeCode: string) => void
  readonly onOccupants: (roomNumber: string, field: 'adults' | 'children', value: number) => void
}

function RoomPicker({ result, picked, partySize, onToggle, onOccupants }: RoomPickerProps) {
  return (
    <ul className={styles.types}>
      {result.room_types.map((type) => {
        const fits = type.max_occupancy >= partySize
        return (
          <li key={type.code} className={styles.type}>
            <div className={styles.typeHeader}>
              <div>
                <h3 className={styles.typeName}>{type.name}</h3>
                <p className={styles.typeMeta}>
                  {formatMoney(type.stay_total, type.currency)} for the stay
                  <span aria-hidden="true"> · </span>
                  {formatMoney(type.average_nightly_rate, type.currency)} a night
                  <span aria-hidden="true"> · </span>
                  sleeps {formatCount(type.max_occupancy)}
                </p>
              </div>
              <Badge tone={fits ? 'success' : 'warning'}>
                {fits ? `${formatCount(type.available_count)} free` : 'Too small for the party'}
              </Badge>
            </div>
            <fieldset className={styles.rooms}>
              <legend className={styles.legend}>Free {type.name} rooms</legend>
              {type.rooms.map((room) => {
                const pick = picked.find((candidate) => candidate.roomNumber === room.room_number)
                return (
                  <div key={room.room_number} className={styles.room}>
                    <label className={form.checkbox}>
                      <input
                        type="checkbox"
                        checked={pick !== undefined}
                        onChange={() => onToggle(room.room_number, type.code)}
                      />
                      Room {room.room_number}
                      {room.floor === null ? null : (
                        <span className={styles.floor}>floor {room.floor}</span>
                      )}
                    </label>
                    {pick === undefined ? null : (
                      <span className={styles.occupants}>
                        <label className={styles.occupant}>
                          Adults
                          <input
                            className={`${form.input} ${styles.tiny}`}
                            type="number"
                            min={1}
                            max={type.max_occupancy}
                            value={pick.adults}
                            onChange={(event) =>
                              onOccupants(
                                room.room_number,
                                'adults',
                                boundedCount(event.target.value, 1, MAX_PARTY),
                              )
                            }
                          />
                        </label>
                        <label className={styles.occupant}>
                          Children
                          <input
                            className={`${form.input} ${styles.tiny}`}
                            type="number"
                            min={0}
                            max={type.max_occupancy}
                            value={pick.children}
                            onChange={(event) =>
                              onOccupants(
                                room.room_number,
                                'children',
                                boundedCount(event.target.value, 0, MAX_PARTY),
                              )
                            }
                          />
                        </label>
                      </span>
                    )}
                  </div>
                )
              })}
            </fieldset>
          </li>
        )
      })}
    </ul>
  )
}

interface GuestPickerProps {
  readonly hotelId: string
  readonly choice: GuestChoice | null
  readonly onChoose: (choice: GuestChoice | null) => void
}

/**
 * What tells two guests of the same name apart, masked as on every booking screen: this list
 * is read over the desk, and the full address and number are the guest's, not the room's.
 * When there is no contact detail at all, the day the record was made still separates them.
 */
function matchDetails(guest: Guest): string {
  const contact = [
    guest.email === null ? null : maskEmail(guest.email),
    guest.phone === null ? null : maskPhone(guest.phone),
  ].filter((part): part is string => part !== null)
  const since = `on file since ${formatDate(guest.created_at.slice(0, 10))}`
  return [contact.length === 0 ? 'No contact details' : contact.join(' · '), since].join(' · ')
}

function GuestPicker({ hotelId, choice, onChoose }: GuestPickerProps) {
  const [query, setQuery] = useState('')
  const settled = useDebouncedValue(query.trim(), 300)
  const [matches, setMatches] = useState<readonly Guest[]>([])
  const [status, setStatus] = useState<'idle' | 'loading' | 'ready' | 'error'>('idle')
  const firstId = useId()
  const lastId = useId()
  const emailId = useId()
  const phoneId = useId()

  useEffect(() => {
    if (settled === '') {
      setMatches([])
      setStatus('idle')
      return
    }
    const controller = new AbortController()
    setStatus('loading')
    guestService
      .list(hotelId, { page: 1, pageSize: 8, q: settled }, controller.signal)
      .then((page) => {
        setMatches(Array.isArray(page.items) ? page.items : [])
        setStatus('ready')
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setStatus('error')
        }
      })
    return () => {
      controller.abort()
    }
  }, [hotelId, settled])

  if (choice?.kind === 'existing') {
    return (
      <div className={styles.chosen}>
        <p className={styles.chosenName}>{choice.name}</p>
        <Button variant="ghost" size="sm" onClick={() => onChoose(null)}>
          Change guest
        </Button>
      </div>
    )
  }

  if (choice?.kind === 'new') {
    const update = (field: 'firstName' | 'lastName' | 'email' | 'phone', value: string) => {
      onChoose({ ...choice, [field]: value })
    }
    return (
      <div className={form.form}>
        <p className={form.intro}>
          A new guest record is created with the booking. Name is required; email and phone are
          how the property reaches them.
        </p>
        <div className={form.grid}>
          <div className={form.field}>
            <label className={form.label} htmlFor={firstId}>
              First name
            </label>
            <input
              id={firstId}
              className={form.input}
              value={choice.firstName}
              maxLength={100}
              autoComplete="off"
              onChange={(event) => update('firstName', event.target.value)}
            />
          </div>
          <div className={form.field}>
            <label className={form.label} htmlFor={lastId}>
              Last name
            </label>
            <input
              id={lastId}
              className={form.input}
              value={choice.lastName}
              maxLength={100}
              autoComplete="off"
              onChange={(event) => update('lastName', event.target.value)}
            />
          </div>
          <div className={form.field}>
            <label className={form.label} htmlFor={emailId}>
              Email (optional)
            </label>
            <input
              id={emailId}
              className={form.input}
              type="email"
              value={choice.email}
              maxLength={254}
              autoComplete="off"
              onChange={(event) => update('email', event.target.value)}
            />
          </div>
          <div className={form.field}>
            <label className={form.label} htmlFor={phoneId}>
              Phone (optional)
            </label>
            <input
              id={phoneId}
              className={form.input}
              type="tel"
              value={choice.phone}
              maxLength={50}
              autoComplete="off"
              onChange={(event) => update('phone', event.target.value)}
            />
          </div>
        </div>
        <div className={form.actions}>
          <Button variant="ghost" size="sm" onClick={() => onChoose(null)}>
            Search existing guests instead
          </Button>
        </div>
      </div>
    )
  }

  return (
    <div className={styles.guestSearch}>
      <div className={styles.guestBar}>
        <SearchField
          label="Find a guest"
          placeholder="Name, email or phone"
          value={query}
          onChange={setQuery}
        />
        <Button
          variant="secondary"
          size="sm"
          onClick={() => {
            const [first = '', ...rest] = query.trim().split(/\s+/)
            onChoose({
              kind: 'new',
              firstName: first,
              lastName: rest.join(' '),
              email: '',
              phone: '',
            })
          }}
        >
          <UserPlus size={16} aria-hidden="true" />
          New guest
        </Button>
      </div>
      {status === 'loading' ? (
        <p className={styles.note} role="status">
          Searching…
        </p>
      ) : status === 'error' ? (
        <p className={styles.note} role="alert">
          The guest search could not be completed. Try again, or add a new guest.
        </p>
      ) : status === 'ready' && matches.length === 0 ? (
        <p className={styles.note} role="status">
          No guest matches. Add them as a new guest.
        </p>
      ) : matches.length > 0 ? (
        <ul className={styles.matches} aria-label="Matching guests">
          {matches.map((match) => (
            <li key={match.public_id}>
              <button
                type="button"
                className={styles.match}
                onClick={() =>
                  onChoose({
                    kind: 'existing',
                    publicId: match.public_id,
                    name: `${match.first_name} ${match.last_name}`,
                  })
                }
              >
                <span className={styles.matchName}>
                  {match.first_name} {match.last_name}
                </span>
                <span className={styles.matchMeta}>{matchDetails(match)}</span>
              </button>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  )
}

interface DetailsFormProps {
  readonly details: BookingDetails
  readonly onChange: (details: BookingDetails) => void
}

function DetailsForm({ details, onChange }: DetailsFormProps) {
  const statusId = useId()
  const sourceId = useId()
  const channelId = useId()
  const requestsId = useId()
  return (
    <div className={form.grid}>
      <div className={form.field}>
        <label className={form.label} htmlFor={statusId}>
          Status
        </label>
        <select
          id={statusId}
          className={form.select}
          value={details.status}
          onChange={(event) =>
            onChange({ ...details, status: event.target.value as BookingDetails['status'] })
          }
        >
          <option value="confirmed">Confirmed</option>
          <option value="pending">Pending — tentative, not yet confirmed</option>
        </select>
        <span className={form.hint}>
          A pending booking does not hold its rooms: another confirmed booking can take them.
        </span>
      </div>
      <div className={form.field}>
        <label className={form.label} htmlFor={sourceId}>
          Source
        </label>
        <select
          id={sourceId}
          className={form.select}
          value={details.source}
          onChange={(event) =>
            onChange({ ...details, source: event.target.value as BookingSource })
          }
        >
          {SOURCES.map((source) => (
            <option key={source} value={source}>
              {sourceLabel(source)}
            </option>
          ))}
        </select>
      </div>
      <div className={form.field}>
        <label className={form.label} htmlFor={channelId}>
          Channel reference (optional)
        </label>
        <input
          id={channelId}
          className={form.input}
          value={details.channelReference}
          maxLength={100}
          onChange={(event) => onChange({ ...details, channelReference: event.target.value })}
        />
        <span className={form.hint}>The booking&rsquo;s number at an OTA, if it came from one.</span>
      </div>
      <div className={`${form.field} ${form.wide}`}>
        <label className={form.label} htmlFor={requestsId}>
          Special requests (optional)
        </label>
        <textarea
          id={requestsId}
          className={form.textarea}
          rows={3}
          maxLength={2000}
          value={details.specialRequests}
          onChange={(event) => onChange({ ...details, specialRequests: event.target.value })}
        />
      </div>
    </div>
  )
}

/** The page heading, shared by every state so the frame never jumps. */
function Frame({ children }: { children: ReactNode }) {
  return (
    <PageContainer>
      <SectionHeader
        as="h1"
        title="New booking"
        description="Take a reservation: the stay, a priced choice of free rooms, the guest and where the booking came from."
      />
      <div className={styles.page}>{children}</div>
    </PageContainer>
  )
}
