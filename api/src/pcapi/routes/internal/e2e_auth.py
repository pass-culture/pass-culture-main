import flask
from pydantic import ValidationError

from pcapi.core.auth import mfa_api
from pcapi.core.users import exceptions as users_exceptions
from pcapi.models.api_errors import ApiErrors
from pcapi.routes.error_handlers.utils import generate_error_response
from pcapi.routes.internal.auth import api_key_required
from pcapi.routes.internal.blueprint import testing_blueprint
from pcapi.routes.native.v3.serialization import authentication
from pcapi.routes.serialization import HttpBodyModel
from pcapi.serialization.decorator import make_json_response
from pcapi.utils.transaction_manager import atomic


class OtpChallengeResponseE2E(HttpBodyModel):
    new_email_sent: bool
    expiration: int
    next_email_at: int
    retry_left: int
    char_count: int
    mfa_token: str
    otp: str


@testing_blueprint.route("/e2e/otp/challenge", methods=["POST"])
@atomic()
@api_key_required
def otp_challenge() -> flask.Response:
    """
    Copy of POST /native/v3/otp/challenge, that sends the OTP in the HTTP response instead of by mail.
    """
    try:
        body = authentication.OtpChallengeRequestV3.model_validate(flask.request.get_json())
    except ValidationError as exc:
        raise ApiErrors({"body": ["Invalid request body"]}, status_code=400) from exc

    try:
        session = mfa_api.load_auth_session(body.mfa_token, authentication.SecondFactor.OTP_MAIL)
    except users_exceptions.InvalidToken as exc:
        raise ApiErrors({"token": ["Token invalide"]}, status_code=401) from exc
    except mfa_api.MultifactorAuthenticationBanned as exc:
        raise ApiErrors({"banExpiration": exc.ban_expiration}, status_code=403) from exc
    except mfa_api.MultifactorAuthenticationViolation as exc:
        return _block_user_connection(exc)

    if session.current_step and not mfa_api.can_send_next_email(session.current_step):
        step = session.current_step
        new_email_sent = False
    else:
        step = mfa_api.renew_otp_mail_step(session)
        session.current_step = step
        new_email_sent = True

    try:
        token = mfa_api.save_auth_session(session)
    except mfa_api.MultifactorAuthenticationExpiredSession as exc:
        raise ApiErrors({"session": ["Session déjà expirée"]}, status_code=422) from exc

    return make_json_response(
        OtpChallengeResponseE2E(
            new_email_sent=new_email_sent,
            expiration=session.expiration,
            next_email_at=step.next_email_at,
            retry_left=step.retry_left,
            char_count=len(step.otp),
            mfa_token=token,
            otp=step.otp,
        ),
        status_code=200,
        by_alias=True,
    )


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
