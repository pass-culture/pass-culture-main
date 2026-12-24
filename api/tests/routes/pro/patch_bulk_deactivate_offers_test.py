from unittest.mock import patch

import pytest

import pcapi.core.offerers.factories as offerers_factories
import pcapi.core.offers.factories as offers_factories
import pcapi.core.users.factories as users_factories
from pcapi.core.offers import schemas as offers_schemas
from pcapi.models import db
from pcapi.models.offer_mixin import OfferStatus


pytestmark = [
    pytest.mark.usefixtures("db_session"),
    pytest.mark.features(WIP_INDIVIDUAL_OFFERS_LIST_V2=True),
]


def _create_pro_with_venue():
    pro = users_factories.ProFactory()
    venue = offerers_factories.VenueFactory()
    offerers_factories.UserOffererFactory(user=pro, offerer=venue.managingOfferer)
    return pro, venue


class Returns200Test:
    def test_deactivates_the_selected_offers(self, client):
        pro, venue = _create_pro_with_venue()
        offer = offers_factories.ThingOfferFactory(venue=venue)
        offers_factories.ThingStockFactory(offer=offer)
        other_offer = offers_factories.ThingOfferFactory(venue=venue)
        offers_factories.ThingStockFactory(offer=other_offer)

        authenticated_client = client.with_session_auth(email=pro.email)
        response = authenticated_client.patch(
            "/offers/bulk-deactivate",
            json={"venueId": venue.id, "isEvent": False, "status": "ACTIVE", "offerIds": [offer.id]},
        )

        assert response.status_code == 200
        assert response.json == {"isAsync": False, "count": 1}
        db.session.refresh(offer)
        db.session.refresh(other_offer)
        assert offer.publicationDatetime is None
        assert other_offer.publicationDatetime is not None

    @patch("pcapi.core.offers.constants.OFFERS_LIST_TOTAL_MAX", 1)
    @patch("pcapi.core.offers.tasks.deactivate_offers_task.delay")
    def test_deactivates_offers_asynchronously_above_the_capped_total(self, mocked_delay, client):
        pro, venue = _create_pro_with_venue()
        for _ in range(2):
            offers_factories.ThingStockFactory(offer__venue=venue)

        authenticated_client = client.with_session_auth(email=pro.email)
        response = authenticated_client.patch(
            "/offers/bulk-deactivate",
            json={"venueId": venue.id, "isEvent": False, "status": "ACTIVE", "allOffers": True},
        )

        assert response.status_code == 200
        assert response.json == {"isAsync": True, "count": None}
        mocked_delay.assert_called_once_with(
            offers_schemas.DeactivateOffersSelection(
                venue_id=venue.id, is_event=False, all_offers=True, status=OfferStatus.ACTIVE
            ).model_dump()
        )


class Returns400Test:
    @pytest.mark.parametrize(
        "selection",
        [
            {},
            {"allOffers": True, "offerIds": [1]},
            {"offerIds": [1], "excludedOfferIds": [2]},
            {"allOffers": True, "periodBeginningDate": "2026-01-01"},
        ],
    )
    def test_invalid_selection(self, client, selection):
        pro, venue = _create_pro_with_venue()

        authenticated_client = client.with_session_auth(email=pro.email)
        response = authenticated_client.patch(
            "/offers/bulk-deactivate",
            json={"venueId": venue.id, "isEvent": False, "status": "ACTIVE", **selection},
        )

        assert response.status_code == 400

    @pytest.mark.parametrize("status", ["INACTIVE", "DRAFT", "PENDING", "EXPIRED"])
    def test_status_cannot_be_deactivated(self, client, status):
        pro, venue = _create_pro_with_venue()

        authenticated_client = client.with_session_auth(email=pro.email)
        response = authenticated_client.patch(
            "/offers/bulk-deactivate",
            json={"venueId": venue.id, "isEvent": False, "status": status, "allOffers": True},
        )

        assert response.status_code == 400
        assert "status" in response.json


class Returns404Test:
    def test_user_has_no_access_to_the_venue(self, client):
        pro = users_factories.ProFactory()
        venue = offerers_factories.VenueFactory()

        authenticated_client = client.with_session_auth(email=pro.email)
        response = authenticated_client.patch(
            "/offers/bulk-deactivate",
            json={"venueId": venue.id, "isEvent": False, "status": "ACTIVE", "allOffers": True},
        )

        assert response.status_code == 404

    @pytest.mark.features(WIP_INDIVIDUAL_OFFERS_LIST_V2=False)
    def test_feature_flag_is_disabled(self, client):
        pro, venue = _create_pro_with_venue()

        authenticated_client = client.with_session_auth(email=pro.email)
        response = authenticated_client.patch(
            "/offers/bulk-deactivate",
            json={"venueId": venue.id, "isEvent": False, "status": "ACTIVE", "allOffers": True},
        )

        assert response.status_code == 404
