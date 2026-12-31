import pytest

from pcapi.core.offerers import factories
from pcapi.core.offerers import models
from pcapi.models import db


pytestmark = pytest.mark.usefixtures("db_session")


class VenueFactoryTest:
    def test_venue_location(self):
        venue = factories.VenueFactory()

        assert venue.location is not None
        assert venue.location.type == models.LocationType.VENUE_LOCATION
        assert venue.location.venue == venue

        assert db.session.query(models.Venue).count() == 1
        assert db.session.query(models.Location).count() == 1


class LocationFactoryTest:
    def test_venue_location_factory(self):
        venue_location = factories.VenueFactory().location
        assert venue_location.type == models.LocationType.VENUE_LOCATION
        assert venue_location.venue.location == venue_location

    def test_offer_location_factory(self):
        offer_location = factories.OfferLocationFactory()
        assert offer_location.type == models.LocationType.OFFER_LOCATION
