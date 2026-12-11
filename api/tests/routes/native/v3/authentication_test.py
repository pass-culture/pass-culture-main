import dataclasses
import datetime
import json
import logging
import secrets
import time
import urllib
from unittest.mock import patch

import pytest

from pcapi import settings
from pcapi.core.auth.mfa_api import USER_BAN_REDIS_KEY
from pcapi.core.auth.mfa_api import get_hashed_password_salt
from pcapi.core.history import factories as history_factories
from pcapi.core.mails import testing as mails_testing
from pcapi.core.mails.transactional.brevo_template_ids import TransactionalEmail
from pcapi.core.users import api as users_api
from pcapi.core.users import constants as users_constants
from pcapi.core.users import factories as users_factories
from pcapi.core.users import models as users_models
from pcapi.models import db
from pcapi.utils.transaction_manager import atomic


pytestmark = pytest.mark.usefixtures("db_session")
SESSION_KEY_PATTERN = "pcapi:token:native_auth_session:%s"
DEVICE_INFO = {
    "os": "iOS",
    "device_id": "ID",
    "source": "app",
}


class SigninTest:
    url = "/native/v3/signin"
    device_info = {
        "os": "iOS",
        "deviceId": "ID",
        "source": "app",
    }

    def test_account_is_active_account_state(self, client, redis):
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "device_info": self.device_info,
        }
        user = users_factories.UserFactory(email=data["identifier"], password=data["password"], isActive=True)

        response = client.post(self.url, json=data)
        assert response.status_code == 200

        assert response.json["expiration"] in (int(time.time()) + 900, int(time.time()) + 899)
        assert len(response.json.get("availableMfas")) == 1

        available_mfa = response.json["availableMfas"][0]
        assert available_mfa["type"] == "OTP_MAIL"

        token = available_mfa["mfaToken"]
        assert redis.ttl(SESSION_KEY_PATTERN % token) in (899, 900)
        session = json.loads(redis.get(SESSION_KEY_PATTERN % token))
        assert session["user_id"] == user.id
        assert session["expiration"] == response.json["expiration"]
        assert set(session["available_second_factors"]) == {o["type"] for o in response.json["availableMfas"]}
        assert session["current_step"] is None
        assert session["device_info"] == DEVICE_INFO

    def test_account_anonymized_user_request_blocked(self, client, redis):
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "device_info": self.device_info,
        }
        users_factories.AnonymizedUserFactory(
            email=data["identifier"],
            password=data["password"],
        )
        response = client.post(self.url, json=data)

        assert response.status_code == 400
        assert response.json == {"general": ["Identifiant ou Mot de passe incorrect"]}
        assert redis.keys(SESSION_KEY_PATTERN % "*") == []

    def test_account_deleted_account_blocked(self, client, redis):
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "device_info": self.device_info,
        }
        user = users_factories.UserFactory(email=data["identifier"], password=data["password"], isActive=False)
        history_factories.SuspendedUserActionHistoryFactory(user=user, reason=users_constants.SuspensionReason.DELETED)

        response = client.post(self.url, json=data)
        assert response.status_code == 400
        assert response.json == {"general": ["Identifiant ou Mot de passe incorrect"]}
        assert redis.keys(SESSION_KEY_PATTERN % "*") == []

    def test_account_suspended_upon_user_request_can_continue(self, client, redis):
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "device_info": self.device_info,
        }
        user = users_factories.UserFactory(email=data["identifier"], password=data["password"], isActive=False)
        history_factories.SuspendedUserActionHistoryFactory(
            user=user, reason=users_constants.SuspensionReason.UPON_USER_REQUEST
        )

        response = client.post(self.url, json=data)
        assert response.status_code == 200

    def test_account_suspended_by_user_for_suspicious_login_can_continue(self, client, redis):
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "device_info": self.device_info,
        }
        user = users_factories.UserFactory(email=data["identifier"], password=data["password"], isActive=False)
        history_factories.SuspendedUserActionHistoryFactory(
            user=user, reason=users_constants.SuspensionReason.SUSPICIOUS_LOGIN_REPORTED_BY_USER
        )

        response = client.post(self.url, json=data)
        assert response.status_code == 200

    def test_account_suspended_by_user_for_anonymization_can_continue(self, client, redis):
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "device_info": self.device_info,
        }
        user = users_factories.UserFactory(email=data["identifier"], password=data["password"], isActive=False)
        history_factories.SuspendedUserActionHistoryFactory(
            user=user, reason=users_constants.SuspensionReason.WAITING_FOR_ANONYMIZATION
        )

        response = client.post(self.url, json=data)
        assert response.status_code == 200

    def test_allow_inactive_user_sign(self, client, redis):
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "device_info": self.device_info,
        }
        users_factories.UserFactory(email=data["identifier"], password=data["password"], isActive=False)

        response = client.post(self.url, json=data)
        assert response.status_code == 200

    def test_user_logs_in_with_wrong_password(self, client, caplog, redis):
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "device_info": self.device_info,
        }
        user = users_factories.UserFactory(email=data["identifier"], password=data["password"])

        # signin with invalid password and ensures the result messsage is generic
        data["password"] = data["password"][:-2]
        with caplog.at_level(logging.INFO):
            response = client.post(self.url, json=data)
        assert response.status_code == 400
        assert response.json == {"general": ["Identifiant ou Mot de passe incorrect"]}
        assert "Failed authentication attempt" in caplog.messages
        assert redis.keys(SESSION_KEY_PATTERN % "*") == []

        assert _count_native_sessions(user.id) == 0

    def test_unknown_user_logs_in(self, client, caplog, redis):
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "device_info": self.device_info,
        }

        # signin with invalid password and ensures the result messsage is generic
        with caplog.at_level(logging.INFO):
            response = client.post(self.url, json=data)
        assert response.status_code == 400
        assert response.json == {"general": ["Identifiant ou Mot de passe incorrect"]}
        assert "Failed authentication attempt" in caplog.messages
        assert redis.keys(SESSION_KEY_PATTERN % "*") == []

    def test_user_without_password_logs_in(self, client, caplog, redis):
        user = users_factories.UserFactory(password=None, isActive=True)

        response = client.post(
            self.url,
            json={
                "identifier": user.email,
                "password": settings.TEST_DEFAULT_PASSWORD,
                "device_info": self.device_info,
            },
        )

        assert response.status_code == 400
        # generic message to prevent enumeration attack
        assert response.json == {"general": ["Identifiant ou Mot de passe incorrect"]}
        assert redis.keys(SESSION_KEY_PATTERN % "*") == []

    def test_user_logs_in_with_missing_fields(self, client, redis):
        response = client.post(self.url, json={})
        assert response.status_code == 400
        assert response.json == {
            "identifier": ["Ce champ est obligatoire"],
            "password": ["Ce champ est obligatoire"],
            "deviceInfo": ["Ce champ est obligatoire"],
        }
        assert redis.keys(SESSION_KEY_PATTERN % "*") == []

    @pytest.mark.settings(RECAPTCHA_IGNORE_VALIDATION=0)
    @pytest.mark.features(ENABLE_NATIVE_APP_RECAPTCHA=False)
    @patch("pcapi.connectors.api_recaptcha.get_token_validation_and_score")
    def should_not_check_recaptcha_when_feature_flag_is_disabled(self, mocked_recaptcha_validation, client, redis):
        mocked_recaptcha_validation.return_value = {"success": False, "error-codes": []}
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "captchaToken": "invalid_token",
            "device_info": self.device_info,
        }
        users_factories.UserFactory(email=data["identifier"], password=data["password"])

        response = client.post(self.url, json=data)

        assert response.status_code == 200

    @pytest.mark.settings(RECAPTCHA_IGNORE_VALIDATION=0)
    @patch("pcapi.connectors.api_recaptcha.get_token_validation_and_score")
    @pytest.mark.parametrize("error", ["invalid-input-response", "timeout-or-duplicate"])
    def test_fail_when_recaptcha_token_is_invalid(self, mocked_recaptcha_validation, error, client, redis):
        mocked_recaptcha_validation.return_value = {"success": False, "error-codes": [error]}
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "captchaToken": "invalid_token",
            "deviceInfo": self.device_info,
        }
        users_factories.UserFactory(email=data["identifier"], password=data["password"])

        response = client.post(self.url, json=data)

        assert response.status_code == 401
        assert response.json == {"token": "Le token est invalide"}
        assert redis.keys(SESSION_KEY_PATTERN % "*") == []

    @pytest.mark.settings(RECAPTCHA_IGNORE_VALIDATION=0)
    def test_fail_when_recaptcha_token_is_missing(self, client, redis):
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "device_info": self.device_info,
        }
        users_factories.UserFactory(email=data["identifier"], password=data["password"])

        response = client.post(self.url, json=data)

        assert response.status_code == 401
        assert response.json == {"token": "Le token est invalide"}
        assert redis.keys(SESSION_KEY_PATTERN % "*") == []

    @patch("pcapi.connectors.api_recaptcha.check_recaptcha_token_is_valid")
    def test_success_when_recaptcha_token_is_valid(self, mocked_check_recaptcha_token_is_valid, client, redis):
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "captchaToken": "valid_token",
            "deviceInfo": self.device_info,
        }
        users_factories.UserFactory(email=data["identifier"], password=data["password"])

        response = client.post(self.url, json=data)

        mocked_check_recaptcha_token_is_valid.assert_called()
        assert response.status_code == 200

    def test_fail_when_missing_device_info(self, client, redis):
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
        }
        users_factories.UserFactory(email=data["identifier"], password=data["password"], isActive=True)

        response = client.post(self.url, json=data)
        assert response.status_code == 400
        assert redis.keys(SESSION_KEY_PATTERN % "*") == []

        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "deviceInfo": {
                "os": "Windows XP",
                "source": "app",
            },
        }
        response = client.post(self.url, json=data)
        assert response.status_code == 400
        assert redis.keys(SESSION_KEY_PATTERN % "*") == []

    def test_fail_when_extra_device_info(self, client, redis):
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "deviceInfo": {
                "os": "Windows XP",
                "deviceId": "ID",
                "source": "app",
                "fontScale": -1,
                "resolution": "750x1334",
                "screenZoomLevel": None,
            },
        }
        users_factories.UserFactory(email=data["identifier"], password=data["password"], isActive=True)

        response = client.post(self.url, json=data)
        assert response.status_code == 400
        assert redis.keys(SESSION_KEY_PATTERN % "*") == []

    def test_user_is_blocked(self, client, redis):
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "device_info": self.device_info,
        }
        user = users_factories.UserFactory(email=data["identifier"], password=data["password"], isActive=True)
        redis.set(USER_BAN_REDIS_KEY % user.id, "1", ex=250)

        response = client.post(self.url, json=data)
        assert response.status_code == 403

        assert response.json["banExpiration"] >= (time.time() + 249)
        assert response.json["banExpiration"] <= (time.time() + 250)

        assert redis.keys(SESSION_KEY_PATTERN % "*") == []


def _count_native_sessions(user_id: int) -> int:
    return db.session.query(users_models.NativeUserSession).filter_by(userId=user_id).count()


class OtpMfaHelper:
    default_token = secrets.token_urlsafe(64)  # reuse the same token for all tests and avoid security warning

    def _generate_session(self, user, redis, second_factor=None, current_step=None):
        redis.set(
            SESSION_KEY_PATTERN % self.default_token,
            json.dumps(
                {
                    "user_id": user.id,
                    "hashed_salt": get_hashed_password_salt(user),
                    "expiration": (int(time.time()) + 900),
                    "available_second_factors": second_factor if second_factor is not None else ["OTP_MAIL"],
                    "current_step": current_step,
                    "device_info": DEVICE_INFO,
                },
            ),
            ex=123,
        )


class OtpMailChallengeTest(OtpMfaHelper):
    url = "/native/v3/otp/challenge"

    def test_nominal(self, client, redis):
        user = users_factories.UserFactory()
        self._generate_session(user, redis=redis)

        response = client.post(self.url, json={"mfaToken": self.default_token})
        assert response.status_code == 200

        assert response.json["newEmailSent"] == True
        assert response.json["expiration"] >= (time.time() + 899)
        assert response.json["expiration"] <= (time.time() + 900)
        assert response.json["nextEmailAt"] >= (time.time() + 59)
        assert response.json["nextEmailAt"] <= (time.time() + 60)
        assert response.json["retryLeft"] == 3
        assert response.json["charCount"] == 6

        token = response.json["mfaToken"]
        session = json.loads(redis.get(SESSION_KEY_PATTERN % token))
        assert session["user_id"] == user.id
        assert session["expiration"] == response.json["expiration"]
        assert session["available_second_factors"] == ["OTP_MAIL"]
        assert session["device_info"] == DEVICE_INFO
        assert session["current_step"]["otp"]
        assert session["current_step"]["next_email_at"] == response.json["nextEmailAt"]
        assert session["current_step"]["retry_left"] == response.json["retryLeft"]

        assert len(mails_testing.outbox) == 1
        assert mails_testing.outbox[0]["template"] == dataclasses.asdict(TransactionalEmail.MFA_OTP_CHALLENGE.value)

    def test_new_otp(self, client, redis):
        user = users_factories.UserFactory()
        self._generate_session(
            user,
            redis=redis,
            current_step={"otp": "123456", "next_email_at": int(time.time()), "retry_left": 1},
        )

        response = client.post(self.url, json={"mfaToken": self.default_token})
        assert response.status_code == 200

        assert response.json["newEmailSent"] == True
        assert response.json["expiration"] >= (time.time() + 899)
        assert response.json["expiration"] <= (time.time() + 900)
        assert response.json["nextEmailAt"] >= (time.time() + 59)
        assert response.json["nextEmailAt"] <= (time.time() + 60)
        assert response.json["retryLeft"] == 1
        assert response.json["charCount"] == 6

        token = response.json["mfaToken"]
        session = json.loads(redis.get(SESSION_KEY_PATTERN % token))
        assert session["user_id"] == user.id
        assert session["expiration"] == response.json["expiration"]
        assert session["available_second_factors"] == ["OTP_MAIL"]
        assert session["device_info"] == DEVICE_INFO
        assert session["current_step"]["otp"]
        assert session["current_step"]["next_email_at"] == response.json["nextEmailAt"]
        assert session["current_step"]["retry_left"] == response.json["retryLeft"]

        assert len(mails_testing.outbox) == 1
        assert mails_testing.outbox[0]["template"] == dataclasses.asdict(TransactionalEmail.MFA_OTP_CHALLENGE.value)

    def test_new_otp_too_early(self, client, redis):
        user = users_factories.UserFactory()
        self._generate_session(
            user,
            redis=redis,
            current_step={
                "otp": "123456",
                "next_email_at": 4102441200,  #  01/01/2100
                "retry_left": 1,
            },
        )

        response = client.post(self.url, json={"mfaToken": self.default_token})
        assert response.status_code == 200

        assert response.json["newEmailSent"] == False

        token = response.json["mfaToken"]
        assert token != self.default_token

        session = json.loads(redis.get(SESSION_KEY_PATTERN % token))
        assert session

        assert not mails_testing.outbox

    def test_invalid_session(self, client, redis):
        response = client.post(self.url, json={"mfaToken": self.default_token})

        assert response.status_code == 401
        assert redis.keys("*") == []

    def test_user_blocked(self, client, redis):
        user = users_factories.UserFactory()
        self._generate_session(user, redis=redis)
        redis.set(USER_BAN_REDIS_KEY % user.id, "1", ex=250)

        response = client.post(self.url, json={"mfaToken": self.default_token})
        assert response.status_code == 403

        assert response.json["banExpiration"] >= (time.time() + 249)
        assert response.json["banExpiration"] <= (time.time() + 250)

        assert redis.keys(SESSION_KEY_PATTERN % "*") == []
        assert redis.ttl(USER_BAN_REDIS_KEY % user.id) in (249, 250)

        assert not mails_testing.outbox

    def test_invalid_second_factor(self, client, redis):
        user = users_factories.UserFactory()
        users_factories.NativeUserSessionFactory(user=user)
        self._generate_session(user, redis=redis, second_factor=[])

        response = client.post(self.url, json={"mfaToken": self.default_token})
        assert response.status_code == 403
        assert response.json == {"token": ["Méthode d'authentification invalide"]}
        assert redis.keys(SESSION_KEY_PATTERN % "*") == []
        assert redis.exists(USER_BAN_REDIS_KEY % user.id)
        assert _count_native_sessions(user.id) == 0

        assert len(mails_testing.outbox) == 1
        assert mails_testing.outbox[0]["template"] == dataclasses.asdict(TransactionalEmail.MFA_FAILED.value)


class OtpResponseMailTest(OtpMfaHelper):
    url = "/native/v3/otp/response"

    def test_success(self, client, redis):
        user = users_factories.UserFactory(
            isActive=True,
            lastConnectionDate=datetime.datetime(2020, 1, 1),
        )
        self._generate_session(
            user,
            redis=redis,
            current_step={"otp": "123456", "next_email_at": int(time.time()) + 20, "retry_left": 1},
        )

        response = client.post(self.url, json={"response": "AZERTY", "mfaToken": self.default_token})
        assert response.status_code == 200

        assert response.json["charCount"] == 0
        assert response.json["expiration"] == 0
        assert response.json["nextEmailAt"] == 0
        assert response.json["retryLeft"] == 0
        assert response.json["sessionTokens"]["accountState"] == "ACTIVE"
        assert response.json["sessionTokens"]["accessToken"]
        assert response.json["sessionTokens"]["refreshToken"]

        assert redis.keys(SESSION_KEY_PATTERN % "*") == []
        assert redis.keys(USER_BAN_REDIS_KEY % "*") == []

        assert user.lastConnectionDate.year > 2025

        assert _count_native_sessions(user.id) == 1

    def test_wrong_otp(self, client, redis):
        user = users_factories.UserFactory(isActive=True)
        users_factories.NativeUserSessionFactory(user=user)
        self._generate_session(
            user,
            redis=redis,
            current_step={"otp": "123456", "next_email_at": int(time.time()) + 20, "retry_left": 3},
        )

        response = client.post(self.url, json={"response": "FALSE2", "mfaToken": self.default_token})
        assert response.status_code == 200

        assert response.json["charCount"] == 6
        assert response.json["expiration"] >= (time.time() + 899)
        assert response.json["expiration"] <= (time.time() + 900)
        assert response.json["nextEmailAt"] >= (time.time() + 19)
        assert response.json["nextEmailAt"] <= (time.time() + 20)
        assert response.json["retryLeft"] == 2
        assert not response.json["sessionTokens"]

        token = response.json["mfaToken"]
        session = json.loads(redis.get(SESSION_KEY_PATTERN % token))

        assert session["user_id"] == user.id
        assert session["expiration"] == response.json["expiration"]
        assert session["available_second_factors"] == ["OTP_MAIL"]
        assert session["current_step"] == {
            "otp": "123456",
            "next_email_at": response.json["nextEmailAt"],
            "retry_left": response.json["retryLeft"],
        }
        assert redis.keys(USER_BAN_REDIS_KEY % "*") == []

        assert _count_native_sessions(user.id) == 1  # user session is not deleted

    def test_wrong_otp_no_retry(self, client, redis):
        user = users_factories.UserFactory(isActive=True)
        self._generate_session(
            user,
            redis=redis,
            current_step={"otp": "123456", "next_email_at": int(time.time()) + 20, "retry_left": 1},
        )
        users_factories.NativeUserSessionFactory(user=user)

        response = client.post(self.url, json={"response": "FALSE2", "mfaToken": self.default_token})

        assert response.status_code == 403
        assert "banExpiration" in response.json
        assert redis.keys(SESSION_KEY_PATTERN % "*") == []
        assert redis.exists(USER_BAN_REDIS_KEY % user.id)

        assert _count_native_sessions(user.id) == 0

        assert len(mails_testing.outbox) == 1
        assert mails_testing.outbox[0]["template"] == dataclasses.asdict(TransactionalEmail.MFA_FAILED.value)

    def test_invalid_token(self, client, redis):
        response = client.post(self.url, json={"response": "FALSE2", "mfaToken": self.default_token})

        assert response.status_code == 401
        assert redis.keys(SESSION_KEY_PATTERN % "*") == []
        assert redis.keys(USER_BAN_REDIS_KEY % "*") == []

    def test_user_blocked(self, client, redis):
        user = users_factories.UserFactory(isActive=True)
        self._generate_session(
            user,
            redis=redis,
            current_step={"otp": "123456", "next_email_at": int(time.time()) + 20, "retry_left": 3},
        )
        redis.set(USER_BAN_REDIS_KEY % user.id, "1", ex=12)

        response = client.post(self.url, json={"response": "AZERTY", "mfaToken": self.default_token})

        assert response.status_code == 403
        assert redis.keys(SESSION_KEY_PATTERN % "*") == []
        assert redis.exists(USER_BAN_REDIS_KEY % user.id)

    def test_invalid_second_factor(self, client, redis):
        user = users_factories.UserFactory(isActive=True)
        users_factories.NativeUserSessionFactory(user=user)
        self._generate_session(user, redis=redis, second_factor=[])

        response = client.post(self.url, json={"response": "AZERTY", "mfaToken": self.default_token})

        assert response.status_code == 403
        assert response.json == {"token": ["Méthode d'authentification invalide"]}
        assert redis.keys(SESSION_KEY_PATTERN % "*") == []
        assert redis.exists(USER_BAN_REDIS_KEY % user.id)

        assert _count_native_sessions(user.id) == 0

        assert len(mails_testing.outbox) == 1
        assert mails_testing.outbox[0]["template"] == dataclasses.asdict(TransactionalEmail.MFA_FAILED.value)

        reset_password_link = mails_testing.outbox[0]["params"]["RESET_PASSWORD_LINK"]
        assert reset_password_link

        token = urllib.parse.parse_qs(urllib.parse.urlparse(reset_password_link).query)["token"][0]
        assert json.loads(redis.get(f"pcapi:token:reset_password:{token}")) == {"user_id": user.id}

    def test_never_called_get(self, client, redis):
        user = users_factories.UserFactory(isActive=True)
        users_factories.NativeUserSessionFactory(user=user)
        self._generate_session(user, redis=redis)

        response = client.post(self.url, json={"response": "AZERTY", "mfaToken": self.default_token})

        assert response.status_code == 403
        assert response.json == {"general": ["Violation du workflow MFA"]}
        assert redis.keys(SESSION_KEY_PATTERN % "*") == []
        assert redis.exists(USER_BAN_REDIS_KEY % user.id)

        assert _count_native_sessions(user.id) == 0

        assert len(mails_testing.outbox) == 1
        assert mails_testing.outbox[0]["template"] == dataclasses.asdict(TransactionalEmail.MFA_FAILED.value)

    def test_user_password_changed(self, client, redis):
        user = users_factories.UserFactory(isActive=True)
        users_factories.NativeUserSessionFactory(user=user)
        self._generate_session(
            user,
            redis=redis,
            current_step={"otp": "123456", "next_email_at": int(time.time()) + 20, "retry_left": 3},
        )

        with atomic():
            users_api.update_user_password(user, "new_password")

        response = client.post(self.url, json={"response": "AZERTY", "mfaToken": self.default_token})

        assert response.status_code == 400, response.json
        assert response.json == {"general": ["Identifiant ou Mot de passe incorrect"]}
        assert redis.keys(SESSION_KEY_PATTERN % "*") == []
        assert not redis.exists(USER_BAN_REDIS_KEY % user.id)

        assert _count_native_sessions(user.id) == 0
        assert len(mails_testing.outbox) == 0

    def test_user_deleted(self, client, redis):
        redis.set(
            SESSION_KEY_PATTERN % self.default_token,
            json.dumps(
                {
                    "user_id": 0,
                    "hashed_salt": "abc",
                    "expiration": (int(time.time()) + 900),
                    "available_second_factors": ["OTP_MAIL"],
                    "current_step": {"otp": "123456", "next_email_at": int(time.time()) + 20, "retry_left": 3},
                    "device_info": DEVICE_INFO,
                },
            ),
            ex=123,
        )

        response = client.post(self.url, json={"response": "AZERTY", "mfaToken": self.default_token})
        assert response.status_code == 400

        assert redis.keys(SESSION_KEY_PATTERN % "*") == []
        assert redis.keys(USER_BAN_REDIS_KEY % "*") == []


class ScenarioTest:
    """
    Test full authentication scenario with multiple factors
    """

    device_info = {
        "os": "iOS",
        "deviceId": "ID",
        "source": "app",
    }

    def test_mail_otp(self, client, redis):
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "device_info": self.device_info,
        }
        users_factories.UserFactory(email=data["identifier"], password=data["password"], isActive=True)

        # first factor: login + password
        response = client.post("/native/v3/signin", json=data)
        assert response.status_code == 200

        # generate OTP  + send email
        next_step = [o for o in response.json["availableMfas"] if o["type"] == "OTP_MAIL"][0]
        response = client.post("/native/v3/otp/challenge", json={"mfaToken": next_step["mfaToken"]})
        assert response.status_code == 200
        assert response.json["retryLeft"] == 3

        assert len(mails_testing.outbox) == 1
        assert mails_testing.outbox[0]["template"] == dataclasses.asdict(TransactionalEmail.MFA_OTP_CHALLENGE.value)

        # send wrong answer
        response = client.post(
            "/native/v3/otp/response", json={"response": "++++++", "mfaToken": response.json["mfaToken"]}
        )
        assert response.status_code == 200
        assert response.json["retryLeft"] == 2
        assert not response.json["sessionTokens"]

        # send good answer
        token = response.json["mfaToken"]
        session = json.loads(redis.get(SESSION_KEY_PATTERN % token))
        otp = session["current_step"]["otp"]
        response = client.post("/native/v3/otp/response", json={"response": otp, "mfaToken": token})
        assert response.status_code == 200

        assert response.json["sessionTokens"]["accountState"] == "ACTIVE"
        assert response.json["sessionTokens"]["accessToken"]
        assert response.json["sessionTokens"]["refreshToken"]
