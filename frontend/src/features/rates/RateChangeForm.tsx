import { useId, useState, type FormEvent } from 'react'

import { Button } from '@/components/ui/Button'
import form from '@/components/ui/Form.module.css'
import { shiftDate } from '@/features/dashboard/period'
import { isNonNegativeMoneyString, toDecimalString } from '@/lib/decimal'
import { formatDate, formatMoney } from '@/lib/format'
import { MAX_UPDATE_DAYS } from '@/services/rates/rateService'
import type { RateCalendarUpdate, RoomTypeRateCalendar } from '@/types/rate'

import styles from './RateChangeForm.module.css'

/** Monday first, as the API counts them: Monday is 0, Sunday is 6. */
const WEEKDAYS: readonly { readonly value: number; readonly label: string; readonly short: string }[] = [
  { value: 0, label: 'Monday', short: 'Mon' },
  { value: 1, label: 'Tuesday', short: 'Tue' },
  { value: 2, label: 'Wednesday', short: 'Wed' },
  { value: 3, label: 'Thursday', short: 'Thu' },
  { value: 4, label: 'Friday', short: 'Fri' },
  { value: 5, label: 'Saturday', short: 'Sat' },
  { value: 6, label: 'Sunday', short: 'Sun' },
]

const ALL_WEEKDAYS = WEEKDAYS.map((day) => day.value)

export interface RateChangeFormProps {
  readonly roomTypes: readonly RoomTypeRateCalendar[]
  readonly firstDate: string
  readonly busy: boolean
  readonly onSubmit: (update: RateCalendarUpdate, describe: string) => Promise<boolean>
}

function daysBetween(from: string, to: string): number {
  const [fy, fm, fd] = from.split('-').map(Number) as [number, number, number]
  const [ty, tm, td] = to.split('-').map(Number) as [number, number, number]
  return Math.round((Date.UTC(ty, tm - 1, td) - Date.UTC(fy, fm - 1, fd)) / 86_400_000) + 1
}

/**
 * Set or clear the rate for a range of nights, optionally only on some weekdays -- "every
 * Friday and Saturday in July at 180" is one change. Clearing returns the nights to the room
 * type's base price.
 */
export function RateChangeForm({ roomTypes, firstDate, busy, onSubmit }: RateChangeFormProps) {
  const [roomType, setRoomType] = useState(roomTypes[0]?.room_type_code ?? '')
  const [from, setFrom] = useState(firstDate)
  const [to, setTo] = useState(shiftDate(firstDate, 6))
  const [mode, setMode] = useState<'set' | 'clear'>('set')
  const [rate, setRate] = useState('')
  const [weekdays, setWeekdays] = useState<readonly number[]>(ALL_WEEKDAYS)
  const [problem, setProblem] = useState<string | null>(null)

  const typeId = useId()
  const fromId = useId()
  const toId = useId()
  const rateId = useId()
  const problemId = useId()
  const modeName = useId()

  const selected = roomTypes.find((type) => type.room_type_code === roomType) ?? roomTypes[0]

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (selected === undefined) {
      return
    }
    if (to < from) {
      setProblem('The last night must be on or after the first.')
      return
    }
    if (daysBetween(from, to) > MAX_UPDATE_DAYS) {
      setProblem(`One change covers at most ${MAX_UPDATE_DAYS} nights.`)
      return
    }
    if (weekdays.length === 0) {
      setProblem('Choose at least one weekday.')
      return
    }
    if (mode === 'set' && !isNonNegativeMoneyString(rate)) {
      setProblem('Enter the nightly rate as an amount, such as 120 or 99.50.')
      return
    }
    setProblem(null)
    const amount = mode === 'set' ? toDecimalString(rate) : null
    const onDays =
      weekdays.length === ALL_WEEKDAYS.length
        ? ''
        : ` on ${WEEKDAYS.filter((day) => weekdays.includes(day.value))
            .map((day) => day.short)
            .join(', ')}`
    const range = `${formatDate(from)} to ${formatDate(to)}${onDays}`
    const describe =
      amount === null
        ? `${selected.room_type_name}: ${range} back to the base price.`
        : `${selected.room_type_name}: ${range} set to ${formatMoney(amount, selected.currency)}.`
    const done = await onSubmit(
      {
        room_type_code: selected.room_type_code,
        date_from: from,
        date_to: to,
        rate: amount,
        ...(weekdays.length === ALL_WEEKDAYS.length ? {} : { weekdays: [...weekdays] }),
      },
      describe,
    )
    if (done && mode === 'set') {
      setRate('')
    }
  }

  return (
    <form className={form.form} onSubmit={submit} noValidate>
      <div className={form.grid}>
        <div className={form.field}>
          <label className={form.label} htmlFor={typeId}>
            Room type
          </label>
          <select
            id={typeId}
            className={form.select}
            value={roomType}
            onChange={(event) => setRoomType(event.target.value)}
          >
            {roomTypes.map((type) => (
              <option key={type.room_type_code} value={type.room_type_code}>
                {type.room_type_name}
              </option>
            ))}
          </select>
        </div>
        <div className={form.field}>
          <label className={form.label} htmlFor={fromId}>
            First night
          </label>
          <input
            id={fromId}
            className={form.input}
            type="date"
            value={from}
            onChange={(event) => {
              setFrom(event.target.value)
              if (to < event.target.value) {
                setTo(event.target.value)
              }
            }}
          />
        </div>
        <div className={form.field}>
          <label className={form.label} htmlFor={toId}>
            Last night
          </label>
          <input
            id={toId}
            className={form.input}
            type="date"
            value={to}
            min={from}
            onChange={(event) => setTo(event.target.value)}
          />
        </div>
      </div>

      <fieldset className={styles.fieldset}>
        <legend className={form.label}>Change</legend>
        <div className={styles.modes}>
          <label className={form.checkbox}>
            <input
              type="radio"
              name={modeName}
              checked={mode === 'set'}
              onChange={() => setMode('set')}
            />
            Set a nightly rate
          </label>
          <label className={form.checkbox}>
            <input
              type="radio"
              name={modeName}
              checked={mode === 'clear'}
              onChange={() => setMode('clear')}
            />
            Return to the base price
            {selected === undefined ? null : ` (${selected.base_price} ${selected.currency})`}
          </label>
        </div>
        {mode === 'set' ? (
          <div className={form.field}>
            <label className={form.label} htmlFor={rateId}>
              Nightly rate{selected === undefined ? '' : ` (${selected.currency})`}
            </label>
            <input
              id={rateId}
              className={`${form.input} ${form.short}`}
              inputMode="decimal"
              autoComplete="off"
              value={rate}
              aria-invalid={problem === null ? undefined : true}
              aria-describedby={problem === null ? undefined : problemId}
              onChange={(event) => setRate(event.target.value)}
            />
          </div>
        ) : null}
      </fieldset>

      <fieldset className={styles.fieldset}>
        <legend className={form.label}>On these nights of the week</legend>
        <div className={styles.weekdays}>
          {WEEKDAYS.map((day) => (
            <label key={day.value} className={styles.weekday}>
              <input
                type="checkbox"
                checked={weekdays.includes(day.value)}
                onChange={(event) =>
                  setWeekdays((current) =>
                    event.target.checked
                      ? [...current, day.value].sort((a, b) => a - b)
                      : current.filter((value) => value !== day.value),
                  )
                }
              />
              <span aria-hidden="true">{day.short}</span>
              <span className={styles.srOnly}>{day.label}</span>
            </label>
          ))}
        </div>
      </fieldset>

      {problem === null ? null : (
        <p className={form.error} id={problemId} role="alert">
          {problem}
        </p>
      )}

      <div className={form.actions}>
        <Button type="submit" variant="primary" disabled={busy || selected === undefined}>
          {busy ? 'Saving…' : mode === 'set' ? 'Apply rate' : 'Clear rates'}
        </Button>
      </div>
    </form>
  )
}
