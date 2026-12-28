import enum
import logging

from pcapi.core.users import models as users_models


FEATURE_NAME = "auth"
ACTION_SIGN_IN = "sign_in"


class AuthType(enum.StrEnum):
    BASIC = "basic"
    MFA = "mfa"
    SSO = "sso"


class MFAStep(enum.StrEnum):
    CREDENTIALS_CHECK = "credentials_check"
    OTP_CHALLENGE = "otp_challenge"
    OTP_RESPONSE = "otp_response"


############### Success logs
# basic sign in
def log_basic_signin_success(logger: logging.Logger, *, user: users_models.User, api_version: str = "v1") -> None:
    extra = _get_success_extra_dict(user.id, api_version)
    extra["auth_type"] = AuthType.BASIC
    # technical_message_id is legacy
    logger.info("User signed in successfully", extra=extra, technical_message_id="users.login")


# MFA
def log_mfa_credentials_check_success(logger: logging.Logger, *, user_id: int, api_version: str) -> None:
    extra = _get_success_extra_dict(user_id, api_version)
    extra["auth_type"] = AuthType.MFA
    extra["step"] = MFAStep.CREDENTIALS_CHECK
    # technical_message_id is legacy
    logger.info("User credentials check successful (1/3)", extra=extra, technical_message_id="users.login")


def log_mfa_otp_challenge_success(logger: logging.Logger, *, user_id: int, api_version: str) -> None:
    extra = _get_success_extra_dict(user_id, api_version)
    extra["auth_type"] = AuthType.MFA
    extra["step"] = MFAStep.OTP_CHALLENGE
    # technical_message_id is legacy
    logger.info("OTP challenge successful (2/3)", extra=extra, technical_message_id="users.login")


def log_mfa_otp_response_success(logger: logging.Logger, *, user_id: int, api_version: str) -> None:
    extra = _get_success_extra_dict(user_id, api_version)
    extra["auth_type"] = AuthType.MFA
    extra["step"] = MFAStep.OTP_RESPONSE
    # technical_message_id is legacy
    logger.info(
        "User signed in successfully - OTP response successful (3/3)", extra=extra, technical_message_id="users.login"
    )


# SSO
def log_sso_sigin_success(logger: logging.Logger, *, user_id: int, api_version: str, sso_provider: str) -> None:
    extra = _get_success_extra_dict(user_id, api_version)
    extra["auth_type"] = AuthType.SSO
    extra["sso_provider"] = sso_provider
    # technical_message_id is legacy
    logger.info(
        "User signed in successfully",
        extra=extra,
        technical_message_id=f"users.login.sso.{sso_provider}",
    )


############### Error logs
# basic sign in
def log_basic_signin_error(logger: logging.Logger, *, email: str, exception: Exception, api_version: str) -> None:
    extra = _get_failure_extra_dict(api_version, exception)
    extra["identifier"] = email
    extra["auth_type"] = AuthType.BASIC
    # technical_message_id is legacy
    logger.warning("User failed to sign in", extra=extra, technical_message_id="users.login")


# MFA
def log_mfa_credentials_check_error(
    logger: logging.Logger, *, email: str, exception: Exception, api_version: str
) -> None:
    extra = _get_failure_extra_dict(api_version, exception)
    extra["identifier"] = email
    extra["auth_type"] = AuthType.MFA
    extra["step"] = MFAStep.CREDENTIALS_CHECK
    # technical_message_id is legacy
    logger.warning("User failed to sign in", extra=extra, technical_message_id="users.login")


def log_mfa_otp_challenge_error(
    logger: logging.Logger, *, user_id: int | None, exception: Exception, api_version: str
) -> None:
    extra = _get_failure_extra_dict(api_version, exception)
    extra["user_id"] = user_id
    extra["auth_type"] = AuthType.MFA
    extra["step"] = MFAStep.OTP_CHALLENGE
    # technical_message_id is legacy
    logger.warning("User failed to sign in", extra=extra, technical_message_id="users.login")


def log_mfa_otp_response_error(
    logger: logging.Logger, *, user_id: int | None, exception: Exception, api_version: str
) -> None:
    extra = _get_failure_extra_dict(api_version, exception)
    extra["user_id"] = user_id
    extra["auth_type"] = AuthType.MFA
    extra["step"] = MFAStep.OTP_RESPONSE
    # technical_message_id is legacy
    logger.warning("User failed to sign in", extra=extra, technical_message_id="users.login")


# SSO
def log_sso_email_not_verified_error(
    logger: logging.Logger, *, email: str | None, api_version: str, sso_provider: str
) -> None:
    extra = _get_failure_extra_dict(api_version)
    extra["auth_type"] = AuthType.SSO
    extra["email"] = email
    logger.warning(
        "User failed to sign in : email not verified",
        extra=extra,
        technical_message_id=f"users.login.sso.{sso_provider}",
    )


def log_sso_no_matching_email_error(
    logger: logging.Logger, *, email: str | None, api_version: str, sso_provider: str
) -> None:
    extra = _get_failure_extra_dict(api_version)
    extra["auth_type"] = AuthType.SSO
    extra["email"] = email
    logger.warning(
        "Successful SSO authentication but no matching email found, sending account creation token",
        extra=extra,
        technical_message_id=f"users.login.sso.{sso_provider}",
    )


def log_sso_invalid_user_state_error(
    logger: logging.Logger,
    *,
    user_id: int,
    account_state: users_models.AccountState,
    api_version: str,
    sso_provider: str,
) -> None:
    extra = _get_failure_extra_dict(api_version)
    extra["auth_type"] = AuthType.SSO
    extra["user_id"] = user_id
    extra["account_state"] = account_state
    logger.warning(
        "SSO access denied: account state is not allowed",
        extra=extra,
        technical_message_id=f"users.login.sso.{sso_provider}",
    )


############### helpers
def _get_success_extra_dict(user_id: int, api_version: str) -> dict:
    return {
        "feature": FEATURE_NAME,
        "action": ACTION_SIGN_IN,
        "user_id": user_id,
        "api_version": api_version,
        # legacy fields
        "avoid_current_user": True,
        "success": True,
    }


def _get_failure_extra_dict(api_version: str, exception: Exception | None = None) -> dict:
    extra = {
        "feature": FEATURE_NAME,
        "action": ACTION_SIGN_IN,
        "api_version": api_version,
        # legacy fields
        "avoid_current_user": True,
        "success": False,
    }

    if exception:
        extra["expection_class"] = type(exception).__name__
        extra["expection_message"] = str(exception)

    return extra
