import hashlib
import json
import logging
import time
import uuid
from datetime import datetime
from datetime import timedelta
from unittest import mock

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from pcapi import settings
from pcapi.core import token as token_tools
from pcapi.core.users.exceptions import InvalidToken
from pcapi.utils import date as date_utils
from pcapi.utils.jwt import encode_jwt_payload


pytestmark = pytest.mark.usefixtures("db_session")


class TokenTest:
    token_type = token_tools.TokenType.EMAIL_CHANGE_CONFIRMATION
    ttl = timedelta(days=1)
    data = {"key1": "value1", "key2": "value2"}
    user_id = 4597

    def test_create_token_then_get_data(self):
        """testing the creation of a token and getting the data"""
        token = token_tools.Token.create(self.token_type, self.ttl, self.user_id, self.data)
        assert token.data == self.data
        assert token.user_id == self.user_id
        assert token.type_ == self.token_type
        assert token.encoded_token is not None
        assert token_tools.Token.get_expiration_date(self.token_type, self.user_id).isoformat(timespec="hours") == (
            date_utils.get_naive_utc_now() + self.ttl
        ).isoformat(timespec="hours")

    def test_create_token_with_no_data_no_ttl(self):
        """no data, no user and no ttl are provided"""
        token = token_tools.Token.create(self.token_type, None, self.user_id)
        assert not token.data and isinstance(token.data, dict)
        assert token.user_id == self.user_id
        assert token.type_ == self.token_type
        assert token.encoded_token is not None
        assert token_tools.Token.get_expiration_date(self.token_type, self.user_id) is None

    def test_token_from_encoded_token_and_get_data(self):
        """if the token is created from an encoded token, the data should be the same"""
        old_token = token_tools.Token.create(
            self.token_type,
            self.ttl,
            self.user_id,
            self.data,
        )
        token = token_tools.Token.load_without_checking(old_token.encoded_token)
        assert token.data == old_token.data
        assert token.user_id == old_token.user_id
        assert token.type_ == old_token.type_
        assert token.encoded_token == old_token.encoded_token
        assert token_tools.Token.get_expiration_date(self.token_type, self.user_id).isoformat(timespec="hours") == (
            date_utils.get_naive_utc_now() + self.ttl
        ).isoformat(timespec="hours")

    def test_get_expiration_date_used_token(self):
        """if the token has been expired using expire_token, the expiration date should be None"""
        token = token_tools.Token.create(self.token_type, self.ttl, self.user_id, self.data)
        token.expire()
        assert token_tools.Token.get_expiration_date(self.token_type, self.user_id) is None

    def test_get_expiration_date_expired_token(self, redis):
        """if the token has been expired using expire_token, the expiration date should be None"""
        token = token_tools.Token.create(self.token_type, self.ttl, self.user_id, self.data)
        key = token.get_redis_key(self.token_type, self.user_id)
        assert self.ttl.total_seconds() - 1 <= redis.ttl(key) <= self.ttl.total_seconds()

        redis.delete(key)
        assert token_tools.Token.get_expiration_date(self.token_type, self.user_id) is None

    def test_check_token_exists(self):
        """if the token exists, no exception should be raised"""
        token = token_tools.Token.create(self.token_type, self.ttl, self.user_id, self.data)
        # should not raise
        token.check(self.token_type, self.user_id)

    def test_check_token_is_used(self):
        """if the token has been expired using expire_token, an exception should be raised"""
        token = token_tools.Token.create(self.token_type, self.ttl, self.user_id, self.data)
        token.expire()
        with pytest.raises(InvalidToken):
            token.check(self.token_type, self.user_id)

    def test_check_token_does_not_exist(self):
        """if the token does not exist, an exception should be raised"""
        encoded_token = encode_jwt_payload(
            {"token_type": self.token_type.value, "user_id": self.user_id, "data": self.data}
        )
        token = token_tools.Token.load_without_checking(encoded_token)
        with pytest.raises(InvalidToken):
            token.check(self.token_type, self.user_id)

    def test_wrong_token(self):
        """if the token has the wrong format, an exception should be raised"""
        with pytest.raises(InvalidToken):
            token_tools.Token.load_without_checking("encoded_token")

        # every token should have a token_type
        encoded_token = encode_jwt_payload({"user_id": self.user_id, "data": self.data})
        with pytest.raises(InvalidToken):
            token_tools.Token.load_without_checking(encoded_token)

    def test_check_token_is_expired(self, app, redis):
        """if the token expiration date is in the past, an exception should be raised"""
        token = token_tools.Token.create(self.token_type, self.ttl, self.user_id, self.data)
        key = token.get_redis_key(self.token_type, self.user_id)

        assert self.ttl.total_seconds() - 1 <= redis.ttl(key) <= self.ttl.total_seconds()

        redis.delete(key)
        with pytest.raises(InvalidToken):
            token.check(self.token_type, self.user_id)

    def test_check_token_wrong_type(self):
        """if the token type is not the same as the one provided when creating the token, an exception should be raised"""
        token = token_tools.Token.create(self.token_type, self.ttl, self.user_id, self.data)
        with pytest.raises(InvalidToken):
            token.check(token_tools.TokenType.EMAIL_CHANGE_VALIDATION, self.user_id)

    def test_check_token_wrong_user(self):
        """if the user_id is not the same as the one provided when creating the token, an exception should be raised"""
        token = token_tools.Token.create(self.token_type, self.ttl, self.user_id, self.data)
        with pytest.raises(InvalidToken):
            token.check(self.token_type, "wrong_user_id")

    def test_check_token_no_user_provided(self):
        """if no user is provided, we do not check the user_id"""
        token = token_tools.Token.create(self.token_type, self.ttl, self.user_id, self.data)
        # should not raise
        token.check(self.token_type)

    def test_expire_twice(self):
        """the expire_token method should not raise if called twice"""
        token = token_tools.Token.create(self.token_type, self.ttl, self.user_id, self.data)
        token.expire()
        # should not raise
        token.expire()

    def check_token_twice(self):
        """the check_token method should not expire the token"""
        token = token_tools.Token.create(self.token_type, self.ttl, self.user_id, self.data)
        # should not raise
        token.check(self.token_type, self.user_id)
        # should not raise
        token.check(self.token_type, self.user_id)


class SecureTokenTest:
    @pytest.mark.parametrize("ttl", [30, timedelta(seconds=30)])
    def test_create_token_with_ttl(self, app, ttl):
        data = {"int": 12, "str": "Ça c'est pas de l'ascii 😉"}

        token = token_tools.create_token(token_type=token_tools.TokenType.CONNECT_AS, data=data, ttl=ttl)

        redis_key = token_tools._get_token_key(token_type=token_tools.TokenType.CONNECT_AS, token=token)
        assert 29 <= app.redis_client.ttl(redis_key) <= 30
        assert len(token) == 86

    @pytest.mark.parametrize("ttl", [30, timedelta(seconds=30)])
    def test_create_unique_token_with_ttl(self, app, ttl):
        data = {"int": 12, "str": "Ça c'est pas de l'ascii 😉"}

        token = token_tools.create_token(
            token_type=token_tools.TokenType.CONNECT_AS, data=data, ttl=ttl, uniqueness_key="{user_id}"
        )

        redis_key = token_tools._get_token_key(token_type=token_tools.TokenType.CONNECT_AS, token=token)
        assert 29 <= app.redis_client.ttl(redis_key) <= 30
        assert len(token) == 86

        unique_key = token_tools._get_uniqueness_key(
            token_type=token_tools.TokenType.CONNECT_AS, uniqueness_key="{user_id}"
        )
        assert 29 <= app.redis_client.ttl(unique_key) <= 30
        assert app.redis_client.get(unique_key) == token

    @pytest.mark.parametrize("ttl", [30, timedelta(seconds=30)])
    def test_create_token_with_int_at(self, app, ttl):
        data = {"int": 12, "str": "Ça c'est pas de l'ascii 😉"}
        at = int(time.time()) + ttl if isinstance(ttl, int) else datetime.now() + ttl

        token = token_tools.create_token(token_type=token_tools.TokenType.CONNECT_AS, data=data, at=at)

        redis_key = token_tools._get_token_key(token_type=token_tools.TokenType.CONNECT_AS, token=token)
        assert 29 <= app.redis_client.ttl(redis_key) <= 30
        assert len(token) == 86

    def test_create_token_without_data_at(self, app):
        token = token_tools.create_token(token_type=token_tools.TokenType.CONNECT_AS, ttl=10)

        redis_key = token_tools._get_token_key(token_type=token_tools.TokenType.CONNECT_AS, token=token)
        assert 9 <= app.redis_client.ttl(redis_key) <= 10
        assert len(token) == 86

    def test_retrieve_token_with_data(self, app):
        data = {"int": 12, "str": "Ça c'est pas de l'ascii 😉"}
        original_token = token_tools.create_token(token_type=token_tools.TokenType.CONNECT_AS, data=data, ttl=3)

        token_data = token_tools.load_token(token=original_token, token_type=token_tools.TokenType.CONNECT_AS)

        redis_key = token_tools._get_token_key(token_type=token_tools.TokenType.CONNECT_AS, token=original_token)
        assert app.redis_client.ttl(redis_key) == -2
        assert token_data["int"] == data["int"]
        assert token_data["str"] == data["str"]

    def test_retrieve_token_without_data(self, app):
        original_token = token_tools.create_token(token_type=token_tools.TokenType.CONNECT_AS, ttl=3)

        data = token_tools.load_token(token_type=token_tools.TokenType.CONNECT_AS, token=original_token)

        redis_key = token_tools._get_token_key(token_type=token_tools.TokenType.CONNECT_AS, token=original_token)
        assert app.redis_client.ttl(redis_key) == -2
        assert data == {}

    def test_retrieve_unique_token_after_a_failed_attempt(self, app, redis):
        invalidated_token = token_tools.create_token(
            token_type=token_tools.TokenType.CONNECT_AS, ttl=3, uniqueness_key="{user_id}"
        )
        valid_token = token_tools.create_token(
            token_type=token_tools.TokenType.CONNECT_AS, ttl=3, uniqueness_key="{user_id}"
        )

        # fail once with the invalidated token
        with pytest.raises(InvalidToken):
            token_tools.load_token(
                token_type=token_tools.TokenType.CONNECT_AS, token=invalidated_token, uniqueness_key="{user_id}"
            )
        assert redis.get("pcapi:token:connect_as:last:{user_id}") is not None

        # succeed with the valid one
        data = token_tools.load_token(
            token_type=token_tools.TokenType.CONNECT_AS, token=valid_token, uniqueness_key="{user_id}"
        )

        redis_key = token_tools._get_token_key(token_type=token_tools.TokenType.CONNECT_AS, token=valid_token)
        assert app.redis_client.ttl(redis_key) == -2
        assert data == {}

        assert redis.get("pcapi:token:connect_as:last:{user_id}") is None

    def test_retrieve_unique_token_from_token_body(self, app, redis):
        invalidated_token = token_tools.create_token(
            token_type=token_tools.TokenType.CONNECT_AS, data={"user_id": 5}, ttl=3, uniqueness_key="5"
        )
        valid_token = token_tools.create_token(
            token_type=token_tools.TokenType.CONNECT_AS, data={"user_id": 5}, ttl=3, uniqueness_key="5"
        )

        # fail once with the invalidated token
        with pytest.raises(InvalidToken):
            token_tools.load_token(
                token_type=token_tools.TokenType.CONNECT_AS, token=invalidated_token, uniqueness_key_from="user_id"
            )
        assert redis.get("pcapi:token:connect_as:last:5") is not None

        # succeed with the valid one
        data = token_tools.load_token(
            token_type=token_tools.TokenType.CONNECT_AS, token=valid_token, uniqueness_key_from="user_id"
        )

        redis_key = token_tools._get_token_key(token_type=token_tools.TokenType.CONNECT_AS, token=valid_token)
        assert app.redis_client.ttl(redis_key) == -2
        assert data == {"user_id": 5}

        assert redis.get("pcapi:token:connect_as:last:5") is None

    def test_retrieve_unknown_token(self, app):
        # create token
        original_token = token_tools.create_token(token_type=token_tools.TokenType.CONNECT_AS, ttl=3)
        redis_key = token_tools._get_token_key(token_type=token_tools.TokenType.CONNECT_AS, token=original_token)

        # remove token from redis
        app.redis_client.delete(redis_key)
        with pytest.raises(InvalidToken):
            token_tools.load_token(token_type=token_tools.TokenType.CONNECT_AS, token=original_token)

    @pytest.mark.parametrize("ttl", [-1, timedelta(seconds=-1)])
    def test_negative_ttl(self, app, ttl):
        with pytest.raises(ValueError):
            token_tools.create_token(token_type=token_tools.TokenType.CONNECT_AS, ttl=ttl)

        redis_key = token_tools._get_token_key(token_type=token_tools.TokenType.CONNECT_AS, token="*")
        assert app.redis_client.keys(redis_key) == []

    @pytest.mark.parametrize("ttl", [-1, timedelta(seconds=-1)])
    def test_past_at(self, app, ttl):
        at = int(time.time()) + ttl if isinstance(ttl, int) else datetime.now() + ttl

        with pytest.raises(ValueError):
            token_tools.create_token(token_type=token_tools.TokenType.CONNECT_AS, at=at)

        redis_key = token_tools._get_token_key(token_type=token_tools.TokenType.CONNECT_AS, token="*")
        assert app.redis_client.keys(redis_key) == []

    def test_ttl_and_at(self, app):
        with pytest.raises(ValueError):
            token_tools.create_token(token_type=token_tools.TokenType.CONNECT_AS, ttl=10, at=10)

        redis_key = token_tools._get_token_key(token_type=token_tools.TokenType.CONNECT_AS, token="*")
        assert app.redis_client.keys(redis_key) == []

    def test_no_expiration(self, app):
        with pytest.raises(ValueError):
            token_tools.create_token(token_type=token_tools.TokenType.CONNECT_AS)

        redis_key = token_tools._get_token_key(token_type=token_tools.TokenType.CONNECT_AS, token="*")
        assert app.redis_client.keys(redis_key) == []

    def test_empty_token(self, app):
        with pytest.raises(ValueError):
            token_tools.load_token(token_type=token_tools.TokenType.CONNECT_AS, token="")


class PasswordLessLoginTokenTest:
    token_type = token_tools.TokenType.PASSWORDLESS_LOGIN
    private_key = rsa.generate_private_key(public_exponent=3, key_size=2048)
    public_key = private_key.public_key()

    private_pem_file = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.TraditionalOpenSSL,
        encryption_algorithm=serialization.NoEncryption(),
    )
    public_pem_file = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )

    @pytest.mark.settings(PASSWORDLESS_LOGIN_PRIVATE_KEY=private_pem_file)
    @mock.patch("flask.current_app.redis_client.set")
    @mock.patch("uuid.uuid4", return_value=uuid.uuid4())
    def test_can_create_password_less_login_token(self, mocked_uuid, mocked_redis_set):
        expected_jti = str(mocked_uuid())
        expected_ttl = timedelta(hours=8)
        expected_user_id = 1
        key_suffix = hashlib.sha256(
            json.dumps({"user_id": str(expected_user_id), "jti": expected_jti}).encode()
        ).hexdigest()
        redis_key = token_tools.PASSWORDLESS_REDIS_KEY_TEMPLATE % {
            "type_": token_tools.TokenType.PASSWORDLESS_LOGIN.value,
            "key_suffix": key_suffix,
        }
        token = token_tools.create_passwordless_login_token(expected_user_id, expected_ttl)

        mocked_redis_set.assert_called_once_with(
            redis_key, json.dumps({"user_id": str(expected_user_id), "jti": expected_jti}), ex=expected_ttl
        )

        payload = jwt.decode(token, self.public_pem_file, algorithms=["RS256"])

        assert payload["jti"] == expected_jti
        assert payload["exp"] - payload["iat"] == 8 * 3600
        assert payload["sub"] == str(expected_user_id)

    @pytest.mark.settings(
        PASSWORDLESS_LOGIN_PRIVATE_KEY=private_pem_file, PASSWORDLESS_LOGIN_PUBLIC_KEY=public_pem_file
    )
    @pytest.mark.parametrize("missing_claim", ["exp", "iat", "sub", "jti"])
    @mock.patch("pcapi.utils.jwt.encode_jwt_payload_rs256")
    @mock.patch("flask.current_app.redis_client.set")
    @mock.patch("uuid.uuid4", return_value=uuid.uuid4())
    def test_token_with_missing_mandatory_claim_raise_decode_error_accordingly(
        self, mocked_uuid, mocked_redis_set, mocked_encode_jwt_rs256, missing_claim
    ):
        jti = str(mocked_uuid())
        ttl = timedelta(hours=8)
        sub = 1
        issued_at = date_utils.get_naive_utc_now() - timedelta(hours=5)
        expiration_date = issued_at + ttl
        exp = int(expiration_date.timestamp())
        iat = int(issued_at.timestamp())

        payload = {}
        if missing_claim != "jti":
            payload["jti"] = jti
        if missing_claim != "exp":
            payload["exp"] = exp
        if missing_claim != "iat":
            payload["iat"] = iat
        if missing_claim != "sub":
            payload["sub"] = str(sub)

        mocked_encode_jwt_rs256.return_value = jwt.encode(
            payload, settings.PASSWORDLESS_LOGIN_PRIVATE_KEY, algorithm="RS256"
        )

        token = token_tools.create_passwordless_login_token(sub, ttl)
        with pytest.raises(InvalidToken) as exc_info:
            token_tools.validate_passwordless_token(token)

        assert isinstance(exc_info.value.__cause__, jwt.exceptions.MissingRequiredClaimError)
        assert str(exc_info.value.__cause__) == f'Token is missing the "{missing_claim}" claim'

    @pytest.mark.settings(
        PASSWORDLESS_LOGIN_PRIVATE_KEY=private_pem_file, PASSWORDLESS_LOGIN_PUBLIC_KEY=public_pem_file
    )
    @mock.patch("pcapi.utils.redis.redis.client.Pipeline.execute")
    @mock.patch("pcapi.utils.redis.redis.client.Pipeline.delete")
    @mock.patch("pcapi.utils.redis.redis.client.Pipeline.get")
    @mock.patch("pcapi.utils.redis.redis.client.Redis.set")
    @mock.patch("uuid.uuid4", return_value=uuid.uuid4())
    def test_can_successfully_consume_passwordless_login_token(
        self, mocked_uuid, mocked_redis_set, mocked_pipeline_get, mocked_pipeline_del, mocked_pipeline_execute
    ):
        expected_jti = str(mocked_uuid())
        expected_ttl = timedelta(hours=8)
        expected_user_id = 1
        key_suffix = hashlib.sha256(
            json.dumps({"user_id": str(expected_user_id), "jti": expected_jti}).encode()
        ).hexdigest()
        redis_key = token_tools.PASSWORDLESS_REDIS_KEY_TEMPLATE % {
            "type_": token_tools.TokenType.PASSWORDLESS_LOGIN.value,
            "key_suffix": key_suffix,
        }
        token = token_tools.create_passwordless_login_token(expected_user_id, expected_ttl)

        mocked_redis_set.assert_called_once_with(
            redis_key, json.dumps({"user_id": str(expected_user_id), "jti": expected_jti}), ex=expected_ttl
        )

        mocked_pipeline_execute.return_value = [f'{{"user_id": "{expected_user_id}", "jti": "{expected_jti}"}}', 1]

        payload = token_tools.validate_passwordless_token(token)

        mocked_pipeline_get.assert_called_once_with(redis_key)
        mocked_pipeline_del.assert_called_once_with(redis_key)
        mocked_pipeline_execute.assert_called_once()

        assert payload["jti"] == expected_jti
        assert payload["exp"] - payload["iat"] == 8 * 3600
        assert payload["sub"] == str(expected_user_id)

    @pytest.mark.settings(
        PASSWORDLESS_LOGIN_PRIVATE_KEY=private_pem_file, PASSWORDLESS_LOGIN_PUBLIC_KEY=public_pem_file
    )
    @mock.patch("pcapi.utils.redis.redis.client.Pipeline.execute")
    @mock.patch("pcapi.utils.redis.redis.client.Pipeline.delete")
    @mock.patch("pcapi.utils.redis.redis.client.Pipeline.get")
    @mock.patch("pcapi.utils.redis.redis.client.Redis.set")
    @mock.patch("uuid.uuid4", return_value=uuid.uuid4())
    def test_aborting_auto_login_when_token_payload_and_redis_queue_mismatch(
        self, mocked_uuid, mocked_redis_set, mocked_pipeline_get, mocked_pipeline_del, mocked_pipeline_execute, caplog
    ):
        expected_jti = str(mocked_uuid())
        expected_ttl = timedelta(hours=8)
        expected_user_id = 1
        wrong_user_id = 2
        key_suffix = hashlib.sha256(
            json.dumps({"user_id": str(expected_user_id), "jti": expected_jti}).encode()
        ).hexdigest()
        redis_key = token_tools.PASSWORDLESS_REDIS_KEY_TEMPLATE % {
            "type_": token_tools.TokenType.PASSWORDLESS_LOGIN.value,
            "key_suffix": key_suffix,
        }
        token = token_tools.create_passwordless_login_token(expected_user_id, expected_ttl)

        mocked_redis_set.assert_called_once_with(
            redis_key, json.dumps({"user_id": str(expected_user_id), "jti": expected_jti}), ex=expected_ttl
        )

        mocked_pipeline_execute.return_value = [f'{{"user_id": "{wrong_user_id}", "jti": "{expected_jti}"}}', 1]

        with pytest.raises(InvalidToken), caplog.at_level(logging.ERROR):
            token_tools.validate_passwordless_token(token)

        mocked_pipeline_get.assert_called_once_with(redis_key)
        mocked_pipeline_del.assert_called_once_with(redis_key)
        mocked_pipeline_execute.assert_called_once()

        assert (
            caplog.records[0].message
            == f"Mismatch between the payload of an authentic passwordless login token and the corresponding redis value. Token jti: {expected_jti} ; Redis jti: {expected_jti} ; Token sub: {expected_user_id} ; Redis sub: {wrong_user_id}"
        )

    @pytest.mark.settings(
        PASSWORDLESS_LOGIN_PRIVATE_KEY=private_pem_file, PASSWORDLESS_LOGIN_PUBLIC_KEY=public_pem_file
    )
    @mock.patch("uuid.uuid4", return_value=uuid.uuid4())
    def test_send_passwordless_login_token_twice(self, mocked_uuid):
        expected_jti = str(mocked_uuid())
        expected_ttl = timedelta(hours=8)
        expected_user_id = 1
        token = token_tools.create_passwordless_login_token(expected_user_id, expected_ttl)

        payload = token_tools.validate_passwordless_token(token)

        assert payload["jti"] == expected_jti
        assert payload["exp"] - payload["iat"] == 8 * 3600
        assert payload["sub"] == str(expected_user_id)

        with pytest.raises(InvalidToken):
            payload = token_tools.validate_passwordless_token(token)
