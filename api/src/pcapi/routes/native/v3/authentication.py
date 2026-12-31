import logging

import flask

from pcapi.connectors import api_recaptcha
from pcapi.core.auth import exceptions as auth_exceptions
from pcapi.core.auth import logging as auth_logging
from pcapi.core.auth import mfa_api
from pcapi.core.users import exceptions as users_exceptions
from pcapi.models.api_errors import ApiErrors
from pcapi.models.feature import FeatureToggle
from pcapi.routes.error_handlers.utils import generate_error_response
from pcapi.routes.native.v3.serialization import authentication
from pcapi.serialization.decorator import make_json_response
from pcapi.serialization.decorator import spectree_serialize
from pcapi.utils.transaction_manager import atomic

from .. import blueprint


logger = logging.getLogger(__name__)


def _get_available_mfa(factor: authentication.SecondFactor, token: str) -> authentication.AvailableMfaV3:
    match factor:
        case authentication.SecondFactor.OTP_MAIL:
            return authentication.AvailableMfaV3(type=factor, mfa_token=token)
    raise ValueError(f"unknown second factor {factor}")


def _get_violation_errors(exc: mfa_api.MultifactorAuthenticationViolation) -> dict:
    match exc:
        case mfa_api.MultifactorAuthenticationInvalidSecondFactor():
            return {"token": ["Méthode d'authentification invalide"]}
        case mfa_api.MultifactorAuthenticationWorkflowViolation():
            return {"general": ["Violation du workflow MFA"]}
        case mfa_api.MultifactorAuthenticationTooManyAttempts():
            return {"banExpiration": exc.ban_expiration}
    raise ValueError(f"unknown authentication violation {type(exc)}")


def _block_user_connection(exc: mfa_api.MultifactorAuthenticationViolation) -> flask.Response:
    """
    Block the user and return the error response.

    The response must be returned by the route instead of raising an `ApiErrors`: an exception
    would make `atomic` roll back the sessions disconnection.
    """
    mfa_api.block_user_connection(exc.user_id)

    errors = _get_violation_errors(exc)
    response = generate_error_response(errors)
    response.status_code = 403
    return response


@blueprint.native_route("/signin", version="v3", methods=["POST"])
@atomic()
@spectree_serialize(
    response_model=authentication.SigninResponseV3,
    on_success_status=200,
    on_error_statuses=[400, 401, 403],
    api=blueprint.api,
)
def signin(body: authentication.SigninRequestV3) -> authentication.SigninResponseV3:
    if FeatureToggle.ENABLE_NATIVE_APP_RECAPTCHA.is_active():
        try:
            api_recaptcha.check_native_app_recaptcha_token(body.captcha_token)
        except (api_recaptcha.ReCaptchaException, api_recaptcha.InvalidRecaptchaTokenException) as exc:
            auth_logging.log_mfa_credentials_check_error(logger, email=body.identifier, exception=exc, api_version="v3")
            raise ApiErrors({"token": "Le token est invalide"}, 401)

    try:
        user = mfa_api.check_first_factor(body.identifier, body.password)
    except auth_exceptions.UnvalidatedAccount as exc:
        auth_logging.log_mfa_credentials_check_error(logger, email=body.identifier, exception=exc, api_version="v3")
        raise ApiErrors({"code": "EMAIL_NOT_VALIDATED", "general": ["L'email n'a pas été validé."]}) from exc
    except auth_exceptions.CredentialsException as exc:
        auth_logging.log_mfa_credentials_check_error(logger, email=body.identifier, exception=exc, api_version="v3")
        raise ApiErrors({"general": ["Identifiant ou Mot de passe incorrect"]}) from exc
    except mfa_api.MultifactorAuthenticationBanned as exc:
        auth_logging.log_mfa_credentials_check_error(logger, email=body.identifier, exception=exc, api_version="v3")
        raise ApiErrors({"banExpiration": exc.ban_expiration}, status_code=403) from exc

    session, token = mfa_api.create_auth_session(user, body.device_info)
    auth_logging.log_mfa_credentials_check_success(logger, user_id=user.id, api_version="v3")
    return authentication.SigninResponseV3(
        available_mfas=[_get_available_mfa(mfa, token) for mfa in session.available_second_factors],
        expiration=session.expiration,
    )


@blueprint.native_route("/otp/challenge", version="v3", methods=["POST"])
@atomic()
@spectree_serialize(
    response_model=authentication.OtpChallengeResponseV3,
    on_success_status=200,
    on_error_statuses=[401, 403, 422],
    api=blueprint.api,
    raw_response=True,
)
def otp_challenge(body: authentication.OtpChallengeRequestV3) -> flask.Response:
    try:
        session = mfa_api.load_auth_session(body.mfa_token, authentication.SecondFactor.OTP_MAIL)
    except (
        auth_exceptions.InvalidToken,
        users_exceptions.InvalidToken,
    ) as exc:  # TODO (tcoudray-pass, 30/12/26) InvalidToken should only be an auth exception
        auth_logging.log_mfa_otp_challenge_error(logger, user_id=None, exception=exc, api_version="v3")
        raise ApiErrors({"token": ["Token invalide"]}, status_code=401) from exc
    except mfa_api.MultifactorAuthenticationBanned as exc:
        auth_logging.log_mfa_otp_challenge_error(logger, user_id=exc.user_id, exception=exc, api_version="v3")
        raise ApiErrors({"banExpiration": exc.ban_expiration}, status_code=403) from exc
    except mfa_api.MultifactorAuthenticationViolation as exc:
        auth_logging.log_mfa_otp_challenge_error(logger, user_id=exc.user_id, exception=exc, api_version="v3")
        return _block_user_connection(exc)

    if session.current_step and not mfa_api.can_send_next_email(session.current_step):
        step = session.current_step
        new_email_sent = False
    else:
        step = mfa_api.renew_otp_mail_step(session)
        session.current_step = step

        try:
            mfa_api.send_otp_to_user(session.user_id, step.otp)
        except users_exceptions.UserDoesNotExist as exc:
            auth_logging.log_mfa_otp_challenge_error(logger, user_id=session.user_id, exception=exc, api_version="v3")
            raise ApiErrors({"token": ["Token invalide"]}, status_code=401) from exc

        new_email_sent = True

    try:
        token = mfa_api.save_auth_session(session)
    except mfa_api.MultifactorAuthenticationExpiredSession as exc:
        auth_logging.log_mfa_otp_challenge_error(logger, user_id=exc.user_id, exception=exc, api_version="v3")
        raise ApiErrors({"session": ["Session déjà expirée"]}, status_code=422) from exc

    auth_logging.log_mfa_otp_challenge_success(logger, user_id=session.user_id, api_version="v3")
    return make_json_response(
        authentication.OtpChallengeResponseV3(
            new_email_sent=new_email_sent,
            expiration=session.expiration,
            next_email_at=step.next_email_at,
            retry_left=step.retry_left,
            char_count=len(step.otp),
            mfa_token=token,
        ),
        status_code=200,
        by_alias=True,
    )


@blueprint.native_route("/otp/response", version="v3", methods=["POST"])
@atomic()
@spectree_serialize(
    response_model=authentication.OtpResponseV3,
    on_success_status=200,
    on_error_statuses=[400, 401, 403, 422],
    api=blueprint.api,
    raw_response=True,
)
def submit_otp_response(body: authentication.OtpRequestV3) -> flask.Response:
    try:
        session = mfa_api.load_auth_session(body.mfa_token, authentication.SecondFactor.OTP_MAIL)
        step = mfa_api.get_otp_mail_step(session)
        is_valid_response = mfa_api.is_otp_mail_response_valid(session.user_id, step, body.response)
    except (
        auth_exceptions.InvalidToken,
        users_exceptions.InvalidToken,
    ) as exc:  # TODO (tcoudray-pass, 30/12/26) InvalidToken should only be an auth exception
        auth_logging.log_mfa_otp_response_error(logger, user_id=None, exception=exc, api_version="v3")
        raise ApiErrors({"token": ["Token invalide"]}, status_code=401) from exc
    except mfa_api.MultifactorAuthenticationBanned as exc:
        auth_logging.log_mfa_otp_response_error(logger, user_id=exc.user_id, exception=exc, api_version="v3")
        raise ApiErrors({"banExpiration": exc.ban_expiration}, status_code=403) from exc
    except mfa_api.MultifactorAuthenticationViolation as exc:
        auth_logging.log_mfa_otp_response_error(logger, user_id=exc.user_id, exception=exc, api_version="v3")
        return _block_user_connection(exc)

    if not is_valid_response:
        try:
            token = mfa_api.save_auth_session(session)
        except mfa_api.MultifactorAuthenticationExpiredSession as exc:
            auth_logging.log_mfa_otp_response_error(logger, user_id=exc.user_id, exception=exc, api_version="v3")
            raise ApiErrors({"session": ["Session déjà expirée"]}, status_code=422) from exc
        return make_json_response(
            authentication.OtpResponseV3(
                expiration=session.expiration,
                next_email_at=step.next_email_at,
                retry_left=step.retry_left,
                char_count=len(step.otp),
                mfa_token=token,
                session_tokens=None,
            ),
            status_code=200,
            by_alias=True,
        )

    try:
        user = mfa_api.get_session_user(session)
        access, refresh = mfa_api.conclude_authentication(user, session.device_info)
    except (auth_exceptions.InvalidToken, auth_exceptions.InvalidIdentifier, users_exceptions.UserDoesNotExist) as exc:
        auth_logging.log_mfa_otp_response_error(logger, user_id=session.user_id, exception=exc, api_version="v3")
        raise ApiErrors({"general": ["Identifiant ou Mot de passe incorrect"]}) from exc

    auth_logging.log_mfa_otp_response_success(logger, user_id=user.id, api_version="v3")
    return make_json_response(
        authentication.OtpResponseV3(
            expiration=0,
            next_email_at=0,
            retry_left=0,
            char_count=0,
            session_tokens=authentication.UserAuthenticatedV3(
                refresh_token=refresh,
                access_token=access,
                account_state=user.account_state,
            ),
            mfa_token=None,
        ),
        status_code=200,
        by_alias=True,
    )
