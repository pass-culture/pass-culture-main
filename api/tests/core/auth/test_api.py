import pytest

from pcapi import settings
from pcapi.connectors.sso import SSOUser
from pcapi.core.auth import exceptions as auth_exceptions
from pcapi.core.auth.api import attach_sso_to_user
from pcapi.core.auth.api import check_user_and_credentials
from pcapi.core.auth.api import extract_roles_from_google_workspace_groups
from pcapi.core.history import factories as history_factories
from pcapi.core.users import constants as users_constants
from pcapi.core.users import factories as users_factories
from pcapi.core.users.models import SingleSignOn
from pcapi.models import db

from .factories import GoogleWorkspaceGroup
from .factories import GoogleWorkspaceGroupList


pytestmark = pytest.mark.usefixtures("db_session")


class CheckUserAndCredentialsTest:
    def test_unknown_user(self):
        with pytest.raises(auth_exceptions.InvalidIdentifier):
            check_user_and_credentials(None, "doe")

    def test_user_with_invalid_password(self):
        user = users_factories.UserFactory.build(isActive=True)
        with pytest.raises(auth_exceptions.InvalidIdentifier):
            check_user_and_credentials(user, "123")

    def test_inactive_user_with_invalid_password(self):
        user = users_factories.UserFactory.build(isActive=False, isEmailValidated=False)
        with pytest.raises(auth_exceptions.InvalidIdentifier):
            check_user_and_credentials(user, "123")

    def test_user_pending_validation_wrong_password(self):
        user = users_factories.UserFactory.build(isActive=True)
        with pytest.raises(auth_exceptions.InvalidIdentifier):
            check_user_and_credentials(user, "doe")

    def test_user_pending_email_validation_wrong_password(self):
        user = users_factories.UserFactory.build(isActive=True, isEmailValidated=False)
        with pytest.raises(auth_exceptions.InvalidIdentifier):
            check_user_and_credentials(user, "doe")

    def test_with_inactive_user(self):
        user = users_factories.UserFactory.build(isActive=False)
        with pytest.raises(auth_exceptions.InvalidIdentifier):
            check_user_and_credentials(user, settings.TEST_DEFAULT_PASSWORD)

    def test_user_pending_validation(self):
        user = users_factories.UserFactory.build(isActive=True, isEmailValidated=False)
        with pytest.raises(auth_exceptions.UnvalidatedAccount):
            check_user_and_credentials(user, settings.TEST_DEFAULT_PASSWORD)

    def test_user_pending_email_validation(self):
        user = users_factories.UserFactory.build(isActive=True, isEmailValidated=False)
        with pytest.raises(auth_exceptions.UnvalidatedAccount):
            check_user_and_credentials(user, settings.TEST_DEFAULT_PASSWORD)

    def test_user_with_valid_password(self):
        user = users_factories.UserFactory.build(isActive=True)
        check_user_and_credentials(user, settings.TEST_DEFAULT_PASSWORD)


@pytest.mark.settings(ENV="staging")
def test_can_extract_roles_from_google_workspace_groups():
    # given
    backoffice_groups = ["backoffice-staging-admin", "backoffice-testing-pro_support"]
    other_groups = ["random-group", "dummy-group"]
    api_response_json = GoogleWorkspaceGroupList(
        groups=[GoogleWorkspaceGroup(name=group) for group in backoffice_groups + other_groups]
    )

    # when
    extracted_roles = extract_roles_from_google_workspace_groups(api_response_json)

    # then
    assert extracted_roles == {"admin"}


class AttachSsoToUserTest:
    sso_user = SSOUser(sub="100428144463745704968", email="jeune@example.com", email_verified=True)

    def test_attaches_sso(self):
        user = users_factories.UserFactory(isEmailValidated=True)

        attach_sso_to_user(user, self.sso_user, "google")

        [sso] = db.session.query(SingleSignOn).filter(SingleSignOn.userId == user.id).all()
        assert sso.ssoProvider == "google"
        assert sso.ssoUserId == self.sso_user.sub

    def test_unsupported_provider(self):
        user = users_factories.UserFactory(isEmailValidated=True)

        with pytest.raises(auth_exceptions.SSOUnsupportedProvider):
            attach_sso_to_user(user, self.sso_user, "facebook")

        assert db.session.query(SingleSignOn).filter(SingleSignOn.userId == user.id).count() == 0

    def test_deleted_account(self):
        # the native route already rejects inactive users: the check must also hold on its own
        user = users_factories.UserFactory(isActive=False, isEmailValidated=True)
        history_factories.SuspendedUserActionHistoryFactory(user=user, reason=users_constants.SuspensionReason.DELETED)

        with pytest.raises(auth_exceptions.SSOAccountNotActive):
            attach_sso_to_user(user, self.sso_user, "google")

        assert db.session.query(SingleSignOn).filter(SingleSignOn.userId == user.id).count() == 0
