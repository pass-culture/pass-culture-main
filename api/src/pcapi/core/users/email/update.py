import contextlib
import enum
import logging
from datetime import datetime

import pcapi.core.external.brevo as external_contacts
from pcapi import settings
from pcapi.core import token as token_utils
from pcapi.core.mails import transactional as transactional_mails
from pcapi.core.users import api
from pcapi.core.users import constants
from pcapi.core.users import exceptions
from pcapi.core.users import models
from pcapi.core.users import repository as users_repository
from pcapi.core.users import sessions
from pcapi.core.users.api import SingleSignOnProviders
from pcapi.core.users.api import revoke_sso_access
from pcapi.core.users.email.send import send_pro_user_emails_for_email_change
from pcapi.models import db
from pcapi.utils import date as date_utils
from pcapi.utils.redis import get_redis_client
from pcapi.utils.urls import generate_app_link


logger = logging.getLogger(__name__)


class EmailChangeAction(enum.Enum):
    CONFIRMATION = "changement-email/confirmation"
    CANCELLATION = "suspension-compte/confirmation"
    VALIDATION = "changement-email/validation"


def _build_link_for_email_change_action(
    action: EmailChangeAction, new_email: str | None, expiration_date: datetime, token: str
) -> str:
    expiration = int(expiration_date.timestamp())
    path = action.value
    params = {
        "token": token,
        "expiration_timestamp": expiration,
    }
    if new_email:
        params["new_email"] = new_email

    return generate_app_link(path, params)


def send_confirmation_email_for_email_change(user: models.User) -> None:
    """Generate a Token
    Generate a link with the token
    Send an email with the link"""

    expiration_date = generate_email_change_token_expiration_date()
    email_change_confirmation_token = token_utils.create_token(
        token_utils.TokenType.EMAIL_CHANGE_CONFIRMATION,
        ttl=constants.EMAIL_CHANGE_TOKEN_LIFE_TIME,
        data={"user_id": user.id},
        uniqueness_key=str(user.id),
    )

    link_for_email_change_confirmation = _build_link_for_email_change_action(
        EmailChangeAction.CONFIRMATION,
        new_email=None,
        expiration_date=expiration_date,
        token=email_change_confirmation_token,
    )
    link_for_email_change_cancellation = _build_link_for_email_change_action(
        EmailChangeAction.CANCELLATION,
        new_email=None,
        expiration_date=expiration_date,
        token=email_change_confirmation_token,
    )
    transactional_mails.send_confirmation_email_change_email(
        user,
        link_for_email_change_confirmation,
        link_for_email_change_cancellation,
    )


def generate_and_send_beneficiary_validation_email_for_email_change(user: models.User, new_email: str) -> None:
    expiration_date = generate_email_change_token_expiration_date()
    email_change_validation_token = token_utils.create_token(
        token_utils.TokenType.EMAIL_CHANGE_VALIDATION,
        data={"user_id": user.id, "new_email": new_email},
        ttl=constants.EMAIL_CHANGE_TOKEN_LIFE_TIME,
        uniqueness_key=str(user.id),
    )

    link_for_email_change_validation = _build_link_for_email_change_action(
        EmailChangeAction.VALIDATION,
        new_email,
        expiration_date,
        token=email_change_validation_token,
    )

    transactional_mails.send_validation_email_change_email(
        user,
        new_email,
        link_for_email_change_validation,
    )


def request_email_update(user: models.User, *, author: models.User) -> None:
    check_no_ongoing_email_update_request(user)
    check_email_update_attempts_count(user)

    email_history = models.UserEmailHistory.build_update_request(user, author=author)
    db.session.add(email_history)

    increment_email_update_attempts_count(user)
    send_confirmation_email_for_email_change(user)


def confirm_new_email_selection_and_send_mail(
    user: models.User, encoded_new_mail_token: str, new_email: str, *, author: models.User
) -> None:
    try:
        token_data = token_utils.load_token(
            token_utils.TokenType.EMAIL_CHANGE_NEW_EMAIL_SELECTION, encoded_new_mail_token, uniqueness_key=str(user.id)
        )
        user_id = token_data["user_id"]
    except exceptions.InvalidToken:
        new_mail_token = token_utils.Token.load_and_check(
            encoded_new_mail_token, token_utils.TokenType.EMAIL_CHANGE_NEW_EMAIL_SELECTION
        )
        user_id = new_mail_token.user_id
        new_mail_token.expire()

    if user.id != user_id:
        raise exceptions.InvalidToken()

    api.check_email_address_does_not_exist(new_email)
    generate_and_send_beneficiary_validation_email_for_email_change(user, new_email)

    email_history = models.UserEmailHistory.build_new_email_selection(user, new_email, author=author)
    db.session.add(email_history)


def confirm_email_update_request(encoded_token: str) -> models.User:
    """Confirm the email update request of the token's owner, thus also the author."""
    try:
        token_data = token_utils.load_token(
            token_utils.TokenType.EMAIL_CHANGE_CONFIRMATION, encoded_token, uniqueness_key_from="user_id"
        )
        user_id = token_data["user_id"]
    except exceptions.InvalidToken:
        token = token_utils.Token.load_and_check(encoded_token, token_utils.TokenType.EMAIL_CHANGE_CONFIRMATION)
        user_id = token.user_id
        token.expire()

    user = db.session.get(models.User, user_id)
    if not user:
        raise exceptions.InvalidToken()

    email_history = models.UserEmailHistory.build_confirmation(user, author=user)
    db.session.add(email_history)

    return user


def cancel_email_update_request(encoded_token: str) -> None:
    """Cancel the email update request of the token's owner, thus also the author."""
    try:
        token_data = token_utils.load_token(
            token_utils.TokenType.EMAIL_CHANGE_CONFIRMATION, encoded_token, uniqueness_key_from="user_id"
        )
        user_id = token_data["user_id"]
    except exceptions.InvalidToken:
        token = token_utils.Token.load_and_check(encoded_token, token_utils.TokenType.EMAIL_CHANGE_CONFIRMATION)
        user_id = token.user_id
        token_data = token.data
        token.expire()

    user = db.session.get(models.User, user_id)
    if not user:
        raise exceptions.InvalidToken()

    new_email = token_data.get("new_email")
    api.suspend_account(
        user,
        reason=constants.SuspensionReason.FRAUD_SUSPICION,
        actor=user,
        comment="Suspension suite à un changement d'email annulé",
    )
    transactional_mails.send_email_update_cancellation_email(user)
    email_history = models.UserEmailHistory.build_cancellation(user, new_email, author=user)
    db.session.add(email_history)


def validate_email_update_request(
    user: models.User,
    new_email: str,
    *,
    author: models.User,
) -> None:
    """
    Change a user's email and add a new (validation) entry to its email
    history.
    """
    old_email = user.email
    if old_email == new_email:
        return

    api.check_email_address_does_not_exist(new_email)
    api.change_email(user, new_email, author=author)

    external_contacts.update_contact_email(user=user, old_email=old_email, new_email=new_email)
    transactional_mails.send_email_change_information_email(user)

    secure_recent_password_reset_token = token_utils.get_last_valid_token(
        token_utils.TokenType.RECENTLY_RESET_PASSWORD, str(user.id)
    )
    if secure_recent_password_reset_token:
        with contextlib.suppress(exceptions.InvalidToken):
            token_utils.load_token(
                token_utils.TokenType.RECENTLY_RESET_PASSWORD,
                secure_recent_password_reset_token,
                uniqueness_key=str(user.id),
            )
    else:
        recent_password_reset_token = token_utils.Token.get_token(
            token_utils.TokenType.RECENTLY_RESET_PASSWORD, user.id
        )
        if recent_password_reset_token:
            recent_password_reset_token.expire()


def request_email_update_from_pro(user: models.User, email: str, password: str, *, author: models.User) -> None:
    check_user_password(user, password)
    check_pro_email_update_attempts(user)
    api.check_email_address_does_not_exist(email)

    token = token_utils.Token.create(
        token_utils.TokenType.EMAIL_CHANGE_VALIDATION,
        ttl=constants.EMAIL_CHANGE_TOKEN_LIFE_TIME,
        user_id=user.id,
        data={"current_email": user.email, "new_email": email},
    )

    email_history = models.UserEmailHistory.build_update_request(user, new_email=email, author=author)
    db.session.add(email_history)
    db.session.flush()

    send_pro_user_emails_for_email_change(user, email, token)


def check_email_update_attempts_count(user: models.User) -> None:
    """Check if the user has reached the maximum number of email update attempts.
    If yes, raise an exception.
    """
    update_email_attempts = get_redis_client().get(f"update_email_attemps_user_{user.id}")
    if update_email_attempts and int(update_email_attempts) >= settings.MAX_EMAIL_UPDATE_ATTEMPTS:
        raise exceptions.EmailUpdateLimitReached()


def increment_email_update_attempts_count(user: models.User) -> None:
    """
    increment or initiate the number of attempts
    """
    update_email_attempts_key = f"update_email_attemps_user_{user.id}"

    result = get_redis_client().incr(update_email_attempts_key)
    if result == 1:
        # If the key did not exist, set the expiration time
        get_redis_client().expire(update_email_attempts_key, settings.EMAIL_UPDATE_ATTEMPTS_TTL)


def check_pro_email_update_attempts(user: models.User) -> None:
    update_email_attempts_key = f"update_email_attemps_user_{user.id}"
    count = get_redis_client().incr(update_email_attempts_key)

    if count == 1:
        get_redis_client().expire(update_email_attempts_key, constants.EMAIL_PRO_UPDATE_ATTEMPTS_TTL)

    if count > constants.MAX_EMAIL_UPDATE_ATTEMPTS_FOR_PRO:
        raise exceptions.EmailUpdateLimitReached()


def request_email_update_from_admin(user: models.User, email: str, *, author: models.User) -> None:
    """
    When email is changed by admin, it is immediately changed in the user profile.
    User can no longer login with his former email, and must confirm new email.
    """
    api.check_email_address_does_not_exist(email)

    email_history = models.UserEmailHistory.build_update_request(user, new_email=email, author=author)

    user.email = email
    user.isEmailValidated = False

    db.session.add(email_history)
    db.session.add(user)

    sessions.disconnect_user_session(user.id)
    sessions.disconnect_native_user_sessions(user.id)

    db.session.flush()

    api.request_email_confirmation(user)


def full_email_update_by_admin(user: models.User, email: str, *, author: models.User, commit: bool = False) -> None:
    """
    Runs the whole email update process at once, without sending any
    confirmation email: log update history, update user's email and
    mark it as validated.
    """
    api.check_email_address_does_not_exist(email)

    admin_update_event = models.UserEmailHistory.build_admin_update(user, new_email=email, author=author)
    db.session.add(admin_update_event)

    user.email = email
    user.isEmailValidated = True
    db.session.add(user)

    sessions.disconnect_user_session(user.id)
    sessions.disconnect_native_user_sessions(user.id)

    revoke_sso_access(user, SingleSignOnProviders.ALL)

    if commit:
        db.session.commit()


def clear_email_by_admin(user: models.User, *, author: models.User) -> None:
    email = f"{user.id}{constants.DELETED_USER_EMAIL}"

    admin_update_event = models.UserEmailHistory.build_admin_update(user, new_email=email, author=author)
    db.session.add(admin_update_event)

    user.email = email
    db.session.add(user)

    sessions.disconnect_user_session(user.id)
    sessions.disconnect_native_user_sessions(user.id)

    db.session.flush()


def get_active_token_expiration(user: models.User) -> datetime | None:
    """
    Returns the expiration date of the active token
    (confirmation, new email selection or validation)
    or None if no ttl or no token exists.
    """
    token_types = (
        token_utils.TokenType.EMAIL_CHANGE_CONFIRMATION,
        token_utils.TokenType.EMAIL_CHANGE_NEW_EMAIL_SELECTION,
        token_utils.TokenType.EMAIL_CHANGE_VALIDATION,
    )
    for token_type in token_types:
        expiration_date = token_utils.get_last_valid_token_ttl(token_type, str(user.id))
        if expiration_date:
            return expiration_date

    for token_type in token_types:
        if expiration_date := token_utils.Token.get_expiration_date(token_type, user.id):
            return expiration_date
    return None


def generate_email_change_token_expiration_date() -> datetime:
    return date_utils.get_naive_utc_now() + constants.EMAIL_CHANGE_TOKEN_LIFE_TIME


def check_user_password(user: models.User, password: str) -> None:
    try:
        users_repository.check_user_and_credentials(user, password)
    except exceptions.InvalidIdentifier as exc:
        raise exceptions.EmailUpdateInvalidPassword() from exc
    except exceptions.UnvalidatedAccount as exc:
        # This should not happen. But, if it did:
        # 1. log the error
        # 2. raise the same error as above, so the end client
        # can't guess what happened.
        logger.error("Unvalidated account tried to change their email", extra={"user": user.id})
        raise exceptions.EmailUpdateInvalidPassword() from exc


def check_no_ongoing_email_update_request(user: models.User) -> None:
    """Raise error if user has an ongoing email update request"""
    if token_utils.get_last_valid_token(
        token_utils.TokenType.EMAIL_CHANGE_CONFIRMATION, str(user.id)
    ) or token_utils.get_last_valid_token(token_utils.TokenType.EMAIL_CHANGE_VALIDATION, str(user.id)):
        raise exceptions.EmailUpdateTokenExists()

    if token_utils.Token.token_exists(
        token_utils.TokenType.EMAIL_CHANGE_CONFIRMATION, user.id
    ) or token_utils.Token.token_exists(token_utils.TokenType.EMAIL_CHANGE_VALIDATION, user.id):
        raise exceptions.EmailUpdateTokenExists()
