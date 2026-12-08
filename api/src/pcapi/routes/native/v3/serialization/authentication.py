import enum

from pcapi.core.users.models import AccountState
from pcapi.routes.native.v2.serialization.common_models import DeviceInfoV2
from pcapi.routes.serialization import HttpBodyModel
from pcapi.routes.serialization import HttpQueryParamsModel


class SecondFactor(enum.StrEnum):
    OTP_MAIL = "OTP_MAIL"


class AvailableMfaV3(HttpBodyModel):
    type: SecondFactor
    mfa_token: str


class SigninRequestV3(HttpQueryParamsModel):
    identifier: str
    password: str
    device_info: DeviceInfoV2
    captcha_token: str | None = None


class SigninResponseV3(HttpBodyModel):
    available_mfas: list[AvailableMfaV3]
    expiration: int


class OtpChallengeRequestV3(HttpBodyModel):
    mfa_token: str


class OtpChallengeResponseV3(HttpBodyModel):
    new_email_sent: bool
    expiration: int
    next_email_at: int
    retry_left: int
    char_count: int
    mfa_token: str


class OtpRequestV3(HttpQueryParamsModel):
    mfa_token: str
    response: str


class UserAuthenticatedV3(HttpBodyModel):
    refresh_token: str
    access_token: str
    account_state: AccountState


class OtpResponseV3(HttpBodyModel):
    expiration: int
    next_email_at: int
    char_count: int
    retry_left: int
    session_tokens: UserAuthenticatedV3 | None
    mfa_token: str | None
