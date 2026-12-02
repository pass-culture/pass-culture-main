import json
import secrets
from datetime import timedelta
from unittest.mock import patch
from urllib.parse import parse_qs
from urllib.parse import urlparse

import pytest

import pcapi.core.mails.testing as mails_testing
import pcapi.core.users.constants as users_constants
from pcapi.core import token as token_utils
from pcapi.core.users import factories as users_factories
from pcapi.core.users import models as users_models
from pcapi.models import db
from pcapi.routes.native.v1.api_errors import account as account_errors
from pcapi.utils import date as date_utils


pytestmark = pytest.mark.usefixtures("db_session")


class UpdateUserEmailTest:
    identifier = "email@example.com"

    def test_update_user_email(self, client):
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier)

        response = client.with_token(user).post("/native/v2/profile/update_email")

        assert response.status_code == 204, response.json

        user = db.session.query(users_models.User).filter_by(email=self.identifier).one()
        assert user.email == self.identifier  # email not updated until validation link is used
        assert user.email_history[0].author == user
        assert len(mails_testing.outbox) == 1  # one confirmation email to the current address

        base_url_params = _get_last_sent_email_url_params()
        assert {"token", "expiration_timestamp"} <= base_url_params.keys()

    def test_update_email_user_not_connected(self, app, client):
        response = client.post("/native/v2/profile/update_email")

        assert response.status_code == 401, response.json

    @pytest.mark.settings(MAX_EMAIL_UPDATE_ATTEMPTS=1)
    @patch("pcapi.core.users.email.update.check_no_ongoing_email_update_request")
    def test_update_email_too_many_attempts(self, _ongoing_email_check_mock, client):
        user = users_factories.UserFactory()

        response = client.with_token(user).post("/native/v2/profile/update_email")
        assert response.status_code == 204
        response = client.with_token(user).post("/native/v2/profile/update_email")

        assert response.status_code == 400
        assert response.json["error_code"] == account_errors.EMAIL_UPDATE_LIMIT.code
        assert response.json["message"] == account_errors.EMAIL_UPDATE_LIMIT.message

    def test_ongoing_email_update_blocks_the_next_update_request(self, client):
        user = users_factories.UserFactory()

        first_response = client.with_token(user).post("/native/v2/profile/update_email")
        assert first_response.status_code == 204
        second_response = client.with_token(user).post("/native/v2/profile/update_email")

        assert second_response.status_code == 400
        assert second_response.json["error_code"] == account_errors.EMAIL_UPDATE_PENDING.code
        assert second_response.json["message"] == account_errors.EMAIL_UPDATE_PENDING.message


class ConfirmUserEmailUpdateTest:
    default_token = secrets.token_urlsafe(64)  # reuse the same token for all tests and avoid security warning

    def _initialize_secure_token(self, redis, user):
        redis.set(
            f"pcapi:token:{token_utils.TokenType.EMAIL_CHANGE_CONFIRMATION.value}:{self.default_token}",
            json.dumps({"user_id": user.id}),
            ex=users_constants.EMAIL_CHANGE_TOKEN_LIFE_TIME,
        )
        redis.set(
            f"pcapi:token:{token_utils.TokenType.EMAIL_CHANGE_CONFIRMATION.value}:last:{user.id}", self.default_token
        )

    def test_email_update_confirmation_with_secure_token(self, client, redis):
        user = users_factories.BeneficiaryGrant18Factory()
        self._initialize_secure_token(redis, user)

        response = client.post("/native/v2/profile/email_update/confirm", json={"token": self.default_token})

        assert response.status_code == 200, response.json
        token = response.json["newEmailSelectionToken"]
        assert json.loads(
            redis.get(f"pcapi:token:{token_utils.TokenType.EMAIL_CHANGE_NEW_EMAIL_SELECTION.value}:{token}")
        ) == {"user_id": user.id}
        assert not redis.exists(
            f"pcapi:token:{token_utils.TokenType.EMAIL_CHANGE_CONFIRMATION.value}:{self.default_token}"
        )

        # ensure the access token is valid
        protected_response = client.get(
            "/native/v1/me", headers={"Authorization": f"Bearer {response.json['accessToken']}"}
        )
        assert protected_response.status_code == 200

        # ensure the refresh token is valid
        refresh_response = client.post(
            "/native/v2/refresh_access_token",
            json={
                "device_info": {
                    "device_id": "idv_qwerty1234",
                    "os": "testOS",
                    "source": "somthing",
                },
            },
            headers={"Authorization": f"Bearer {response.json['refreshToken']}"},
        )
        assert refresh_response.status_code == 200

        # no password token because the user already has a password
        assert response.json["resetPasswordToken"] is None

    def test_email_update_confirmation(self, client, redis):
        user = users_factories.BeneficiaryGrant18Factory()
        token = token_utils.Token.create(
            type_=token_utils.TokenType.EMAIL_CHANGE_CONFIRMATION,
            ttl=users_constants.EMAIL_CHANGE_TOKEN_LIFE_TIME,
            user_id=user.id,
        ).encoded_token

        response = client.post("/native/v2/profile/email_update/confirm", json={"token": token})

        assert response.status_code == 200, response.json
        selection_token = response.json["newEmailSelectionToken"]
        assert json.loads(
            redis.get(f"pcapi:token:{token_utils.TokenType.EMAIL_CHANGE_NEW_EMAIL_SELECTION.value}:{selection_token}")
        ) == {"user_id": user.id}

        # ensure the access token is valid
        protected_response = client.get(
            "/native/v1/me", headers={"Authorization": f"Bearer {response.json['accessToken']}"}
        )
        assert protected_response.status_code == 200

        # ensure the refresh token is valid
        refresh_response = client.post(
            "/native/v2/refresh_access_token",
            json={
                "device_info": {
                    "device_id": "idv_qwerty1234",
                    "os": "testOS",
                    "source": "somthing",
                },
            },
            headers={"Authorization": f"Bearer {response.json['refreshToken']}"},
        )
        assert refresh_response.status_code == 200

        # no password token because the user already has a password
        assert response.json["resetPasswordToken"] is None

    def test_email_update_confirmation_without_password_with_secure_token(self, client, redis):
        user = users_factories.UserFactory(password=None)
        self._initialize_secure_token(redis, user)

        response = client.post("/native/v2/profile/email_update/confirm", json={"token": self.default_token})

        assert response.status_code == 200, response.json
        encoded_token = response.json["resetPasswordToken"]
        assert encoded_token is not None
        assert json.loads(redis.get(f"pcapi:token:{token_utils.TokenType.RESET_PASSWORD.value}:{encoded_token}")) == {
            "user_id": user.id
        }

    def test_email_update_confirmation_without_password(self, client, redis):
        user = users_factories.UserFactory(password=None)
        token = token_utils.Token.create(
            type_=token_utils.TokenType.EMAIL_CHANGE_CONFIRMATION,
            ttl=users_constants.EMAIL_CHANGE_TOKEN_LIFE_TIME,
            user_id=user.id,
        ).encoded_token

        response = client.post("/native/v2/profile/email_update/confirm", json={"token": token})

        assert response.status_code == 200, response.json

        encoded_token = response.json["resetPasswordToken"]
        assert encoded_token is not None

        assert json.loads(redis.get(f"pcapi:token:{token_utils.TokenType.RESET_PASSWORD.value}:{encoded_token}")) == {
            "user_id": user.id
        }

    def test_email_update_confirmation_with_invalid_token(self, client):
        response = client.post("/native/v2/profile/email_update/confirm", json={"token": "invalid token"})

        assert response.status_code == 401, response.json
        assert response.json["code"] == "INVALID_TOKEN"


class NewEmailSelectionTest:
    default_token = secrets.token_urlsafe(64)

    def test_new_email_selection_with_secure_token(self, client, redis):
        user = users_factories.BeneficiaryGrant18Factory()
        token = self.default_token
        redis.set(
            f"pcapi:token:{token_utils.TokenType.EMAIL_CHANGE_NEW_EMAIL_SELECTION.value}:{token}",
            json.dumps({"user_id": user.id}),
            ex=users_constants.EMAIL_CHANGE_TOKEN_LIFE_TIME,
        )
        redis.set(
            f"pcapi:token:{token_utils.TokenType.EMAIL_CHANGE_NEW_EMAIL_SELECTION.value}:last:{user.id}",
            self.default_token,
        )

        new_email = "alice@example.com"
        response = client.with_token(user).post(
            "/native/v2/profile/email_update/new_email", json={"token": token, "newEmail": new_email}
        )

        assert response.status_code == 204, response.json
        assert not redis.exists(f"pcapi:token:{token_utils.TokenType.EMAIL_CHANGE_NEW_EMAIL_SELECTION.value}:{token}")
        assert user.email_history[0].eventType == users_models.EmailHistoryEventTypeEnum.NEW_EMAIL_SELECTION
        assert user.email_history[0].author == user

        assert len(mails_testing.outbox) == 1
        assert mails_testing.outbox[0]["params"]["FIRSTNAME"] == user.firstName

        base_url_params = _get_last_sent_email_url_params()
        assert {"new_email", "token", "expiration_timestamp"} <= base_url_params.keys()
        assert base_url_params["new_email"] == [new_email]
        validation_token = base_url_params["token"][0]
        assert json.loads(
            redis.get(f"pcapi:token:{token_utils.TokenType.EMAIL_CHANGE_VALIDATION.value}:{validation_token}")
        ) == {"user_id": user.id, "new_email": new_email}

    def test_new_email_selection(self, client, redis):
        user = users_factories.BeneficiaryGrant18Factory()
        token = token_utils.Token.create(
            type_=token_utils.TokenType.EMAIL_CHANGE_NEW_EMAIL_SELECTION,
            ttl=users_constants.EMAIL_CHANGE_TOKEN_LIFE_TIME,
            user_id=user.id,
        ).encoded_token

        new_email = "alice@example.com"
        response = client.with_token(user).post(
            "/native/v2/profile/email_update/new_email", json={"token": token, "newEmail": new_email}
        )

        assert response.status_code == 204, response.json
        assert not token_utils.Token.token_exists(token_utils.TokenType.EMAIL_CHANGE_NEW_EMAIL_SELECTION, user.id)
        assert not redis.exists(f"pcapi:token:{token_utils.TokenType.EMAIL_CHANGE_NEW_EMAIL_SELECTION.value}:{token}")
        assert user.email_history[0].eventType == users_models.EmailHistoryEventTypeEnum.NEW_EMAIL_SELECTION
        assert user.email_history[0].author == user

        assert len(mails_testing.outbox) == 1
        assert mails_testing.outbox[0]["params"]["FIRSTNAME"] == user.firstName

        base_url_params = _get_last_sent_email_url_params()
        assert {"new_email", "token", "expiration_timestamp"} <= base_url_params.keys()
        assert base_url_params["new_email"] == [new_email]
        validation_token = base_url_params["token"][0]
        assert json.loads(
            redis.get(f"pcapi:token:{token_utils.TokenType.EMAIL_CHANGE_VALIDATION.value}:{validation_token}")
        ) == {"user_id": user.id, "new_email": new_email}

    def test_email_selection_without_password(self, client):
        user = users_factories.UserFactory(password=None)
        token = token_utils.Token.create(
            type_=token_utils.TokenType.EMAIL_CHANGE_NEW_EMAIL_SELECTION,
            ttl=users_constants.EMAIL_CHANGE_TOKEN_LIFE_TIME,
            user_id=user.id,
        ).encoded_token

        response = client.with_token(user).post(
            "/native/v2/profile/email_update/new_email",
            json={"token": token, "newEmail": "alice@example.com"},
        )

        assert response.status_code == 403, response.json
        assert response.json["code"] == "PASSWORD_NEEDED"

    def test_email_selection_with_invalid_token(self, client):
        user = users_factories.BeneficiaryGrant18Factory()

        response = client.with_token(user).post(
            "/native/v2/profile/email_update/new_email",
            json={"token": "invalid token", "newEmail": "alice@example.com"},
        )

        assert response.status_code == 401, response.json
        assert response.json["code"] == "INVALID_TOKEN"

    def test_email_selection_unauthentified(self, client):
        response = client.post(
            "/native/v2/profile/email_update/new_email",
            json={"token": "invalid token", "newEmail": "alice@example.com"},
        )

        assert response.status_code == 401, response.json

    def test_email_selection_with_existing_email(self, client):
        another_user = users_factories.UserFactory()
        user = users_factories.BeneficiaryGrant18Factory()
        token = token_utils.Token.create(
            type_=token_utils.TokenType.EMAIL_CHANGE_NEW_EMAIL_SELECTION,
            ttl=users_constants.EMAIL_CHANGE_TOKEN_LIFE_TIME,
            user_id=user.id,
        ).encoded_token

        response = client.with_token(user).post(
            "/native/v2/profile/email_update/new_email", json={"token": token, "newEmail": another_user.email}
        )

        # to prevent user enumeration attacks, no error is raised
        assert response.status_code == 204, response.json

        # confirmation email is not sent
        assert len(mails_testing.outbox) == 0

        # tokens are consumed even when the requested email already exists
        assert not token_utils.Token.token_exists(token_utils.TokenType.EMAIL_CHANGE_NEW_EMAIL_SELECTION, user.id)


class EmailUpdateStatusTest:
    default_token = secrets.token_urlsafe(64)

    def _initialize_secure_token(self, redis, user, token_type):
        redis.set(
            f"pcapi:token:{token_type.value}:{self.default_token}",
            json.dumps({"user_id": user.id}),
            ex=users_constants.EMAIL_CHANGE_TOKEN_LIFE_TIME,
        )
        redis.set(
            f"pcapi:token:{token_type.value}:last:{user.id}",
            self.default_token,
            ex=users_constants.EMAIL_CHANGE_TOKEN_LIFE_TIME,
        )

    def test_update_request_status_with_secure_token(self, client, redis):
        user = users_factories.UserFactory()
        users_factories.EmailUpdateEntryFactory(user=user, newUserEmail=None, newDomainEmail=None)
        self._initialize_secure_token(redis, user, token_utils.TokenType.EMAIL_CHANGE_CONFIRMATION)

        response = client.with_token(user).get("/native/v2/profile/email_update/status")

        assert response.status_code == 200, response.json
        assert response.json == {
            "newEmail": None,
            "expired": False,
            "status": users_models.EmailHistoryEventTypeEnum.UPDATE_REQUEST.value,
            "token": None,
            "resetPasswordToken": None,
            "hasRecentlyResetPassword": False,
        }
        assert redis.exists(f"pcapi:token:{token_utils.TokenType.EMAIL_CHANGE_CONFIRMATION.value}:{self.default_token}")

    def test_status_returns_secure_new_email_selection_token(self, client, redis):
        user = users_factories.UserFactory()
        users_factories.EmailConfirmationEntryFactory(user=user, newUserEmail=None, newDomainEmail=None)
        self._initialize_secure_token(redis, user, token_utils.TokenType.EMAIL_CHANGE_NEW_EMAIL_SELECTION)

        response = client.with_token(user).get("/native/v2/profile/email_update/status")

        assert response.status_code == 200, response.json
        assert response.json == {
            "newEmail": None,
            "expired": False,
            "status": users_models.EmailHistoryEventTypeEnum.CONFIRMATION.value,
            "token": self.default_token,
            "resetPasswordToken": None,
            "hasRecentlyResetPassword": False,
        }
        assert redis.exists(
            f"pcapi:token:{token_utils.TokenType.EMAIL_CHANGE_NEW_EMAIL_SELECTION.value}:{self.default_token}"
        )

    def test_status_returns_secure_reset_password_token(self, client, redis):
        user = users_factories.UserFactory(password=None)
        users_factories.EmailConfirmationEntryFactory(user=user, newUserEmail=None, newDomainEmail=None)
        self._initialize_secure_token(redis, user, token_utils.TokenType.RESET_PASSWORD)

        response = client.with_token(user).get("/native/v2/profile/email_update/status")

        assert response.status_code == 200, response.json
        assert response.json == {
            "newEmail": None,
            "expired": True,
            "status": users_models.EmailHistoryEventTypeEnum.CONFIRMATION.value,
            "token": None,
            "resetPasswordToken": self.default_token,
            "hasRecentlyResetPassword": False,
        }
        assert redis.exists(f"pcapi:token:{token_utils.TokenType.RESET_PASSWORD.value}:{self.default_token}")

    def test_status_returns_secure_recently_reset_password(self, client, redis):
        user = users_factories.UserFactory(password=None)
        users_factories.EmailUpdateEntryFactory(user=user, newUserEmail=None, newDomainEmail=None)
        self._initialize_secure_token(redis, user, token_utils.TokenType.RECENTLY_RESET_PASSWORD)

        response = client.with_token(user).get("/native/v2/profile/email_update/status")

        assert response.status_code == 200, response.json
        assert response.json == {
            "newEmail": None,
            "expired": True,
            "status": users_models.EmailHistoryEventTypeEnum.UPDATE_REQUEST.value,
            "token": None,
            "resetPasswordToken": None,
            "hasRecentlyResetPassword": True,
        }
        assert redis.exists(f"pcapi:token:{token_utils.TokenType.RECENTLY_RESET_PASSWORD.value}:{self.default_token}")

    def test_new_email_selection_status_with_secure_token(self, client, redis):
        user = users_factories.UserFactory()
        users_factories.NewEmailSelectionEntryFactory(user=user, newUserEmail="alice", newDomainEmail="example.com")
        self._initialize_secure_token(redis, user, token_utils.TokenType.EMAIL_CHANGE_VALIDATION)

        response = client.with_token(user).get("/native/v2/profile/email_update/status")

        assert response.status_code == 200, response.json
        assert response.json == {
            "newEmail": "alice@example.com",
            "expired": False,
            "status": users_models.EmailHistoryEventTypeEnum.NEW_EMAIL_SELECTION.value,
            "token": None,
            "resetPasswordToken": None,
            "hasRecentlyResetPassword": False,
        }
        assert redis.exists(f"pcapi:token:{token_utils.TokenType.EMAIL_CHANGE_VALIDATION.value}:{self.default_token}")

    def test_update_request_status(self, client):
        user = users_factories.BeneficiaryGrant18Factory()
        users_factories.EmailUpdateEntryFactory(user=user, newUserEmail=None, newDomainEmail=None)
        token = token_utils.Token.create(
            type_=token_utils.TokenType.EMAIL_CHANGE_CONFIRMATION,
            ttl=users_constants.EMAIL_CHANGE_TOKEN_LIFE_TIME,
            user_id=user.id,
        )

        response = client.with_token(user).get("/native/v2/profile/email_update/status")

        assert response.status_code == 200, response.json
        assert response.json == {
            "newEmail": None,
            "expired": False,
            "status": users_models.EmailHistoryEventTypeEnum.UPDATE_REQUEST.value,
            "token": None,
            "resetPasswordToken": None,
            "hasRecentlyResetPassword": False,
        }
        token.expire()

    def test_status_returns_new_email_selection_token(self, client):
        yesterday = date_utils.get_naive_utc_now() + timedelta(days=-1)
        user = users_factories.BeneficiaryGrant18Factory()
        users_factories.EmailUpdateEntryFactory(
            user=user, creationDate=yesterday, newUserEmail=None, newDomainEmail=None
        )
        users_factories.EmailConfirmationEntryFactory(user=user, newUserEmail=None, newDomainEmail=None)
        token = token_utils.Token.create(
            type_=token_utils.TokenType.EMAIL_CHANGE_NEW_EMAIL_SELECTION,
            ttl=users_constants.EMAIL_CHANGE_TOKEN_LIFE_TIME,
            user_id=user.id,
        )

        response = client.with_token(user).get("/native/v2/profile/email_update/status")

        assert response.status_code == 200, response.json
        assert response.json == {
            "newEmail": None,
            "expired": False,
            "status": users_models.EmailHistoryEventTypeEnum.CONFIRMATION.value,
            "token": token.encoded_token,
            "resetPasswordToken": None,
            "hasRecentlyResetPassword": False,
        }
        token.expire()

    def test_status_returns_reset_password_token(self, client):
        yesterday = date_utils.get_naive_utc_now() + timedelta(days=-1)
        user = users_factories.UserFactory(password=None)
        users_factories.EmailUpdateEntryFactory(
            user=user, creationDate=yesterday, newUserEmail=None, newDomainEmail=None
        )
        users_factories.EmailConfirmationEntryFactory(user=user, newUserEmail=None, newDomainEmail=None)
        reset_password_token = token_utils.Token.create(
            type_=token_utils.TokenType.RESET_PASSWORD,
            ttl=users_constants.RESET_PASSWORD_TOKEN_LIFE_TIME,
            user_id=user.id,
        )

        response = client.with_token(user).get("/native/v2/profile/email_update/status")

        assert response.status_code == 200, response.json
        assert response.json == {
            "newEmail": None,
            "expired": True,
            "status": users_models.EmailHistoryEventTypeEnum.CONFIRMATION.value,
            "token": None,
            "resetPasswordToken": reset_password_token.encoded_token,
            "hasRecentlyResetPassword": False,
        }
        reset_password_token.expire()

    def test_status_returns_recently_reset_password(self, client):
        yesterday = date_utils.get_naive_utc_now() + timedelta(days=-1)
        user = users_factories.UserFactory(password=None)
        users_factories.EmailUpdateEntryFactory(
            user=user, creationDate=yesterday, newUserEmail=None, newDomainEmail=None
        )
        recently_reset_password_token = token_utils.Token.create(
            type_=token_utils.TokenType.RECENTLY_RESET_PASSWORD,
            ttl=users_constants.RESET_PASSWORD_TOKEN_LIFE_TIME,
            user_id=user.id,
        )

        response = client.with_token(user).get("/native/v2/profile/email_update/status")

        assert response.status_code == 200, response.json
        assert response.json == {
            "newEmail": None,
            "expired": True,
            "status": users_models.EmailHistoryEventTypeEnum.UPDATE_REQUEST.value,
            "token": None,
            "resetPasswordToken": None,
            "hasRecentlyResetPassword": True,
        }
        recently_reset_password_token.expire()

    def test_new_email_selection_status(self, client):
        yesterday = date_utils.get_naive_utc_now() + timedelta(days=-1)
        two_days_ago = yesterday + timedelta(days=-1)
        user = users_factories.BeneficiaryGrant18Factory()
        users_factories.EmailUpdateEntryFactory(
            user=user, creationDate=two_days_ago, newUserEmail=None, newDomainEmail=None
        )
        users_factories.EmailConfirmationEntryFactory(
            user=user, creationDate=yesterday, newUserEmail=None, newDomainEmail=None
        )
        users_factories.NewEmailSelectionEntryFactory(user=user, newUserEmail="alice", newDomainEmail="example.com")
        token = token_utils.Token.create(
            type_=token_utils.TokenType.EMAIL_CHANGE_VALIDATION,
            ttl=users_constants.EMAIL_CHANGE_TOKEN_LIFE_TIME,
            user_id=user.id,
            data={"new_email": "alice@example.com"},
        )

        response = client.with_token(user).get("/native/v2/profile/email_update/status")

        assert response.status_code == 200, response.json
        assert response.json == {
            "newEmail": "alice@example.com",
            "expired": False,
            "status": users_models.EmailHistoryEventTypeEnum.NEW_EMAIL_SELECTION.value,
            "token": None,
            "resetPasswordToken": None,
            "hasRecentlyResetPassword": False,
        }
        token.expire()

    def test_status_without_prior_history(self, client):
        user = users_factories.BeneficiaryGrant18Factory()

        response = client.with_token(user).get("/native/v2/profile/email_update/status")

        assert response.status_code == 404, response.json

    def test_status_unauthenticated(self, client):
        response = client.get("/native/v2/profile/email_update/status")

        assert response.status_code == 401, response.json


class SelectNewPasswordTest:
    default_token = secrets.token_urlsafe(64)

    def test_select_new_password_with_secure_token(self, client, redis):
        user = users_factories.UserFactory(password=None)
        token = self.default_token
        redis.set(
            f"pcapi:token:{token_utils.TokenType.RESET_PASSWORD.value}:{token}",
            json.dumps({"user_id": user.id}),
            ex=users_constants.RESET_PASSWORD_TOKEN_LIFE_TIME,
        )
        redis.set(f"pcapi:token:{token_utils.TokenType.RESET_PASSWORD.value}:last:{user.id}", self.default_token)

        response = client.post(
            "/native/v2/profile/email_update/new_password",
            json={"resetPasswordToken": token, "newPassword": "New_password1998!"},
        )

        assert response.status_code == 204, response.json
        assert user.checkPassword("New_password1998!")
        assert not redis.exists(f"pcapi:token:{token_utils.TokenType.RESET_PASSWORD.value}:{token}")
        assert redis.get(f"pcapi:token:{token_utils.TokenType.RECENTLY_RESET_PASSWORD.value}:last:{user.id}")

    def test_select_new_password(self, client, redis):
        user = users_factories.UserFactory(password=None)
        token = token_utils.Token.create(
            token_utils.TokenType.RESET_PASSWORD,
            users_constants.RESET_PASSWORD_TOKEN_LIFE_TIME,
            user_id=user.id,
        ).encoded_token

        response = client.post(
            "/native/v2/profile/email_update/new_password",
            json={"resetPasswordToken": token, "newPassword": "New_password1998!"},
        )

        assert response.status_code == 204, response.json
        assert user.checkPassword("New_password1998!")
        assert not token_utils.Token.token_exists(token_utils.TokenType.RESET_PASSWORD, user.id)


class UpdateUserEmailIntegrationTest:
    def test_user_email_update_flow(self, client):
        user = users_factories.BeneficiaryGrant18Factory()

        email_update_start_response = client.with_token(user).post("/native/v2/profile/update_email")
        assert email_update_start_response == 204, email_update_start_response.json

        [email_update_confirmation_token] = _get_last_sent_email_url_params()["token"]
        email_update_confirmation_response = client.post(
            "/native/v2/profile/email_update/confirm", json={"token": email_update_confirmation_token}
        )
        assert email_update_confirmation_response == 200, email_update_confirmation_response.json

        new_email = "alice@example.com"
        new_email_selection_token = email_update_confirmation_response.json["newEmailSelectionToken"]
        new_email_selection_response = client.with_token(user).post(
            "/native/v2/profile/email_update/new_email",
            json={"token": new_email_selection_token, "newEmail": new_email},
        )
        assert new_email_selection_response == 204, new_email_selection_response

        [email_update_confirmation_token] = _get_last_sent_email_url_params()["token"]
        email_update_confirmation_response = client.with_token(user).put(
            "/native/v1/profile/email_update/validate",
            json={"token": email_update_confirmation_token},
        )
        assert email_update_confirmation_response == 200, email_update_confirmation_response

        assert user.email == new_email

    def test_user_email_update_flow_without_password(self, client):
        user = users_factories.UserFactory(password=None)

        email_update_start_response = client.with_token(user).post("/native/v2/profile/update_email")
        assert email_update_start_response == 204, email_update_start_response.json

        [email_update_confirmation_token] = _get_last_sent_email_url_params()["token"]
        email_update_confirmation_response = client.post(
            "/native/v2/profile/email_update/confirm", json={"token": email_update_confirmation_token}
        )
        assert email_update_confirmation_response == 200, email_update_confirmation_response.json

        reset_password_token = email_update_confirmation_response.json["resetPasswordToken"]
        reset_password_response = client.with_token(user).post(
            "/native/v2/profile/email_update/new_password",
            json={"reset_password_token": reset_password_token, "newPassword": "user@AZERTY123"},
        )
        assert reset_password_response == 204, reset_password_response.json

        new_email = "alice@example.com"
        new_email_selection_token = email_update_confirmation_response.json["newEmailSelectionToken"]
        new_email_selection_response = client.with_token(user).post(
            "/native/v2/profile/email_update/new_email",
            json={"token": new_email_selection_token, "newEmail": new_email},
        )
        assert new_email_selection_response == 204, new_email_selection_response

        [email_update_confirmation_token] = _get_last_sent_email_url_params()["token"]
        email_update_confirmation_response = client.with_token(user).put(
            "/native/v1/profile/email_update/validate",
            json={"token": email_update_confirmation_token},
        )
        assert email_update_confirmation_response == 200, email_update_confirmation_response

        assert user.email == new_email

    def test_user_email_update_cancellation(self, client):
        user = users_factories.BeneficiaryGrant18Factory()
        current_email = user.email

        email_update_start_response = client.with_token(user).post("/native/v2/profile/update_email")
        assert email_update_start_response == 204, email_update_start_response.json

        [email_update_cancellation_token] = _get_last_sent_email_url_params("CANCELLATION_LINK")["token"]
        email_update_cancellation_response = client.post(
            "/native/v1/profile/email_update/cancel", json={"token": email_update_cancellation_token}
        )
        assert email_update_cancellation_response == 204

        assert user.email == current_email
        assert not user.isActive


def _get_last_sent_email_url_params(link_param: str = "CONFIRMATION_LINK"):
    activation_email = mails_testing.outbox[-1]
    link_param = urlparse(activation_email["params"][link_param])
    url_params = parse_qs(link_param.query)
    return url_params
