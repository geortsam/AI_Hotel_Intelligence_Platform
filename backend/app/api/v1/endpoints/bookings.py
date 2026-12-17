"""Booking endpoints, nested under their owning hotel.

``/hotels/{hotel_public_id}/bookings/{booking_public_id}``.

**No sub-resources for allocations or nights, and that is the schema's decision.** The
deferred night-completeness trigger requires an allocation and its nights to exist together
at COMMIT; since each request is one transaction, a route that created an allocation on its
own could never commit. Allocations and their nightly rates are therefore part of the booking
payload, not independently writable resources -- which also keeps the hierarchy at the depth
the existing guards enforce.

HTTP concerns only. The 404s, 409s and 422s are raised by the service and schemas and rendered
by the Stage 3A handlers.
"""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Query, status

from app.api.deps import BookingServiceDep, ReconciliationServiceDep, require_role
from app.api.preconditions import STALE_UPDATE_RESPONSE, IfMatch
from app.models.enums import HotelRole
from app.schemas.booking import (
    BookingCreate,
    BookingListQuery,
    BookingResponse,
    BookingSort,
    BookingSourceLiteral,
    BookingStatusLiteral,
    BookingUpdate,
    StayDeparture,
    StayDeparturePreview,
    StayExtension,
    StayModification,
    StayModificationResponse,
)
from app.schemas.common import ErrorResponse, Page
from app.schemas.reconciliation import BookingReconciliation
from app.services.booking import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE

router = APIRouter(prefix="/hotels/{hotel_public_id}/bookings", tags=["bookings"])

HotelPath = Annotated[uuid.UUID, Path(description="Public identifier of the owning hotel.")]
BookingPath = Annotated[uuid.UUID, Path(description="Public identifier of the booking.")]

NOT_FOUND_RESPONSE: dict[int | str, dict[str, Any]] = {
    status.HTTP_404_NOT_FOUND: {
        "model": ErrorResponse,
        "description": "The hotel, the guest, a named room, or the booking does not exist.",
    }
}
CONFLICT_RESPONSE: dict[int | str, dict[str, Any]] = {
    status.HTTP_409_CONFLICT: {
        "model": ErrorResponse,
        "description": "A room is already booked for overlapping dates, the reference is "
        "taken, or the booking is still referenced by other records.",
    }
}
#: The writes that put a room on sale -- creation, a status change, a stay change, an extension
#: -- are also refused on an inactive room or a room of an inactive type (Issue H1).
SALE_CONFLICT_RESPONSE: dict[int | str, dict[str, Any]] = {
    status.HTTP_409_CONFLICT: {
        "model": ErrorResponse,
        "description": "A room is already booked for overlapping dates, a room or its room "
        "type is inactive, the reference is taken, or the booking is still referenced by other "
        "records.",
    }
}
#: A status change can also be refused for checking a guest out before the planned
#: check-out: that is an early departure, recorded on its own route (Issue H2). And for
#: checking a guest in, or recording a no-show, before the arrival day (Stage MR).
STATUS_CONFLICT_RESPONSE: dict[int | str, dict[str, Any]] = {
    status.HTTP_409_CONFLICT: {
        "model": ErrorResponse,
        "description": "A room is already booked for overlapping dates, a room or its room "
        "type is inactive, the lifecycle does not permit the change, a confirmed stay is "
        "checked in or recorded as a no-show before its arrival day, or a checked-in stay is "
        "checked out before its planned check-out -- an early departure, recorded with "
        "POST .../stay/departure.",
    }
}
#: Why an early departure, or its preview, is refused (Issue H2).
DEPARTURE_CONFLICT_RESPONSE: dict[int | str, dict[str, Any]] = {
    status.HTTP_409_CONFLICT: {
        "model": ErrorResponse,
        "description": "The booking is not checked_in, or the departure date is outside the "
        "permitted range: it must be later than check-in, earlier than the planned check-out, "
        "no later than the hotel's today and later than 28 days before it -- a night 28 days "
        "old may already be accuracy-scored. Also returned "
        "when the booking's ledger is in another currency.",
    }
}


@router.post(
    "",
    response_model=BookingResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a booking with its rooms and nightly rates",
    description="Creates the booking, its room allocations and every priced night in one "
    "transaction. Room availability is decided by the database's exclusion constraint, not "
    "by a prior check.",
    responses={**NOT_FOUND_RESPONSE, **SALE_CONFLICT_RESPONSE},
    # Stage 4.2: staff or above. Declared here because which role a
    # verb needs is a fact about the HTTP surface, not about the hotel.
    dependencies=[Depends(require_role(HotelRole.STAFF))],
)
def create_booking(
    hotel_public_id: HotelPath, payload: BookingCreate, service: BookingServiceDep
) -> BookingResponse:
    """201 on success; 404 for an unknown hotel, guest or room; 409 when a room is already
    held for overlapping dates by an active booking."""
    return service.create(hotel_public_id, payload)


@router.get(
    "",
    response_model=Page[BookingResponse],
    summary="List and search a hotel's bookings",
    description="One page of bookings matching every filter given, most recent arrival date "
    "first unless `sort` says otherwise. `q` matches the reference, the channel reference and "
    "the guest's name or e-mail, case-insensitively. Date bounds are inclusive; `stay_from` and "
    "`stay_to` select stays occupying any night in that range. The total counts every match.",
    responses={
        **NOT_FOUND_RESPONSE,
        status.HTTP_422_UNPROCESSABLE_CONTENT: {
            "model": ErrorResponse,
            "description": "A range's start is after its end, or a parameter is malformed.",
        },
    },
)
def list_bookings(
    hotel_public_id: HotelPath,
    service: BookingServiceDep,
    q: Annotated[
        str | None,
        Query(
            min_length=1,
            max_length=100,
            description="Search the reference, channel reference, guest name and e-mail.",
        ),
    ] = None,
    booking_status: Annotated[
        list[BookingStatusLiteral] | None,
        Query(alias="status", description="Keep these statuses; repeat for several."),
    ] = None,
    source: Annotated[
        list[BookingSourceLiteral] | None,
        Query(description="Keep these sources; repeat for several."),
    ] = None,
    check_in_from: Annotated[dt.date | None, Query(description="Arrivals on or after.")] = None,
    check_in_to: Annotated[dt.date | None, Query(description="Arrivals on or before.")] = None,
    check_out_from: Annotated[dt.date | None, Query(description="Departures on or after.")] = None,
    check_out_to: Annotated[dt.date | None, Query(description="Departures on or before.")] = None,
    stay_from: Annotated[
        dt.date | None, Query(description="Stays occupying a night on or after this date.")
    ] = None,
    stay_to: Annotated[
        dt.date | None, Query(description="Stays occupying a night on or before this date.")
    ] = None,
    sort: Annotated[
        BookingSort, Query(description="check_in_desc (default), check_in_asc or booked_desc.")
    ] = "check_in_desc",
    page: int = Query(default=1, ge=1, description="1-based page number."),
    page_size: int = Query(
        default=DEFAULT_PAGE_SIZE,
        ge=1,
        le=MAX_PAGE_SIZE,
        description=f"Rows per page (max {MAX_PAGE_SIZE}).",
    ),
) -> Page[BookingResponse]:
    """404 for an unknown hotel -- distinct from a known hotel with no bookings."""
    text = q.strip() if q is not None else ""
    query = BookingListQuery(
        text=text or None,
        statuses=tuple(dict.fromkeys(booking_status or ())),
        sources=tuple(dict.fromkeys(source or ())),
        check_in_from=check_in_from,
        check_in_to=check_in_to,
        check_out_from=check_out_from,
        check_out_to=check_out_to,
        stay_from=stay_from,
        stay_to=stay_to,
        sort=sort,
    )
    return service.list(hotel_public_id, page=page, page_size=page_size, query=query)


@router.get(
    "/{booking_public_id}",
    response_model=BookingResponse,
    summary="Get a booking",
    responses=NOT_FOUND_RESPONSE,
)
def get_booking(
    hotel_public_id: HotelPath, booking_public_id: BookingPath, service: BookingServiceDep
) -> BookingResponse:
    """Resolved by hotel AND public id, so another property's booking is unreachable."""
    return service.get(hotel_public_id, booking_public_id)


@router.get(
    "/{booking_public_id}/reconciliation",
    response_model=BookingReconciliation,
    summary="Reconcile a booking against its ledger",
    description=(
        "What the stay is worth by the server's own reckoning, what has been charged and "
        "refunded against it, and what remains. Derived at read time; nothing is stored."
    ),
    responses={**NOT_FOUND_RESPONSE, **CONFLICT_RESPONSE},
)
def get_reconciliation(
    hotel_public_id: HotelPath,
    booking_public_id: BookingPath,
    service: ReconciliationServiceDep,
) -> BookingReconciliation:
    """A derived view of ONE booking, which is why it lives here and not under /analytics.

    Two architectural rules bracket this route and both were consulted rather than bent.
    `test_the_ledger_itself_exposes_no_aggregation_route` forbids totals on a ledger
    collection -- so this is not a field on `/payments`, which still returns only rows. And
    every `/analytics/` route requires an explicit date window, because a period report with
    an implicit one means different things on different days; a single booking has no window
    to ask for, so it does not belong in that domain either.

    A read, carrying the same access rule as reading the booking or its payments: membership
    of the hotel, no additional role.
    """
    return service.booking_reconciliation(hotel_public_id, booking_public_id)


@router.patch(
    "/{booking_public_id}",
    response_model=BookingResponse,
    summary="Partially update a booking",
    description="Status, occupancy, source and commercial fields only. Dates, guest, "
    "reference and room allocation are not editable here -- changing them is a re-pricing "
    "operation the deferred night-completeness trigger will not accept as a field edit. "
    "Checking a confirmed booking in, or recording it as a no-show, before its arrival day "
    "in the hotel's own calendar is refused with 409. "
    "Checking a checked_in booking out before its planned check-out is refused with 409: "
    "an early departure is recorded with POST .../stay/departure, which removes the nights "
    "not stayed. An optional If-Match carrying the booking's updated_at makes a field edit "
    "conditional: 412 STALE_UPDATE, with nothing written, if the booking has changed since.",
    responses={**NOT_FOUND_RESPONSE, **STATUS_CONFLICT_RESPONSE, **STALE_UPDATE_RESPONSE},
    # Stage 4.2: staff or above. Declared here because which role a verb
    # needs is a fact about the HTTP surface, not about the hotel.
    dependencies=[Depends(require_role(HotelRole.STAFF))],
)
def update_booking(
    hotel_public_id: HotelPath,
    booking_public_id: BookingPath,
    payload: BookingUpdate,
    if_match: IfMatch,
    service: BookingServiceDep,
) -> BookingResponse:
    """Confirming a booking whose room has since been taken returns 409: the status change
    cascades to the allocations and re-triggers the exclusion constraint. 412 if an
    ``If-Match`` names a version of the booking that is no longer current (Issue H6)."""
    return service.update(hotel_public_id, booking_public_id, payload, expected_updated_at=if_match)


@router.patch(
    "/{booking_public_id}/stay",
    response_model=StayModificationResponse,
    summary="Move a booking's stay",
    description=(
        "Replace a booking's dates and room allocation in one transaction. The whole stay is "
        "restated, not patched: moving the dates rewrites every allocation and every priced "
        "night, so the payload carries all of them, in the same shape a booking is created "
        "with. Room availability is decided by the database's exclusion constraint. "
        "The nights are re-priced by the server and the response reports what that did to "
        "the money: whether anything is now owed, whether anything became refundable, or "
        "neither. Nothing is charged and nothing is refunded -- settling a difference is a "
        "separate act through the payment endpoints."
    ),
    dependencies=[Depends(require_role(HotelRole.STAFF))],
    responses={**NOT_FOUND_RESPONSE, **SALE_CONFLICT_RESPONSE},
)
def modify_stay(
    hotel_public_id: HotelPath,
    booking_public_id: BookingPath,
    payload: StayModification,
    service: BookingServiceDep,
) -> StayModificationResponse:
    """A sub-resource, and the one kind this router is allowed to have.

    Allocations and nights get no routes of their own because the deferred completeness
    trigger means neither can be committed alone. This route does not break that rule -- it
    is the whole stay aggregate, written in a single transaction, which is precisely the unit
    the trigger judges.

    Carries STAFF, the same role that already guards creating and updating a booking.
    """
    return service.modify_stay(hotel_public_id, booking_public_id, payload)


@router.post(
    "/{booking_public_id}/stay/extension",
    response_model=StayModificationResponse,
    status_code=status.HTTP_200_OK,
    summary="Extend a checked-in guest's stay",
    description=(
        "Keeps an in-house guest longer by moving check-out outward. Only a booking that "
        "is checked_in may be extended; a pending or confirmed booking is served by the "
        "stay modification endpoint instead, which can restate the whole stay. "
        "The payload carries one field, and the fields it lacks are the contract: "
        "check-in cannot move, no room can be added, changed or released, the stay "
        "cannot be shortened, and the new check-out must be strictly later than the "
        "current one -- a request that repeats the current date is refused rather than "
        "reported as a successful no-op. "
        "The nights already slept keep the rates they were sold at; only the added "
        "nights are priced, by the server, from the room type's configured rate. No "
        "amount can be proposed. The extension is subject to availability: it succeeds "
        "only if the room is free for the added nights, decided by the database's "
        "exclusion constraint rather than by a prior check, and returns 409 otherwise. "
        "The response reports what the extension did to the money. Nothing is charged "
        "and nothing is refunded -- settling a difference is a separate act through the "
        "payment endpoints."
    ),
    dependencies=[Depends(require_role(HotelRole.STAFF))],
    responses={**NOT_FOUND_RESPONSE, **SALE_CONFLICT_RESPONSE},
)
def extend_stay(
    hotel_public_id: HotelPath,
    booking_public_id: BookingPath,
    payload: StayExtension,
    service: BookingServiceDep,
) -> StayModificationResponse:
    """A route of its own, and the separation is the design.

    It would have been shorter to widen ``PATCH .../stay``: admit ``checked_in``, make
    ``check_in_date`` and ``rooms`` optional, and infer from the payload's shape which
    of two very different operations the caller meant. That is precisely the wrong
    trade. It would make the status policy depend on which fields a client happened to
    send, put "may this guest's room be reassigned?" behind an omitted key, and hand the
    replace-the-whole-stay operation a status it is documented to refuse -- so a client
    that forgot ``rooms`` on a checked-in booking would release the room the guest is
    asleep in.

    Two routes instead. Each names exactly what it may do, each carries its own status
    policy, and neither can be reached by accident from the other. They share the
    response model because a caller needs the same two things afterwards either way.

    POST rather than PATCH: this appends nights to a stay rather than restating a
    representation of it, and it is deliberately not idempotent -- extending twice
    extends twice, and a repeat of the SAME target date is refused with a 409 saying so.
    200 rather than 201 because no separately addressable resource is created.

    Carries STAFF, the same role that guards creating, updating and modifying a booking.
    Extending an in-house stay is front-desk work, and inventing a higher bar for it
    than for cancelling the same booking would be a policy nobody decided.
    """
    return service.extend_stay(hotel_public_id, booking_public_id, payload)


@router.post(
    "/{booking_public_id}/stay/departure",
    response_model=StayModificationResponse,
    status_code=status.HTTP_200_OK,
    summary="Record a checked-in guest's early departure",
    description=(
        "A checked_in guest left before the planned check-out. The departure date becomes "
        "the new check-out -- nights are half-open, so the night of that date is not stayed "
        "-- every night on or after it is removed from the stay, and the booking is checked "
        "out, in one transaction. The date must be later than check-in, earlier than the "
        "planned check-out (leaving on that day is an ordinary check-out), no later than the "
        "hotel's today and later than 28 days before it, so no earlier than today minus 27 -- "
        "a night already 28 days old may have been scored for forecast accuracy and cannot be "
        "removed; the hotel's today is read in "
        "its own time zone. The response reports what the departure did to the money, "
        "computed from the rates of the nights actually removed: nothing is refunded, and "
        "settling a difference is a separate act through the payment endpoints. Not "
        "idempotent: once the booking is checked out a repeat is refused with 409."
    ),
    dependencies=[Depends(require_role(HotelRole.STAFF))],
    responses={**NOT_FOUND_RESPONSE, **DEPARTURE_CONFLICT_RESPONSE},
)
def depart_early(
    hotel_public_id: HotelPath,
    booking_public_id: BookingPath,
    payload: StayDeparture,
    service: BookingServiceDep,
) -> StayModificationResponse:
    """The mirror of the extension (Issue H2), and a route of its own for the same reason.

    A plain ``checked_in -> checked_out`` releases the room but keeps every night, so a guest
    who left early went on counting as occupancy and revenue. This removes the nights not
    stayed in the same transaction that checks the guest out. STAFF, like every other change
    to a booking's stay.
    """
    return service.depart_early(hotel_public_id, booking_public_id, payload)


@router.get(
    "/{booking_public_id}/stay/departure",
    response_model=StayDeparturePreview,
    summary="Preview an early departure",
    description=(
        "What recording an early departure on departure_date would do, without doing it: the "
        "nights it would remove, what that would do to the money, and the range of departure "
        "dates the booking accepts today. departure_date defaults to the hotel's today. "
        "Refused with 409 exactly where the departure itself would be."
    ),
    dependencies=[Depends(require_role(HotelRole.STAFF))],
    responses={**NOT_FOUND_RESPONSE, **DEPARTURE_CONFLICT_RESPONSE},
)
def preview_departure(
    hotel_public_id: HotelPath,
    booking_public_id: BookingPath,
    service: BookingServiceDep,
    departure_date: Annotated[
        dt.date | None,
        Query(description="The day the guest left. Defaults to the hotel's today."),
    ] = None,
) -> StayDeparturePreview:
    """Read-only, so the departure form can show the server's own figure before anyone
    confirms -- the same rule, the same nights and the same ledger. STAFF, like the action."""
    return service.preview_departure(hotel_public_id, booking_public_id, departure_date)


@router.delete(
    "/{booking_public_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a booking",
    responses={**NOT_FOUND_RESPONSE, **CONFLICT_RESPONSE},
    # Stage 4.2: manager or above. Declared here because which role a verb
    # needs is a fact about the HTTP surface, not about the hotel.
    dependencies=[Depends(require_role(HotelRole.MANAGER))],
)
def delete_booking(
    hotel_public_id: HotelPath, booking_public_id: BookingPath, service: BookingServiceDep
) -> None:
    """204 on success -- allocations and nights cascade away with it, and its reviews and
    revenue lines are kept, detached from it. 409 when payments have been recorded against it;
    cancelling is the usual alternative."""
    service.delete(hotel_public_id, booking_public_id)
