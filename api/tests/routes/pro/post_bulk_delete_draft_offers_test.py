from unittest.mock import patch

import pytest

import pcapi.core.offerers.factories as offerers_factories
import pcapi.core.offers.factories as offers_factories
import pcapi.core.users.factories as users_factories
from pcapi.core.offers import models as offers_models
from pcapi.core.offers import schemas as offers_schemas
from pcapi.models import db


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
    def test_deletes_only_the_selected_draft_offers(self, client):
        pro, venue = _create_pro_with_venue()
        draft_offer = offers_factories.ThingOfferFactory(
            venue=venue, validation=offers_models.OfferValidationStatus.DRAFT
        )
        approved_offer = offers_factories.ThingOfferFactory(venue=venue)
        draft_offer_id = draft_offer.id
        approved_offer_id = approved_offer.id

        authenticated_client = client.with_session_auth(email=pro.email)
        response = authenticated_client.post(
            "/offers/bulk-delete-drafts",
            json={"venueId": venue.id, "isEvent": False, "offerIds": [draft_offer_id, approved_offer_id]},
        )

        assert response.status_code == 200
        assert response.json == {"isAsync": False, "count": 1}
        assert db.session.query(offers_models.Offer).filter_by(id=draft_offer_id).count() == 0
        assert db.session.query(offers_models.Offer).filter_by(id=approved_offer_id).count() == 1

    @patch("pcapi.core.offers.constants.OFFERS_LIST_TOTAL_MAX", 1)
    @patch("pcapi.core.offers.tasks.delete_draft_offers_task.delay")
    def test_deletes_offers_asynchronously_above_the_capped_total(self, mocked_delay, client):
        pro, venue = _create_pro_with_venue()
        offers_factories.ThingOfferFactory.create_batch(
            2, venue=venue, validation=offers_models.OfferValidationStatus.DRAFT
        )

        authenticated_client = client.with_session_auth(email=pro.email)
        response = authenticated_client.post(
            "/offers/bulk-delete-drafts", json={"venueId": venue.id, "isEvent": False, "allOffers": True}
        )

        assert response.status_code == 200
        assert response.json == {"isAsync": True, "count": None}
        mocked_delay.assert_called_once_with(
            offers_schemas.OffersSelection(venue_id=venue.id, is_event=False, all_offers=True).model_dump()
        )


class Returns404Test:
    def test_user_has_no_access_to_the_venue(self, client):
        pro = users_factories.ProFactory()
        venue = offerers_factories.VenueFactory()

        authenticated_client = client.with_session_auth(email=pro.email)
        response = authenticated_client.post(
            "/offers/bulk-delete-drafts", json={"venueId": venue.id, "isEvent": False, "allOffers": True}
        )

        assert response.status_code == 404

    @pytest.mark.features(WIP_INDIVIDUAL_OFFERS_LIST_V2=False)
    def test_feature_flag_is_disabled(self, client):
        pro, venue = _create_pro_with_venue()

        authenticated_client = client.with_session_auth(email=pro.email)
        response = authenticated_client.post(
            "/offers/bulk-delete-drafts", json={"venueId": venue.id, "isEvent": False, "allOffers": True}
        )

        assert response.status_code == 404
