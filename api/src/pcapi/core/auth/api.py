import re
import typing

import google.auth
import googleapiclient.discovery
from google.auth import credentials as auth_credentials
from google.auth import iam
from google.auth.transport import requests as auth_requests
from google.oauth2 import id_token
from google.oauth2 import service_account

from pcapi import settings
from pcapi.connectors.sso import SSOProviderFactory
from pcapi.connectors.sso import SSOProviderName
from pcapi.connectors.sso import SSOUser
from pcapi.core.auth import exceptions
from pcapi.core.auth import repository
from pcapi.core.users import repository as users_repository
from pcapi.core.users.models import AccountState
from pcapi.core.users.models import User
from pcapi.utils import crypto


TOKEN_URI = "https://accounts.google.com/o/oauth2/token"

BACKOFFICE_SERVICE_ACCOUNT_SCOPES = ("https://www.googleapis.com/auth/admin.directory.group.readonly",)

BACKOFFICE_ROLE_NAME_RE = re.compile(
    r"^backoffice-((?P<env>(development|testing|staging|production|integration))-)(?P<role>.+)$"
)

_HASHED_PLACEHOLDER = crypto.hash_password("placeholder")


def delegate_credentials(
    credentials: auth_credentials.Credentials, subject: str, scopes: tuple[str]
) -> service_account.Credentials:
    request = auth_requests.Request()

    credentials.refresh(request)

    signer = iam.Signer(request, credentials, credentials.service_account_email)  # type: ignore[attr-defined]

    updated_credentials = service_account.Credentials(
        signer,
        credentials.service_account_email,  # type: ignore[attr-defined]
        TOKEN_URI,
        scopes=scopes,
        subject=subject,
    )

    return updated_credentials


def get_groups_from_google_workspace(email: str) -> dict:
    credentials, _ = google.auth.default()
    delegated_credentials = delegate_credentials(
        credentials, settings.BACKOFFICE_USER_EMAIL, BACKOFFICE_SERVICE_ACCOUNT_SCOPES
    )
    directory_service = googleapiclient.discovery.build("admin", "directory_v1", credentials=delegated_credentials)
    response = directory_service.groups().list(userKey=email).execute()
    return response


def extract_roles_from_google_workspace_groups(api_response: dict) -> set[str]:
    roles = set()
    for group in api_response.get("groups", []):
        if match := BACKOFFICE_ROLE_NAME_RE.match(group.get("name")):
            # add role if either:
            #   1. no env defined inside role name (eg. backoffice-admin
            #      instead of backoffice-staging-admin) or
            #   2. defined env does not match the current env
            env = match.group("env")
            if env.lower() != settings.ENV:
                continue

            roles.add(match.group("role"))
    return roles


def get_id_token_from_google(client_id: str) -> str:
    open_id_connect_token = id_token.fetch_id_token(auth_requests.Request(), client_id)
    return open_id_connect_token


def get_sso_user_from_auth_token(authorization_code: str, provider: SSOProviderName, is_web: bool) -> SSOUser:
    sso_provider = SSOProviderFactory.create(provider, is_web)
    user = sso_provider.validate_token(authorization_code)

    return user


def attach_sso_to_user(user: User, sso_user: SSOUser, provider: str) -> User:
    try:
        sso_provider = SSOProviderName(provider)
    except ValueError as e:
        raise exceptions.SSOUnsupportedProvider from e

    if user.has_anonymized_role or user.account_state.is_deleted:
        raise exceptions.SSOAccountNotActive

    if not (user.isEmailValidated and sso_user.email_verified):
        raise exceptions.SSOUnverifiedEmail

    if user.get_sso(sso_provider) is not None:
        raise exceptions.SSOAlreadyAttached

    if repository.get_sso_user_by_provider_and_id(sso_provider, sso_user.sub) is not None:
        raise exceptions.SSOAttachedToAnotherAccount

    users_repository.create_single_sign_on(
        user,
        sso_provider,
        sso_user.sub,
        sso_user.extra_data,
    )

    return user


def check_user_and_credentials(user: User | None, password: str, allow_inactive: bool = False) -> None:
    # Order is important to prevent end-user to guess user emails
    # We need to check email and password before checking email validation
    if not user:
        # Hash the given password, just like we would do if the user
        # or the password existed. This avoids user enumeration by comparing
        # server response time.
        crypto.check_password(password, _HASHED_PLACEHOLDER)
        raise exceptions.InvalidIdentifier("User not found")
    if not user.password:
        # same as before
        crypto.check_password(password, _HASHED_PLACEHOLDER)
        raise exceptions.InvalidIdentifier("User does not have a password")
    if user.account_state.is_deleted:
        # same as before
        crypto.check_password(password, _HASHED_PLACEHOLDER)
        raise exceptions.DeletedUser("User is deleted")
    if user.account_state == AccountState.ANONYMIZED:
        # same as before
        crypto.check_password(password, _HASHED_PLACEHOLDER)
        raise exceptions.AnonymisedUser("User is anonymized")
    if not (user.checkPassword(password) and (user.isActive or allow_inactive)):
        raise exceptions.InvalidIdentifier("Password invalid")
    if not user.isEmailValidated:
        raise exceptions.UnvalidatedAccount("User account is not validated")


def sign_user_in(identifier: str, password: str, allow_inactive: bool = False) -> User:
    user = users_repository.find_user_by_email(identifier)
    check_user_and_credentials(user, password, allow_inactive)
    return typing.cast(User, user)
