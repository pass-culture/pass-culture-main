import factory

from pcapi.core.auth.models import SingleSignOn
from pcapi.core.factories import BaseFactory
from pcapi.core.users.factories import UserFactory


class SingleSignOnFactory(BaseFactory):
    class Meta:
        model = SingleSignOn

    user = factory.SubFactory(UserFactory)
    ssoProvider = "google"
    ssoUserId = factory.Sequence("{}".format)
