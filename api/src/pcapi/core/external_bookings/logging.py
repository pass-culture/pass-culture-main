import logging

from pcapi.core.bookings import models as bookings_models
from pcapi.core.offers import models as offers_models


FEATURE_NAME = "external_bookings"
ACTION_BOOK = "book"
ACTION_CANCEL = "cancel"


# error logs
def log_booking_error(
    target_logger: logging.Logger,
    *,
    stock: offers_models.Stock,
    booking: bookings_models.Booking,
    exception: Exception,
) -> None:
    extra_data = _get_extra_data(stock, booking)
    extra_data["feature"] = FEATURE_NAME
    extra_data["action"] = ACTION_BOOK
    extra_data["expection_class"] = type(exception).__name__
    extra_data["expection_message"] = str(exception)
    target_logger.warning(
        "External booking failed",
        extra=extra_data,
        technical_message_id="providers.external.booking",  # legacy
    )


def log_cancel_error(
    target_logger: logging.Logger,
    *,
    stock: offers_models.Stock,
    booking: bookings_models.Booking,
    exception: Exception,
) -> None:
    extra_data = _get_extra_data(stock, booking)
    extra_data["feature"] = FEATURE_NAME
    extra_data["action"] = ACTION_CANCEL
    extra_data["expection_class"] = type(exception).__name__
    extra_data["expection_message"] = str(exception)
    target_logger.warning("External booking cancellation failed", extra=extra_data)


# success logs
def log_booking_success(
    target_logger: logging.Logger,
    *,
    stock: offers_models.Stock,
    booking: bookings_models.Booking,
) -> None:
    extra_data = _get_extra_data(stock, booking)
    extra_data["feature"] = FEATURE_NAME
    extra_data["action"] = ACTION_BOOK
    target_logger.info(
        "External booking succeeded",
        extra=extra_data,
        technical_message_id="providers.external.booking",  # legacy
    )


def log_cancel_success(
    target_logger: logging.Logger,
    *,
    stock: offers_models.Stock,
    booking: bookings_models.Booking,
) -> None:
    extra_data = _get_extra_data(stock, booking)
    extra_data["feature"] = FEATURE_NAME
    extra_data["action"] = ACTION_BOOK
    target_logger.info("External booking cancellation succeeded", extra=extra_data)


def _get_extra_data(stock: offers_models.Stock, booking: bookings_models.Booking) -> dict:
    return {
        "provider_id": stock.offer.lastProviderId,
        "venue_id": stock.offer.venueId,
        "offer_id": stock.offerId,
        "stock_id": stock.id,
        "stock_id_at_providers": stock.idAtProviders,
        "booking_quantity": booking.quantity,
        "booking_id": booking.id,
    }
