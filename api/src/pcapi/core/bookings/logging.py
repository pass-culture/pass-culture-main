import logging

from . import models


FEATURE_NAME = "bookings"

# list of action available for this feature (for logging purposes)
# pro / provider action
ACTION_USED = "used"
ACTION_UNUSED = "unused"
# beneficiary action
ACTION_BOOK = "book"
ACTION_CANCEL = "cancel"


# error logs
def log_validation_error(target_logger: logging.Logger, booking: models.Booking, exception: Exception) -> None:
    booking_extra_data = _get_booking_extra_data(booking)
    booking_extra_data["feature"] = FEATURE_NAME
    booking_extra_data["action"] = ACTION_USED
    booking_extra_data["expection_class"] = type(exception).__name__
    booking_extra_data["expection_message"] = str(exception)
    target_logger.warning("Booking validation failed", extra=booking_extra_data)


def log_booking_to_validate_not_found_error(target_logger: logging.Logger, token: str) -> None:
    target_logger.warning(
        "Booking not found",
        extra={"feature": FEATURE_NAME, "action": ACTION_USED, "token": token},
    )


def log_used_cancellation_error(target_logger: logging.Logger, booking: models.Booking, exception: Exception) -> None:
    booking_extra_data = _get_booking_extra_data(booking)
    booking_extra_data["feature"] = FEATURE_NAME
    booking_extra_data["action"] = ACTION_UNUSED
    booking_extra_data["expection_class"] = type(exception).__name__
    booking_extra_data["expection_message"] = str(exception)
    target_logger.warning("Booking validation cancellation failed", extra=booking_extra_data)


# success logs
def log_validation_success(target_logger: logging.Logger, booking: models.Booking) -> None:
    booking_extra_data = _get_booking_extra_data(booking)
    booking_extra_data["feature"] = FEATURE_NAME
    booking_extra_data["action"] = ACTION_USED
    target_logger.info("Booking successfully validated", extra=booking_extra_data)


def log_used_cancellation_success(target_logger: logging.Logger, booking: models.Booking) -> None:
    booking_extra_data = _get_booking_extra_data(booking)
    booking_extra_data["feature"] = FEATURE_NAME
    booking_extra_data["action"] = ACTION_UNUSED
    target_logger.info("Booking validation successfully canceled", extra=booking_extra_data)


def _get_booking_extra_data(booking: models.Booking) -> dict[str, str | int]:
    return {
        "token": booking.token,
        "booking_id": booking.id,
        "stock_id": booking.stockId,
        "offer_id": booking.stock.offerId,
    }
