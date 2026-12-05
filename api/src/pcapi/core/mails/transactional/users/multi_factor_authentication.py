from pcapi.core import mails
from pcapi.core import token as token_utils
from pcapi.core.mails import models
from pcapi.core.mails.transactional.brevo_template_ids import TransactionalEmail
from pcapi.core.users.models import User
from pcapi.utils.urls import generate_app_link


def send_otp_by_email(user: User, otp: str) -> None:
    data = models.TransactionalEmailData(
        template=TransactionalEmail.MFA_OTP_CHALLENGE.value, params={"ONETIMEPASSWORD": otp}
    )
    mails.send(recipients=[user.email], data=data)


def send_failed_mfa_email(user: User, reset_password_token: token_utils.Token) -> None:
    expiration_date = reset_password_token.get_expiration_date_from_token()
    assert expiration_date  # helps mypy
    reset_password_link = generate_app_link(
        path="mot-de-passe-perdu",
        params={
            "token": reset_password_token.encoded_token,
            "expiration_timestamp": int(expiration_date.timestamp()),
            "email": user.email,
        },
    )
    data = models.TransactionalEmailData(
        template=TransactionalEmail.MFA_FAILED.value,
        params={"FIRSTNAME": user.firstName, "RESET_PASSWORD_LINK": reset_password_link},
    )
    mails.send(recipients=[user.email], data=data)
