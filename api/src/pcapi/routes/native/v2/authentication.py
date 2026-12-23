import logging
from hashlib import sha256

from flask import g
from flask import request
from flask_login import current_user
from sqlalchemy.ext.mutable import MutableDict

import pcapi.core.token as token_utils
from pcapi.connectors import api_recaptcha
from pcapi.connectors.sso import SSOProviderFactory
from pcapi.connectors.sso import SSOProviderName
from pcapi.connectors.sso.exceptions import SSOException
from pcapi.core.auth import api as auth_api
from pcapi.core.auth import exceptions as auth_exceptions
from pcapi.core.auth import repository as auth_repository
from pcapi.core.users import api as users_api
from pcapi.core.users import exceptions as users_exceptions
from pcapi.core.users import models as user_models
from pcapi.core.users import repository as users_repo
from pcapi.core.users.sessions import create_user_jwt_tokens
from pcapi.core.users.sessions import refresh_user_jwt_tokens
from pcapi.models import api_errors
from pcapi.models import db
from pcapi.models.api_errors import ApiErrors
from pcapi.models.feature import FeatureToggle
from pcapi.routes.native.security import _raise_forbidden
from pcapi.routes.native.security import authenticated_and_active_user_required
from pcapi.routes.native.security import authenticated_with_refresh_token
from pcapi.routes.native.v2.serialization import authentication
from pcapi.serialization.decorator import feature_flag_required
from pcapi.serialization.decorator import spectree_serialize
from pcapi.utils.repository import transaction
from pcapi.utils.transaction_manager import atomic

from .. import blueprint


logger = logging.getLogger(__name__)


@blueprint.native_route("/signin", version="v2", methods=["POST"])
@spectree_serialize(
    response_model=authentication.SigninResponseV2,
    on_success_status=200,
    on_error_statuses=[400, 401],
    api=blueprint.api,
    deprecated=True,
)
@feature_flag_required(FeatureToggle.ENABLE_SINGLE_FACTOR_AUTH)
def signin(body: authentication.SigninRequestV2) -> authentication.SigninResponseV2:
    if FeatureToggle.ENABLE_NATIVE_APP_RECAPTCHA.is_active():
        try:
            api_recaptcha.check_native_app_recaptcha_token(body.token)
        except (api_recaptcha.ReCaptchaException, api_recaptcha.InvalidRecaptchaTokenException):
            raise ApiErrors({"token": "Le token est invalide"}, 401)
    try:
        user = users_repo.get_user_with_credentials(body.identifier, body.password, allow_inactive=True)
    except users_exceptions.UnvalidatedAccount as exc:
        raise ApiErrors({"code": "EMAIL_NOT_VALIDATED", "general": ["L'email n'a pas été validé."]}) from exc
    except users_exceptions.CredentialsException as exc:
        raise ApiErrors({"general": ["Identifiant ou Mot de passe incorrect"]}) from exc

    if user.account_state.is_deleted or user.account_state == user_models.AccountState.ANONYMIZED:
        raise ApiErrors({"general": ["Identifiant ou Mot de passe incorrect"]})

    logger.info(
        "Successful authentication attempt",
        extra={
            "identifier": body.identifier,
            "user": user.id,
            "avoid_current_user": True,
            "success": True,
            "api_version": "v2",
            "feature": "users",
            "action": "login",
        },
        technical_message_id="users.login",
    )

    users_api.save_device_info_and_notify_user(user, body.device_info)

    users_api.update_last_connection_date(user)
    tokens = create_user_jwt_tokens(
        user=user,
        device_info=body.device_info,
    )
    return authentication.SigninResponseV2(
        access_token=tokens.access,
        refresh_token=tokens.refresh,
        account_state=user.account_state,
    )


@blueprint.native_route("/refresh_access_token", version="v2", methods=["POST"])
@atomic()
@authenticated_with_refresh_token
@spectree_serialize(response_model=authentication.RefreshResponseV2, api=blueprint.api, on_error_statuses=[401])
def refresh(body: authentication.RefreshRequestV2) -> authentication.RefreshResponseV2:
    # TODO remove when PC-42051 is in prod
    if (email_hash := g.jwt.data.user_claims.get("email_hash", None)) and email_hash != sha256(
        current_user.email.encode()
    ).hexdigest():
        _raise_forbidden(current_user.id)

    # TODO rpa : after removing `v1/refresh_access_token` move that code in authenticated_with_refresh_token
    if g.jwt.data.sub.isdigit():  # after 07/2027 this condition will always be True
        native_user_session = (
            db.session.query(user_models.NativeUserSession)
            .filter(user_models.NativeUserSession.refreshToken == g.jwt.data.jti)
            .one_or_none()
        )
        if not native_user_session:
            _raise_forbidden(g.jwt.data.sub)
        assert native_user_session is not None  # helps mypy

        if native_user_session.deviceId and native_user_session.deviceId != body.device_info.device_id:
            # sometime we don't have the deviceId when generating the token but if we do let's check it
            _raise_forbidden(g.jwt.data.sub)

    users_api.update_last_connection_date(current_user)
    tokens = refresh_user_jwt_tokens(
        user=current_user,
        device_info=body.device_info,
    )
    return authentication.RefreshResponseV2(access_token=tokens.access, refresh_token=tokens.refresh)


@blueprint.native_route("/oauth/state", version="v2", methods=["GET"])
@spectree_serialize(response_model=authentication.OauthStateResponseV2, on_success_status=200, api=blueprint.api)
def sso_oauth_state() -> authentication.OauthStateResponseV2:
    encoded_oauth_state_token = users_api.create_oauth_state_token()
    return authentication.OauthStateResponseV2(oauth_state_token=encoded_oauth_state_token)


_SSO_ACCESS_DENIED_ERROR = {
    "code": "SSO_ERROR",
    "general": ["La connexion avec ce compte SSO est refusée. Contacte le support pour plus d'informations."],
}


@blueprint.native_route("/oauth/<string:sso_provider>/authorize", version="v2", methods=["POST"])
@spectree_serialize(
    response_model=authentication.SigninResponseV2,
    on_success_status=200,
    on_error_statuses=[400, 401],
    api=blueprint.api,
)
def sso_authorize(sso_provider: str, body: authentication.OAuthSigninRequestV2) -> authentication.SigninResponseV2:
    try:
        provider_name = SSOProviderName(sso_provider)
    except ValueError as e:
        raise api_errors.ApiErrors({"error": "Unknown SSO provider"}) from e

    try:
        oauth_state_token = token_utils.UUIDToken.load_and_check(
            body.oauth_state_token, token_utils.TokenType.OAUTH_STATE
        )
    except (users_exceptions.ExpiredToken, users_exceptions.InvalidToken) as e:
        raise ApiErrors(
            {
                "code": "SSO_LOGIN_TIMEOUT",
                "general": ["La demande de connexion a mis trop de temps."],
            },
            status_code=400,
        ) from e
    oauth_state_token.expire()

    is_web = request.headers.get("platform") == "web"
    try:
        provider = SSOProviderFactory.create(provider_name, is_web)
        sso_user = provider.validate_token(body.authorization_code)
    except SSOException:
        raise ApiErrors({"code": "SSO_ERROR", "general": "L'authentification a échoué"}, status_code=401)

    if not sso_user.email_verified:
        logger.warning(
            "SSO access denied: email not verified",
            extra={"sso_provider": sso_provider},
        )
        raise ApiErrors(_SSO_ACCESS_DENIED_ERROR)

    if not sso_user.email:
        raise api_errors.ApiErrors(
            {"code": "EMAIL_MISSING", "general": ["L'email n'a pas pu être récupéré auprès du fournisseur SSO."]}
        )

    email = sso_user.email
    sso_user_id = sso_user.sub
    sso_extra_data = sso_user.extra_data

    single_sign_on = auth_repository.get_single_sign_on_from_provider(sso_provider, sso_user_id)
    if not single_sign_on:
        user = users_repo.find_user_by_email(email)
    else:
        user = single_sign_on.user

    if not user:
        logger.info(
            "Successful SSO authentication but no matching email found, sending account creation token",
            extra={
                "sso_provider": sso_provider,
                "avoid_current_user": True,
                "feature": "users",
                "action": f"login.sso.{sso_provider}",
            },
            technical_message_id=f"users.login.sso.{sso_provider}",
        )
        encoded_account_creation_token = users_api.create_account_creation_token(sso_user)
        # the frontends (web, ios & android app) will handle this error and redirect to the account creation form
        raise ApiErrors(
            {
                "code": "SSO_EMAIL_NOT_FOUND",
                "accountCreationToken": encoded_account_creation_token,
                "email": email,
                "general": [f"Aucun compte pass Culture lié à {email} n'a été trouvé"],
            },
            status_code=401,
        )

    if user.account_state.is_deleted or user.account_state == user_models.AccountState.ANONYMIZED:
        logger.warning(
            "SSO access denied: account state is not allowed",
            extra={"sso_provider": sso_provider, "account_state": user.account_state},
        )
        raise ApiErrors(_SSO_ACCESS_DENIED_ERROR)

    sso_user_id = sso_user.sub
    with transaction():
        if not user.isEmailValidated:
            # An account registered with a password and with its email not validated is a symptom
            # of an account pre-hijacking attack waiting for an email validation. To prevent this
            # we disable the email + password login when a SSO is enabled.
            user.password = None
            user.isEmailValidated = True

        user_ssos_for_provider = [sso for sso in user.single_sign_ons if sso.ssoProvider == sso_provider]

        if user_ssos_for_provider:
            current_provider_sso = user_ssos_for_provider[0]
            current_provider_sso.ssoUserId = sso_user.sub

            if sso_provider == "apple":
                extra_data = MutableDict[str, str]()

                if current_provider_sso.ssoExtraData is not None:
                    extra_data.update(current_provider_sso.ssoExtraData)

                if sso_extra_data:
                    extra_data.update(sso_extra_data)

                current_provider_sso.ssoExtraData = extra_data or None
        else:
            auth_repository.create_single_sign_on(
                user,
                sso_provider,
                sso_user_id,
                sso_extra_data,
            )

    users_api.save_device_info_and_notify_user(user, body.device_info)

    users_api.update_last_connection_date(user)
    logger.info(
        "Successful authentication attempt",
        extra={
            "sso_provider": sso_provider,
            "avoid_current_user": True,
            "feature": "users",
            "action": f"login.sso.{sso_provider}",
        },
        technical_message_id=f"users.login.sso.{sso_provider}",
    )
    tokens = create_user_jwt_tokens(user=user, device_info=body.device_info)
    return authentication.SigninResponseV2(
        access_token=tokens.access,
        refresh_token=tokens.refresh,
        account_state=user.account_state,
    )


@blueprint.native_route("/sso/<string:sso_provider>", version="v2", methods=["POST"])
@atomic()
@authenticated_and_active_user_required
@spectree_serialize(
    response_model=None,
    on_success_status=204,
    on_error_statuses=[400, 401],
    api=blueprint.api,
)
def sso_attach_account(sso_provider: str, body: authentication.SSOAttachAccountRequest) -> None:
    try:
        provider_name = SSOProviderName(sso_provider)
    except ValueError as e:
        raise api_errors.ApiErrors({"error": "Unknown SSO provider"}) from e

    try:
        is_web = request.headers.get("platform") == "web"
        auth_code = body.authorization_code

        oauth_state_token = token_utils.UUIDToken.load_and_check(
            body.oauth_state_token, token_utils.TokenType.OAUTH_STATE
        )
        oauth_state_token.expire()

        sso_user = auth_api.get_sso_user_from_auth_token(auth_code, provider_name, is_web)
        auth_api.attach_sso_to_user(current_user, sso_user, provider_name)

    except (users_exceptions.ExpiredToken, users_exceptions.InvalidToken) as e:
        raise ApiErrors(
            {
                "code": "SSO_LOGIN_TIMEOUT",
                "general": ["La demande de connexion a mis trop de temps."],
            },
            status_code=400,
        ) from e
    except SSOException:
        raise ApiErrors({"code": "SSO_ERROR", "general": "L'authentification a échoué"}, status_code=401)
    except (auth_exceptions.SSOUnverifiedEmail, auth_exceptions.SSOAccountNotActive) as e:
        raise ApiErrors({"code": e.code}, status_code=401)
    except auth_exceptions.AuthException as e:
        raise ApiErrors({"code": e.code}, status_code=400)


@blueprint.native_route("/sso/<int:sso_user_id>", version="v2", methods=["DELETE"])
@atomic()
@authenticated_and_active_user_required
@spectree_serialize(
    response_model=None,
    on_success_status=204,
    on_error_statuses=[400],
    api=blueprint.api,
)
def sso_remove_account(sso_user_id: int) -> None:
    try:
        auth_api.remove_sso_from_user(current_user, sso_user_id)
    except auth_exceptions.AuthException as e:
        raise ApiErrors({"code": e.code}, status_code=400)
