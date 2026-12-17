"""The rate calendar and pricing suggestions (Stage MR, market readiness).

``/api/v1/hotels/{hotel_public_id}/rates``. Reading the calendar and its suggestions needs
membership; changing a rate needs a manager, as changing a room type's base price does.

HTTP concerns only: the calendar's rules and the suggestion rules live in
:mod:`app.services.rate`.
"""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Query, status

from app.api.deps import RateServiceDep, require_role
from app.models.enums import HotelRole
from app.schemas.common import ErrorResponse
from app.schemas.rate import RateCalendarResponse, RateCalendarUpdate, RateSuggestionsResponse
from app.services.rate import MAX_CALENDAR_DAYS, MAX_SUGGESTION_DAYS, MAX_UPDATE_DAYS

router = APIRouter(prefix="/hotels/{hotel_public_id}/rates", tags=["rates"])

HotelPath = Annotated[uuid.UUID, Path(description="Public identifier of the hotel.")]

NOT_FOUND: dict[int | str, dict[str, Any]] = {
    status.HTTP_404_NOT_FOUND: {
        "model": ErrorResponse,
        "description": "No such hotel, or no such room type at this hotel.",
    }
}


def range_refused(max_days: int) -> dict[int | str, dict[str, Any]]:
    return {
        status.HTTP_422_UNPROCESSABLE_CONTENT: {
            "model": ErrorResponse,
            "description": (
                f"date_to is before date_from, or the range is longer than {max_days} days."
            ),
        }
    }


@router.get(
    "",
    response_model=RateCalendarResponse,
    summary="Read the rate calendar",
    description=(
        "Every active room type's rate for each night of an inclusive date range: the "
        "calendar's rate where one is set, otherwise the room type's base price. "
        f"At most {MAX_CALENDAR_DAYS} days per request."
    ),
    responses={**NOT_FOUND, **range_refused(MAX_CALENDAR_DAYS)},
)
def read_rate_calendar(
    hotel_public_id: HotelPath,
    service: RateServiceDep,
    date_from: Annotated[dt.date, Query(description="First night shown, inclusive.")],
    date_to: Annotated[dt.date, Query(description="Last night shown, inclusive.")],
) -> RateCalendarResponse:
    return service.calendar(hotel_public_id, date_from, date_to)


@router.post(
    "/updates",
    response_model=RateCalendarResponse,
    status_code=status.HTTP_200_OK,
    summary="Set or clear a room type's rate over a range of nights",
    description=(
        "Sets `rate` for every night from `date_from` to `date_to` (inclusive) of one room "
        "type, or -- with `rate: null` -- clears those nights back to the base price. "
        "`weekdays` (0 = Monday ... 6 = Sunday) limits the change to those days of the week. "
        "Bookings already made keep the rates they were sold at. Returns the calendar over "
        f"the changed range. At most {MAX_UPDATE_DAYS} days per request. Requires the manager "
        "role."
    ),
    responses={
        **NOT_FOUND,
        **range_refused(MAX_UPDATE_DAYS),
        status.HTTP_409_CONFLICT: {
            "model": ErrorResponse,
            "description": "The room type changed while the update was being applied.",
        },
    },
    dependencies=[Depends(require_role(HotelRole.MANAGER))],
)
def update_rate_calendar(
    hotel_public_id: HotelPath,
    payload: RateCalendarUpdate,
    service: RateServiceDep,
) -> RateCalendarResponse:
    """200, not 201: the calendar's nights are not resources with addresses of their own."""
    return service.update(hotel_public_id, payload)


@router.get(
    "/suggestions",
    response_model=RateSuggestionsResponse,
    summary="Suggest rates from what is already booked",
    description=(
        "Rule-based suggestions for future nights: raise a room type's rate on nights that "
        "are filling up, lower it on nights close to arrival with little booked. Each "
        "suggestion states its rule in `reason`. Nothing is changed until a suggested rate is "
        f"applied through `POST .../rates/updates`. At most {MAX_SUGGESTION_DAYS} days per "
        "request."
    ),
    responses={**NOT_FOUND, **range_refused(MAX_SUGGESTION_DAYS)},
)
def suggest_rates(
    hotel_public_id: HotelPath,
    service: RateServiceDep,
    date_from: Annotated[dt.date, Query(description="First night considered, inclusive.")],
    date_to: Annotated[dt.date, Query(description="Last night considered, inclusive.")],
) -> RateSuggestionsResponse:
    return service.suggestions(hotel_public_id, date_from, date_to)
