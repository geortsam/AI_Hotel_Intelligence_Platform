import { api } from '@/services/api/client'
import type { RateCalendar, RateCalendarUpdate, RateSuggestions } from '@/types/rate'

/** The server's own bounds (`app.services.rate`): a range wider than these is a 422. */
export const MAX_CALENDAR_DAYS = 92
export const MAX_UPDATE_DAYS = 366
export const MAX_SUGGESTION_DAYS = 92

export const rateService = {
  /**
   * The calendar for every active room type over `[dateFrom, dateTo]`, inclusive.
   *
   * Throws `ApiError`: **404** for an unknown hotel or one the caller cannot reach, **422**
   * for a reversed range or one longer than {@link MAX_CALENDAR_DAYS} nights.
   */
  calendar(
    hotelPublicId: string,
    dateFrom: string,
    dateTo: string,
    signal?: AbortSignal,
  ): Promise<RateCalendar> {
    return api.get<RateCalendar>(`/hotels/${hotelPublicId}/rates`, {
      query: { date_from: dateFrom, date_to: dateTo },
      ...(signal ? { signal } : {}),
    })
  },

  /**
   * Set or clear one room type's rate over a range. Answers with the calendar of that range.
   *
   * Bookings already made keep the rates they were sold at; only bookings made afterwards,
   * and quotes, see the change.
   *
   * Throws `ApiError`: **403** below the manager role, **404** for an unknown hotel or room
   * type, **422** for a negative rate, an empty weekday list or a range over
   * {@link MAX_UPDATE_DAYS} nights.
   */
  update(
    hotelPublicId: string,
    payload: RateCalendarUpdate,
    signal?: AbortSignal,
  ): Promise<RateCalendar> {
    return api.post<RateCalendar>(`/hotels/${hotelPublicId}/rates/updates`, {
      body: payload,
      ...(signal ? { signal } : {}),
    })
  },

  /**
   * Nights the demand rules would price differently, from the bookings on the books now.
   * Read-only: applying one is an {@link update} the reader chooses to make.
   */
  suggestions(
    hotelPublicId: string,
    dateFrom: string,
    dateTo: string,
    signal?: AbortSignal,
  ): Promise<RateSuggestions> {
    return api.get<RateSuggestions>(`/hotels/${hotelPublicId}/rates/suggestions`, {
      query: { date_from: dateFrom, date_to: dateTo },
      ...(signal ? { signal } : {}),
    })
  },
} as const
