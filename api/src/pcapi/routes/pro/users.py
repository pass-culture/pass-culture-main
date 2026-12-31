import logging
from functools import partial

import flask
import sqlalchemy.orm as sa_orm
from flask_login import current_user
from flask_login import login_required
from flask_login import login_user
from flask_login import logout_user
from werkzeug import Response

from pcapi import settings
from pcapi.connectors import harvestr
from pcapi.connectors.api_recaptcha import ReCaptchaException
from pcapi.connectors.api_recaptcha import check_web_recaptcha_token
from pcapi.core import token as token_utils
from pcapi.core.auth import api as auth_api
from pcapi.core.auth import exceptions as auth_exceptions
from pcapi.core.auth import logging as auth_logging
from pcapi.core.finance import models as finance_models
from pcapi.core.history import api as history_api
from pcapi.core.history import constants as history_constants
from pcapi.core.mails import transactional as transactional_mails
from pcapi.core.offerers import models as offerers_models
from pcapi.core.token.serialization import ConnectAsInternalModel
from pcapi.core.users import api as users_api
from pcapi.core.users import email as email_api
from pcapi.core.users import exceptions as users_exceptions
from pcapi.core.users import gdpr_api
from pcapi.core.users import models as users_models
from pcapi.core.users import repository as users_repository
from pcapi.core.users.api import update_password_and_external_user
from pcapi.core.users.api import update_user_password
from pcapi.core.users.email import repository as email_repository
from pcapi.core.users.gdpr_api import anonymize_pro_user
from pcapi.core.users.password_utils import check_password_strength
from pcapi.core.users.password_utils import check_password_validity
from pcapi.models import db
from pcapi.models.api_errors import ApiErrors
from pcapi.models.api_errors import ForbiddenError
from pcapi.models.api_errors import ResourceNotFoundError
from pcapi.models.api_errors import UnauthorizedError
from pcapi.models.feature import FeatureToggle
from pcapi.models.utils import get_or_404
from pcapi.routes.pro.blueprint import pro_blueprint
from pcapi.routes.serialization import users as users_serializers
from pcapi.routes.serialization.cookies_consent import CookieConsentRequest
from pcapi.routes.serialization.password_serialize import CheckTokenBodyModel
from pcapi.routes.serialization.password_serialize import NewPasswordBodyModel
from pcapi.routes.serialization.password_serialize import ResetPasswordBodyModel
from pcapi.serialization.decorator import spectree_serialize
from pcapi.utils.rest import check_user_has_access_to_offerer
from pcapi.utils.transaction_manager import atomic
from pcapi.utils.transaction_manager import on_commit

from . import blueprint


logger = logging.getLogger(__name__)


@pro_blueprint.route("/users/signup", methods=["POST"])
@atomic()
@spectree_serialize(on_success_status=204, api=blueprint.pro_schema)
def signup_pro(body: users_serializers.ProUserCreationBodyV2Model) -> None:
    try:
        check_web_recaptcha_token(
            body.token,
            settings.RECAPTCHA_SECRET,
            original_action="signup",
            minimal_score=settings.RECAPTCHA_MINIMAL_SCORE,
        )
    except ReCaptchaException:
        raise ApiErrors({"token": "The given token is invalid"})

    try:
        new_user = users_api.create_pro_user(body)

        structure_simulation_info = None
        if body.structure_simulation_infos is not None:
            structure_simulation_info = offerers_models.StructureSimulationInfo(
                activity=offerers_models.Activity[body.structure_simulation_infos.activity.name],
                is_open_to_public=body.structure_simulation_infos.is_open_to_public,
                siret=body.structure_simulation_infos.siret,
                targets=body.structure_simulation_infos.targets,
            )

        users_api.create_and_send_signup_email_confirmation(new_user, structure_simulation_info)
    except users_exceptions.UserAlreadyExistsException:
        user = users_repository.find_user_by_email(body.email)
        assert user
        token = users_api.create_reset_password_token(user)
        transactional_mails.send_double_signup_to_pro_email(user, token)


@pro_blueprint.route("/users/validate_signup/<token>", methods=["PATCH"])
@atomic()
@spectree_serialize(on_success_status=204, api=blueprint.pro_schema)
def validate_user(token: str) -> None:
    try:
        user_id = token_utils.validate_passwordless_token(token)["sub"]
        user = get_or_404(users_models.User, user_id)
        users_api.validate_pro_user_email(user)
    except (users_exceptions.InvalidToken, users_exceptions.ExpiredToken):
        raise ResourceNotFoundError(errors={"global": "Le lien est invalide ou a expiré. Veuillez recommencer."})
    logout_user()
    login_user(user)
    users_api.update_last_connection_date(user)


@pro_blueprint.route("/users/current", methods=["GET"])
@login_required
@atomic()
@spectree_serialize(response_model=users_serializers.SharedCurrentUserResponseModel, api=blueprint.pro_schema)
def get_profile() -> users_serializers.SharedCurrentUserResponseModel:
    user = current_user._get_current_object()  # get underlying User object from proxy
    return users_serializers.SharedCurrentUserResponseModel.instantiate_model(
        user,
        is_impersonated=flask.session.get("internal_admin_email") is not None,
    )


# TODO (tcoudray-pass, 08/04/2026) merge `/users/identity` and `/users/phone`
@pro_blueprint.route("/users/identity", methods=["PATCH"])
@atomic()
@login_required
@spectree_serialize(response_model=users_serializers.UserIdentityResponseModel, api=blueprint.pro_schema)
def patch_user_identity(body: users_serializers.UserIdentityBodyModel) -> users_serializers.UserIdentityResponseModel:
    user = current_user._get_current_object()
    if not user.has_pro_role:
        raise ApiErrors(
            {"firstName": ["Vos modifications ne peuvent pas être acceptées tant que votre compte n’a pas été validé"]}
        )
    attributes = body.model_dump()
    users_api.update_user_info(user, author=current_user, **attributes)
    return users_serializers.UserIdentityResponseModel.model_validate(user)


@pro_blueprint.route("/users/phone", methods=["PATCH"])
@atomic()
@login_required
@spectree_serialize(response_model=users_serializers.UserPhoneResponseModel, api=blueprint.pro_schema)
def patch_user_phone(body: users_serializers.UserPhoneBodyModel) -> users_serializers.UserPhoneResponseModel:
    user = current_user._get_current_object()
    if not user.has_pro_role:
        raise ApiErrors(
            {
                "phoneNumber": [
                    "Vos modifications ne peuvent pas être acceptées tant que votre compte n’a pas été validé"
                ]
            }
        )
    attributes = body.model_dump()
    users_api.update_user_info(user, author=current_user, **attributes)
    return users_serializers.UserPhoneResponseModel.model_validate(user)


@pro_blueprint.route("/users/validate_email", methods=["PATCH"])
@atomic()
@spectree_serialize(on_success_status=204, api=blueprint.pro_schema)
def patch_validate_email(body: users_serializers.ChangeProEmailBody) -> None:
    try:
        token = token_utils.Token.load_and_check(body.token, token_utils.TokenType.EMAIL_CHANGE_VALIDATION)
        on_commit(token.expire)
        users_api.change_pro_user_email(
            current_email=token.data["current_email"], new_email=token.data["new_email"], user_id=token.user_id
        )
    except (users_exceptions.InvalidToken, users_exceptions.UserDoesNotExist):
        raise ApiErrors({"global": ["Token invalide"]})
    except users_exceptions.EmailExistsError:
        # Returning an error message might help the end client find
        # existing email addresses.
        pass


@pro_blueprint.route("/users/email", methods=["POST"])
@atomic()
@login_required
@spectree_serialize(api=blueprint.pro_schema, on_success_status=204)
def post_user_email(body: users_serializers.UserResetEmailBodyModel) -> None:
    user = current_user._get_current_object()
    if not user.has_pro_role:
        raise ApiErrors(
            {"email": ["Vos modifications ne peuvent pas être acceptées tant que votre compte n’a pas été validé"]}
        )
    try:
        email_api.request_email_update_from_pro(user, author=user, email=body.email, password=body.password)
    except users_exceptions.EmailUpdateTokenExists:
        raise ApiErrors({"email": ["Une demande de modification d'adresse email est déjà en cours"]})
    except users_exceptions.EmailUpdateInvalidPassword:
        raise ApiErrors({"password": ["Votre mot de passe est incorrect"]})
    except users_exceptions.InvalidEmailError:
        raise ApiErrors({"password": ["Votre adresse email est invalide"]})
    except users_exceptions.EmailUpdateLimitReached:
        raise ApiErrors({"email": ["Trop de tentatives, réessayez dans 24 heures"]})
    except users_exceptions.EmailExistsError:
        # return a generic response to avoid user emails enumeration
        return


@pro_blueprint.route("/users/email_pending_validation", methods=["GET"])
@atomic()
@login_required
@spectree_serialize(response_model=users_serializers.UserEmailValidationResponseModel, api=blueprint.pro_schema)
def get_user_email_pending_validation() -> users_serializers.UserEmailValidationResponseModel:
    user = current_user._get_current_object()
    pending_validation = email_repository.get_latest_pending_email_validation(user)
    return users_serializers.UserEmailValidationResponseModel.model_validate(pending_validation or {})


@pro_blueprint.route("/users/password", methods=["POST"])
@atomic()
@login_required
@spectree_serialize(on_success_status=204, on_error_statuses=[400], api=blueprint.pro_schema)
def post_change_password(body: users_serializers.ChangePasswordBodyModel) -> None:
    user: users_models.User = current_user._get_current_object()

    if not user.has_pro_role:
        raise ApiErrors(
            {
                "oldPassword": [
                    "Vos modifications ne peuvent pas être acceptées tant que votre compte n’a pas été validé"
                ]
            }
        )

    new_password = body.new_password
    new_confirmation_password = body.new_confirmation_password
    old_password = body.old_password
    check_password_validity(new_password, new_confirmation_password, old_password, user)
    update_user_password(user=user, new_password=new_password, keep_current_session=True)

    transactional_mails.send_reset_password_email_to_connected_pro(user)


@pro_blueprint.route("/users/signin", methods=["POST"])
@atomic()
@spectree_serialize(response_model=users_serializers.SharedLoginUserResponseModel, api=blueprint.pro_schema)
def signin(body: users_serializers.LoginUserBodyModel) -> users_serializers.SharedLoginUserResponseModel:
    if not body.captcha_token:
        raise ApiErrors({"captchaToken": "Ce champ est obligatoire"})
    try:
        check_web_recaptcha_token(
            body.captcha_token,
            settings.RECAPTCHA_SECRET,
            original_action="loginUser",
            minimal_score=settings.RECAPTCHA_MINIMAL_SCORE,
        )
    except ReCaptchaException as e:
        auth_logging.log_basic_signin_error(logger, email=body.identifier, exception=e, api_version="v3")
        raise ApiErrors({"captchaToken": "The given token is invalid"})

    try:
        user = auth_api.sign_user_in(body.identifier, body.password)
    except auth_exceptions.UnvalidatedAccount as e:
        auth_logging.log_basic_signin_error(logger, email=body.identifier, exception=e, api_version="v3")
        raise UnauthorizedError(errors={"identifier": ["Ce compte n'est pas validé."]})
    except auth_exceptions.CredentialsException as e:
        auth_logging.log_basic_signin_error(logger, email=body.identifier, exception=e, api_version="v3")
        raise UnauthorizedError(errors={"identifier": ["Identifiant ou mot de passe incorrect"]})

    if user.has_admin_role:
        raise UnauthorizedError(errors={"identifier": ["Vous ne pouvez pas vous connecter avec un compte ADMIN."]})

    logout_user()
    login_user(user)
    users_api.update_last_connection_date(user)

    auth_logging.log_basic_signin_success(logger, user=user, api_version="v3")

    return users_serializers.SharedLoginUserResponseModel.model_validate(user)


@pro_blueprint.route("/users/signout", methods=["GET"])
@atomic()
@login_required
@spectree_serialize(api=blueprint.pro_schema, on_success_status=204)
def signout() -> None:
    logout_user()


@pro_blueprint.route("/users/anonymize", methods=["POST"])
@atomic()
@login_required
@spectree_serialize(on_success_status=204, on_error_statuses=[400, 404], api=blueprint.pro_schema)
def anonymize() -> None:
    if not FeatureToggle.PRO_AUTONOMOUS_ANONYMIZATION.is_active():
        raise ResourceNotFoundError(errors={"global": "Cette fonctionnalité n'est pas disponible"})

    user = current_user._get_current_object()

    if not gdpr_api.can_anonymise_pro_user(user):
        raise ForbiddenError({"global": ["Le compte ne peut pas être anonymisé de manière autonome"]})

    anonymized = anonymize_pro_user(
        user=user, author=user, action_history_comment="Demande d’anonymisation depuis l’espace partenaire"
    )
    if anonymized:
        on_commit(
            partial(
                logger.info,
                "User has been anonymized",
                extra={"user_id": user.id, "feature": "users", "action": "anonymized"},
                technical_message_id="user.anonymized",
            )
        )
        transactional_mails.send_anonymization_confirmation_email_to_pro(user.email)
    else:
        raise ApiErrors({"global": ["Une erreur est survenue lors de l'anonymisation du compte"]})


@pro_blueprint.route("/users/anonymize/eligibility", methods=["GET"])
@atomic()
@login_required
@spectree_serialize(response_model=users_serializers.ProAnonymizationEligibilityResponseModel, api=blueprint.pro_schema)
def get_pro_anonymization_eligibility() -> users_serializers.ProAnonymizationEligibilityResponseModel:
    user = current_user._get_current_object()

    return users_serializers.ProAnonymizationEligibilityResponseModel(
        is_only_pro=gdpr_api.is_only_pro(user),
        has_suspended_offerer=gdpr_api.has_suspended_offerer(user),
        is_sole_user_with_ongoing_activities=gdpr_api.is_sole_user_with_ongoing_activities(user),
    )


@pro_blueprint.route("/users/cookies", methods=["POST"])
@atomic()
@spectree_serialize(on_success_status=204, on_error_statuses=[400], api=blueprint.pro_schema)
def cookies_consent(body: CookieConsentRequest) -> None:
    logger.info(
        "Cookies consent",
        extra={"analyticsSource": "app-pro", "feature": "cookies", "action": "consent", **body.dict()},
        technical_message_id="cookies_consent",
    )


@pro_blueprint.route("/users/connect-as/<token>", methods=["GET"])
@atomic()
@spectree_serialize(api=blueprint.pro_schema, raw_response=True, json_format=False)
def connect_as(token: str) -> Response:
    # This route is not used by PRO but it is used by the Backoffice
    try:
        token_redis_data = token_utils.load_token(token_type=token_utils.TokenType.CONNECT_AS, token=token)
    except users_exceptions.InvalidToken:
        raise ForbiddenError({"global": "Le token est invalide"})

    token_data = ConnectAsInternalModel(**token_redis_data)
    user = db.session.query(users_models.User).filter(users_models.User.id == token_data.user_id).one_or_none()

    if not user:
        raise ResourceNotFoundError({"user": "L'utilisateur demandé n'existe pas"})

    if not user.isActive:
        raise ForbiddenError({"user": "L'utilisateur est inactif"})

    if user.has_admin_role:
        raise ForbiddenError({"user": "L'utilisateur est un admin"})

    if user.has_anonymized_role:
        raise ForbiddenError({"user": "L'utilisateur est anonyme"})

    if not (user.has_non_attached_pro_role or user.has_pro_role):
        raise ForbiddenError({"user": "L'utilisateur n'est pas un pro"})

    history_api.add_action(history_constants.ActionType.CONNECT_AS_USER, author=current_user, user=user)
    logout_user()
    login_user(user)
    flask.session["internal_admin_email"] = token_data.internal_admin_email
    flask.session["internal_admin_id"] = token_data.internal_admin_id
    return flask.redirect(token_data.redirect_link, code=302)


@pro_blueprint.route("/users/log-user-review", methods=["POST"])
@atomic()
@login_required
@spectree_serialize(on_success_status=204, api=blueprint.pro_schema)
def submit_user_review(body: users_serializers.SubmitReviewRequestModel) -> None:
    if not FeatureToggle.ENABLE_PRO_FEEDBACK.is_active():
        raise ApiErrors(errors={"global": "service not available"}, status_code=503)

    check_user_has_access_to_offerer(current_user, body.offerer_id)

    if body.user_comment:
        harvestr.create_message(
            title=f"Retour - {body.page_title}",
            content=body.user_comment,
            requester=harvestr.HaverstrRequester(
                name=current_user.full_name,
                externalUid=str(current_user.id),
                email=current_user.email,
            ),
            labels=["AC", f"location: {body.location}"],
        )

    logger.info(
        "User submitting review",
        extra={
            "offerer_id": body.offerer_id,
            "user_satisfaction": body.user_satisfaction,
            "user_comment": body.user_comment,
            "source_page": body.location,
            "feature": "users",
            "action": "review",
        },
        technical_message_id="user_review",
    )


@pro_blueprint.route("/users/reset-password", methods=["POST"])
@atomic()
@spectree_serialize(on_success_status=204, api=blueprint.pro_schema)
def reset_password(body: ResetPasswordBodyModel) -> None:
    try:
        check_web_recaptcha_token(
            body.token,
            settings.RECAPTCHA_SECRET,
            original_action="resetPassword",
            minimal_score=settings.RECAPTCHA_MINIMAL_SCORE,
        )
    except ReCaptchaException:
        raise ApiErrors({"token": "The given token is invalid"})
    user = users_repository.find_user_by_email(body.email)

    if not user or not user.isActive:
        # Here we also return a 204 to prevent attacker from discovering which email exists in db
        return

    token = users_api.create_reset_password_token(user)
    if user.is_beneficiary:
        transactional_mails.send_reset_password_email_to_user(token)
    else:
        transactional_mails.send_reset_password_email_to_pro(token)


@pro_blueprint.route("/users/new-password", methods=["POST"])
@atomic()
@spectree_serialize(on_success_status=204, on_error_statuses=[400], api=blueprint.pro_schema)
def post_new_password(body: NewPasswordBodyModel) -> None:
    token_value = body.token
    new_password = body.newPassword

    check_password_strength("newPassword", new_password)
    try:
        token = token_utils.Token.load_and_check(token_value, token_utils.TokenType.RESET_PASSWORD)
        on_commit(token.expire)
        user = (
            db.session.query(users_models.User)
            .options(sa_orm.selectinload(users_models.User.deposits).selectinload(finance_models.Deposit.recredits))
            .filter_by(id=token.user_id)
            .one()
        )
    except users_exceptions.InvalidToken:
        raise ApiErrors({"token": ["Votre lien de changement de mot de passe est invalide."]})

    update_password_and_external_user(user, new_password)


@pro_blueprint.route("/users/check-token", methods=["POST"])
@atomic()
@spectree_serialize(on_success_status=204, on_error_statuses=[400], api=blueprint.pro_schema)
def post_check_token(body: CheckTokenBodyModel) -> None:
    try:
        token_utils.Token.load_and_check(body.token, token_utils.TokenType.RESET_PASSWORD)
    except users_exceptions.InvalidToken:
        raise ApiErrors({"token": ["Votre lien de changement de mot de passe est invalide."]})
