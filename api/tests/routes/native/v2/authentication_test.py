import copy
import hashlib
import logging
import uuid
from datetime import datetime
from datetime import timedelta
from unittest.mock import patch

import pytest
import time_machine
from flask_jwt_extended import decode_token
from flask_jwt_extended.utils import create_refresh_token

from pcapi import settings
from pcapi.connectors.sso import SSOUser
from pcapi.connectors.sso.exceptions import AppleSignInException
from pcapi.connectors.sso.exceptions import GoogleSignInException
from pcapi.core import token as token_utils
from pcapi.core.auth import factories as auth_factories
from pcapi.core.auth.models import SingleSignOn
from pcapi.core.history import factories as history_factories
from pcapi.core.testing import assert_num_queries
from pcapi.core.users import constants as users_constants
from pcapi.core.users import factories as users_factories
from pcapi.core.users import models as users_models
from pcapi.core.users import testing as brevo_testing
from pcapi.core.users.models import AccountState
from pcapi.core.users.models import NativeUserSession
from pcapi.models import db


pytestmark = pytest.mark.usefixtures("db_session")


class SigninTest:
    device_info = {
        "os": "iOS",
        "deviceId": "ID",
        "source": "app",
    }

    def test_account_is_active_account_state(self, client, caplog):
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "device_info": self.device_info,
        }
        user = users_factories.UserFactory(email=data["identifier"], password=data["password"], isActive=True)

        with caplog.at_level(logging.INFO):
            response = client.post("/native/v2/signin", json=data)
        assert response.status_code == 200
        assert response.json["accountState"] == AccountState.ACTIVE.value
        assert "Successful authentication attempt" in caplog.messages
        assert (
            db.session.query(NativeUserSession)
            .filter(
                NativeUserSession.accessToken == decode_token(response.json["accessToken"])["jti"],
                NativeUserSession.refreshToken == decode_token(response.json["refreshToken"])["jti"],
                NativeUserSession.deviceId == self.device_info["deviceId"],
                NativeUserSession.userId == user.id,
            )
            .count()
        )

    def test_account_suspended_upon_user_request_account_state(self, client):
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "device_info": self.device_info,
        }
        user = users_factories.UserFactory(email=data["identifier"], password=data["password"], isActive=False)
        history_factories.SuspendedUserActionHistoryFactory(
            user=user, reason=users_constants.SuspensionReason.UPON_USER_REQUEST
        )

        response = client.post("/native/v2/signin", json=data)
        assert response.status_code == 200
        assert response.json["accountState"] == AccountState.SUSPENDED_UPON_USER_REQUEST.value

    def test_account_anonymized_user_request_account_state(self, client):
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "device_info": self.device_info,
        }
        users_factories.AnonymizedUserFactory(
            email=data["identifier"],
            password=data["password"],
        )
        response = client.post("/native/v2/signin", json=data)

        assert response.status_code == 400
        assert response.json == {"general": ["Identifiant ou Mot de passe incorrect"]}

    def test_account_suspended_by_user_for_suspicious_login_account_state(self, client):
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "device_info": self.device_info,
        }
        user = users_factories.UserFactory(email=data["identifier"], password=data["password"], isActive=False)
        history_factories.SuspendedUserActionHistoryFactory(
            user=user, reason=users_constants.SuspensionReason.SUSPICIOUS_LOGIN_REPORTED_BY_USER
        )

        response = client.post("/native/v2/signin", json=data)
        assert response.status_code == 200
        assert response.json["accountState"] == AccountState.SUSPICIOUS_LOGIN_REPORTED_BY_USER.value

    def test_account_suspended_by_user_for_anonymization(self, client):
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "device_info": self.device_info,
        }
        user = users_factories.UserFactory(email=data["identifier"], password=data["password"], isActive=False)
        history_factories.SuspendedUserActionHistoryFactory(
            user=user, reason=users_constants.SuspensionReason.WAITING_FOR_ANONYMIZATION
        )

        response = client.post("/native/v2/signin", json=data)
        assert response.status_code == 200
        assert response.json["accountState"] == AccountState.WAITING_FOR_ANONYMIZATION.value

    def test_account_deleted_account_state(self, client):
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "device_info": self.device_info,
        }
        user = users_factories.UserFactory(email=data["identifier"], password=data["password"], isActive=False)
        history_factories.SuspendedUserActionHistoryFactory(user=user, reason=users_constants.SuspensionReason.DELETED)

        response = client.post("/native/v2/signin", json=data)
        assert response.status_code == 400
        assert response.json == {"general": ["Identifiant ou Mot de passe incorrect"]}

    def test_allow_inactive_user_sign(self, client):
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "device_info": self.device_info,
        }
        users_factories.UserFactory(email=data["identifier"], password=data["password"], isActive=False)

        response = client.post("/native/v2/signin", json=data)
        assert response.status_code == 200

    def test_user_logs_in_with_wrong_password(self, client, caplog):
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "device_info": self.device_info,
        }
        users_factories.UserFactory(email=data["identifier"], password=data["password"])

        # signin with invalid password and ensures the result messsage is generic
        data["password"] = data["password"][:-2]
        with caplog.at_level(logging.INFO):
            response = client.post("/native/v2/signin", json=data)
        assert response.status_code == 400
        assert response.json == {"general": ["Identifiant ou Mot de passe incorrect"]}
        assert "Failed authentication attempt" in caplog.messages

    def test_unknown_user_logs_in(self, client, caplog):
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "device_info": self.device_info,
        }

        # signin with invalid password and ensures the result messsage is generic
        with caplog.at_level(logging.INFO):
            response = client.post("/native/v2/signin", json=data)
        assert response.status_code == 400
        assert response.json == {"general": ["Identifiant ou Mot de passe incorrect"]}
        assert "Failed authentication attempt" in caplog.messages

    def test_user_without_password_logs_in(self, client, caplog):
        user = users_factories.UserFactory(password=None, isActive=True)

        response = client.post(
            "/native/v2/signin",
            json={
                "identifier": user.email,
                "password": settings.TEST_DEFAULT_PASSWORD,
                "device_info": self.device_info,
            },
        )

        assert response.status_code == 400
        # generic message to prevent enumeration attack
        assert response.json == {"general": ["Identifiant ou Mot de passe incorrect"]}

    def test_user_logs_in_with_missing_fields(self, client):
        response = client.post("/native/v2/signin", json={})
        assert response.status_code == 400
        assert response.json == {
            "identifier": ["Ce champ est obligatoire"],
            "password": ["Ce champ est obligatoire"],
            "deviceInfo": ["Ce champ est obligatoire"],
        }

    @pytest.mark.settings(RECAPTCHA_IGNORE_VALIDATION=0)
    @pytest.mark.features(ENABLE_NATIVE_APP_RECAPTCHA=False)
    @patch("pcapi.connectors.api_recaptcha.get_token_validation_and_score")
    def should_not_check_recaptcha_when_feature_flag_is_disabled(self, mocked_recaptcha_validation, client):
        mocked_recaptcha_validation.return_value = {"success": False, "error-codes": []}
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "token": "invalid_token",
            "device_info": self.device_info,
        }
        users_factories.UserFactory(email=data["identifier"], password=data["password"])

        response = client.post("/native/v2/signin", json=data)

        assert response.status_code == 200

    @pytest.mark.settings(RECAPTCHA_IGNORE_VALIDATION=0)
    @patch("pcapi.connectors.api_recaptcha.get_token_validation_and_score")
    @pytest.mark.parametrize("error", ["invalid-input-response", "timeout-or-duplicate"])
    def test_fail_when_recaptcha_token_is_invalid(self, mocked_recaptcha_validation, error, client):
        mocked_recaptcha_validation.return_value = {"success": False, "error-codes": [error]}
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "token": "invalid_token",
            "device_info": self.device_info,
        }
        users_factories.UserFactory(email=data["identifier"], password=data["password"])

        response = client.post("/native/v2/signin", json=data)

        assert response.status_code == 401
        assert response.json == {"token": "Le token est invalide"}

    @pytest.mark.settings(RECAPTCHA_IGNORE_VALIDATION=0)
    def test_fail_when_recaptcha_token_is_missing(self, client):
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "device_info": self.device_info,
        }
        users_factories.UserFactory(email=data["identifier"], password=data["password"])

        response = client.post("/native/v2/signin", json=data)

        assert response.status_code == 401
        assert response.json == {"token": "Le token est invalide"}

    @patch("pcapi.connectors.api_recaptcha.check_recaptcha_token_is_valid")
    def test_success_when_recaptcha_token_is_valid(self, mocked_check_recaptcha_token_is_valid, client):
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "token": "valid_token",
            "device_info": self.device_info,
        }
        users_factories.UserFactory(email=data["identifier"], password=data["password"])

        response = client.post("/native/v2/signin", json=data)

        mocked_check_recaptcha_token_is_valid.assert_called()
        assert response.status_code == 200

    def test_fail_when_missing_device_info(self, client):
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
        }
        users_factories.UserFactory(email=data["identifier"], password=data["password"], isActive=True)

        response = client.post("/native/v2/signin", json=data)
        assert response.status_code == 400

        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "deviceInfo": {
                "os": "Windows XP",
                "source": "app",
            },
        }
        response = client.post("/native/v2/signin", json=data)
        assert response.status_code == 400

    def test_fail_when_extra_device_info(self, client):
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

        response = client.post("/native/v2/signin", json=data)
        assert response.status_code == 400


class RefreshAccessTokenTest:
    device_info = {
        "os": "iOS",
        "deviceId": "ID",
        "source": "app",
    }

    @time_machine.travel("2020-03-15", tick=False)
    def test_refresh_token_route_updates_user_last_connection_date(self, client):
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "device_info": self.device_info,
        }
        user = users_factories.UserFactory(
            email=data["identifier"], password=data["password"], lastConnectionDate=datetime(1990, 1, 1)
        )

        refresh_token = create_refresh_token(identity=str(user.id))
        users_factories.NativeUserSessionFactory(
            user=user,
            refreshToken=decode_token(refresh_token)["jti"],
            deviceId=self.device_info["deviceId"],
        )

        client.with_explicit_token(refresh_token)
        refresh_response = client.post("/native/v2/refresh_access_token", json={"device_info": self.device_info})
        assert refresh_response.status_code == 200

        assert refresh_response.json["refreshToken"] != refresh_token
        assert user.lastConnectionDate == datetime(2020, 3, 15)
        assert len(brevo_testing.brevo_requests) == 1

    def test_user_logs_in_and_refreshes_token(self, client):
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "device_info": self.device_info,
        }
        user = users_factories.UserFactory(email=data["identifier"], password=data["password"])

        # Get the refresh and access token
        response = client.post("/native/v2/signin", json=data)
        assert response.status_code == 200
        assert db.session.query(NativeUserSession).count() == 1
        assert (
            db.session.query(NativeUserSession)
            .filter(
                NativeUserSession.accessToken == decode_token(response.json["accessToken"])["jti"],
                NativeUserSession.refreshToken == decode_token(response.json["refreshToken"])["jti"],
                NativeUserSession.deviceId == self.device_info["deviceId"],
                NativeUserSession.userId == user.id,
            )
            .count()
        )

        refresh_token = response.json["refreshToken"]
        access_token = response.json["accessToken"]

        # Ensure the access token is valid
        client.with_explicit_token(access_token)
        response = client.get("/native/v1/me")
        assert response.status_code == 200

        # Ensure the access token contains user.id
        decoded = decode_token(access_token)
        assert decoded["sub"] == str(user.id)

        # Ensure the refresh token can generate a new access token
        client.with_explicit_token(refresh_token)
        response = client.post("/native/v2/refresh_access_token", json={"device_info": self.device_info})
        assert response.status_code == 200, response.json
        assert db.session.query(NativeUserSession).count() == 1
        assert (
            db.session.query(NativeUserSession)
            .filter(
                NativeUserSession.accessToken == decode_token(response.json["accessToken"])["jti"],
                NativeUserSession.refreshToken == decode_token(response.json["refreshToken"])["jti"],
                NativeUserSession.deviceId == self.device_info["deviceId"],
                NativeUserSession.userId == user.id,
            )
            .count()
        )
        access_token = response.json["accessToken"]

        # Ensure the new access token is valid
        client.with_explicit_token(access_token)
        response = client.get("/native/v1/me")
        assert response.status_code == 200

        # Ensure the new access token contains user.id
        decoded = decode_token(access_token)
        assert decoded["sub"] == str(user.id)

    def test_device_info_required(self, client):
        data = {
            "identifier": "user@test.com",
            "password": settings.TEST_DEFAULT_PASSWORD,
            "device_info": self.device_info,
        }
        user = users_factories.UserFactory(email=data["identifier"])

        # Get the refresh
        response = client.post("/native/v2/signin", json=data)
        assert response.status_code == 200
        assert db.session.query(NativeUserSession).count() == 1
        assert (
            db.session.query(NativeUserSession)
            .filter(
                NativeUserSession.accessToken == decode_token(response.json["accessToken"])["jti"],
                NativeUserSession.refreshToken == decode_token(response.json["refreshToken"])["jti"],
                NativeUserSession.deviceId == self.device_info["deviceId"],
                NativeUserSession.userId == user.id,
            )
            .count()
        )

        refresh_token = response.json["refreshToken"]

        # Ensure the device_info is needed for access token refresh
        client.with_explicit_token(refresh_token)
        response = client.post("/native/v2/refresh_access_token", json={})
        assert response.status_code == 400, response.json

        # Ensure the device_id is mandatory for access token refresh
        response = client.post("/native/v2/refresh_access_token", json={"device_info": {"os": "iOS", "source": "app"}})
        assert response.status_code == 400, response.json

    def test_invalid_device_id(self, client):
        user = users_factories.UserFactory()

        refresh_token = create_refresh_token(identity=str(user.id))
        old_session = users_factories.NativeUserSessionFactory(
            user=user,
            refreshToken=decode_token(refresh_token)["jti"],
            deviceId="something different",
        )

        client.with_explicit_token(refresh_token)
        refresh_response = client.post("/native/v2/refresh_access_token", json={"device_info": self.device_info})
        assert refresh_response.status_code == 401

        assert db.session.query(users_models.NativeUserSession).count() == 1
        assert (
            db.session.query(users_models.NativeUserSession)
            .filter(users_models.NativeUserSession.id == old_session.id)
            .count()
            == 1
        )

    def test_no_device_id(self, client):
        user = users_factories.UserFactory()

        refresh_token = create_refresh_token(identity=str(user.id))
        users_factories.NativeUserSessionFactory(
            user=user,
            refreshToken=decode_token(refresh_token)["jti"],
            deviceId="",
        )

        client.with_explicit_token(refresh_token)
        refresh_response = client.post("/native/v2/refresh_access_token", json={"device_info": self.device_info})
        assert refresh_response.status_code == 200

        assert db.session.query(users_models.NativeUserSession).count() == 1
        assert refresh_response.json["refreshToken"] != refresh_token

    def test_no_session(self, client):
        user = users_factories.UserFactory()
        refresh_token = create_refresh_token(identity=str(user.id))

        client.with_explicit_token(refresh_token)
        refresh_response = client.post("/native/v2/refresh_access_token", json={"device_info": self.device_info})
        assert refresh_response.status_code == 401

        assert db.session.query(users_models.NativeUserSession).count() == 0

    def test_with_legacy_token(self, client):
        user = users_factories.UserFactory(email="user@test.com")
        refresh_token = create_refresh_token(identity=user.email, additional_claims={"user_id": user.id})

        client.with_explicit_token(refresh_token)
        response = client.post("/native/v2/refresh_access_token", json={"device_info": self.device_info})
        assert response.status_code == 200
        assert db.session.query(NativeUserSession).count() == 1
        assert (
            db.session.query(NativeUserSession)
            .filter(
                NativeUserSession.accessToken == decode_token(response.json["accessToken"])["jti"],
                NativeUserSession.refreshToken == decode_token(response.json["refreshToken"])["jti"],
                NativeUserSession.deviceId == self.device_info["deviceId"],
                NativeUserSession.userId == user.id,
            )
            .count()
        )

    def test_with_valid_email(self, client):
        user = users_factories.BeneficiaryFactory()
        token = create_refresh_token(
            identity=str(user.id),
            expires_delta=timedelta(seconds=30),
            additional_claims={"user_claims": {"email_hash": hashlib.sha256(user.email.encode()).hexdigest()}},
        )

        users_factories.NativeUserSessionFactory(
            user=user,
            refreshToken=decode_token(token)["jti"],
            deviceId=self.device_info["deviceId"],
        )

        response = client.with_explicit_token(token).post(
            "/native/v2/refresh_access_token", json={"device_info": self.device_info}
        )

        assert response.status_code == 200
        access_token = response.json.get("accessToken")
        assert access_token
        assert db.session.query(NativeUserSession).count() == 1
        assert (
            db.session.query(NativeUserSession)
            .filter(
                NativeUserSession.accessToken == decode_token(access_token)["jti"],
                NativeUserSession.refreshToken == decode_token(token)["jti"],
            )
            .count()
        ) == 0

    def test_with_invalid_email(self, client):
        user = users_factories.BeneficiaryFactory()
        token = create_refresh_token(
            identity=str(user.id),
            expires_delta=timedelta(seconds=30),
            additional_claims={"user_claims": {"email_hash": hashlib.sha256(b"invalid@invalid").hexdigest()}},
        )

        users_factories.NativeUserSessionFactory(
            user=user,
            refreshToken=decode_token(token)["jti"],
            deviceId=self.device_info["deviceId"],
        )

        response = client.with_explicit_token(token).post(
            "/native/v2/refresh_access_token", json={"device_info": self.device_info}
        )

        assert response.status_code == 401


class SSOSigninTest:
    valid_sso_user = SSOUser(
        sub="100428144463745704968",
        email="docteur.cuesta@passkoultour.app",
        email_verified=True,
    )
    device_info = {
        "os": "iOS",
        "deviceId": "ID",
        "source": "app",
    }

    # the provider name must match exactly a `SSOProviderName`
    @pytest.mark.parametrize("sso_provider", ["unknown_sso", "Apple", "GOOGLE"])
    def test_fails_if_unknown_provider(self, sso_provider, client):
        response = client.post(
            f"/native/v2/oauth/{sso_provider}/authorize",
            json={
                "authorizationCode": "4/google_code",
                "oauthStateToken": "wontbechecked",
                "device_info": self.device_info,
            },
        )

        assert response.status_code == 400
        assert response.json == {"error": "Unknown SSO provider"}

    @patch("pcapi.connectors.sso.apple.AppleSSOProvider.validate_token")
    def test_cant_fetch_apple_user(self, mocked_apple_oauth, client):
        oauth_state_token = token_utils.UUIDToken.create(
            token_utils.TokenType.OAUTH_STATE, users_constants.ACCOUNT_CREATION_TOKEN_LIFE_TIME
        )
        mocked_apple_oauth.side_effect = AppleSignInException

        response = client.post(
            "/native/v2/oauth/apple/authorize",
            json={
                "authorizationCode": "4/apple_code",
                "oauthStateToken": oauth_state_token.encoded_token,
                "device_info": self.device_info,
            },
        )

        assert response.status_code == 401
        assert response.json["code"] == "SSO_ERROR"
        assert response.json["general"] == "L'authentification a échoué"

    @patch("pcapi.connectors.sso.google.GoogleSSOProvider.validate_token")
    def test_cant_fetch_google_user(self, mocked_google_oauth, client):
        oauth_state_token = token_utils.UUIDToken.create(
            token_utils.TokenType.OAUTH_STATE, users_constants.ACCOUNT_CREATION_TOKEN_LIFE_TIME
        )
        mocked_google_oauth.side_effect = GoogleSignInException

        response = client.post(
            "/native/v2/oauth/google/authorize",
            json={
                "authorizationCode": "4/google_code",
                "oauthStateToken": oauth_state_token.encoded_token,
                "device_info": self.device_info,
            },
        )

        assert response.status_code == 401
        assert response.json["code"] == "SSO_ERROR"
        assert response.json["general"] == "L'authentification a échoué"

    @patch("pcapi.connectors.sso.google.GoogleSSOProvider.validate_token")
    def test_account_is_active(self, mocked_google_oauth, client, caplog):
        auth_factories.SingleSignOnFactory(
            ssoUserId=self.valid_sso_user.sub, user__email=self.valid_sso_user.email, user__isActive=True
        )
        oauth_state_token = token_utils.UUIDToken.create(
            token_utils.TokenType.OAUTH_STATE, users_constants.ACCOUNT_CREATION_TOKEN_LIFE_TIME
        )
        mocked_google_oauth.return_value = self.valid_sso_user

        with caplog.at_level(logging.INFO):
            response = client.post(
                "/native/v2/oauth/google/authorize",
                json={
                    "authorizationCode": "4/google_code",
                    "oauthStateToken": oauth_state_token.encoded_token,
                    "device_info": self.device_info,
                },
            )

        assert response.status_code == 200
        assert response.json["accountState"] == AccountState.ACTIVE.value
        assert "Successful authentication attempt" in caplog.messages

    @patch("pcapi.connectors.sso.google.GoogleSSOProvider.validate_token")
    def test_account_is_deleted(self, mocked_google_oauth, client):
        user = users_factories.UserFactory(email=self.valid_sso_user.email, isActive=False)
        auth_factories.SingleSignOnFactory(user=user, ssoUserId=self.valid_sso_user.sub)
        history_factories.SuspendedUserActionHistoryFactory(user=user, reason=users_constants.SuspensionReason.DELETED)
        oauth_state_token = token_utils.UUIDToken.create(
            token_utils.TokenType.OAUTH_STATE, users_constants.ACCOUNT_CREATION_TOKEN_LIFE_TIME
        )
        mocked_google_oauth.return_value = self.valid_sso_user

        response = client.post(
            "/native/v2/oauth/google/authorize",
            json={
                "authorizationCode": "4/google_code",
                "oauthStateToken": oauth_state_token.encoded_token,
                "device_info": self.device_info,
            },
        )

        assert response.status_code == 400
        assert response.json["code"] == "SSO_ERROR"

    @patch("pcapi.connectors.sso.google.GoogleSSOProvider.validate_token")
    def test_account_is_anonymized(self, mocked_google_oauth, client):
        user = users_factories.AnonymizedUserFactory(email=self.valid_sso_user.email)
        auth_factories.SingleSignOnFactory(user=user, ssoUserId=self.valid_sso_user.sub)
        oauth_state_token = token_utils.UUIDToken.create(
            token_utils.TokenType.OAUTH_STATE, users_constants.ACCOUNT_CREATION_TOKEN_LIFE_TIME
        )
        mocked_google_oauth.return_value = self.valid_sso_user

        response = client.post(
            "/native/v2/oauth/google/authorize",
            json={
                "authorizationCode": "4/google_code",
                "oauthStateToken": oauth_state_token.encoded_token,
                "device_info": self.device_info,
            },
        )

        assert response.status_code == 400
        assert response.json["code"] == "SSO_ERROR"

    @patch("pcapi.connectors.sso.google.GoogleSSOProvider.validate_token")
    def test_account_creation_token_if_account_does_not_exist(self, mocked_google_oauth, client, caplog):
        oauth_state_token = token_utils.UUIDToken.create(
            token_utils.TokenType.OAUTH_STATE, users_constants.ACCOUNT_CREATION_TOKEN_LIFE_TIME
        )
        mocked_google_oauth.return_value = self.valid_sso_user

        with caplog.at_level(logging.INFO):
            response = client.post(
                "/native/v2/oauth/google/authorize",
                json={
                    "authorizationCode": "4/google_code",
                    "oauthStateToken": oauth_state_token.encoded_token,
                    "device_info": self.device_info,
                },
            )

        assert response.status_code == 401
        assert {"code", "accountCreationToken", "general", "email"} == response.json.keys()
        assert response.json["code"] == "SSO_EMAIL_NOT_FOUND"
        assert response.json["email"] == self.valid_sso_user.email

        decoded_account_creation_token = token_utils.UUIDToken.load_without_checking(
            response.json["accountCreationToken"]
        )
        assert uuid.UUID(decoded_account_creation_token.key_suffix)
        assert SSOUser.model_validate(decoded_account_creation_token.data)
        assert not decoded_account_creation_token.check(
            token_utils.TokenType.ACCOUNT_CREATION, decoded_account_creation_token.key_suffix
        )

    @pytest.mark.parametrize("sso_provider", ("apple", "google"))
    @patch("pcapi.connectors.sso.google.GoogleSSOProvider.validate_token")
    @patch("pcapi.connectors.sso.apple.AppleSSOProvider.validate_token")
    def test_updates_single_sign_on_email_change(self, mocked_apple_oauth, mocked_google_oauth, sso_provider, client):
        user = users_factories.UserFactory(isActive=True)
        google_sso = auth_factories.SingleSignOnFactory(user=user, ssoUserId="old id", ssoProvider=sso_provider)
        oauth_state_token = token_utils.UUIDToken.create(
            token_utils.TokenType.OAUTH_STATE, users_constants.ACCOUNT_CREATION_TOKEN_LIFE_TIME
        )
        mocked_apple_oauth.return_value = self.valid_sso_user
        mocked_google_oauth.return_value = self.valid_sso_user
        user.email = self.valid_sso_user.email

        response = client.post(
            f"/native/v2/oauth/{sso_provider}/authorize",
            json={
                "authorizationCode": "fakeAuthCode",
                "oauthStateToken": oauth_state_token.encoded_token,
                "device_info": self.device_info,
            },
        )

        assert response.status_code == 200
        assert google_sso.ssoUserId == self.valid_sso_user.sub

    @patch("pcapi.connectors.sso.google.GoogleSSOProvider.validate_token")
    def test_single_sign_on_inserts_sso_method_if_email_found(self, mocked_google_oauth, client):
        user = users_factories.UserFactory(email=self.valid_sso_user.email, isActive=True)
        oauth_state_token = token_utils.UUIDToken.create(
            token_utils.TokenType.OAUTH_STATE, users_constants.ACCOUNT_CREATION_TOKEN_LIFE_TIME
        )
        mocked_google_oauth.return_value = self.valid_sso_user

        response = client.post(
            "/native/v2/oauth/google/authorize",
            json={
                "authorizationCode": "4/google_code",
                "oauthStateToken": oauth_state_token.encoded_token,
                "device_info": self.device_info,
            },
        )

        assert response.status_code == 200

        created_sso = (
            db.session.query(SingleSignOn).filter(SingleSignOn.user == user, SingleSignOn.ssoProvider == "google").one()
        )
        assert created_sso.ssoUserId == self.valid_sso_user.sub

    @patch("pcapi.connectors.sso.google.GoogleSSOProvider.validate_token")
    def test_single_sign_on_raises_if_email_not_validated(self, mocked_google_oauth, client):
        users_factories.UserFactory(email=self.valid_sso_user.email, isActive=True)
        oauth_state_token = token_utils.UUIDToken.create(
            token_utils.TokenType.OAUTH_STATE, users_constants.ACCOUNT_CREATION_TOKEN_LIFE_TIME
        )
        unvalidated_email_google_user = copy.deepcopy(self.valid_sso_user)
        unvalidated_email_google_user.email_verified = False
        mocked_google_oauth.return_value = unvalidated_email_google_user

        response = client.post(
            "/native/v2/oauth/google/authorize",
            json={
                "authorizationCode": "4/google_code",
                "oauthStateToken": oauth_state_token.encoded_token,
                "device_info": self.device_info,
            },
        )

        assert response.status_code == 400

    @patch("pcapi.connectors.sso.google.GoogleSSOProvider.validate_token")
    def test_single_sign_on_validates_email_and_deletes_password(self, mocked_google_oauth, client, caplog):
        user = users_factories.UserFactory(email=self.valid_sso_user.email, isEmailValidated=False)
        oauth_state_token = token_utils.UUIDToken.create(
            token_utils.TokenType.OAUTH_STATE, users_constants.ACCOUNT_CREATION_TOKEN_LIFE_TIME
        )
        mocked_google_oauth.return_value = self.valid_sso_user

        response = client.post(
            "/native/v2/oauth/google/authorize",
            json={
                "authorizationCode": "4/google_code",
                "oauthStateToken": oauth_state_token.encoded_token,
                "device_info": self.device_info,
            },
        )

        assert response.status_code == 200, response.json
        assert user.isEmailValidated
        assert user.password is None

    @pytest.mark.parametrize("sso_provider", ("apple", "google"))
    @patch("pcapi.connectors.sso.google.GoogleSSOProvider.validate_token")
    @patch("pcapi.connectors.sso.apple.AppleSSOProvider.validate_token")
    def test_single_sign_on_does_not_duplicate_ssos(
        self, mocked_apple_oauth, mocked_google_oauth, sso_provider, client
    ):
        single_sign_on = auth_factories.SingleSignOnFactory(
            user__email=self.valid_sso_user.email, ssoUserId=self.valid_sso_user.sub, ssoProvider=sso_provider
        )
        oauth_state_token = token_utils.UUIDToken.create(
            token_utils.TokenType.OAUTH_STATE, users_constants.ACCOUNT_CREATION_TOKEN_LIFE_TIME
        )
        mocked_apple_oauth.return_value = self.valid_sso_user
        mocked_google_oauth.return_value = self.valid_sso_user

        response = client.post(
            f"/native/v2/oauth/{sso_provider}/authorize",
            json={
                "authorizationCode": "fakeAuthCode",
                "oauthStateToken": oauth_state_token.encoded_token,
                "device_info": self.device_info,
            },
        )

        assert response.status_code == 200
        assert db.session.query(SingleSignOn).filter(SingleSignOn.user == single_sign_on.user).count() == 1

    def test_oauth_state_token_past_expiration_date(self, client):
        with time_machine.travel("2022-01-01"):
            oauth_state_token = token_utils.UUIDToken.create(
                token_utils.TokenType.OAUTH_STATE, users_constants.ACCOUNT_CREATION_TOKEN_LIFE_TIME
            )

        response = client.post(
            "/native/v2/oauth/google/authorize",
            json={
                "authorizationCode": "4/google_code",
                "oauthStateToken": oauth_state_token.encoded_token,
                "device_info": self.device_info,
            },
        )

        assert response.status_code == 400, response.json
        assert response.json["code"] == "SSO_LOGIN_TIMEOUT"

    def test_oauth_state_token_expired(self, client):
        oauth_state_token = token_utils.UUIDToken.create(
            token_utils.TokenType.OAUTH_STATE, users_constants.ACCOUNT_CREATION_TOKEN_LIFE_TIME
        )
        oauth_state_token.expire()

        response = client.post(
            "/native/v2/oauth/google/authorize",
            json={
                "authorizationCode": "4/google_code",
                "oauthStateToken": oauth_state_token.encoded_token,
                "device_info": self.device_info,
            },
        )

        assert response.status_code == 400, response.json
        assert response.json["code"] == "SSO_LOGIN_TIMEOUT"

    @patch("pcapi.connectors.sso.google.GoogleSSOProvider.validate_token")
    def test_authorization_expires_oauth_state_token(self, mocked_google_oauth, client):
        auth_factories.SingleSignOnFactory(
            ssoUserId=self.valid_sso_user.sub, user__email=self.valid_sso_user.email, user__isActive=True
        )
        oauth_state_token = token_utils.UUIDToken.create(
            token_utils.TokenType.OAUTH_STATE, users_constants.ACCOUNT_CREATION_TOKEN_LIFE_TIME
        )
        mocked_google_oauth.return_value = self.valid_sso_user

        response = client.post(
            "/native/v2/oauth/google/authorize",
            json={
                "authorizationCode": "4/google_code",
                "oauthStateToken": oauth_state_token.encoded_token,
                "device_info": self.device_info,
            },
        )

        assert response.status_code == 200, response.json
        assert not token_utils.UUIDToken.token_exists(token_utils.TokenType.OAUTH_STATE, oauth_state_token.key_suffix)

    def test_oauth_state_token_creation(self, client):
        with assert_num_queries(0):
            response = client.get("/native/v2/oauth/state")
            assert response.status_code == 200, response.json

        oauth_state_token = token_utils.UUIDToken.load_without_checking(response.json["oauthStateToken"])
        assert uuid.UUID(oauth_state_token.key_suffix)
        assert not oauth_state_token.check(token_utils.TokenType.OAUTH_STATE, oauth_state_token.key_suffix)

    @patch("pcapi.connectors.sso.google.GoogleSSOProvider.validate_token")
    def test_oauth_state_token_roundtrip(self, mocked_google_oauth, client):
        auth_factories.SingleSignOnFactory(
            ssoUserId=self.valid_sso_user.sub, user__email=self.valid_sso_user.email, user__isActive=True
        )
        mocked_google_oauth.return_value = self.valid_sso_user

        oauth_state_token_response = client.get("/native/v2/oauth/state")
        authorization_response = client.post(
            "/native/v2/oauth/google/authorize",
            json={
                "authorizationCode": "4/google_code",
                "oauthStateToken": oauth_state_token_response.json["oauthStateToken"],
                "device_info": self.device_info,
            },
        )

        assert authorization_response.status_code == 200, authorization_response.json

    @pytest.mark.parametrize("header,is_web", [("web", True), ("", False), ("other", False)])
    @patch("pcapi.connectors.sso.google.GoogleSSOProvider.validate_token", autospec=True)
    def test_get_platform_from_request_headers(self, mocked_google_oauth, client, header, is_web):
        auth_factories.SingleSignOnFactory(
            ssoUserId=self.valid_sso_user.sub, user__email=self.valid_sso_user.email, user__isActive=True
        )
        oauth_state_token = token_utils.UUIDToken.create(
            token_utils.TokenType.OAUTH_STATE, users_constants.ACCOUNT_CREATION_TOKEN_LIFE_TIME
        )
        mocked_google_oauth.return_value = self.valid_sso_user

        response = client.post(
            "/native/v2/oauth/google/authorize",
            json={
                "authorizationCode": "4/google_code",
                "oauthStateToken": oauth_state_token.encoded_token,
                "device_info": self.device_info,
            },
            headers={"platform": header},
        )

        assert response.status_code == 200, response.json
        provider, authorization_code = mocked_google_oauth.call_args.args
        assert authorization_code == "4/google_code"
        assert provider.client_type == ("web" if is_web else "mobile")

    def test_single_sign_on_fail_when_missing_device_info(self, client):
        auth_factories.SingleSignOnFactory(
            ssoUserId=self.valid_sso_user.sub, user__email=self.valid_sso_user.email, user__isActive=True
        )
        oauth_state_token = token_utils.UUIDToken.create(
            token_utils.TokenType.OAUTH_STATE, users_constants.ACCOUNT_CREATION_TOKEN_LIFE_TIME
        )

        response = client.post(
            "/native/v2/oauth/google/authorize",
            json={"authorizationCode": "4/google_code", "oauthStateToken": oauth_state_token.encoded_token},
        )

        assert response.status_code == 400

    @patch("pcapi.connectors.sso.apple.AppleSSOProvider.validate_token")
    def test_apple_denied_without_sso_link_and_without_email(self, mocked_apple_oauth, client):
        # Without an existing SSO link we cannot identify the user by sub alone: the email is
        # required to match or create an account, so the login must be denied when it is missing.
        oauth_state_token = token_utils.UUIDToken.create(
            token_utils.TokenType.OAUTH_STATE, users_constants.ACCOUNT_CREATION_TOKEN_LIFE_TIME
        )
        apple_user_without_email = SSOUser(
            sub=self.valid_sso_user.sub,
            email=None,
            email_verified=None,
            extra_data=None,
        )
        mocked_apple_oauth.return_value = apple_user_without_email

        response = client.post(
            "/native/v2/oauth/apple/authorize",
            json={
                "authorizationCode": "4/apple_code",
                "oauthStateToken": oauth_state_token.encoded_token,
                "device_info": self.device_info,
            },
        )

        assert response.status_code == 400
        assert response.json["code"] == "SSO_ERROR"


class SSORefreshTokenPersistenceTest:
    valid_sso_user = SSOUser(
        sub="100428144463745704968",
        email="docteur.cuesta@passculture.app",  # gitleaks:allow
        email_verified=True,
        extra_data={"mobile": "apple-refresh-token"},
    )
    device_info = {
        "os": "iOS",
        "deviceId": "ID",
        "source": "app",
    }

    @patch("pcapi.connectors.sso.apple.AppleSSOProvider.validate_token")
    def test_persists_encrypted_refresh_token(self, mocked_apple_oauth, client):
        user = users_factories.UserFactory(email=self.valid_sso_user.email, isActive=True)
        oauth_state_token = token_utils.UUIDToken.create(
            token_utils.TokenType.OAUTH_STATE, users_constants.ACCOUNT_CREATION_TOKEN_LIFE_TIME
        )
        mocked_apple_oauth.return_value = self.valid_sso_user

        response = client.post(
            "/native/v2/oauth/apple/authorize",
            json={
                "authorizationCode": "4/apple_code",
                "oauthStateToken": oauth_state_token.encoded_token,
                "device_info": self.device_info,
            },
        )

        assert response.status_code == 200
        sso = (
            db.session.query(SingleSignOn).filter(SingleSignOn.user == user, SingleSignOn.ssoProvider == "apple").one()
        )
        assert sso.ssoExtraData is not None
        assert sso.ssoExtraData == {"mobile": "apple-refresh-token"}

    @patch("pcapi.connectors.sso.apple.AppleSSOProvider.validate_token")
    def test_overwrite_existing_refresh_token_on_relog(self, mocked_apple_oauth, client):
        user = users_factories.UserFactory(email=self.valid_sso_user.email, isActive=True)
        auth_factories.SingleSignOnFactory(
            user=user,
            ssoProvider="apple",
            ssoUserId=self.valid_sso_user.sub,
            ssoExtraData={"mobile": "previous-token"},
        )
        oauth_state_token = token_utils.UUIDToken.create(
            token_utils.TokenType.OAUTH_STATE, users_constants.ACCOUNT_CREATION_TOKEN_LIFE_TIME
        )
        mocked_apple_oauth.return_value = self.valid_sso_user

        response = client.post(
            "/native/v2/oauth/apple/authorize",
            json={
                "authorizationCode": "4/apple_code",
                "oauthStateToken": oauth_state_token.encoded_token,
                "device_info": self.device_info,
            },
        )

        assert response.status_code == 200
        sso = (
            db.session.query(SingleSignOn).filter(SingleSignOn.user == user, SingleSignOn.ssoProvider == "apple").one()
        )
        assert sso.ssoExtraData is not None
        assert sso.ssoExtraData == {"mobile": "apple-refresh-token"}


class SSOAttachAccountTest:
    apple_sso_user = SSOUser(
        sub="001234.apple-sub",
        email="xyz123@privaterelay.appleid.com",
        email_verified=True,
        is_private_email=True,
        extra_data={"mobile": "apple-refresh-token"},
    )
    google_sso_user = SSOUser(
        sub="100428144463745704968",
        email="docteur.cuesta@passkoultour.app",
        email_verified=True,
    )
    device_info = {
        "os": "iOS",
        "deviceId": "ID",
        "source": "app",
    }

    def _create_oauth_state_token(self) -> token_utils.UUIDToken:
        return token_utils.UUIDToken.create(
            token_utils.TokenType.OAUTH_STATE, users_constants.ACCOUNT_CREATION_TOKEN_LIFE_TIME
        )

    def _attach(self, client, provider, oauth_state_token=None):
        oauth_state_token = oauth_state_token or self._create_oauth_state_token()
        return client.post(
            f"/native/v2/sso/{provider}",
            json={
                "authorizationCode": f"4/{provider}_code",
                "oauthStateToken": oauth_state_token.encoded_token,
                "device_info": self.device_info,
            },
        )

    def _get_ssos(self, user):
        return db.session.query(SingleSignOn).filter(SingleSignOn.userId == user.id).all()

    @patch("pcapi.connectors.sso.apple.AppleSSOProvider.validate_token")
    def test_attach_apple_sso(self, mocked_apple_oauth, client):
        user = users_factories.UserFactory(email=self.apple_sso_user.email, isEmailValidated=True)
        mocked_apple_oauth.return_value = self.apple_sso_user

        response = self._attach(client.with_token(user), "apple")

        assert response.status_code == 204, response.json
        [sso] = self._get_ssos(user)
        assert sso.ssoProvider == "apple"
        assert sso.ssoUserId == self.apple_sso_user.sub
        assert sso.ssoExtraData == {"mobile": "apple-refresh-token"}

    @patch("pcapi.connectors.sso.google.GoogleSSOProvider.validate_token")
    def test_attach_google_sso(self, mocked_google_oauth, client):
        user = users_factories.UserFactory(email=self.google_sso_user.email, isEmailValidated=True)
        mocked_google_oauth.return_value = self.google_sso_user

        response = self._attach(client.with_token(user), "google")

        assert response.status_code == 204, response.json
        [sso] = self._get_ssos(user)
        assert sso.ssoProvider == "google"
        assert sso.ssoUserId == self.google_sso_user.sub

    @pytest.mark.usefixtures("clean_database")
    @patch("pcapi.connectors.sso.apple.AppleSSOProvider.validate_token")
    def test_attached_sso_is_committed(self, mocked_apple_oauth, client):
        # the other tests read the SSO in the request session: this one checks that it is really committed
        user = users_factories.UserFactory(email=self.apple_sso_user.email, isEmailValidated=True)
        user_id = user.id
        mocked_apple_oauth.return_value = self.apple_sso_user

        response = self._attach(client.with_token(user), "apple")

        assert response.status_code == 204, response.json
        db.session.close()  # drop everything that was not committed
        [sso] = db.session.query(SingleSignOn).filter(SingleSignOn.userId == user_id).all()
        assert sso.ssoProvider == "apple"
        assert sso.ssoUserId == self.apple_sso_user.sub
        assert sso.ssoExtraData == {"mobile": "apple-refresh-token"}

    @patch("pcapi.connectors.sso.apple.AppleSSOProvider.validate_token")
    def test_attach_sso_with_email_different_from_account_email(self, mocked_apple_oauth, client):
        user = users_factories.UserFactory(email="jeune@example.com", isEmailValidated=True)
        mocked_apple_oauth.return_value = self.apple_sso_user

        response = self._attach(client.with_token(user), "apple")

        assert response.status_code == 204, response.json
        [sso] = self._get_ssos(user)
        assert sso.ssoUserId == self.apple_sso_user.sub
        assert user.email == "jeune@example.com"

    @patch("pcapi.connectors.sso.google.GoogleSSOProvider.validate_token")
    def test_account_email_not_validated(self, mocked_google_oauth, client):
        user = users_factories.UserFactory(email=self.google_sso_user.email, isEmailValidated=False)
        mocked_google_oauth.return_value = self.google_sso_user

        response = self._attach(client.with_token(user), "google")

        assert response.status_code == 401
        assert response.json["code"] == "SSO_UNVERIFIED_EMAIL"
        assert self._get_ssos(user) == []

    @patch("pcapi.connectors.sso.google.GoogleSSOProvider.validate_token")
    def test_sso_already_attached_to_another_account(self, mocked_google_oauth, client):
        existing_sso = auth_factories.SingleSignOnFactory(ssoProvider="google", ssoUserId=self.google_sso_user.sub)
        account_a = existing_sso.user
        account_b = users_factories.UserFactory(isEmailValidated=True)
        mocked_google_oauth.return_value = self.google_sso_user

        response = self._attach(client.with_token(account_b), "google")

        assert response.status_code == 400
        assert response.json["code"] == "SSO_ATTACHED_TO_ANOTHER_ACCOUNT"
        assert self._get_ssos(account_b) == []
        [sso] = self._get_ssos(account_a)
        assert sso.ssoUserId == self.google_sso_user.sub

    @patch("pcapi.connectors.sso.apple.AppleSSOProvider.validate_token")
    def test_provider_already_attached_to_account(self, mocked_apple_oauth, client):
        user = users_factories.UserFactory(isEmailValidated=True)
        auth_factories.SingleSignOnFactory(
            user=user,
            ssoProvider="apple",
            ssoUserId="previous-apple-sub",
            ssoExtraData={"mobile": "previous-token"},
        )
        mocked_apple_oauth.return_value = self.apple_sso_user

        response = self._attach(client.with_token(user), "apple")

        assert response.status_code == 400
        assert response.json["code"] == "SSO_ALREADY_ATTACHED"
        [sso] = self._get_ssos(user)
        assert sso.ssoUserId == "previous-apple-sub"
        assert sso.ssoExtraData == {"mobile": "previous-token"}

    @pytest.mark.parametrize(
        "provider,validate_token_path,exception",
        [
            ("apple", "pcapi.connectors.sso.apple.AppleSSOProvider.validate_token", AppleSignInException),
            ("google", "pcapi.connectors.sso.google.GoogleSSOProvider.validate_token", GoogleSignInException),
        ],
    )
    def test_invalid_provider_code(self, provider, validate_token_path, exception, client):
        user = users_factories.UserFactory(isEmailValidated=True)

        with patch(validate_token_path, side_effect=exception):
            response = self._attach(client.with_token(user), provider)

        assert response.status_code == 401
        assert response.json["code"] == "SSO_ERROR"
        assert self._get_ssos(user) == []

    @patch("pcapi.connectors.sso.google.GoogleSSOProvider.validate_token")
    def test_oauth_state_token_expired(self, mocked_google_oauth, client):
        user = users_factories.UserFactory(isEmailValidated=True)
        oauth_state_token = self._create_oauth_state_token()
        oauth_state_token.expire()
        mocked_google_oauth.return_value = self.google_sso_user

        response = self._attach(client.with_token(user), "google", oauth_state_token)

        assert response.status_code == 400
        assert response.json["code"] == "SSO_LOGIN_TIMEOUT"
        assert self._get_ssos(user) == []
        mocked_google_oauth.assert_not_called()

    @patch("pcapi.connectors.sso.google.GoogleSSOProvider.validate_token")
    def test_oauth_state_token_past_expiration_date(self, mocked_google_oauth, client):
        user = users_factories.UserFactory(isEmailValidated=True)
        with time_machine.travel("2022-01-01"):
            oauth_state_token = self._create_oauth_state_token()
        mocked_google_oauth.return_value = self.google_sso_user

        response = self._attach(client.with_token(user), "google", oauth_state_token)

        assert response.status_code == 400
        assert response.json["code"] == "SSO_LOGIN_TIMEOUT"
        assert self._get_ssos(user) == []

    @patch("pcapi.connectors.sso.google.GoogleSSOProvider.validate_token")
    def test_attach_expires_oauth_state_token(self, mocked_google_oauth, client):
        user = users_factories.UserFactory(isEmailValidated=True)
        oauth_state_token = self._create_oauth_state_token()
        mocked_google_oauth.return_value = self.google_sso_user

        response = self._attach(client.with_token(user), "google", oauth_state_token)

        assert response.status_code == 204, response.json
        assert not token_utils.UUIDToken.token_exists(token_utils.TokenType.OAUTH_STATE, oauth_state_token.key_suffix)

    @patch("pcapi.connectors.sso.google.GoogleSSOProvider.validate_token")
    def test_unauthenticated(self, mocked_google_oauth, client):
        response = self._attach(client, "google")

        assert response.status_code == 401
        mocked_google_oauth.assert_not_called()

    def test_unknown_provider(self, client):
        user = users_factories.UserFactory(isEmailValidated=True)

        response = self._attach(client.with_token(user), "unknown_sso")

        assert response.status_code == 400
        assert self._get_ssos(user) == []

    @patch("pcapi.connectors.sso.google.GoogleSSOProvider.validate_token")
    def test_sso_email_not_verified(self, mocked_google_oauth, client):
        user = users_factories.UserFactory(isEmailValidated=True)
        mocked_google_oauth.return_value = self.google_sso_user.model_copy(update={"email_verified": False})

        response = self._attach(client.with_token(user), "google")

        assert response.status_code == 401
        assert response.json["code"] == "SSO_UNVERIFIED_EMAIL"
        assert self._get_ssos(user) == []

    @patch("pcapi.connectors.sso.google.GoogleSSOProvider.validate_token")
    def test_account_email_validation_unknown(self, mocked_google_oauth, client):
        user = users_factories.UserFactory(isEmailValidated=None)
        mocked_google_oauth.return_value = self.google_sso_user

        response = self._attach(client.with_token(user), "google")

        assert response.status_code == 401
        assert response.json["code"] == "SSO_UNVERIFIED_EMAIL"
        assert self._get_ssos(user) == []

    @patch("pcapi.connectors.sso.google.GoogleSSOProvider.validate_token")
    def test_deleted_account(self, mocked_google_oauth, client):
        user = users_factories.UserFactory(isActive=False, isEmailValidated=True)
        history_factories.SuspendedUserActionHistoryFactory(user=user, reason=users_constants.SuspensionReason.DELETED)
        mocked_google_oauth.return_value = self.google_sso_user

        response = self._attach(client.with_token(user), "google")

        assert response.status_code == 401
        mocked_google_oauth.assert_not_called()
        assert self._get_ssos(user) == []

    @patch("pcapi.connectors.sso.google.GoogleSSOProvider.validate_token")
    def test_anonymized_account(self, mocked_google_oauth, client):
        user = users_factories.AnonymizedUserFactory(isEmailValidated=True)
        mocked_google_oauth.return_value = self.google_sso_user

        response = self._attach(client.with_token(user), "google")

        assert response.status_code == 401
        assert response.json["code"] == "SSO_ACCOUNT_NOT_ACTIVE"
        assert self._get_ssos(user) == []

    @pytest.mark.parametrize(
        "previous_account_factory",
        [
            pytest.param(
                lambda: (
                    history_factories.SuspendedUserActionHistoryFactory(
                        user__isActive=False, reason=users_constants.SuspensionReason.DELETED
                    ).user
                ),
                id="deleted account",
            ),
            pytest.param(users_factories.AnonymizedUserFactory, id="anonymized account"),
        ],
    )
    @patch("pcapi.connectors.sso.google.GoogleSSOProvider.validate_token")
    def test_sso_attached_to_closed_account(self, mocked_google_oauth, previous_account_factory, client):
        previous_account = previous_account_factory()
        auth_factories.SingleSignOnFactory(
            user=previous_account, ssoProvider="google", ssoUserId=self.google_sso_user.sub
        )
        user = users_factories.UserFactory(isEmailValidated=True)
        mocked_google_oauth.return_value = self.google_sso_user

        response = self._attach(client.with_token(user), "google")

        assert response.status_code == 400
        assert response.json["code"] == "SSO_ATTACHED_TO_ANOTHER_ACCOUNT"
        assert self._get_ssos(user) == []
        [sso] = self._get_ssos(previous_account)
        assert sso.ssoUserId == self.google_sso_user.sub


class SSORemoveAccountTest:
    google_sso_user = SSOUser(
        sub="100428144463745704968",
        email="docteur.cuesta@passkoultour.app",
        email_verified=True,
    )
    device_info = {
        "os": "iOS",
        "deviceId": "ID",
        "source": "app",
    }

    def _remove(self, client, sso_id):
        return client.delete(f"/native/v2/sso/{sso_id}")

    def _get_ssos(self, user):
        return db.session.query(SingleSignOn).filter(SingleSignOn.userId == user.id).all()

    def test_remove_google_sso(self, client):
        user = users_factories.UserFactory(isEmailValidated=True)
        sso = auth_factories.SingleSignOnFactory(user=user, ssoProvider="google")

        response = self._remove(client.with_token(user), sso.id)

        assert response.status_code == 204, response.json
        assert self._get_ssos(user) == []

    @patch("pcapi.connectors.sso.apple.AppleSSOProvider.revoke_access")
    def test_remove_apple_sso_revokes_apple_token(self, mocked_revoke_access, client):
        user = users_factories.UserFactory(isEmailValidated=True)
        sso = auth_factories.SingleSignOnFactory(
            user=user, ssoProvider="apple", ssoExtraData={"mobile": "apple-refresh-token"}
        )

        response = self._remove(client.with_token(user), sso.id)

        assert response.status_code == 204, response.json
        mocked_revoke_access.assert_called_once_with("apple-refresh-token")
        assert self._get_ssos(user) == []

    @pytest.mark.usefixtures("clean_database")
    def test_removed_sso_is_committed(self, client):
        # the other tests read the SSOs in the request session: this one checks that the deletion is really committed
        user = users_factories.UserFactory(isEmailValidated=True)
        user_id = user.id
        sso = auth_factories.SingleSignOnFactory(user=user, ssoProvider="google")

        response = self._remove(client.with_token(user), sso.id)

        assert response.status_code == 204, response.json
        db.session.close()  # drop everything that was not committed
        assert db.session.query(SingleSignOn).filter(SingleSignOn.userId == user_id).count() == 0

    def test_remove_sso_without_password_when_another_sso_remains(self, client):
        user = users_factories.UserFactory(isEmailValidated=True)
        user.password = None
        auth_factories.SingleSignOnFactory(user=user, ssoProvider="apple")
        google_sso = auth_factories.SingleSignOnFactory(user=user, ssoProvider="google")

        response = self._remove(client.with_token(user), google_sso.id)

        assert response.status_code == 204, response.json
        [sso] = self._get_ssos(user)
        assert sso.ssoProvider == "apple"

    def test_remove_last_sso_without_password(self, client):
        user = users_factories.UserFactory(isEmailValidated=True)
        user.password = None
        sso = auth_factories.SingleSignOnFactory(user=user, ssoProvider="google")

        response = self._remove(client.with_token(user), sso.id)

        assert response.status_code == 400
        assert response.json["code"] == "SSO_UNAUTHORIZED_REMOVE"
        assert self._get_ssos(user) == [sso]
        assert user.password is None

    def test_unknown_sso(self, client):
        user = users_factories.UserFactory(isEmailValidated=True)

        response = self._remove(client.with_token(user), 0)

        assert response.status_code == 400
        assert response.json["code"] == "SSO_USER_NOT_FOUND"

    def test_sso_of_another_account(self, client):
        user = users_factories.UserFactory(isEmailValidated=True)
        auth_factories.SingleSignOnFactory(user=user, ssoProvider="google")
        other_sso = auth_factories.SingleSignOnFactory(ssoProvider="google")

        response = self._remove(client.with_token(user), other_sso.id)

        assert response.status_code == 400
        assert response.json["code"] == "SSO_ATTACHED_TO_ANOTHER_ACCOUNT"
        assert db.session.query(SingleSignOn).filter(SingleSignOn.id == other_sso.id).count() == 1

    def test_unauthenticated(self, client):
        sso = auth_factories.SingleSignOnFactory(ssoProvider="google")

        response = self._remove(client, sso.id)

        assert response.status_code == 401
        assert db.session.query(SingleSignOn).filter(SingleSignOn.id == sso.id).count() == 1

    @patch("pcapi.connectors.sso.google.GoogleSSOProvider.validate_token")
    def test_removed_sso_no_longer_logs_in(self, mocked_google_oauth, client):
        user = users_factories.UserFactory(email="jeune@example.com", isEmailValidated=True)
        sso = auth_factories.SingleSignOnFactory(user=user, ssoProvider="google", ssoUserId=self.google_sso_user.sub)
        response = self._remove(client.with_token(user), sso.id)
        assert response.status_code == 204, response.json

        mocked_google_oauth.return_value = self.google_sso_user
        oauth_state_token = token_utils.UUIDToken.create(
            token_utils.TokenType.OAUTH_STATE, users_constants.ACCOUNT_CREATION_TOKEN_LIFE_TIME
        )
        response = client.post(
            "/native/v2/oauth/google/authorize",
            json={
                "authorizationCode": "4/google_code",
                "oauthStateToken": oauth_state_token.encoded_token,
                "device_info": self.device_info,
            },
        )

        assert response.status_code == 401
        assert response.json["code"] == "SSO_EMAIL_NOT_FOUND"
        assert self._get_ssos(user) == []

    def test_invalid_sso_id(self, client):
        user = users_factories.UserFactory(isEmailValidated=True)

        response = self._remove(client.with_token(user), "not-an-id")

        # only matches the `POST /sso/<sso_provider>` route
        assert response.status_code == 405
