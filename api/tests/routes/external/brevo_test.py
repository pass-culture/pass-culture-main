import logging
from unittest.mock import call
from unittest.mock import patch

import pytest

from pcapi import settings
from pcapi.connectors.recommendations import models as recommendations_models
from pcapi.connectors.recommendations.exceptions import ApiException
from pcapi.connectors.recommendations.exceptions import ApiTimeoutException
from pcapi.core.categories import subcategories
from pcapi.core.history import constants as history_constants
from pcapi.core.history import models as history_models
from pcapi.core.offers.factories import OfferFactory
from pcapi.core.offers.factories import ProductFactory
from pcapi.core.offers.factories import ProductMediationFactory
from pcapi.core.offers.models import ImageType
from pcapi.core.testing import assert_num_queries
from pcapi.core.users.factories import BeneficiaryFactory
from pcapi.core.users.factories import UserFactory
from pcapi.models import db
from pcapi.settings import RECOMMENDATION_API_URL


class SubscribeOrUnsubscribeTestHelper:
    # attributes overriden in inherited test classes
    endpoint = NotImplemented
    initial_marketing_email = NotImplemented
    expected_marketing_email = NotImplemented

    def test_webhook_ok(self, client):
        existing_user = UserFactory(
            email="lucy.ellingson@kennet.ca",
            notificationSubscriptions={"marketing_push": True, "marketing_email": self.initial_marketing_email},
        )
        data = {"email": "lucy.ellingson@kennet.ca"}
        assert existing_user.notificationSubscriptions["marketing_email"] is self.initial_marketing_email

        response = client.post(f"{self.endpoint}?token={settings.BREVO_WEBHOOK_SECRET_QUERY_PARAM}", json=data)

        assert response.status_code == 204
        db.session.refresh(existing_user)
        assert existing_user.notificationSubscriptions["marketing_email"] is self.expected_marketing_email

        action = (
            db.session.query(history_models.ActionHistory)
            .filter(
                history_models.ActionHistory.actionType == history_constants.ActionType.INFO_MODIFIED,
                history_models.ActionHistory.authorUserId == existing_user.id,
                history_models.ActionHistory.userId == existing_user.id,
            )
            .one()
        )
        assert action.extraData == {
            "modified_info": {
                "notificationSubscriptions.marketing_email": {
                    "old_info": self.initial_marketing_email,
                    "new_info": self.expected_marketing_email,
                }
            },
        }

    def test_webhook_bad_request(self, client):
        data = {}
        with assert_num_queries(0):
            response = client.post(f"{self.endpoint}?token={settings.BREVO_WEBHOOK_SECRET_QUERY_PARAM}", json=data)
            assert response.status_code == 400

    def test_webhook_user_does_not_exist(self, client):
        data = {"email": "lucy.ellingson@kennet.ca"}

        with assert_num_queries(1):
            response = client.post(f"{self.endpoint}?token={settings.BREVO_WEBHOOK_SECRET_QUERY_PARAM}", json=data)
            assert response.status_code == 204  # avoids enumeration

    def test_webhook_user_missing_token(self, client):
        data = {"email": "lucy.ellingson@kennet.ca"}

        with assert_num_queries(0):
            response = client.post(self.endpoint, json=data)
            assert response.status_code == 401

    def test_webhook_user_bad_token(self, client):
        data = {"email": "lucy.ellingson@kennet.ca"}

        with assert_num_queries(0):
            response = client.post(f"{self.endpoint}?token=something", json=data)
            assert response.status_code == 401


@pytest.mark.usefixtures("db_session")
class UnsubscribeUserTest(SubscribeOrUnsubscribeTestHelper):
    endpoint = "/webhooks/brevo/unsubscribe"
    initial_marketing_email = True
    expected_marketing_email = False


@pytest.mark.usefixtures("db_session")
class SubscribeUserTest(SubscribeOrUnsubscribeTestHelper):
    endpoint = "/webhooks/brevo/subscribe"
    initial_marketing_email = False
    expected_marketing_email = True


@pytest.mark.usefixtures("db_session")
class NotifyImportContactsTest:
    def test_notify_importcontacts(self, client, caplog):
        with caplog.at_level(logging.INFO):
            response = client.post(
                f"/webhooks/brevo/importcontacts/18/1?token={settings.BREVO_WEBHOOK_SECRET_QUERY_PARAM}"
            )

        assert response.status_code == 204
        assert caplog.records[0].message == "Brevo import_contacts finished"
        assert caplog.records[0].extra == {
            "list_id": 18,
            "iteration": 1,
        }

    def test_notify_importcontacts_missing_token(self, client):
        response = client.post("/webhooks/brevo/importcontacts/18/1")
        assert response.status_code == 401

    def test_notify_importcontacts_bad_token(self, client):
        response = client.post("/webhooks/brevo/importcontacts/18/1?token=something")
        assert response.status_code == 401


@pytest.mark.usefixtures("db_session")
@pytest.mark.settings(BREVO_WEBHOOK_SECRET="secret")
@pytest.mark.features(WIP_ENABLE_NEW_BREVO_RECOMMENDATION_WEBHOOK=True)
class GetUserRecommendationsTest:
    headers = {"Authorization": "Bearer secret"}

    @patch(
        "pcapi.connectors.recommendations.api.get_playlist",
        return_value=recommendations_models.PlaylistResponse(playlist_recommended_offers=["1", "2"], params={}),
    )
    def test_get_user_recommendations(self, get_playlist_mock, client):
        user = BeneficiaryFactory(id=1)
        product = ProductFactory(thumbCount=1, subcategoryId=subcategories.LIVRE_PAPIER.id)
        ProductMediationFactory(product=product, uuid="12345678", imageType=ImageType.RECTO)
        OfferFactory(id=1, product=product)
        offer_2 = OfferFactory(id=2)

        user_id = user.id
        expected_num_queries = 1  # user + deposit
        expected_num_queries += 1  # bookings
        expected_num_queries += 1  # offers
        with assert_num_queries(expected_num_queries):
            response = client.get(f"/webhooks/brevo/recommendations/{user_id}", headers=self.headers)

        assert response.status_code == 200
        get_playlist_mock.assert_called_with(
            user,
            params={"latitude": 48.87171, "longitude": 2.308289},
            body={
                "subcategories": [
                    "ABO_BIBLIOTHEQUE",
                    "ABO_CONCERT",
                    "ABO_MEDIATHEQUE",
                    "ABO_PRATIQUE_ART",
                    "ABO_SPECTACLE",
                    "ATELIER_PRATIQUE_ART",
                    "CONCERT",
                    "CONFERENCE",
                    "DECOUVERTE_METIERS",
                    "EVENEMENT_MUSIQUE",
                    "EVENEMENT_PATRIMOINE",
                    "FESTIVAL_ART_VISUEL",
                    "FESTIVAL_CINE",
                    "FESTIVAL_LIVRE",
                    "FESTIVAL_MUSIQUE",
                    "FESTIVAL_SPECTACLE",
                    "MUSEE_VENTE_DISTANCE",
                    "RENCONTRE",
                    "SALON",
                    "SPECTACLE_REPRESENTATION",
                    "VISITE_GUIDEE",
                    "VISITE",
                ],
                "price_max": 150.0,
            },
        )
        assert sorted(response.json["offers"], key=lambda item: item["name"]) == [
            {"image": None, "name": offer_2.name, "url": "https://webapp-v2.example.com/offre/2"},
            {
                "image": "http://localhost/storage/thumbs/12345678",
                "name": product.name,
                "url": "https://webapp-v2.example.com/offre/1",
            },
        ]

    @patch(
        "pcapi.connectors.recommendations.api.get_playlist",
        return_value=recommendations_models.PlaylistResponse(playlist_recommended_offers=["1"], params={}),
    )
    def test_calls_without_filters_if_not_enough_offers_returned(self, get_playlist_mock, client):
        user = BeneficiaryFactory()
        OfferFactory(id=1)
        OfferFactory(id=2)

        user_id = user.id
        expected_num_queries = 1  # user + deposit
        expected_num_queries += 1  # bookings
        expected_num_queries += 1  # offers
        with assert_num_queries(expected_num_queries):
            response = client.get(f"/webhooks/brevo/recommendations/{user_id}", headers=self.headers)

        assert response.status_code == 200
        get_playlist_mock.assert_has_calls(
            [
                call(
                    user,
                    params={"latitude": 48.87171, "longitude": 2.308289},
                    body={
                        "subcategories": [
                            "ABO_BIBLIOTHEQUE",
                            "ABO_CONCERT",
                            "ABO_MEDIATHEQUE",
                            "ABO_PRATIQUE_ART",
                            "ABO_SPECTACLE",
                            "ATELIER_PRATIQUE_ART",
                            "CONCERT",
                            "CONFERENCE",
                            "DECOUVERTE_METIERS",
                            "EVENEMENT_MUSIQUE",
                            "EVENEMENT_PATRIMOINE",
                            "FESTIVAL_ART_VISUEL",
                            "FESTIVAL_CINE",
                            "FESTIVAL_LIVRE",
                            "FESTIVAL_MUSIQUE",
                            "FESTIVAL_SPECTACLE",
                            "MUSEE_VENTE_DISTANCE",
                            "RENCONTRE",
                            "SALON",
                            "SPECTACLE_REPRESENTATION",
                            "VISITE_GUIDEE",
                            "VISITE",
                        ],
                        "price_max": 150.0,
                    },
                ),
                call(user, params={"latitude": 48.87171, "longitude": 2.308289}, body=None),
            ]
        )

    @pytest.mark.settings(
        BREVO_WEBHOOK_SECRET="secret",
        RECOMMENDATION_BACKEND="HttpBackend",
        RECOMMENDATION_API_URL="https://recommendation.api",
    )
    def test_recommendation_api_payload_is_serializable(self, requests_mock, client):
        user_id = UserFactory().id
        requests_mock.post(
            RECOMMENDATION_API_URL + f"/playlist_recommendation/{user_id}",
            json={"playlist_recommended_offers": [], "params": {}},
        )

        response = client.get(f"/webhooks/brevo/recommendations/{user_id}", headers=self.headers)

        assert response.status_code == 200

    def test_401_on_invalid_token(self, client):
        user_id = UserFactory(id=1).id
        response = client.get(
            f"/webhooks/brevo/recommendations/{user_id}", headers={"Authorization": "Bearer invalid-secret"}
        )

        assert response.status_code == 401

    def test_fails_on_user_not_found(self, client):
        response = client.get("/webhooks/brevo/recommendations/0", headers=self.headers)

        assert response.status_code == 404

    @pytest.mark.settings(
        BREVO_WEBHOOK_SECRET="secret",
        RECOMMENDATION_BACKEND="HttpBackend",
        RECOMMENDATION_API_URL="https://recommendation.api",
    )
    def test_fails_on_decode_error(self, requests_mock, client):
        user_id = UserFactory(id=1).id
        requests_mock.post(
            RECOMMENDATION_API_URL + f"/playlist_recommendation/{user_id}",
            text="invalid JSON}",
        )

        response = client.get(f"/webhooks/brevo/recommendations/{user_id}", headers=self.headers)

        assert response.status_code == 500

    @patch("pcapi.connectors.recommendations.api.get_playlist", side_effect=ApiException)
    def test_fails_on_api_error(self, _get_playlist_mock, client):
        user_id = UserFactory(id=1).id
        response = client.get(f"/webhooks/brevo/recommendations/{user_id}", headers=self.headers)

        assert response.status_code == 503

    @patch("pcapi.connectors.recommendations.api.get_playlist", side_effect=ApiTimeoutException)
    def test_fails_on_api_timeout(self, _get_playlist_mock, client):
        user_id = UserFactory(id=1).id
        response = client.get(f"/webhooks/brevo/recommendations/{user_id}", headers=self.headers)

        assert response.status_code == 503
