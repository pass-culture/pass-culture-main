import logging

from pcapi.core.users import models as users_models


FEATURE_NAME = "auth"
ACTION_SIGN_IN = "sign_in"


def log_basic_signin_success(
    target_logger: logging.Logger,
    *,
    user: users_models.User,
    api_version: str = "v1",
) -> None:
    target_logger.info(
        "User signed in successfully",
        extra={
            "feature": FEATURE_NAME,
            "action": ACTION_SIGN_IN,
            "user_id": user.id,
            "api_version": api_version,
            "auth_type": "basic",
            # legacy fields
            "avoid_current_user": True,
            "success": True,
        },
        technical_message_id="users.login",  # legacy
    )


def log_basic_signin_error(
    target_logger: logging.Logger,
    *,
    email: str,
    exception: Exception,
    api_version: str = "v1",
) -> None:
    target_logger.warning(
        "User failed to sign in",
        extra={
            "feature": FEATURE_NAME,
            "action": ACTION_SIGN_IN,
            "identifier": email,
            "expection_class": type(exception).__name__,
            "expection_message": str(exception),
            "api_version": api_version,
            "auth_type": "basic",
            # legacy fields
            "avoid_current_user": True,
            "success": False,
        },
        technical_message_id="users.login",  # legacy
    )
