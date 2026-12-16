import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { AlertTriangle, Building2, CalendarX2, Plus, SearchX, WifiOff } from 'lucide-react'

import { LinkButton } from '@/components/ui/LinkButton'
import { PageContainer } from '@/components/ui/PageContainer'
import { SectionHeader } from '@/components/ui/SectionHeader'
import { BookingCards } from '@/features/bookings/BookingCards'
import { BookingFilters } from '@/features/bookings/BookingFilters'
import { BookingTable } from '@/features/bookings/BookingTable'
import { Pagination } from '@/features/bookings/Pagination'
import {
  EMPTY_FILTERS,
  hasActiveFilters,
  toListFilters,
  type BookingFilterState,
} from '@/features/bookings/filters'
import { useBookingList } from '@/features/bookings/useBookingList'
import { todayInZone } from '@/features/dashboard/period'
import { StateMessage } from '@/features/dashboard/StateMessage'
import { useDebouncedValue } from '@/lib/useDebouncedValue'
import { useIsCompact } from '@/lib/useIsCompact'
import { ROUTES } from '@/router/routes'
import { describeFailure } from '@/services/api/failures'
import { DEFAULT_PAGE_SIZE } from '@/services/bookings/bookingService'
import { useHotelContext } from '@/session/HotelProvider'

import styles from './BookingsPage.module.css'

/** Every option is inside the router's own `ge=1, le=100`, so none can produce a 422. */
const PAGE_SIZE_OPTIONS = [20, 50, 100] as const

/**
 * Bookings: every reservation of the selected property, searchable and filterable on the
 * server.
 *
 * The search box is debounced, so typing a name sends one request once the typing stops;
 * the status, date and order controls apply at once. Any change returns the view to the
 * first page, because page 4 of the old result says nothing about the new one.
 *
 * Each list item is already a complete booking, the booker's name included, so nothing is
 * fetched per row. Changing page, page size or filters issues one request and aborts the one
 * it supersedes.
 */
export function BookingsPage() {
  const hotelContext = useHotelContext()
  const hotel = hotelContext.selected

  const [pageSize, setPageSize] = useState<number>(DEFAULT_PAGE_SIZE)
  const [filters, setFilters] = useState<BookingFilterState>(EMPTY_FILTERS)
  const search = useDebouncedValue(filters.search)

  const timeZone = hotel?.timezone ?? 'UTC'
  const today = todayInZone(timeZone)
  const query = useMemo(
    () => toListFilters({ ...filters, search }, today),
    [filters, search, today],
  )

  /*
   * The page belongs to one query of one hotel. A new search, filter, order or property
   * starts again from page 1 in the same render, so no request is ever sent for page 4 of a
   * result that has no page 4.
   */
  const pagingKey = JSON.stringify([hotel?.public_id ?? null, query])
  const [paging, setPaging] = useState({ key: pagingKey, page: 1 })
  const page = paging.key === pagingKey ? paging.page : 1
  const setPage = (next: number) => {
    setPaging({ key: pagingKey, page: next })
  }

  const { status, page: result, error, retry } = useBookingList(
    hotel?.public_id ?? null,
    page,
    pageSize,
    query,
  )

  /* Switching hotel clears the filters: they were about the other property. */
  useEffect(() => {
    setFilters(EMPTY_FILTERS)
  }, [hotel?.public_id])

  const isCompact = useIsCompact()

  /* --- no hotel to list bookings for --------------------------------------------------- */

  if (hotelContext.status === 'empty') {
    return (
      <Frame>
        <StateMessage
          level={2}
          icon={Building2}
          tone="status"
          title="No hotel is linked to your account"
          detail="Bookings are held per property, and this account is not yet a member of one. An owner or manager can add you to a hotel from its member list."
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

  const active = hasActiveFilters(filters)
  const isLoading = hotel === null || status === 'idle' || status === 'loading'
  const total = result?.total ?? 0
  const pages = result?.pages ?? 0

  let body: ReactNode
  if (status === 'error' && error !== null) {
    const notice = describeFailure(error, {
      notFound: {
        title: 'Hotel not available',
        detail:
          'This hotel could not be found, or your access to it has been removed. Try selecting another hotel.',
        canRetry: false,
      },
      serverFault: {
        title: 'Bookings are temporarily unavailable',
        detail: 'The list could not be loaded. Try again shortly.',
        canRetry: true,
      },
    })
    body = (
      <StateMessage
        level={2}
        icon={AlertTriangle}
        tone="alert"
        title={notice.title}
        detail={notice.detail}
        {...(notice.canRetry ? { onRetry: retry } : {})}
      />
    )
  } else if (isLoading) {
    body = (
      <>
        <p className={styles.loadingNote} role="status">
          Loading bookings…
        </p>
        {isCompact ? (
          <BookingCards bookings={[]} isLoading skeletonRows={5} />
        ) : (
          <BookingTable bookings={[]} timeZone="UTC" isLoading skeletonRows={8} />
        )}
      </>
    )
  } else if (total === 0 && !active) {
    body = (
      <StateMessage
        level={2}
        icon={CalendarX2}
        tone="status"
        title="No bookings yet"
        detail="This hotel has no reservations recorded. Take the first one with New booking."
      />
    )
  } else if (total === 0) {
    body = (
      <StateMessage
        level={2}
        icon={SearchX}
        tone="status"
        title="No bookings match"
        detail="Nothing in this property's bookings matches the search and filters. Try a shorter search, other dates, or clear the filters."
      />
    )
  } else {
    body = (
      <>
        {isCompact ? (
          <BookingCards bookings={result?.items ?? []} />
        ) : (
          <BookingTable bookings={result?.items ?? []} timeZone={timeZone} />
        )}
        <Pagination
          page={page}
          pageSize={pageSize}
          total={total}
          pages={pages}
          pageSizeOptions={PAGE_SIZE_OPTIONS}
          onPageChange={setPage}
          onPageSizeChange={(next) => {
            // A new page size makes the old offset meaningless, so the view returns to the
            // first page rather than landing somewhere the operator did not choose.
            setPageSize(next)
            setPage(1)
          }}
        />
      </>
    )
  }

  return (
    <Frame>
      <BookingFilters
        value={filters}
        onChange={setFilters}
        matchCount={isLoading || status === 'error' ? null : total}
      />
      {body}
    </Frame>
  )
}

/**
 * The page frame, held constant across every state, so the search box keeps its focus while
 * the results below it reload.
 */
function Frame({ children }: { readonly children: ReactNode }) {
  return (
    <PageContainer>
      <div className={styles.header}>
        <SectionHeader
          as="h1"
          title="Bookings"
          description="Every reservation for this property. Search by guest or confirmation number, or narrow by status and dates."
        />
        <LinkButton variant="primary" to={ROUTES.newBooking}>
          <Plus size={16} aria-hidden="true" />
          New booking
        </LinkButton>
      </div>
      {children}
    </PageContainer>
  )
}
