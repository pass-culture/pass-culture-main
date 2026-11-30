import pytest

from pcapi.core import testing
from pcapi.core.users import factories as users_factories
from pcapi.models.feature import FeatureToggle
from pcapi.routes.pro import features

from tests.conftest import TestClient


pytestmark = pytest.mark.usefixtures("db_session")


class Returns200Test:
    def when_user_is_logged_in(self, client: TestClient):
        user = users_factories.UserFactory()

        queries = testing.AUTHENTICATION_QUERIES
        queries += 1  # select features
        client = client.with_session_auth(user.email)
        with testing.assert_num_queries(queries):
            response = client.get("/features")
            assert response.status_code == 200

        assert len(response.json) == len(features.PRO_FEATURES)
        feature_names = {feature_dict["name"] for feature_dict in response.json}
        expected = {
            FeatureToggle.ENABLE_BEAMER.name,
            FeatureToggle.ENABLE_MARSEILLE.name,
            FeatureToggle.ENABLE_PRO_FEEDBACK.name,
            FeatureToggle.PRO_AUTONOMOUS_ANONYMIZATION.name,
            FeatureToggle.WIP_CLOSE_VENUE.name,
            FeatureToggle.WIP_ENABLE_CULTURAL_OUTREACH.name,
            FeatureToggle.WIP_ENABLE_SIGNUP_DOCS_UPLOAD.name,
            FeatureToggle.WIP_HOME_STATS_V2.name,
            FeatureToggle.WIP_INDIVIDUAL_OFFERS_LIST_V2.name,
            FeatureToggle.WIP_NFD.name,
        }
        assert feature_names == expected

    def when_user_is_not_logged_in(self, client: TestClient):
        queries = 1  # select features
        with testing.assert_num_queries(queries):
            response = client.get("/features")
            assert response.status_code == 200
