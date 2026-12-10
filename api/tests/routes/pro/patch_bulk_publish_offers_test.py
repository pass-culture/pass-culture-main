from unittest.mock import patch

import pytest

import pcapi.core.offerers.factories as offerers_factories
import pcapi.core.offerers.models as offerers_models
import pcapi.core.offers.factories as offers_factories
import pcapi.core.users.factories as users_factories
from pcapi.core.offers import schemas as offers_schemas
from pcapi.models import db


pytestmark = [
    pytest.mark.usefixtures("db_session"),
    pytest.mark.features(WIP_INDIVIDUAL_OFFERS_LIST_V2=True),
]


def _create_pro_with_venue(**venue_kwargs):
    pro = users_factories.ProFactory()
    venue = offerers_factories.VenueFactory(**venue_kwargs)
    offerers_factories.UserOffererFactory(user=pro, offerer=venue.managingOfferer)
    return pro, venue


class Returns200Test:
    def test_publishes_the_inactive_offers(self, client):
        pro, venue = _create_pro_with_venue()
        inactive_offer = offers_factories.ThingOfferFactory(venue=venue, publicationDatetime=None)
        active_offer = offers_factories.ThingOfferFactory(venue=venue)
        offers_factories.ThingStockFactory(offer=active_offer)
        publication_datetime = active_offer.publicationDatetime

        authenticated_client = client.with_session_auth(email=pro.email)
        response = authenticated_client.patch(
            "/offers/bulk-publish", json={"venueId": venue.id, "isEvent": False, "allOffers": True}
        )

        assert response.status_code == 200
        assert response.json == {"isAsync": False, "count": 1}
        db.session.refresh(inactive_offer)
        db.session.refresh(active_offer)
        assert inactive_offer.publicationDatetime is not None
        assert active_offer.publicationDatetime == publication_datetime

    @patch("pcapi.core.offers.constants.OFFERS_LIST_TOTAL_MAX", 1)
    @patch("pcapi.core.offers.tasks.publish_offers_task.delay")
    def test_publishes_offers_asynchronously_above_the_capped_total(self, mocked_delay, client):
        pro, venue = _create_pro_with_venue()
        offers_factories.ThingOfferFactory.create_batch(2, venue=venue, publicationDatetime=None)

        authenticated_client = client.with_session_auth(email=pro.email)
        response = authenticated_client.patch(
            "/offers/bulk-publish", json={"venueId": venue.id, "isEvent": False, "allOffers": True}
        )

        assert response.status_code == 200
        assert response.json == {"isAsync": True, "count": None}
        mocked_delay.assert_called_once_with(
            offers_schemas.OffersSelection(venue_id=venue.id, is_event=False, all_offers=True).model_dump()
        )


class Returns403Test:
    def test_venue_is_closed(self, client):
        pro, venue = _create_pro_with_venue(state=offerers_models.VenueState.CLOSED)
        offer = offers_factories.ThingOfferFactory(venue=venue)
        publication_datetime = offer.publicationDatetime

        authenticated_client = client.with_session_auth(email=pro.email)
        response = authenticated_client.patch(
            "/offers/bulk-publish", json={"venueId": venue.id, "isEvent": False, "allOffers": True}
        )

        assert response.status_code == 403
        db.session.refresh(offer)
        assert offer.publicationDatetime == publication_datetime


class Returns404Test:
    def test_user_has_no_access_to_the_venue(self, client):
        pro = users_factories.ProFactory()
        venue = offerers_factories.VenueFactory()

        authenticated_client = client.with_session_auth(email=pro.email)
        response = authenticated_client.patch(
            "/offers/bulk-publish", json={"venueId": venue.id, "isEvent": False, "allOffers": True}
        )

        assert response.status_code == 404

    @pytest.mark.features(WIP_INDIVIDUAL_OFFERS_LIST_V2=False)
    def test_feature_flag_is_disabled(self, client):
        pro, venue = _create_pro_with_venue()

        authenticated_client = client.with_session_auth(email=pro.email)
        response = authenticated_client.patch(
            "/offers/bulk-publish", json={"venueId": venue.id, "isEvent": False, "allOffers": True}
        )

        assert response.status_code == 404
