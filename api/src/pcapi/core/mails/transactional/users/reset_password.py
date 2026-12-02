import datetime
import warnings

import pcapi.core.users.models as users_models
from pcapi.core import mails
from pcapi.core import token as token_utils
from pcapi.core.mails import models
from pcapi.core.mails.transactional.brevo_template_ids import TransactionalEmail
from pcapi.core.users import constants
from pcapi.models import db
from pcapi.utils.urls import generate_app_link


def send_secure_reset_password_mail(
    token: str,
    user: users_models.User,
    expiration_date: datetime.datetime,
    reason: constants.SuspensionReason | None = None,
) -> None:
    email_template = (
        TransactionalEmail.NEW_PASSWORD_REQUEST_FOR_SUSPICIOUS_LOGIN
        if reason == constants.SuspensionReason.SUSPICIOUS_LOGIN_REPORTED_BY_USER
        else TransactionalEmail.NEW_PASSWORD_REQUEST
    )
    data = get_secure_reset_password_email_data(token, user, expiration_date, email_template.value)
    mails.send(recipients=[user.email], data=data)


def send_email_already_exists_email(
    token: str,
    user: users_models.User,
    expiration_date: datetime.datetime,
) -> None:
    data = get_secure_reset_password_email_data(
        token, user, expiration_date, TransactionalEmail.EMAIL_ALREADY_EXISTS.value
    )
    mails.send(recipients=[user.email], data=data)


def get_secure_reset_password_email_data(
    token: str,
    user: users_models.User,
    expiration_date: datetime.datetime,
    email_template: models.Template,
) -> models.TransactionalEmailData:
    reset_password_link = generate_app_link(
        path="mot-de-passe-perdu",
        params={
            "token": token,
            "expiration_timestamp": int(expiration_date.timestamp()),
            "email": user.email,
        },
    )
    return models.TransactionalEmailData(
        template=email_template,
        params={
            "FIRSTNAME": user.firstName,
            "RESET_PASSWORD_LINK": reset_password_link,
        },
    )


@warnings.deprecated("use send_secure_reset_password_mail instead", category=None)
def send_reset_password_email_to_user(
    token: token_utils.Token, reason: constants.SuspensionReason | None = None
) -> None:
    user = db.session.get(users_models.User, token.user_id)
    assert user  # helps mypy
    email_template = (
        TransactionalEmail.NEW_PASSWORD_REQUEST_FOR_SUSPICIOUS_LOGIN
        if reason == constants.SuspensionReason.SUSPICIOUS_LOGIN_REPORTED_BY_USER
        else TransactionalEmail.NEW_PASSWORD_REQUEST
    )
    data = get_reset_password_email_data(user, token, email_template.value)
    mails.send(recipients=[user.email], data=data)


@warnings.deprecated("use send_secure_reset_password_mail instead", category=None)
def get_reset_password_email_data(
    user: users_models.User, token: token_utils.Token, email_template: models.Template
) -> models.TransactionalEmailData:
    # We called `create_reset_password_token()` without explicly
    # passing an empty expiration date. The token hence has one.
    expiration_date = token.get_expiration_date_from_token()
    assert expiration_date  # helps mypy
    reset_password_link = generate_app_link(
        path="mot-de-passe-perdu",
        params={
            "token": token.encoded_token,
            "expiration_timestamp": int(expiration_date.timestamp()),
            "email": user.email,
        },
    )

    return models.TransactionalEmailData(
        template=email_template,
        params={
            "FIRSTNAME": user.firstName,
            "RESET_PASSWORD_LINK": reset_password_link,
        },
    )
