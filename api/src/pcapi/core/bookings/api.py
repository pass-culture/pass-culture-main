import datetime
import json
import logging
import time
import typing
import warnings
from functools import partial
from itertools import groupby
from operator import attrgetter

import sqlalchemy as sa
import sqlalchemy.exc as sa_exc
import sqlalchemy.orm as sa_orm
from sqlalchemy.sql.base import ExecutableOption

import pcapi.core.external_bookings.api as external_bookings_api
import pcapi.core.external_bookings.exceptions as external_bookings_exceptions
import pcapi.core.finance.api as finance_api
import pcapi.core.finance.exceptions as finance_exceptions
import pcapi.core.finance.models as finance_models
import pcapi.core.finance.repository as finance_repository
import pcapi.core.geography.models as geography_models
import pcapi.core.mails.transactional as transactional_mails
import pcapi.core.offers.api as offers_api
import pcapi.core.offers.exceptions as offers_exceptions
import pcapi.core.offers.models as offers_models
import pcapi.core.offers.validation as offers_validation
import pcapi.core.providers.repository as providers_repository
import pcapi.serialization.utils as serialization_utils
from pcapi.connectors.ems import EMSAPIException
from pcapi.core import search
from pcapi.core.achievements import api as achievements_api
from pcapi.core.bookings.metrics import cancel_external_bookings_execution_time_histogram
from pcapi.core.bookings.metrics import external_bookings_execution_time_histogram
from pcapi.core.categories.subcategories import NUMBER_SECONDS_HIDE_QR_CODE
from pcapi.core.categories.subcategories import SEANCE_CINE
from pcapi.core.educational import models as educational_models
from pcapi.core.educational import utils as educational_utils
from pcapi.core.external.attributes.api import update_external_pro
from pcapi.core.external.attributes.api import update_external_user
from pcapi.core.external.batch import transactional_notifications
from pcapi.core.external.batch import trigger_events
from pcapi.core.offerers import models as offerers_models
from pcapi.core.offers import repository as offers_repository
from pcapi.core.providers import exceptions as providers_exceptions
from pcapi.core.providers.clients.ems_client import EMS_EXTERNAL_BOOKINGS_TO_CANCEL
from pcapi.core.providers.clients.ems_client import EMSAPIClient
from pcapi.core.providers.tasks import BookingAction
from pcapi.core.search.models import IndexationReason
from pcapi.core.users import constants as users_constants
from pcapi.core.users import models as users_models
from pcapi.core.users.repository import get_and_lock_user
from pcapi.core.users.utils import get_age_at_date
from pcapi.models import db
from pcapi.models.api_errors import ApiErrors
from pcapi.models.feature import FeatureToggle
from pcapi.utils import date as date_utils
from pcapi.utils import queue
from pcapi.utils.redis import get_redis_client
from pcapi.utils.repository import transaction
from pcapi.utils.requests import exceptions as requests_exceptions
from pcapi.utils.transaction_manager import atomic
from pcapi.utils.transaction_manager import is_managed_transaction
from pcapi.utils.transaction_manager import mark_transaction_as_invalid
from pcapi.utils.transaction_manager import on_commit

from . import constants
from . import exceptions
from . import models
from . import repository
from . import utils
from . import validation


logger = logging.getLogger(__name__)


def _is_ended_booking(booking: models.Booking) -> bool:
    if (
        booking.stock.beginningDatetime
        and booking.status != models.BookingStatus.CANCELLED
        and booking.stock.beginningDatetime >= date_utils.get_naive_utc_now()
    ):
        # consider future events as "ongoing" even if they are used
        return False

    if (booking.stock.canHaveActivationCodes and booking.activationCode) or booking.display_even_if_used:
        # consider digital bookings and free offer from defined subcategories as special: is_used should be true anyway so
        # let's use displayAsEnded
        return bool(booking.displayAsEnded)

    return (
        not booking.stock.offer.isPermanent
        if booking.is_used_or_reimbursed
        else booking.status == models.BookingStatus.CANCELLED
    )


def is_booking_by_18_user(booking: models.Booking) -> bool:
    if not booking.deposit or not booking.user.birth_date:
        return False
    if booking.deposit.type == finance_models.DepositType.GRANT_18:
        return True
    if booking.deposit.type == finance_models.DepositType.GRANT_17_18:
        return get_age_at_date(booking.user.birth_date, booking.dateCreated, booking.user.departementCode) >= 18
    return False


def _get_booking_options() -> list[ExecutableOption]:
    return [
        sa_orm.joinedload(models.Booking.stock)
        .load_only(
            offers_models.Stock.id,
            offers_models.Stock.beginningDatetime,
            offers_models.Stock.price,
            offers_models.Stock.features,
            offers_models.Stock.offerId,
        )
        .options(
            sa_orm.joinedload(offers_models.Stock.offer)
            .load_only(
                offers_models.Offer.bookingContact,
                offers_models.Offer.name,
                offers_models.Offer.url,
                offers_models.Offer.subcategoryId,
                offers_models.Offer.withdrawalDetails,
                offers_models.Offer.withdrawalType,
                offers_models.Offer.withdrawalDelay,
                offers_models.Offer._extraData,
            )
            .options(
                sa_orm.joinedload(offers_models.Offer.product)
                .load_only(
                    offers_models.Product.id,
                    offers_models.Product.thumbCount,
                )
                .joinedload(offers_models.Product.productMediations),
                sa_orm.joinedload(offers_models.Offer.venue)
                .load_only(
                    offerers_models.Venue.name,
                    offerers_models.Venue.publicName,
                    offerers_models.Venue._bannerUrl,
                    offerers_models.Venue.isOpenToPublic,
                    offerers_models.Venue.venueTypeCode,
                )
                .options(
                    sa_orm.joinedload(offerers_models.Venue.offererAddress).joinedload(
                        offerers_models.OffererAddress.address
                    ),
                    sa_orm.joinedload(offerers_models.Venue.googlePlacesInfo),
                ),
                sa_orm.joinedload(offers_models.Offer.mediations),
                sa_orm.joinedload(offers_models.Offer.offererAddress)
                .load_only(offerers_models.OffererAddress.addressId, offerers_models.OffererAddress.label)
                .joinedload(offerers_models.OffererAddress.address),
            ),
            sa_orm.joinedload(offers_models.Stock.priceCategory),
        ),
        sa_orm.joinedload(models.Booking.activationCode),
        sa_orm.joinedload(models.Booking.externalBookings),
        sa_orm.joinedload(models.Booking.deposit).load_only(finance_models.Deposit.type),
        sa_orm.joinedload(models.Booking.user).joinedload(users_models.User.reactions),
    ]


def get_booking_by_id(user: users_models.User, booking_id: int) -> models.Booking | None:
    """
    Get a booking by id for a user, with all the data needed for the bookings page
    including the offer and venue data.
    """
    return (
        db.session.query(models.Booking)
        .filter_by(userId=user.id, id=booking_id)
        .options(*_get_booking_options())
        .one_or_none()
    )


def get_individual_bookings(user: users_models.User) -> list[models.Booking]:
    """
    Get all bookings for a user, with all the data needed for the bookings page
    including the offer and venue data.
    """
    return (db.session.query(models.Booking).filter_by(userId=user.id).options(*_get_booking_options())).all()


def _sort_ended_bookings(bookings: list[models.Booking]) -> list[models.Booking]:
    return sorted(
        bookings,
        key=lambda b: b.stock.beginningDatetime or b.dateUsed or b.cancellationDate or datetime.datetime.min,
        reverse=True,
    )


def _sort_ongoing_bookings(bookings: list[models.Booking]) -> list[models.Booking]:
    # put permanent bookings at the end with datetime.max
    return sorted(
        bookings,
        key=lambda b: (b.expirationDate or b.stock.beginningDatetime or datetime.datetime.max, -b.id),
    )


def classify_and_sort_bookings(
    individual_bookings: list[models.Booking],
) -> tuple[list[models.Booking], list[models.Booking]]:
    """
    Classify bookings between ended and ongoing bookings
    """
    ended_bookings = []
    ongoing_bookings = []
    for booking in individual_bookings:
        if _is_ended_booking(booking):
            ended_bookings.append(booking)
        else:
            ongoing_bookings.append(booking)
            booking.qrCodeData = utils.get_qr_code_data(booking.token)  # type: ignore [attr-defined]

    return (_sort_ended_bookings(ended_bookings), _sort_ongoing_bookings(ongoing_bookings))


def get_user_bookings_by_status(user: users_models.User, status: str) -> list[models.Booking]:
    """
    Get 'ended' or 'ongoing' bookings for a user, with only the data needed for the booking page.
    """
    query = (
        db.session.query(models.Booking)
        .filter_by(userId=user.id)
        .options(
            sa_orm.load_only(
                models.Booking.amount,
                models.Booking.cancellationDate,
                models.Booking.cancellationReason,
                models.Booking.dateCreated,
                models.Booking.dateUsed,
                models.Booking.displayAsEnded,
                models.Booking.quantity,
                models.Booking.status,
            ),
            sa_orm.joinedload(models.Booking.activationCode).load_only(
                offers_models.ActivationCode.code,
                offers_models.ActivationCode.expirationDate,
            ),
            sa_orm.joinedload(models.Booking.stock)
            .load_only(
                offers_models.Stock.id,
                offers_models.Stock.beginningDatetime,
                offers_models.Stock.offerId,
                offers_models.Stock.price,
            )
            .joinedload(offers_models.Stock.offer)
            .load_only(
                offers_models.Offer.name,
                offers_models.Offer.subcategoryId,
                offers_models.Offer.withdrawalDelay,
                offers_models.Offer.withdrawalType,
                offers_models.Offer.isDuo,
                offers_models.Offer.canExpire,
            )
            .options(
                sa_orm.joinedload(offers_models.Offer.product),
                sa_orm.joinedload(offers_models.Offer.venue)
                .load_only(offerers_models.Venue.name)
                .joinedload(offerers_models.Venue.offererAddress)
                .load_only(offerers_models.OffererAddress.label)
                .joinedload(offerers_models.OffererAddress.address)
                .load_only(geography_models.Address.timezone),
                sa_orm.joinedload(offers_models.Offer.mediations),
            )
            .options(
                sa_orm.joinedload(offers_models.Offer.offererAddress)
                .load_only(offerers_models.OffererAddress.label)
                .joinedload(offerers_models.OffererAddress.address)
                .load_only(geography_models.Address.timezone, geography_models.Address.city),
            ),
            sa_orm.joinedload(models.Booking.user).joinedload(users_models.User.reactions),
        )
    )

    is_ended = sa.or_(
        models.Booking.displayAsEnded.is_(True),
        models.Booking.status.in_(
            [
                models.BookingStatus.USED,
                models.BookingStatus.PENDING_REIMBURSEMENT,
                models.BookingStatus.REIMBURSED,
                models.BookingStatus.CANCELLED,
            ]
        ),
    )

    if status == models.BookingsListStatus.ENDED.value:
        bookings = query.filter(is_ended).all()
        return _sort_ended_bookings(bookings)

    bookings = query.filter(sa.not_(is_ended)).all()
    return _sort_ongoing_bookings(bookings)


def _book_offer(
    beneficiary: users_models.User,
    stock_id: int,
    quantity: int,
) -> models.Booking:
    """
    Return a booking or raise an exception if it's not possible.
    Update a user's credit information on Batch.
    """
    # The call to transaction here ensures we free the FOR UPDATE lock
    # on the stock if validation issues an exception
    with transaction():
        stock = offers_repository.get_and_lock_stock(stock_id=stock_id)
        get_and_lock_user(beneficiary.id)
        validation.check_offer_category_is_bookable_by_user(beneficiary, stock)
        validation.check_can_book_free_offer(beneficiary, stock)
        validation.check_offer_already_booked(beneficiary, stock.offer)
        validation.check_quantity(stock.offer, quantity)
        validation.check_stock_is_bookable(stock, quantity)
        total_amount = quantity * stock.price
        validation.check_expenses_limits(beneficiary, total_amount, stock.offer)

        is_activation_code_applicable = (
            stock.canHaveActivationCodes
            and db.session.query(
                db.session.query(offers_models.ActivationCode).filter_by(stock=stock).exists()
            ).scalar()
        )
        if is_activation_code_applicable:
            validation.check_activation_code_available(stock)

        booking = models.Booking(
            userId=beneficiary.id,
            stockId=stock.id,
            amount=stock.price,
            quantity=quantity,
            token=repository.generate_booking_token(),
            venueId=stock.offer.venueId,
            offererId=stock.offer.venue.managingOffererId,
            priceCategoryLabel=(stock.priceCategory.label if stock.priceCategory else None),
            status=models.BookingStatus.CONFIRMED,
            depositId=(
                beneficiary.deposit.id if (beneficiary.has_active_deposit and beneficiary.deposit is not None) else None
            ),
        )

        log_extra_data = {
            "provider_id": stock.offer.lastProviderId,
            "venue_id": stock.offer.venueId,
            "offer_id": stock.offerId,
            "stock_id": stock.id,
            "stock_id_at_providers": stock.idAtProviders,
            "booking_quantity": booking.quantity,
            "booking_id": booking.id,
            "user_id": beneficiary.id,
            "feature": "external_bookings",
            "action": "book",
        }

        booking.dateCreated = date_utils.get_naive_utc_now()
        booking.cancellationLimitDate = compute_booking_cancellation_limit_date(
            stock.beginningDatetime, booking.dateCreated
        )
        if beneficiary.deposit is not None and beneficiary.deposit_type == finance_models.DepositType.GRANT_17_18:
            recredit_types = [recredit.recreditType for recredit in beneficiary.deposit.recredits]
            if finance_models.RecreditType.RECREDIT_18 in recredit_types:
                booking.usedRecreditType = models.BookingRecreditType.RECREDIT_18
            elif finance_models.RecreditType.RECREDIT_17 in recredit_types:
                booking.usedRecreditType = models.BookingRecreditType.RECREDIT_17

        if is_activation_code_applicable:
            activation_code = offers_repository.get_available_activation_code(stock)
            assert activation_code  # helps mypy
            booking.activationCode = activation_code
            booking.mark_as_used(models.BookingValidationAuthorType.AUTO)
        if stock.is_automatically_used:
            booking.mark_as_used(models.BookingValidationAuthorType.AUTO)

        is_cinema_external_ticket_applicable = providers_repository.is_cinema_external_ticket_applicable(stock.offer)

        if is_cinema_external_ticket_applicable:
            offers_validation.check_offer_is_from_current_cinema_provider(stock.offer)
            try:
                start_time = time.time()
                tickets = external_bookings_api.book_cinema_ticket(
                    venue_id=stock.offer.venueId,
                    stock_id_at_providers=stock.idAtProviders,
                    booking=booking,
                    beneficiary=beneficiary,
                )
                logger.info(
                    "Cinema tickets successfully booked",
                    extra=log_extra_data,
                    technical_message_id="providers.external.booking",
                )
                histogram_metric_status = "success"
            except Exception as e:
                logger.warning(
                    "Unable to book cinema tickets",
                    extra={
                        **log_extra_data,
                        "exception_type": e.__class__.__name__,
                        "exception_message": str(e),
                    },
                    technical_message_id="providers.external.booking",
                )
                histogram_metric_status = "failure"
                raise
            finally:
                elapsedseconds = time.time() - start_time
                external_bookings_execution_time_histogram.labels(
                    provider_id=stock.offer.lastProviderId,
                    provider_label=stock.offer.lastProvider.name if stock.offer.lastProvider else None,
                    subcategory_id=stock.offer.subcategoryId,
                    status=histogram_metric_status,
                ).observe(elapsedseconds)

            booking.externalBookings = [
                models.ExternalBooking(
                    barcode=ticket.barcode,
                    seat=ticket.seat_number,
                    additional_information=ticket.additional_information,
                )
                for ticket in tickets
            ]

        if stock.offer.isEventLinkedToTicketingService:
            try:
                start_time = time.time()
                tickets, remaining_quantity = external_bookings_api.book_event_ticket(booking, stock, beneficiary)

                booking.externalBookings = [
                    models.ExternalBooking(barcode=ticket.barcode, seat=ticket.seat_number) for ticket in tickets
                ]
                if remaining_quantity is None:
                    stock.quantity = None
                else:
                    stock.quantity = stock.dnBookedQuantity + remaining_quantity + booking.quantity

                logger.info(
                    "Event tickets successfully booked",
                    extra=log_extra_data,
                )
                histogram_metric_status = "success"
            except Exception as e:
                logger.warning(
                    "Unable to book event tickets",
                    extra={
                        **log_extra_data,
                        "exception_message": str(e),
                        "exception_type": e.__class__.__name__,
                    },
                )
                histogram_metric_status = "failure"
                raise
            finally:
                elapsedseconds = time.time() - start_time
                external_bookings_execution_time_histogram.labels(
                    provider_id=stock.offer.lastProviderId,
                    provider_label=stock.offer.lastProvider.name if stock.offer.lastProvider else None,
                    subcategory_id=stock.offer.subcategoryId,
                    status=histogram_metric_status,
                ).observe(elapsedseconds)

        stock.dnBookedQuantity += booking.quantity
        logger.info(
            "Updating dnBookedQuantity after a successful booking",
            extra={
                "booking_id": booking.id,
                "booking_quantity": booking.quantity,
                "stock_dnBookedQuantity": stock.dnBookedQuantity,
            },
        )

        db.session.add_all((booking, stock))
        db.session.flush()  # to setup relations on `booking` for `add_event()` below.

        if booking.status == models.BookingStatus.USED:
            finance_api.add_event(
                finance_models.FinanceEventMotive.BOOKING_USED,
                booking=booking,
            )
            achievements_api.unlock_achievement(booking)
    return booking


def book_offer(
    beneficiary: users_models.User,
    stock_id: int,
    quantity: int,
) -> models.Booking:
    """
    Return a booking or raise an exception if it's not possible.
    Update a user's credit information on Batch.
    """
    stock = (
        db.session.query(offers_models.Stock)
        .filter_by(id=stock_id)
        .options(
            sa_orm.joinedload(offers_models.Stock.offer)
            .joinedload(offers_models.Offer.venue)
            .joinedload(offerers_models.Venue.offererAddress)
            .joinedload(offerers_models.OffererAddress.address),
            sa_orm.joinedload(offers_models.Stock.offer)
            .joinedload(offers_models.Offer.offererAddress)
            .joinedload(offerers_models.OffererAddress.address),
        )
        .one_or_none()
    )
    if not stock:
        raise offers_exceptions.StockDoesNotExist()

    first_venue_booking = not db.session.query(
        db.session.query(models.Booking).filter(models.Booking.venueId == stock.offer.venueId).exists()
    ).scalar()

    try:
        booking = _book_offer(beneficiary, stock_id, quantity)
    except external_bookings_exceptions.ShowSoldOutException as error:
        offers_api.edit_stock(
            stock,
            quantity=(stock.dnBookedQuantity + error.remainingQuantity),
            editing_provider=stock.offer.lastProvider,
        )
        db.session.commit()
        logger.info(
            "Could not book offer: Event has not enough seats left",
            extra={"offer_id": stock.offer.id, "provider_id": stock.offer.lastProviderId},
        )
        raise
    except external_bookings_exceptions.ShowRemovedException:
        # Event show does not exist anymore on provider side so we delete the stock on our side
        # (can occur with cinema integrations)
        offers_api.delete_stock(stock)
        db.session.commit()
        raise

    trigger_events.track_offer_booked_event(beneficiary.id, stock.offer)
    external_bookings_api.send_booking_notification_to_external_service(booking, BookingAction.BOOK)

    transactional_mails.send_user_new_booking_to_pro_email(booking, first_venue_booking)
    transactional_mails.send_individual_booking_confirmation_email_to_beneficiary(booking)

    search.async_index_offer_ids(
        [stock.offerId],
        reason=IndexationReason.BOOKING_CREATION,
    )

    update_external_user(booking.user)
    update_external_pro(stock.offer.venue.bookingEmail)

    return booking


def cancel_booking_for_finance_incident(booking: models.Booking) -> None:
    """
    What it does :
        - Call _execute_cancel_booking
        - (DB) Update booking stock if the stock was already cancelled on provider side
        - (Log) Log booking cancellation with technical id
        - (Async task) Notify provider (if offer linked to a provider)
        - (Async task) Index offer on Algolia
    """
    log_extra_data = {
        "booking_id": booking.id,
        "reason": models.BookingCancellationReasons.FINANCE_INCIDENT.name,
        "booking_token": booking.token,
        "beneficiary_user_id": booking.user.id,
        "feature": constants.FEATURE_NAME,
        "action": constants.ACTION_CANCEL,
    }
    try:
        _execute_cancel_booking(
            booking=booking,
            reason=models.BookingCancellationReasons.FINANCE_INCIDENT,
            raise_if_error=True,
            cancel_related_finance_event=False,
            cancel_even_if_reimbursed=True,
        )
    except external_bookings_exceptions.ExternalBookingAlreadyCancelledError as error:
        logger.warning(
            "[Core] Booking cancellation failed",
            extra={
                **log_extra_data,
                "exception_class": error.__class__.__name__,
                "exception_message": str(error),
            },
        )
        booking.cancel_booking(
            reason=models.BookingCancellationReasons.FINANCE_INCIDENT,
            cancel_even_if_reimbursed=True,
        )
        if error.remainingQuantity is None:
            booking.stock.quantity = None
        else:
            booking.stock.quantity = booking.stock.dnBookedQuantity + error.remainingQuantity

    logger.info(
        "[Core] Booking has been cancelled",
        extra=log_extra_data,
    )
    external_bookings_api.send_booking_notification_to_external_service(booking, BookingAction.CANCEL)
    on_commit(
        partial(
            search.async_index_offer_ids,
            [booking.stock.offerId],
            reason=IndexationReason.BOOKING_CANCELLATION,
        )
    )


def _cancel_booking(
    booking: models.Booking,
    reason: models.BookingCancellationReasons,
    *,
    cancel_even_if_used: bool = False,
    raise_if_error: bool = False,
    one_side_cancellation: bool = False,
    author_id: int | None = None,
) -> bool:
    """
    TODO (tcoudray-pass, 13/5/25) Refactor this function, what it does:
        - Call _execute_cancel_booking
        - (DB) Update booking stock if the stock was already cancelled on provider side
        - (Log) Log booking cancellation with technical id
        - (Async task) Update user's credit information on Batch
        - (Async task) Notify provider (if offer linked to a provider)
        - (Async task) Update pro information on Brevo
        - (Async task) Index offer on Algolia
    """
    log_extra_data = {
        "booking_id": booking.id,
        "reason": reason.name,
        "booking_token": booking.token,
        "beneficiary_user_id": booking.user.id,
        "feature": constants.FEATURE_NAME,
        "action": constants.ACTION_CANCEL,
    }
    try:
        if not _execute_cancel_booking(
            booking=booking,
            reason=reason,
            cancel_even_if_used=cancel_even_if_used,
            raise_if_error=raise_if_error,
            one_side_cancellation=one_side_cancellation,
            author_id=author_id,
        ):
            return False
    except Exception as error:
        logger.warning(
            "[Core] Booking cancellation failed",
            extra={
                **log_extra_data,
                "exception_class": error.__class__.__name__,
                "exception_message": str(error),
            },
        )
        if isinstance(error, external_bookings_exceptions.ExternalBookingAlreadyCancelledError):
            booking.cancel_booking(
                reason=reason,
                cancel_even_if_used=cancel_even_if_used,
                author_id=author_id,
            )
            if error.remainingQuantity is None:
                booking.stock.quantity = None
            else:
                booking.stock.quantity = booking.stock.dnBookedQuantity + error.remainingQuantity
        elif isinstance(error, external_bookings_exceptions.ExternalBookingException):
            if raise_if_error:
                raise error
        else:
            raise

    # After UPDATE query, objet is refreshed when accessed.
    # Force refresh with joinedload to avoid N+1 queries below.
    booking = (
        db.session.query(models.Booking)
        .filter_by(id=booking.id)
        .options(
            sa_orm.joinedload(models.Booking.externalBookings),
            sa_orm.joinedload(models.Booking.stock, innerjoin=True).joinedload(
                offers_models.Stock.offer, innerjoin=True
            ),
            sa_orm.joinedload(models.Booking.user, innerjoin=True)
            .selectinload(users_models.User.deposits)
            .selectinload(finance_models.Deposit.recredits),
        )
        .one()
    )

    trigger_events.track_booking_cancellation(booking)
    external_bookings_api.send_booking_notification_to_external_service(booking, BookingAction.CANCEL)

    update_external_user(booking.user)
    update_external_pro(booking.venue.bookingEmail)
    on_commit(
        partial(
            search.async_index_offer_ids,
            [booking.stock.offerId],
            reason=IndexationReason.BOOKING_CANCELLATION,
        )
    )

    logger.info(
        "[Core] Booking has been cancelled",
        extra=log_extra_data,
    )
    return True


def _execute_cancel_booking(
    booking: models.Booking,
    reason: models.BookingCancellationReasons,
    *,
    cancel_even_if_used: bool = False,
    cancel_even_if_reimbursed: bool = False,
    cancel_related_finance_event: bool = True,
    raise_if_error: bool = False,
    one_side_cancellation: bool = False,
    author_id: int | None = None,
) -> bool:
    """
    TODO (tcoudray-pass, 13/5/25) Refactor this function: It does not follow our pattern
    What it does:
        - (DB) Update booking object
        - (External Call) Make call to ticketing service if booking.isExternal
        - (DB) Add finance event
        - (DB) Update stock quantity
        - (Check) Check stock quantity is valid
    """
    with transaction():
        with db.session.no_autoflush:
            stock = offers_repository.get_and_lock_stock(stock_id=booking.stockId)
            db.session.refresh(booking)
            logger.info(
                "Cancelling booking...",
                extra={
                    "booking_id": booking.id,
                    "stock_dnBookedQuantity": stock.dnBookedQuantity,
                    "booking_quantity": booking.quantity,
                    "feature": constants.FEATURE_NAME,
                    "action": constants.ACTION_CANCEL,
                },
            )
            try:
                booking.cancel_booking(
                    reason=reason,
                    cancel_even_if_used=cancel_even_if_used,
                    cancel_even_if_reimbursed=cancel_even_if_reimbursed,
                    author_id=author_id,
                )
                db.session.add(booking)
                db.session.flush()

                if cancel_related_finance_event and finance_api.cancel_latest_event(booking):
                    finance_api.add_event(
                        finance_models.FinanceEventMotive.BOOKING_CANCELLED_AFTER_USE,
                        booking=booking,
                    )
                if not one_side_cancellation and booking.isExternal:
                    provider = booking.stock.offer.lastProvider
                    assert provider  # to make mypy happy
                    barcodes = [external_booking.barcode for external_booking in booking.externalBookings]
                    log_extra_data = {
                        "beneficiary_user_id": booking.userId,
                        "booking_id": booking.id,
                        "offer_id": booking.stock.offerId,
                        "provider_id": provider.id,
                        "venue_id": booking.stock.offer.venueId,
                        "feature": "external_bookings",
                        "action": "cancel",
                    }
                    try:
                        start_time = time.time()
                        external_bookings_api.cancel_tickets(barcodes, provider=provider, stock=stock)
                        logger.info(
                            "[Core] Tickets successfully cancelled on provider side",
                            extra=log_extra_data,
                        )
                        histogram_metric_status = "success"
                    except Exception as exc:
                        logger.warning(
                            "[Core] Unable to cancel tickets on provider side",
                            extra={
                                **log_extra_data,
                                "exception_class": exc.__class__.__name__,
                                "exception_message": str(exc),
                            },
                        )
                        histogram_metric_status = "failure"
                        raise
                    finally:
                        elapsedseconds = time.time() - start_time
                        cancel_external_bookings_execution_time_histogram.labels(
                            provider_id=stock.offer.lastProviderId,
                            provider_label=stock.offer.lastProvider.name if stock.offer.lastProvider else None,
                            subcategory_id=stock.offer.subcategoryId,
                            status=histogram_metric_status,
                        ).observe(elapsedseconds)
            except (
                exceptions.BookingIsAlreadyUsed,
                exceptions.BookingIsAlreadyCancelled,
                finance_exceptions.NonCancellablePricingError,
            ) as e:
                if raise_if_error:
                    raise
                if is_managed_transaction():
                    mark_transaction_as_invalid()
                else:
                    db.session.rollback()
                logger.info(
                    "%s: %s",
                    type(e).__name__,
                    str(e),
                    extra={
                        "booking": booking.id,
                        "reason": str(reason),
                    },
                )
                return False

            stock.dnBookedQuantity -= booking.quantity
            if booking.activationCode and stock.quantity:
                stock.quantity -= 1

            db.session.add(booking)
            db.session.add(stock)
            if stock.quantity is not None and stock.quantity < 0:
                if is_managed_transaction():
                    mark_transaction_as_invalid()
                else:
                    db.session.rollback()
                raise ApiErrors(errors={"quantity": "La quantité doit être positive."})

            try:
                if is_managed_transaction():
                    db.session.flush()
                else:
                    db.session.commit()
            except sa_exc.InternalError as exc:
                if is_managed_transaction():
                    mark_transaction_as_invalid()
                else:
                    db.session.rollback()
                if exc.orig and "quantity_too_low" in str(exc.orig):
                    raise ApiErrors(
                        errors={"quantity": "Le stock total ne peut être inférieur au nombre de réservations"}
                    )
                raise
    return True


def _cancel_bookings_from_stock(
    stock: offers_models.Stock,
    reason: models.BookingCancellationReasons,
    one_side_cancellation: bool = False,
    author_id: int | None = None,
) -> list[models.Booking]:
    """
    Cancel multiple bookings and update the users' credit information on Batch.
    Note that this will not reindex the stock.offer in Algolia
    """
    cancelled_bookings: list[models.Booking] = []
    for booking in stock.bookings:
        # Do not make several SQL queries per booking then rollback to savepoint for those which cannot be cancelled.
        # This optimization could avoid timeout in the backoffice when an EAN is rejected with many past bookings.
        if booking.status in (
            models.BookingStatus.PENDING_REIMBURSEMENT,
            models.BookingStatus.REIMBURSED,
            models.BookingStatus.CANCELLED,
        ):
            continue

        cancel_even_if_used = stock.offer.isEvent
        if booking.status == models.BookingStatus.USED and not cancel_even_if_used:
            continue

        if _cancel_booking(
            booking,
            reason,
            cancel_even_if_used=cancel_even_if_used,
            one_side_cancellation=one_side_cancellation,
            author_id=author_id,
        ):
            cancelled_bookings.append(booking)

    return cancelled_bookings


def cancel_booking_by_beneficiary(booking: models.Booking) -> None:
    """
    What it does :
        - (Check) Check booking can be cancelled
        - Call _cancel_booking
        - (Async task) Send email to offerer
    """
    validation.check_booking_can_be_cancelled(booking)
    validation.check_booking_cancellation_limit_date(booking)
    _cancel_booking(booking, models.BookingCancellationReasons.BENEFICIARY, raise_if_error=True)
    transactional_mails.send_booking_cancellation_by_beneficiary_email(booking)
    transactional_mails.send_booking_cancellation_by_beneficiary_to_pro_email(booking)


def cancel_booking_by_offerer(booking: models.Booking) -> None:
    """
    What it does :
        - (Check) Check booking can be cancelled
        - Call _cancel_booking
        - (Async task) Send email to offerer
        - (Async task) Send email to beneficiary
    """
    validation.check_booking_can_be_cancelled(booking)
    validation.check_booking_cancellation_limit_date(booking)
    _cancel_booking(booking, models.BookingCancellationReasons.OFFERER, raise_if_error=True)
    transactional_mails.send_booking_cancellation_by_pro_to_beneficiary_email(booking)
    transactional_mails.send_booking_cancellation_confirmation_by_pro_to_pro_email(booking)
    transactional_notifications.send_cancel_booking_notification(booking_ids=[booking.id])


def cancel_bookings_from_stock_by_offerer(
    stock: offers_models.Stock, author_id: int | None = None, user_connect_as: bool | None = None
) -> list[models.Booking]:
    if user_connect_as:
        cancellation_reason = models.BookingCancellationReasons.OFFERER_CONNECT_AS
    else:
        cancellation_reason = models.BookingCancellationReasons.OFFERER
    return _cancel_bookings_from_stock(stock, cancellation_reason, one_side_cancellation=True, author_id=author_id)


def cancel_bookings_from_rejected_offer(offer: offers_models.Offer) -> list[models.Booking]:
    cancelled_bookings = []
    for stock in offer.stocks:
        cancelled_bookings.extend(
            _cancel_bookings_from_stock(stock, models.BookingCancellationReasons.FRAUD_INAPPROPRIATE)
        )
    logger.info(
        "Cancelled bookings for rejected offer",
        extra={
            "bookings": [b.id for b in cancelled_bookings],
            "offer": offer.id,
        },
    )

    return cancelled_bookings


def cancel_booking_for_fraud(booking: models.Booking, reason: users_constants.SuspensionReason) -> None:
    """
    What it does :
        - (Check) Check booking can be cancelled
        - Call _cancel_booking
        - (Log) Log if success -> duplicate the log in `_cancel_booking` with the additional info
        of the fraud reason
        - (Async task) Send email to offerer (and beneficiary)
    """
    validation.check_booking_can_be_cancelled(booking)
    cancelled = _cancel_booking(
        booking,
        (
            models.BookingCancellationReasons.FRAUD_SUSPICION
            if reason == users_constants.SuspensionReason.FRAUD_SUSPICION
            else models.BookingCancellationReasons.FRAUD
        ),
    )
    if not cancelled:
        return
    logger.info("Cancelled booking for fraud reason", extra={"booking": booking.id, "reason": reason.value})
    transactional_mails.send_booking_cancellation_by_beneficiary_to_pro_email(booking)


def cancel_booking_on_user_requested_account_suspension(booking: models.Booking) -> None:
    """
    What it does :
        - (Check) Check booking can be cancelled
        - Call _cancel_booking
        - (Log) Log if success -> duplicate the log in `_cancel_booking` with the additional info
        of that it was a user-requested account suspension
        - (Async task) Send email to offerer and beneficiary
    """
    validation.check_booking_can_be_cancelled(booking)
    cancelled = _cancel_booking(booking, models.BookingCancellationReasons.BENEFICIARY)
    if not cancelled:
        return
    logger.info(
        "Cancelled booking on user-requested account suspension",
        extra={"booking": booking.id},
    )
    transactional_mails.send_booking_cancellation_by_beneficiary_email(booking)
    transactional_mails.send_booking_cancellation_by_beneficiary_to_pro_email(booking)


def cancel_booking_on_closed_offerer_or_venue(
    booking: models.Booking, reason: models.BookingCancellationReasons, *, author_id: int | None = None
) -> None:
    """
    What it does :
        - (Check) Check booking can be cancelled
        - Call _cancel_booking
        - (DB) Cancel booking uniterally if external cancellation failed or provider is no longer active or valid
        - (Log) Log if success -> duplicate the log in `_cancel_booking` with the additional info
        of that it was a cancellation caused by offerer or venue closing
        - (Async task) Send email to beneficiary only, as pro already received an email
    """
    validation.check_booking_can_be_cancelled(booking)
    try:
        _cancel_booking(booking, reason, raise_if_error=True, author_id=author_id)
    except (external_bookings_exceptions.ExternalBookingException, providers_exceptions.ProviderException) as exc:
        logger.info(
            "API error while cancelling external booking, try to cancel unilaterally",
            extra={"exc": exc, "booking": booking.id},
        )
        _cancel_booking(booking, reason, one_side_cancellation=True, raise_if_error=True, author_id=author_id)

    # exception has been raised if cancellation failed
    logger.info("Cancelled booking on %s", reason.name, extra={"booking": booking.id})
    transactional_mails.send_booking_cancellation_by_pro_to_beneficiary_email(booking)


def mark_as_used(booking: models.Booking, validation_author_type: models.BookingValidationAuthorType) -> None:
    validation.check_is_usable(booking)

    booking.mark_as_used(validation_author_type)

    finance_api.add_event(finance_models.FinanceEventMotive.BOOKING_USED, booking=booking)
    achievements_api.unlock_achievement(booking)

    db.session.flush()

    logger.info(
        "Booking was marked as used",
        extra={"booking_id": booking.id, "feature": "booking", "action": "used"},
        technical_message_id="booking.used",
    )

    update_external_user(booking.user)


def mark_as_used_with_uncancelling(
    booking: models.Booking, validation_author_type: models.BookingValidationAuthorType
) -> None:
    """Mark a booking as used from cancelled status.

    This function should be called only if the booking
    has been cancelled by mistake or fraudulently after the offer was
    retrieved (for example, when a beneficiary retrieved a book from a
    library and then cancelled their booking before the library marked
    it as used).
    """
    # I'm not 100% sure the transaction is required here
    # It is not clear to me whether or not Flask-SQLAlchemy will make
    # a rollback if we raise a validation exception.
    # Since I lock the stock, I really want to make sure the lock is
    # removed ASAP.
    if (
        booking.deposit
        and booking.deposit.expirationDate
        and booking.deposit.expirationDate < date_utils.get_naive_utc_now()
    ):
        raise exceptions.BookingDepositCreditExpired()

    if booking.status == models.BookingStatus.CANCELLED:
        if booking.validated_booking_incident:
            raise exceptions.BookingIsLinkedToValidatedFinanceIncident()
        booking.uncancel_booking_set_used()
        stock = offers_repository.get_and_lock_stock(stock_id=booking.stockId)
        stock.dnBookedQuantity += booking.quantity
        db.session.add(stock)
        db.session.flush()
    booking.validationAuthorType = validation_author_type
    db.session.add(booking)

    finance_api.add_event(
        finance_models.FinanceEventMotive.BOOKING_USED_AFTER_CANCELLATION,
        booking=booking,
    )
    achievements_api.unlock_achievement(booking)

    db.session.flush()
    logger.info("Booking was uncancelled and marked as used", extra={"bookingId": booking.id})

    update_external_user(booking.user)


def mark_as_cancelled(
    booking: models.Booking,
    reason: models.BookingCancellationReasons,
    one_side_cancellation: bool = False,
    author_id: int | None = None,
) -> None:
    """
    A booking can be cancelled only if it has not been cancelled before and if
    it has not been refunded. Since a payment can be retried, it is safer to
    say that a booking with payment, whatever its status, should be considered
    refunded. A used booking without payment can be marked as cancelled by an
    admin user.

    One side cancellation. Mainly to be used from the backoffice. The external provider API
    is not called and the booking is cancelled on our side.
    """
    if booking.status == models.BookingStatus.CANCELLED:
        raise exceptions.BookingIsAlreadyCancelled()

    if finance_repository.has_reimbursement(booking):
        raise exceptions.BookingIsAlreadyRefunded()

    if one_side_cancellation and (
        not models.BookingCancellationReasons.is_from_backoffice(reason)
        or (
            booking.stock.offer.lastProvider
            and booking.stock.offer.lastProvider.localClass not in constants.ONE_SIDE_BOOKINGS_CANCELLATION_PROVIDERS
        )
        or (
            booking.stock.beginningDatetime
            and booking.stock.beginningDatetime < date_utils.get_naive_utc_now() - datetime.timedelta(days=15)
        )
    ):
        raise exceptions.OneSideCancellationForbidden()

    _cancel_booking(
        booking=booking,
        reason=reason,
        cancel_even_if_used=True,
        raise_if_error=True,
        one_side_cancellation=one_side_cancellation,
        author_id=author_id,
    )

    if one_side_cancellation:
        logger.info("External booking cancelled unilaterally", extra={"booking_id": booking.id})
        assert booking.stock.beginningDatetime
        if booking.stock.beginningDatetime < date_utils.get_naive_utc_now():
            transactional_mails.send_booking_cancelled_unilaterally_provider_support_email(booking)
        else:
            transactional_mails.send_booking_cancellation_by_beneficiary_to_pro_email(booking, one_side_cancellation)
    else:
        transactional_mails.send_booking_cancellation_by_beneficiary_to_pro_email(booking)


def mark_as_unused(booking: models.Booking) -> None:
    validation.check_can_be_mark_as_unused(booking)
    finance_api.cancel_latest_event(booking)
    finance_api.add_event(
        finance_models.FinanceEventMotive.BOOKING_UNUSED,
        booking=booking,
    )
    booking.mark_as_unused_set_confirmed()

    db.session.flush()

    logger.info(
        "Booking was marked as unused",
        extra={"booking_id": booking.id, "feature": "booking", "action": "unused"},
        technical_message_id="booking.unused",
    )

    update_external_user(booking.user)
    update_external_pro(booking.venue.bookingEmail)


def compute_booking_cancellation_limit_date(
    event_beginning: datetime.datetime | None, booking_date: datetime.datetime
) -> datetime.datetime | None:
    if event_beginning is None:
        return None

    event_beginning = serialization_utils.as_utc_without_timezone(event_beginning)
    before_event_cancellation_date = event_beginning - constants.CONFIRM_BOOKING_BEFORE_EVENT_DELAY
    after_booking_cancellation_date = booking_date + constants.CONFIRM_BOOKING_AFTER_CREATION_DELAY

    earliest_cancellation_date = min(before_event_cancellation_date, after_booking_cancellation_date)

    return max(earliest_cancellation_date, booking_date)


def update_cancellation_limit_dates(
    bookings_to_update: list[models.Booking], new_beginning_datetime: datetime.datetime
) -> list[models.Booking]:
    for booking in bookings_to_update:
        booking.cancellationLimitDate = _compute_edition_cancellation_limit_date(
            event_beginning=new_beginning_datetime,
            edition_date=date_utils.get_naive_utc_now(),
        )
    db.session.add_all(bookings_to_update)
    db.session.flush()
    return bookings_to_update


def _compute_edition_cancellation_limit_date(
    event_beginning: datetime.datetime, edition_date: datetime.datetime
) -> datetime.datetime:
    after_edition_cancellation_date = edition_date + constants.CONFIRM_BOOKING_AFTER_CREATION_DELAY
    return min(event_beginning, after_edition_cancellation_date)


def recompute_dnBookedQuantity(stock_ids: list[int]) -> None:
    """
    Changes are not committed within this function, use db.session.commit() if necessary.
    """
    query = f"""
      WITH bookings_per_stock AS (
        SELECT
          stock.id AS stock_id,
          COALESCE(SUM(booking.quantity), 0) AS total_bookings
        FROM stock
        -- The `NOT status CANCELLED` condition MUST be part of the JOIN.
        -- If it were part of the WHERE clause, that would exclude
        -- stocks that only have cancelled bookings.
        LEFT OUTER JOIN booking
          ON booking."stockId" = stock.id
          AND booking.status != '{models.BookingStatus.CANCELLED.value}'
        WHERE stock.id IN :stock_ids
        GROUP BY stock.id
      )
      UPDATE stock
      SET "dnBookedQuantity" = bookings_per_stock.total_bookings
      FROM bookings_per_stock
      WHERE stock.id = bookings_per_stock.stock_id
    """
    db.session.execute(sa.text(query), {"stock_ids": tuple(stock_ids)})


def auto_mark_as_used_after_event() -> None:
    """Automatically mark as used bookings that correspond to events that
    have happened (with a delay).
    """
    if not FeatureToggle.UPDATE_BOOKING_USED.is_active():
        raise ValueError("This function is behind a deactivated feature flag.")

    now = date_utils.get_naive_utc_now()
    threshold = now - constants.AUTO_USE_AFTER_EVENT_TIME_DELAY

    # Revisit with SQLAlchemy 2.
    #
    # I tried to update and select bookings in a single query, like this:
    #     WITH updated AS (
    #       UPDATE booking
    #       SET "dateUsed" = :now, status = 'USED'
    #       FROM stock WHERE ...
    #       RETURNING booking.id
    #     )
    #     SELECT ... FROM booking JOIN ...
    #     WHERE booking.id IN (select id from updated)
    #
    # In SQLAlchemy:
    #     individual_updated = (
    #         sa.update(models.Booking)
    #         .returning(models.Booking.id)
    #         .where(
    #             models.Booking.status == models.BookingStatus.CONFIRMED,
    #             models.Booking.stockId == offers_models.Stock.id,
    #             offers_models.Stock.beginningDatetime < threshold,
    #         )
    #         .values(dateUsed=now, status=models.BookingStatus.USED)
    #     )
    #     individual_select = sa.select(models.Booking).options(
    #         sa_orm.joinedload(models.Booking.stock, innerjoin=True),
    #         sa_orm.joinedload(models.Booking.venue, innerjoin=True),
    #     )
    #     individual_bookings = db.session.execute(
    #         individual_select.where(models.Booking.id.in_(sa.select([individual_updated.cte(name="updated").c.id]))),
    #         execution_options={"synchronize_session": True},
    #     )
    #
    # But it does not work: the SELECT part does not see updated
    # columns (and here we need to see the newly set value of
    # `dateUsed`, otherwise `finance.api.add_event()` raises an
    # error).
    #
    # I think that it might be possible to make it work by using
    # `returning(models.Booking)` instead of `returning(models.Booking.id)`, and
    # joining related tables. SQLAlchemy would know that what it gets
    # from the CTE must be used to populate `models.Booking` objects.
    # However, this is only possible in SQLAlchemy 2.

    # Individual bookings: update and add a finance event for each one.
    db.session.execute(
        sa.update(models.Booking)
        .where(
            models.Booking.status == models.BookingStatus.CONFIRMED,
            models.Booking.stockId == offers_models.Stock.id,
            offers_models.Stock.beginningDatetime < threshold,
        )
        .values(
            dateUsed=now, status=models.BookingStatus.USED, validationAuthorType=models.BookingValidationAuthorType.AUTO
        ),
        execution_options={"synchronize_session": False},
    )
    # `dateUsed` is precise enough that it's very unlikely to get a
    # booking that was marked as used from another channel (and that
    # would already have an event). If it happened, `add_event` would
    # fail because of the PostgreSQL partially unique constraint on
    # `bookingId`.
    individual_bookings = (
        db.session.query(models.Booking)
        .filter_by(dateUsed=now)
        .options(
            sa_orm.joinedload(models.Booking.stock, innerjoin=True).joinedload(offers_models.Stock.offer),
            sa_orm.joinedload(models.Booking.venue, innerjoin=True),
            sa_orm.joinedload(models.Booking.user).selectinload(users_models.User.achievements),
        )
    )
    n_individual_bookings_updated = 0
    for booking in individual_bookings:
        finance_api.add_event(
            finance_models.FinanceEventMotive.BOOKING_USED,
            booking=booking,
        )
        achievements_api.unlock_achievement(booking)
        n_individual_bookings_updated += 1

    # Collective bookings: update and add a finance event for each
    # one. We do the same as above, except that we add a log for data
    # analysis.
    db.session.execute(
        sa.update(educational_models.CollectiveBooking)
        .where(
            educational_models.CollectiveBooking.status == educational_models.CollectiveBookingStatus.CONFIRMED,
            educational_models.CollectiveBooking.collectiveStockId == educational_models.CollectiveStock.id,
            educational_models.CollectiveStock.endDatetime < threshold,
        )
        .values(dateUsed=now, status=educational_models.CollectiveBookingStatus.USED),
        execution_options={"synchronize_session": False},
    )
    collective_bookings = (
        db.session.query(educational_models.CollectiveBooking)
        .filter_by(dateUsed=now)
        .options(
            sa_orm.joinedload(educational_models.CollectiveBooking.collectiveStock, innerjoin=True),
            sa_orm.joinedload(educational_models.CollectiveBooking.venue, innerjoin=True),
        )
    )
    n_collective_bookings_updated = 0
    for collective_booking in collective_bookings:
        finance_api.add_event(
            finance_models.FinanceEventMotive.BOOKING_USED,
            booking=collective_booking,
        )
        n_collective_bookings_updated += 1
        educational_utils.log_information_for_data_purpose(
            event_name="BookingUsed",
            extra_data={"bookingId": collective_booking.id, "stockId": collective_booking.collectiveStockId},
            uai=None,
            user_role=None,
        )

    db.session.commit()

    logger.info(
        "Automatically marked bookings as used after event",
        extra={
            "dateUsed": now,
            "individualBookingsUpdatedCount": n_individual_bookings_updated,
            "collectiveBookingsUpdatedCount": n_collective_bookings_updated,
        },
    )


def get_individual_bookings_from_stock(
    stock_id: int,
) -> typing.Generator[sa.Row[tuple[int, int]]]:
    query = (
        db.session.query(
            models.Booking.id,
            models.Booking.userId,
        )
        .filter(
            models.Booking.stockId == stock_id,
            models.Booking.status != models.BookingStatus.CANCELLED,
        )
        .distinct()
    )
    yield from query.yield_per(1_000)


def archive_old_bookings() -> None:
    date_condition = models.Booking.dateCreated < date_utils.get_naive_utc_now() - constants.ARCHIVE_DELAY

    query_old_booking_ids = (
        db.session.query(models.Booking)
        .join(models.Booking.stock)
        .join(offers_models.Stock.offer)
        .join(models.Booking.activationCode)
        .filter(date_condition)
        .filter(
            offers_models.Offer.hasUrl,
            offers_models.ActivationCode.id.is_not(None),
        )
        .with_entities(models.Booking.id)
        .union(
            db.session.query(models.Booking)
            .join(models.Booking.stock)
            .join(offers_models.Stock.offer)
            .filter(date_condition)
            .filter(models.Booking.display_even_if_used)
            .with_entities(models.Booking.id)
        )
    )

    number_updated = (
        db.session.query(models.Booking)
        .filter(models.Booking.id.in_(query_old_booking_ids))
        .update(
            {"displayAsEnded": True},
            synchronize_session=False,
        )
    )
    db.session.commit()

    logger.info(
        "Old activation code bookings archived (displayAsEnded=True)",
        extra={
            "archivedBookings": number_updated,
        },
    )


def handle_expired_individual_bookings() -> None:
    logger.info("[handle_expired_individual_bookings] Start")

    try:
        _cancel_expired_individual_bookings()
    except Exception as e:
        logger.exception("Error in cancel_expired_individual_bookings : %s", e)
        return

    try:
        with atomic():
            _notify_users_of_expired_individual_bookings()
    except Exception as e:
        logger.exception("Error in notify_users_of_expired_individual_bookings : %s", e)

    try:
        with atomic():
            _notify_offerers_of_expired_individual_bookings()
    except Exception as e:
        logger.exception("Error in notify_offerers_of_expired_individual_bookings : %s", e)

    logger.info("[handle_expired_individual_bookings] End")


def _cancel_expired_individual_bookings(batch_size: int = 500) -> None:
    if is_managed_transaction():
        warnings.warn(
            "Don't use _cancel_expired_individual_bookings in atomic bloc - it may hold locks for a while",
            RuntimeWarning,
        )
    expiring_individual_bookings_query = repository.find_expiring_individual_bookings_query()
    expiring_booking_ids = [b[0] for b in expiring_individual_bookings_query.with_entities(models.Booking.id).all()]

    logger.info("[cancel_expired_bookings] %d expiring bookings to cancel", len(expiring_booking_ids))

    # we flush here to make sure there is no unexpected objects in SQLA cache before the update,
    # as we use synchronize_session=False
    db.session.flush()

    start_index = 0
    updated_total = 0

    while start_index < len(expiring_booking_ids):
        with atomic():
            booking_ids_to_update = expiring_booking_ids[start_index : start_index + batch_size]
            updated = (
                db.session.query(models.Booking)
                .filter(models.Booking.id.in_(booking_ids_to_update))
                .update(
                    {
                        "status": models.BookingStatus.CANCELLED,
                        "cancellationReason": models.BookingCancellationReasons.EXPIRED,
                        "cancellationDate": date_utils.get_naive_utc_now(),
                    },
                    synchronize_session=False,
                )
            )
            # Recompute denormalized stock quantity
            stocks_to_recompute = [
                row[0]
                for row in db.session.query(models.Booking.stockId)
                .filter(models.Booking.id.in_(booking_ids_to_update))
                .distinct()
                .all()
            ]
            recompute_dnBookedQuantity(stocks_to_recompute)

        updated_total += updated

        logger.info(
            "[cancel_expired_bookings] %d Bookings have been cancelled in this batch",
            updated,
        )

        start_index += batch_size

    logger.info("[cancel_expired_bookings] %d Bookings have been cancelled", updated_total)


def _notify_users_of_expired_individual_bookings(expired_on: datetime.date | None = None) -> None:
    expired_on = expired_on or datetime.date.today()

    logger.info("[notify_users_of_expired_bookings] Start")
    user_ids = repository.find_user_ids_with_expired_individual_bookings(expired_on)
    notified_users_str = []
    for user_id in user_ids:
        user = db.session.get(users_models.User, user_id)
        assert user  # helps mypy
        transactional_mails.send_expired_bookings_to_beneficiary_email(
            user,
            repository.get_expired_individual_bookings_for_user(user),
        )
        notified_users_str.append(user.id)

    logger.info(
        "[notify_users_of_expired_bookings] %d Users have been notified: %s",
        len(notified_users_str),
        notified_users_str,
    )


def _notify_offerers_of_expired_individual_bookings(expired_on: datetime.date | None = None) -> None:
    expired_on = expired_on or datetime.date.today()
    logger.info("[notify_offerers_of_expired_bookings] Start")

    expired_individual_bookings_grouped_by_offerer = {
        offerer: list(bookings)
        for offerer, bookings in groupby(
            repository.find_expired_individual_bookings_ordered_by_offerer(expired_on),
            attrgetter("offerer"),
        )
    }

    notified_offerers = []

    for offerer, bookings in expired_individual_bookings_grouped_by_offerer.items():
        transactional_mails.send_bookings_expiration_to_pro_email(bookings)
        notified_offerers.append(offerer)

    logger.info(
        "[notify_users_of_expired_individual_bookings] %d Offerers have been notified: %s",
        len(notified_offerers),
        notified_offerers,
    )


def cancel_unstored_external_bookings() -> None:
    """
    Cancel external bookings if we don't have a corresponding Booking object on our side.
        When a user wants to book an offer that can be booked by an external partner, we first request a booking
        from the partner, and then we try to create a Booking in our database.
        If the second action fails, we need to request the partner to cancel the booking on their side. To do that,
        we push the information to a Redis queue, and regularly check whether we have a corresponding Booking.
    To avoid cancel external bookings in process of pass culture booking, we check if the barcode has an age of 1 min
    in the queue, if it doesn't it will be enqueued again and wait for the next time.
    """
    while True:
        external_booking_info = queue.pop_from_queue(constants.REDIS_EXTERNAL_BOOKINGS_NAME)
        if not external_booking_info:
            break
        if (
            date_utils.get_naive_utc_now().timestamp() - external_booking_info["timestamp"]
            < constants.EXTERNAL_BOOKINGS_MINIMUM_ITEM_AGE_IN_QUEUE
        ):
            queue.add_to_queue(
                constants.REDIS_EXTERNAL_BOOKINGS_NAME,
                external_booking_info,
                at_head=True,
            )
            break

        barcode = external_booking_info["barcode"]
        external_bookings = db.session.query(models.ExternalBooking).filter_by(barcode=barcode).all()
        if not external_bookings:
            booking_type = external_booking_info.get("booking_type")
            if booking_type == constants.RedisExternalBookingType.EVENT:
                provider_id = external_booking_info["cancel_event_info"]["provider_id"]
                provider = providers_repository.get_active_provider_by_id(provider_id)
                stock_id = external_booking_info["cancel_event_info"]["stock_id"]
                stock = db.session.query(offers_models.Stock).filter_by(id=stock_id).one_or_none()
                if not stock or not provider:
                    logger.error("Couldn't find stock or provider for external booking", extra=external_booking_info)
                    raise external_bookings_exceptions.ExternalBookingException(
                        "Error while canceling unstored ticket. Barcode: ",
                        str(barcode),
                    )
                venue_provider = providers_repository.get_venue_provider_by_venue_and_provider_ids(
                    stock.offer.venueId, provider.id
                )
                external_bookings_api.cancel_event_ticket(provider, stock, [barcode], False, venue_provider)
            else:
                venue_id = int(external_booking_info["venue_id"])
                external_bookings_api.cancel_cinema_ticket(venue_id, [barcode])


def cancel_ems_external_bookings() -> None:
    EMS_DEADLINE_BEFORE_CANCELLING = 90
    redis_client = get_redis_client()
    ems_queue = EMS_EXTERNAL_BOOKINGS_TO_CANCEL

    while redis_client.llen(ems_queue) > 0:
        element = redis_client.rpop(ems_queue)
        assert isinstance(element, str)
        booking_to_cancel = json.loads(element)
        cinema_id, token, timestamp = (
            booking_to_cancel["cinema_id"],
            booking_to_cancel["token"],
            booking_to_cancel["timestamp"],
        )

        if timestamp + EMS_DEADLINE_BEFORE_CANCELLING > date_utils.get_naive_utc_now().timestamp():
            # This is the oldest booking to cancel we have in the queue and its too recent.
            redis_client.rpush(ems_queue, json.dumps(booking_to_cancel))
            return

        client = EMSAPIClient(cinema_id=cinema_id)
        try:
            tickets = client.get_ticket(token)
        except EMSAPIException as exc:
            logger.info(
                "Fail to fetch the external booking informations with exception: %s",
                str(exc),
                extra={"token": token, "cinema_id": cinema_id},
            )
            continue

        try:
            client.cancel_booking_with_tickets(tickets)
        except (requests_exceptions.ReadTimeout, requests_exceptions.Timeout):
            logger.info(
                "Fail to cancel external booking due to timeout", extra={"token": token, "cinema_id": cinema_id}
            )
        except EMSAPIException as exc:
            logger.info(
                "Fail to cancel external booking due to EMSAPIException: %s",
                str(exc),
                extra={"token": token, "cinema_id": cinema_id},
            )


def is_external_event_booking_visible(offer: offers_models.Offer, stock: offers_models.Stock) -> bool:
    if offer.withdrawalType == offers_models.WithdrawalTypeEnum.IN_APP and stock.beginningDatetime:
        delta = stock.beginningDatetime - date_utils.get_naive_utc_now()
        return delta.total_seconds() < NUMBER_SECONDS_HIDE_QR_CODE
    return True


def is_voucher_displayed(offer: offers_models.Offer, isExternal: bool) -> bool:
    if offer.subcategoryId == SEANCE_CINE.id:
        return not isExternal

    return not offer.isEvent


def has_email_been_sent(stock: offers_models.Stock, withdrawal_delay: int | None) -> bool:
    if withdrawal_delay and stock.beginningDatetime:
        delta = stock.beginningDatetime - date_utils.get_naive_utc_now()
        return delta.total_seconds() < withdrawal_delay
    return False


def move_booking(booking: models.Booking, destination_venue_id: int) -> None:
    if booking.isCancelled:
        raise exceptions.BookingIsCancelled()

    if finance_repository.has_reimbursement(booking):
        raise exceptions.BookingIsAlreadyRefunded()

    source_booking_email = booking.venue.bookingEmail

    destination_venue = (
        db.session.query(offerers_models.Venue)
        .join(offerers_models.Venue.managingOfferer)
        .filter(
            offerers_models.Venue.id == destination_venue_id,
            offerers_models.Venue.state.is_distinct_from(offerers_models.VenueState.CLOSED),
            offerers_models.Offerer.isValidated,
            offerers_models.Offerer.isActive.is_(True),
        )
        .one_or_none()
    )

    if not destination_venue:
        raise exceptions.VenueIsNotActive()

    logger.info(
        "Move individual booking",
        extra={
            "booking_id": booking.id,
            "token": booking.token,
            "status": booking.status.value,
            "offerer_id": booking.offererId,
            "venue_id": booking.venueId,
            "new_offerer_id": destination_venue.managingOffererId,
            "new_venue_id": destination_venue_id,
        },
    )

    booking.offererId = destination_venue.managingOffererId
    booking.venueId = destination_venue_id

    pricing = db.session.query(finance_models.Pricing).filter_by(bookingId=booking.id).one_or_none()
    if pricing:
        db.session.query(finance_models.PricingLine).filter_by(pricingId=pricing.id).delete(synchronize_session=False)
        db.session.delete(pricing)

    finance_event = (
        db.session.query(finance_models.FinanceEvent)
        .filter(
            finance_models.FinanceEvent.bookingId == booking.id,
            finance_models.FinanceEvent.status.in_(finance_models.CANCELLABLE_FINANCE_EVENT_STATUSES),
        )
        .one_or_none()
    )
    if finance_event:
        finance_event.venueId = destination_venue.id
        new_pricing_point_id = destination_venue.current_pricing_point_id
        finance_event.pricingPointId = new_pricing_point_id
        if new_pricing_point_id:
            finance_event.status = finance_models.FinanceEventStatus.READY
            # pricingOrderingDate can be reset to NOW -- agreed by accountant.
            finance_event.pricingOrderingDate = date_utils.get_naive_utc_now()
        else:
            finance_event.status = finance_models.FinanceEventStatus.PENDING
            finance_event.pricingOrderingDate = None
        db.session.add(finance_event)

    db.session.flush()

    update_external_pro(source_booking_email)
    update_external_pro(destination_venue.bookingEmail)


def _get_booking_extra_data(booking: models.Booking) -> dict[str, str | int]:
    return {
        "token": booking.token,
        "booking_id": booking.id,
        "stock_id": booking.stockId,
        "offer_id": booking.stock.offerId,
    }


# error logs
def log_validation_error(target_logger: logging.Logger, booking: models.Booking, exception: Exception) -> None:
    booking_extra_data = _get_booking_extra_data(booking)
    booking_extra_data["feature"] = constants.FEATURE_NAME
    booking_extra_data["action"] = constants.ACTION_USED
    booking_extra_data["expection"] = exception.__class__.__name__
    target_logger.warning("Booking validation failed", extra=booking_extra_data)


def log_booking_to_validate_not_found_error(target_logger: logging.Logger, token: str) -> None:
    target_logger.warning(
        "Booking not found",
        extra={"feature": constants.FEATURE_NAME, "action": constants.ACTION_USED, "token": token},
    )


def log_used_cancellation_error(target_logger: logging.Logger, booking: models.Booking, exception: Exception) -> None:
    booking_extra_data = _get_booking_extra_data(booking)
    booking_extra_data["feature"] = constants.FEATURE_NAME
    booking_extra_data["action"] = constants.ACTION_UNUSED
    booking_extra_data["expection"] = exception.__class__.__name__
    target_logger.warning("Booking validation cancellation failed", extra=booking_extra_data)


# success logs
def log_validation_success(target_logger: logging.Logger, booking: models.Booking) -> None:
    booking_extra_data = _get_booking_extra_data(booking)
    booking_extra_data["feature"] = constants.FEATURE_NAME
    booking_extra_data["action"] = constants.ACTION_USED
    target_logger.info("Booking successfully validated", extra=booking_extra_data)


def log_used_cancellation_success(target_logger: logging.Logger, booking: models.Booking) -> None:
    booking_extra_data = _get_booking_extra_data(booking)
    booking_extra_data["feature"] = constants.FEATURE_NAME
    booking_extra_data["action"] = constants.ACTION_UNUSED
    target_logger.info("Booking validation successfully canceled", extra=booking_extra_data)
