import base64
import decimal
import logging
import pathlib
from datetime import UTC
from datetime import datetime
from datetime import timedelta
from unittest import mock

import pytest
import sqlalchemy as sa
import sqlalchemy.orm as sa_orm
import time_machine
from prometheus_client import REGISTRY

from pcapi import settings
from pcapi.connectors import youtube
from pcapi.core import testing
from pcapi.core.artist import factories as artist_factories
from pcapi.core.artist import models as artist_models
from pcapi.core.geography import factories as geography_factories
from pcapi.core.offerers import factories as offerers_factories
from pcapi.core.offerers import models as offerers_models
from pcapi.core.offers import factories as offers_factories
from pcapi.core.offers import models as offers_models
from pcapi.models import db
from pcapi.models import offer_mixin
from pcapi.utils import human_ids

import tests
from tests.routes import image_data
from tests.routes.provider.helpers import PublicAPIVenueEndpointHelper


logger = logging.getLogger(__name__)

ACCESSIBILITY_FIELDS = {
    "audioDisabilityCompliant": True,
    "mentalDisabilityCompliant": True,
    "motorDisabilityCompliant": True,
    "visualDisabilityCompliant": True,
}

now_datetime_with_tz = datetime.now(UTC)


@pytest.mark.usefixtures("db_session")
class PostEventTest(PublicAPIVenueEndpointHelper):
    endpoint_url = "/public/offers/v1/events"
    endpoint_method = "post"

    base_num_queries = 1  # select the api_key
    base_num_queries += 1  # select the provider
    base_num_queries += 1  # select the venue
    base_num_queries += 1  # select the venue (bis ?)
    base_num_queries += 1  # select offerer_address
    base_num_queries += 1  # insert offerer_address
    base_num_queries += 1  # insert offer
    base_num_queries += 1  # update offer
    base_num_queries += 1  # select mediation
    base_num_queries += 1  # select price category
    base_num_queries += 1  # select offer's meta data

    num_queries_location_type_venue = base_num_queries
    num_queries_location_type_address_existing = base_num_queries
    num_queries_location_type_address_creation = base_num_queries + 1

    num_queries_live_music_event = base_num_queries + 1  # select artist offer links

    @staticmethod
    def _get_base_payload(venue_id: int) -> dict:
        return {
            "categoryRelatedFields": {"category": "RENCONTRE"},
            "accessibility": ACCESSIBILITY_FIELDS,
            "location": {"type": "physical", "venueId": venue_id},
            "name": "Le champ des possibles",
            "hasTicket": False,
        }

    def test_should_raise_404_because_has_no_access_to_venue(self):
        plain_api_key, _ = self.setup_provider()
        venue = self.setup_venue()

        response = self.make_request(plain_api_key, json_body=self._get_base_payload(venue_id=venue.id))
        assert response.status_code == 404

    def test_should_raise_404_because_venue_provider_is_inactive(self):
        plain_api_key, venue_provider = self.setup_inactive_venue_provider()
        response = self.make_request(plain_api_key, json_body=self._get_base_payload(venue_id=venue_provider.venue.id))

        assert response.status_code == 404

    @time_machine.travel(now_datetime_with_tz, tick=False)
    def test_event_minimal_body(self):
        plain_api_key, venue_provider = self.setup_active_venue_provider()

        json_body = self._get_base_payload(venue_id=venue_provider.venue.id)
        db.session.flush()

        with testing.assert_num_queries(self.num_queries_location_type_venue):
            response = self.make_request(plain_api_key, json_body=json_body)

        assert response.status_code == 200

        created_offer = db.session.query(offers_models.Offer).one()
        assert created_offer.name == "Le champ des possibles"
        assert created_offer.venue == venue_provider.venue
        assert created_offer.subcategoryId == "RENCONTRE"
        assert created_offer.audioDisabilityCompliant is True
        assert created_offer.lastProvider.name == venue_provider.provider.name
        assert created_offer.mentalDisabilityCompliant is True
        assert created_offer.motorDisabilityCompliant is True
        assert created_offer.visualDisabilityCompliant is True
        assert created_offer.isDuo
        assert created_offer.extraData == {}
        assert created_offer.bookingEmail is None

        assert created_offer.description is None
        assert created_offer.publicationDatetime == now_datetime_with_tz.replace(second=0, microsecond=0)
        assert created_offer.finalizationDatetime == now_datetime_with_tz
        assert not created_offer.bookingAllowedDatetime
        assert created_offer.status == offer_mixin.OfferStatus.DRAFT
        assert created_offer.withdrawalDetails is None
        assert created_offer.withdrawalType is None
        assert created_offer.withdrawalDelay is None

        assert created_offer.offererAddress.type is offerers_models.LocationType.OFFER_LOCATION
        assert created_offer.offererAddressId != created_offer.venue.offererAddress.id
        assert created_offer.offererAddress.addressId == created_offer.venue.offererAddress.addressId
        assert created_offer.offererAddress.label is None

        create_offer_requests_total = REGISTRY.get_sample_value(
            "create_offer_requests_total",
            labels={
                "origin": "provider_event",
                "provider_id": str(venue_provider.provider.id),
                "provider_label": str(venue_provider.provider.name),
                "subcategory_id": str(json_body["categoryRelatedFields"]["category"]),
                "status": "success",
                "error_type": "None",
            },
        )

        assert create_offer_requests_total == 1

    @time_machine.travel(now_datetime_with_tz, tick=False)
    def test_live_music_event_minimal_body(self):
        plain_api_key, venue_provider = self.setup_active_venue_provider()

        json_body = self._get_base_payload(venue_id=venue_provider.venue.id)
        json_body["categoryRelatedFields"] = {"category": "CONCERT", "musicType": "ELECTRO-HOUSE"}
        json_body["bookingContact"] = "contact@example.com"
        db.session.flush()

        with testing.assert_num_queries(self.num_queries_live_music_event):
            response = self.make_request(plain_api_key, json_body=json_body)

        assert response.status_code == 200
        assert response.json["categoryRelatedFields"]["artists"] == []
        created_offer = db.session.query(offers_models.Offer).one()
        assert created_offer.subcategoryId == "CONCERT"
        assert created_offer.artistOfferLinks == []

    @pytest.mark.parametrize(
        "request_field,column",
        [
            ("spotifyId", "spotify_id"),
            ("isniId", "isni_id"),
            ("appleMusicId", "apple_music_id"),
            ("deezerId", "deezer_id"),
            ("geniusId", "genius_id"),
            ("soundcloudId", "soundcloud_id"),
        ],
    )
    def test_should_link_the_artist_found_on_every_platform(self, request_field, column):
        plain_api_key, venue_provider = self.setup_active_venue_provider()
        artist = artist_factories.ArtistFactory(name="Barbara")
        artist_factories.ArtistMusicPlatformFactory(artist=artist, **{column: "some-platform-id"})

        json_body = self._get_base_payload(venue_id=venue_provider.venue.id)
        json_body["categoryRelatedFields"] = {
            "category": "CONCERT",
            "musicType": "ELECTRO-HOUSE",
            "artists": [{"artistType": "performer", request_field: "some-platform-id"}],
        }
        json_body["bookingContact"] = "contact@example.com"
        response = self.make_request(plain_api_key, json_body=json_body)

        assert response.status_code == 200, response.json
        assert response.json["categoryRelatedFields"]["artists"] == [{"name": "Barbara", "artistType": "performer"}]

        created_offer = db.session.query(offers_models.Offer).one()
        links = {(link.artist_id, link.artist_type) for link in created_offer.artistOfferLinks}
        assert links == {(artist.id, artist_models.ArtistType.PERFORMER)}

    def test_should_pick_the_artist_by_platform_priority(self):
        plain_api_key, venue_provider = self.setup_active_venue_provider()
        spotify_artist = artist_factories.ArtistFactory(name="Barbara")
        artist_factories.ArtistMusicPlatformFactory(artist=spotify_artist, spotify_id="4TNiKyCX2oCvdo1sTgHcRw")
        deezer_artist = artist_factories.ArtistFactory(name="Jacques Brel")
        artist_factories.ArtistMusicPlatformFactory(artist=deezer_artist, deezer_id="3590")

        # spotify has a higher priority
        json_body = self._get_base_payload(venue_id=venue_provider.venue.id)
        json_body["categoryRelatedFields"] = {
            "category": "CONCERT",
            "musicType": "ELECTRO-HOUSE",
            "artists": [{"artistType": "performer", "deezerId": "3590", "spotifyId": "4TNiKyCX2oCvdo1sTgHcRw"}],
        }
        json_body["bookingContact"] = "contact@example.com"
        response = self.make_request(plain_api_key, json_body=json_body)

        assert response.status_code == 200, response.json
        assert response.json["categoryRelatedFields"]["artists"] == [{"name": "Barbara", "artistType": "performer"}]

        created_offer = db.session.query(offers_models.Offer).one()
        links = {(link.artist_id, link.artist_type) for link in created_offer.artistOfferLinks}
        assert links == {(spotify_artist.id, artist_models.ArtistType.PERFORMER)}

    @pytest.mark.parametrize("artists", [None, []])
    def test_should_not_link_any_artist(self, artists):
        plain_api_key, venue_provider = self.setup_active_venue_provider()

        json_body = self._get_base_payload(venue_id=venue_provider.venue.id)
        json_body["categoryRelatedFields"] = {
            "category": "CONCERT",
            "musicType": "ELECTRO-HOUSE",
            "artists": artists,
        }
        json_body["bookingContact"] = "contact@example.com"
        db.session.flush()

        with testing.assert_num_queries(self.num_queries_live_music_event):
            response = self.make_request(plain_api_key, json_body=json_body)

        assert response.status_code == 200, response.json
        assert response.json["categoryRelatedFields"]["artists"] == []
        created_offer = db.session.query(offers_models.Offer).one()
        assert created_offer.artistOfferLinks == []

    @pytest.mark.parametrize("category", ["SEANCE_CINE", "FESTIVAL_LIVRE"])
    def test_should_ignore_the_artists_of_an_event_that_is_not_a_live_music_event(self, category):
        plain_api_key, venue_provider = self.setup_active_venue_provider()
        artist_factories.ArtistMusicPlatformFactory(
            artist=artist_factories.ArtistFactory(name="Barbara"),
            spotify_id="4TNiKyCX2oCvdo1sTgHcRw",
        )

        json_body = self._get_base_payload(venue_id=venue_provider.venue.id)
        json_body["categoryRelatedFields"] = {
            "category": category,
            "artists": [{"artistType": "performer", "spotifyId": "4TNiKyCX2oCvdo1sTgHcRw"}],
        }
        response = self.make_request(plain_api_key, json_body=json_body)

        assert response.status_code == 200, response.json
        assert "artists" not in response.json["categoryRelatedFields"]

        created_offer = db.session.query(offers_models.Offer).one()
        assert created_offer.artistOfferLinks == []

    def test_should_raise_400_because_the_artist_type_is_null(self):
        plain_api_key, venue_provider = self.setup_active_venue_provider()

        json_body = self._get_base_payload(venue_id=venue_provider.venue.id)
        json_body["categoryRelatedFields"] = {
            "category": "CONCERT",
            "musicType": "ELECTRO-HOUSE",
            "artists": [{"artistType": None, "spotifyId": "4TNiKyCX2oCvdo1sTgHcRw"}],
        }
        json_body["bookingContact"] = "contact@example.com"
        response = self.make_request(plain_api_key, json_body=json_body)

        assert response.status_code == 400
        assert response.json == {
            "categoryRelatedFields.CONCERT_create.artists.0.artistType": ["none is not an allowed value"]
        }
        assert db.session.query(offers_models.Offer).first() is None

    def test_should_raise_400_because_the_artist_type_is_unknown(self):
        plain_api_key, venue_provider = self.setup_active_venue_provider()

        json_body = self._get_base_payload(venue_id=venue_provider.venue.id)
        json_body["categoryRelatedFields"] = {
            "category": "CONCERT",
            "musicType": "ELECTRO-HOUSE",
            "artists": [{"artistType": "stage_director", "spotifyId": "4TNiKyCX2oCvdo1sTgHcRw"}],
        }
        json_body["bookingContact"] = "contact@example.com"
        response = self.make_request(plain_api_key, json_body=json_body)

        assert response.status_code == 400
        assert response.json == {
            "categoryRelatedFields.CONCERT_create.artists.0.artistType": [
                "value is not a valid enumeration member; permitted: 'author', 'performer'"
            ]
        }
        assert db.session.query(offers_models.Offer).first() is None

    def test_should_raise_400_because_the_artist_has_no_platform_id(self):
        plain_api_key, venue_provider = self.setup_active_venue_provider()

        json_body = self._get_base_payload(venue_id=venue_provider.venue.id)
        json_body["categoryRelatedFields"] = {
            "category": "CONCERT",
            "musicType": "ELECTRO-HOUSE",
            "artists": [{"artistType": "performer"}],
        }
        json_body["bookingContact"] = "contact@example.com"
        response = self.make_request(plain_api_key, json_body=json_body)

        assert response.status_code == 400
        assert response.json == {
            "categoryRelatedFields.CONCERT_create.artists.0.__root__": ["At least one platform id must be set"]
        }
        assert db.session.query(offers_models.Offer).first() is None

    def test_should_raise_400_because_the_artist_platform_ids_are_empty(self):
        plain_api_key, venue_provider = self.setup_active_venue_provider()

        json_body = self._get_base_payload(venue_id=venue_provider.venue.id)
        json_body["categoryRelatedFields"] = {
            "category": "CONCERT",
            "musicType": "ELECTRO-HOUSE",
            "artists": [{"artistType": "performer", "spotifyId": None, "deezerId": ""}],
        }
        json_body["bookingContact"] = "contact@example.com"
        response = self.make_request(plain_api_key, json_body=json_body)

        assert response.status_code == 400
        assert response.json == {
            "categoryRelatedFields.CONCERT_create.artists.0.__root__": ["At least one platform id must be set"]
        }
        assert db.session.query(offers_models.Offer).first() is None

    def test_should_raise_400_because_the_artist_has_an_unknown_field(self):
        plain_api_key, venue_provider = self.setup_active_venue_provider()

        json_body = self._get_base_payload(venue_id=venue_provider.venue.id)
        json_body["categoryRelatedFields"] = {
            "category": "CONCERT",
            "musicType": "ELECTRO-HOUSE",
            "artists": [{"artistType": "performer", "wikidataId": "Q1234"}],
        }
        json_body["bookingContact"] = "contact@example.com"
        response = self.make_request(plain_api_key, json_body=json_body)

        assert response.status_code == 400
        assert response.json == {
            "categoryRelatedFields.CONCERT_create.artists.0.wikidataId": ["extra fields not permitted"]
        }
        assert db.session.query(offers_models.Offer).first() is None

    def test_event_with_deprecated_music_type_triggers_warning_log(self, caplog):
        # TODO(jbaudet-pass): remove test once the deprecated enum
        # music type is not allowed anymore
        plain_api_key, venue_provider = self.setup_active_venue_provider()

        payload = self._get_base_payload(venue_provider.venueId)
        payload["categoryRelatedFields"] = {"category": "CONCERT", "musicType": "METAL-DOOM_METAL"}
        payload["bookingContact"] = "booking@test.com"

        with caplog.at_level(logging.INFO):
            response = self.make_request(plain_api_key, json_body=payload)

        assert response.status_code == 200
        assert next(rec for rec in caplog.records if rec.msg == "offer: using old music type")

    def test_event_with_new_and_expected_music_type_does_not_trigger_warning_log(self, caplog):
        # TODO(jbaudet-pass): remove test once the deprecated enum
        # music type is not allowed anymore
        plain_api_key, venue_provider = self.setup_active_venue_provider()

        payload = self._get_base_payload(venue_provider.venueId)
        payload["categoryRelatedFields"] = {"category": "CONCERT", "musicType": "METAL"}
        payload["bookingContact"] = "booking@test.com"

        with caplog.at_level(logging.INFO):
            response = self.make_request(plain_api_key, json_body=payload)

        assert response.status_code == 200
        assert not [rec for rec in caplog.records if rec.msg == "offer: using old music type"]

    @time_machine.travel(now_datetime_with_tz, tick=False)
    def test_future_event(self):
        plain_api_key, venue_provider = self.setup_active_venue_provider()

        payload = self._get_base_payload(venue_provider.venueId)
        publication_date = datetime.now(UTC).replace(minute=0, second=0) + timedelta(days=30)
        payload["publicationDate"] = publication_date.isoformat()
        response = self.make_request(plain_api_key, json_body=payload)

        assert response.status_code == 200
        created_offer = db.session.query(offers_models.Offer).one()

        assert created_offer.publicationDatetime == publication_date.replace(second=0, microsecond=0)
        assert created_offer.finalizationDatetime == now_datetime_with_tz
        assert not created_offer.bookingAllowedDatetime

    @time_machine.travel(datetime(2025, 6, 26, tzinfo=UTC), tick=False)
    @pytest.mark.parametrize(
        "request_publication_date,address_tz,expected_publication_date,response_publication_date",
        [
            # request publication date has tz
            (
                "2025-06-26T14:30:00+02:00",
                "Europe/Paris",
                datetime(2025, 6, 26, 12, 30, tzinfo=UTC),
                "2025-06-26T12:30:00Z",
            ),
            (
                "2025-06-26T14:30:00Z",
                "America/Cayenne",
                datetime(2025, 6, 26, 14, 30, tzinfo=UTC),
                "2025-06-26T14:30:00Z",
            ),
            # request publication date does NOT have tz
            (
                "2025-06-26T14:30:00",
                "America/Cayenne",
                datetime(2025, 6, 26, 17, 30, tzinfo=UTC),
                "2025-06-26T17:30:00Z",
            ),
        ],
    )
    def test_publication_date_with_and_without_tz(
        self, request_publication_date, address_tz, expected_publication_date, response_publication_date
    ):
        plain_api_key, venue_provider = self.setup_active_venue_provider()
        venue_provider.venue.offererAddress.address.timezone = address_tz

        payload = self._get_base_payload(venue_provider.venueId)
        payload["publicationDate"] = request_publication_date
        response = self.make_request(plain_api_key, json_body=payload)

        assert response.status_code == 200
        assert response.json["publicationDatetime"] == response_publication_date
        created_offer = db.session.query(offers_models.Offer).one()

        assert created_offer.publicationDatetime == expected_publication_date
        assert created_offer.finalizationDatetime == datetime(2025, 6, 26, tzinfo=UTC)

        assert not created_offer.bookingAllowedDatetime

    @time_machine.travel(datetime(2025, 6, 25, 12, 30, tzinfo=UTC), tick=False)
    @pytest.mark.parametrize(
        "partial_request_json,expected_publication_datetime,expected_response_publication_datetime",
        [
            (
                {"publicationDatetime": "2025-08-01T08:00:00+02:00"},  # tz: Europe/Paris
                datetime(2025, 8, 1, 6, tzinfo=UTC),
                "2025-08-01T06:00:00Z",
            ),
            (
                {"publicationDatetime": "now"},
                datetime(2025, 6, 25, 12, 30, tzinfo=UTC),
                "2025-06-25T12:30:00Z",
            ),
            # should default to now
            ({}, datetime(2025, 6, 25, 12, 30, tzinfo=UTC), "2025-06-25T12:30:00Z"),
            # draft
            ({"publicationDatetime": None}, None, None),
        ],
    )
    def test_publication_datetime_param(
        self, partial_request_json, expected_publication_datetime, expected_response_publication_datetime
    ):
        plain_api_key, venue_provider = self.setup_active_venue_provider()

        payload = self._get_base_payload(venue_provider.venueId)
        payload.update(**partial_request_json)

        response = self.make_request(plain_api_key, json_body=payload)

        assert response.status_code == 200
        assert response.json["publicationDatetime"] == expected_response_publication_datetime

        created_offer = db.session.query(offers_models.Offer).one()
        assert created_offer.publicationDatetime == expected_publication_datetime

    @time_machine.travel(datetime(2025, 6, 25, 12, 30, tzinfo=UTC), tick=False)
    @pytest.mark.parametrize(
        "partial_request_json,expected_booking_allowed_datetime,expected_response_booking_allowed_datetime",
        [
            (
                {"bookingAllowedDatetime": "2025-08-01T08:00:00+02:00"},  # tz: Europe/Paris
                datetime(2025, 8, 1, 6, tzinfo=UTC),
                "2025-08-01T06:00:00Z",
            ),
            ({"bookingAllowedDatetime": None}, None, None),
            # should default to `None``
            ({}, None, None),
        ],
    )
    def test_booking_allowed_datetime_param(
        self,
        partial_request_json,
        expected_booking_allowed_datetime,
        expected_response_booking_allowed_datetime,
    ):
        plain_api_key, venue_provider = self.setup_active_venue_provider()

        payload = self._get_base_payload(venue_provider.venueId)
        payload.update(**partial_request_json)

        response = self.make_request(plain_api_key, json_body=payload)

        assert response.status_code == 200
        assert response.json["bookingAllowedDatetime"] == expected_response_booking_allowed_datetime

        created_offer = db.session.query(offers_models.Offer).one()
        assert created_offer.bookingAllowedDatetime == expected_booking_allowed_datetime

    @time_machine.travel(datetime(2025, 6, 25, 12, 30, tzinfo=UTC), tick=False)
    @pytest.mark.settings(YOUTUBE_API_BACKEND="pcapi.connectors.youtube.YoutubeTestingBackend")
    @mock.patch("pcapi.core.videos.api.get_video_metadata_from_cache")
    def test_event_creation_with_full_body(self, get_video_metadata_from_cache_mock, clear_tests_assets_bucket):
        plain_api_key, venue_provider = self.setup_active_venue_provider()

        payload = {
            "enableDoubleBookings": True,
            "bookingContact": "contact@example.com",
            "bookingEmail": "nicoj@example.com",
            "categoryRelatedFields": {
                "author": "Ray Charles",
                "category": "CONCERT",
                "musicType": "ELECTRO-HOUSE",
                "performer": "Nicolas Jaar",
                "stageDirector": "Alfred",  # field not applicable
            },
            "description": "Space is only noise if you can see",
            "eventDuration": 120,
            "accessibility": {
                "audioDisabilityCompliant": False,
                "mentalDisabilityCompliant": True,
                "motorDisabilityCompliant": True,
                "visualDisabilityCompliant": True,
            },
            "externalTicketOfficeUrl": "https://maposaic.com",
            "image": {
                "credit": "Jean-Crédit Photo",
                "file": image_data.GOOD_IMAGE,
            },
            "videoUrl": "https://www.youtube.com/watch?v=YPCOQslGx-I",
            "itemCollectionDetails": "A retirer au 6ème sous-sol du parking de la gare entre minuit et 2",
            "location": {"type": "physical", "venueId": venue_provider.venueId},
            "name": "Nicolas Jaar dans ton salon",
            "priceCategories": [{"price": 30000, "label": "triangle or", "idAtProvider": "gold_triangle"}],
            "hasTicket": True,
            "idAtProvider": "T'as un bel id tu sais",
        }

        get_video_metadata_from_cache_mock.return_value = youtube.YoutubeVideoMetadata(
            id="YPCOQslGx-I",
            title="Prince - I wanna be your lover",
            thumbnail_url="/mon/thumnail/url.jpg",
            duration=548,
        )

        response = self.make_request(plain_api_key, json_body=payload)

        assert response.status_code == 200
        created_offer = db.session.query(offers_models.Offer).one()
        assert created_offer.lastProvider.name == venue_provider.provider.name
        assert created_offer.name == "Nicolas Jaar dans ton salon"
        assert created_offer.venue == venue_provider.venue
        assert created_offer.subcategoryId == "CONCERT"
        assert created_offer.audioDisabilityCompliant is False
        assert created_offer.mentalDisabilityCompliant is True
        assert created_offer.motorDisabilityCompliant is True
        assert created_offer.visualDisabilityCompliant is True
        assert created_offer.isDuo is True
        assert created_offer.extraData == {
            "author": "Ray Charles",
            "musicType": "880",
            "musicSubType": "894",
            "gtl_id": "04000000",
            "performer": "Nicolas Jaar",
        }
        assert created_offer.bookingEmail == "nicoj@example.com"

        assert created_offer.finalizationDatetime == datetime(2025, 6, 25, 12, 30, tzinfo=UTC)
        assert created_offer.publicationDatetime == datetime(2025, 6, 25, 12, 30, tzinfo=UTC)

        assert not created_offer.bookingAllowedDatetime
        assert created_offer.description == "Space is only noise if you can see"
        assert created_offer.externalTicketOfficeUrl == "https://maposaic.com"
        assert created_offer.status == offer_mixin.OfferStatus.DRAFT
        assert created_offer.withdrawalDetails == "A retirer au 6ème sous-sol du parking de la gare entre minuit et 2"
        assert created_offer.withdrawalType == offers_models.WithdrawalTypeEnum.IN_APP
        assert created_offer.withdrawalDelay is None
        assert created_offer.idAtProvider == "T'as un bel id tu sais"

        created_mediation = db.session.query(offers_models.Mediation).one()
        assert created_mediation.offer == created_offer
        assert created_offer.image.url == created_mediation.thumbUrl
        assert (
            created_offer.image.url
            == f"{settings.OBJECT_STORAGE_URL}/thumbs/mediations/{human_ids.humanize(created_mediation.id)}"
        )

        created_price_category = db.session.query(offers_models.PriceCategory).one()
        assert created_price_category.price == decimal.Decimal(300)
        assert created_price_category.label == "triangle or"
        assert created_price_category.idAtProvider == "gold_triangle"

        assert response.json == {
            "bookingAllowedDatetime": None,
            "publicationDatetime": "2025-06-25T12:30:00Z",
            "accessibility": {
                "audioDisabilityCompliant": False,
                "mentalDisabilityCompliant": True,
                "motorDisabilityCompliant": True,
                "visualDisabilityCompliant": True,
            },
            "bookingContact": "contact@example.com",
            "bookingEmail": "nicoj@example.com",
            "categoryRelatedFields": {
                "artists": [],
                "author": "Ray Charles",
                "category": "CONCERT",
                "musicType": "ELECTRO-HOUSE",
                "performer": "Nicolas Jaar",
            },
            "description": "Space is only noise if you can see",
            "enableDoubleBookings": True,
            "eventDuration": 120,
            "externalTicketOfficeUrl": "https://maposaic.com",
            "id": created_offer.id,
            "idAtProvider": "T'as un bel id tu sais",
            "image": {
                "credit": "Jean-Crédit Photo",
                "url": f"http://localhost/storage/thumbs/mediations/{human_ids.humanize(created_mediation.id)}",
            },
            "itemCollectionDetails": "A retirer au 6ème sous-sol du parking de la gare entre minuit et 2",
            "location": {"type": "physical", "venueId": venue_provider.venueId},
            "name": "Nicolas Jaar dans ton salon",
            "status": "DRAFT",
            "priceCategories": [
                {
                    "id": created_price_category.id,
                    "price": 30000,
                    "label": "triangle or",
                    "idAtProvider": "gold_triangle",
                }
            ],
            "hasTicket": True,
            "videoUrl": "https://www.youtube.com/watch?v=YPCOQslGx-I",
        }

    def test_event_creation_with_titelive_type(self, clear_tests_assets_bucket):
        plain_api_key, venue_provider = self.setup_active_venue_provider()
        payload = {
            "bookingContact": "contact@example.com",
            "categoryRelatedFields": {
                "author": "Ray Charles",
                "category": "CONCERT",
                "musicType": "MUSIQUE_CLASSIQUE",
                "performer": "Nicolas Jaar",
            },
            "accessibility": {
                "audioDisabilityCompliant": False,
                "mentalDisabilityCompliant": True,
                "motorDisabilityCompliant": True,
                "visualDisabilityCompliant": True,
            },
            "location": {"type": "physical", "venueId": venue_provider.venueId},
            "name": "Nicolas Jaar dans ton salon",
            "priceCategories": [{"price": 0, "label": "triangle or"}],
            "hasTicket": False,
        }
        response = self.make_request(plain_api_key, json_body=payload)

        assert response.status_code == 200
        created_offer = db.session.query(offers_models.Offer).one()
        assert created_offer.subcategoryId == "CONCERT"
        assert created_offer.extraData == {
            "author": "Ray Charles",
            "gtl_id": "01000000",
            "musicType": "600",
            "musicSubType": "-1",
            "performer": "Nicolas Jaar",
        }
        assert response.json["categoryRelatedFields"] == {
            "artists": [],
            "author": "Ray Charles",
            "category": "CONCERT",
            "musicType": "MUSIQUE_CLASSIQUE",
            "performer": "Nicolas Jaar",
        }

    def test_event_creation_with_titelive_type_with_active_serialization(self, clear_tests_assets_bucket):
        plain_api_key, venue_provider = self.setup_active_venue_provider()

        payload = {
            "bookingContact": "contact@example.com",
            "bookingEmail": "nicoj@example.com",
            "categoryRelatedFields": {
                "author": "Ray Charles",
                "category": "CONCERT",
                "musicType": "JAZZ-BLUES",
                "performer": "Nicolas Jaar",
                "stageDirector": "Alfred",  # field not applicable
            },
            "eventDuration": 120,
            "accessibility": {
                "audioDisabilityCompliant": False,
                "mentalDisabilityCompliant": True,
                "motorDisabilityCompliant": True,
                "visualDisabilityCompliant": True,
            },
            "externalTicketOfficeUrl": "https://maposaic.com",
            "itemCollectionDetails": "A retirer au 6ème sous-sol du parking de la gare entre minuit et 2",
            "location": {"type": "physical", "venueId": venue_provider.venueId},
            "name": "Nicolas Jaar dans ton salon",
            "priceCategories": [{"price": 30000, "label": "triangle or"}],
            "hasTicket": True,
        }
        response = self.make_request(plain_api_key, json_body=payload)

        assert response.status_code == 200
        created_offer = db.session.query(offers_models.Offer).one()
        assert created_offer.subcategoryId == "CONCERT"
        assert created_offer.extraData == {
            "author": "Ray Charles",
            "gtl_id": "02000000",
            "musicType": "501",
            "musicSubType": "-1",
            "performer": "Nicolas Jaar",
        }
        assert created_offer.externalTicketOfficeUrl == "https://maposaic.com"
        assert created_offer.withdrawalDetails == "A retirer au 6ème sous-sol du parking de la gare entre minuit et 2"
        assert created_offer.withdrawalType == offers_models.WithdrawalTypeEnum.IN_APP

        assert response.json["categoryRelatedFields"] == {
            "artists": [],
            "author": "Ray Charles",
            "category": "CONCERT",
            "musicType": "JAZZ-BLUES",
            "performer": "Nicolas Jaar",
        }

    @pytest.mark.usefixtures("db_session")
    def test_other_music_type_serialization(self):
        plain_api_key, venue_provider = self.setup_active_venue_provider()

        payload = {
            "categoryRelatedFields": {"category": "CONCERT", "musicType": "OTHER"},
            "accessibility": ACCESSIBILITY_FIELDS,
            "location": {"type": "physical", "venueId": venue_provider.venueId},
            "name": "Le champ des possibles",
            "hasTicket": False,
            "bookingContact": "booking@conta.ct",
        }

        response = self.make_request(plain_api_key, json_body=payload)

        assert response.status_code == 200
        created_offer = db.session.query(offers_models.Offer).one()
        assert created_offer.extraData == {"musicType": "-1", "musicSubType": "-1", "gtl_id": "19000000"}

        assert response.json["categoryRelatedFields"] == {
            "artists": [],
            "author": None,
            "category": "CONCERT",
            "musicType": "AUTRES",  # The music type is inferred from gtl_id
            "performer": None,
        }

    def test_event_with_custom_address(self):
        plain_api_key, venue_provider = self.setup_active_venue_provider(provider_has_ticketing_urls=False)
        payload = self._get_base_payload(venue_provider.venueId)
        address = geography_factories.AddressFactory()
        offerer_address = offerers_factories.OfferLocationFactory(
            address=address,
            venue=venue_provider.venue,
            label="My beautiful address no one knows about",
        )
        payload["location"] = {
            "type": "address",
            "venueId": venue_provider.venueId,
            "addressId": address.id,
            "addressLabel": "My beautiful address no one knows about",
        }

        response = self.make_request(plain_api_key, json_body=payload)
        assert response.status_code == 200
        assert response.json["location"]["addressId"] == address.id
        assert response.json["location"]["addressLabel"] == "My beautiful address no one knows about"
        created_offer = db.session.query(offers_models.Offer).one()
        assert created_offer.offererAddress == offerer_address

    def test_event_with_custom_address_should_create_offerer_address(self):
        plain_api_key, venue_provider = self.setup_active_venue_provider(provider_has_ticketing_urls=False)
        payload = self._get_base_payload(venue_provider.venueId)
        address = geography_factories.AddressFactory()

        assert (
            not db.session.query(offerers_models.OffererAddress)
            .filter(
                offerers_models.OffererAddress.addressId == address.id,
                offerers_models.OffererAddress.label == "My beautiful address no one knows about",
            )
            .one_or_none()
        )

        payload["location"] = {
            "type": "address",
            "venueId": venue_provider.venueId,
            "addressId": address.id,
            "addressLabel": "My beautiful address no one knows about",
        }
        response = self.make_request(plain_api_key, json_body=payload)
        assert response.status_code == 200
        created_offer = db.session.query(offers_models.Offer).one()
        offerer_address = (
            db.session.query(offerers_models.OffererAddress)
            .filter(
                offerers_models.OffererAddress.addressId == address.id,
                offerers_models.OffererAddress.label == "My beautiful address no one knows about",
            )
            .one()
        )
        assert created_offer.offererAddress == offerer_address

    def test_event_with_custom_address_should_raiser_404_because_address_does_not_exist(self):
        plain_api_key, venue_provider = self.setup_active_venue_provider(provider_has_ticketing_urls=False)
        payload = self._get_base_payload(venue_provider.venueId)
        address = geography_factories.AddressFactory()
        not_existing_address_id = address.id + 1

        payload["location"] = {
            "type": "address",
            "venueId": venue_provider.venueId,
            "addressId": not_existing_address_id,
        }
        response = self.make_request(plain_api_key, json_body=payload)
        assert response.status_code == 404
        assert response.json == {
            "location.AddressLocation.addressId": [f"There is no address with id {not_existing_address_id}"]
        }
        create_offer_requests_total = REGISTRY.get_sample_value(
            "create_offer_requests_total",
            labels={
                "origin": "provider_event",
                "provider_id": str(venue_provider.provider.id),
                "provider_label": str(venue_provider.provider.name),
                "subcategory_id": str(payload["categoryRelatedFields"]["category"]),
                "status": "failure",
                "error_type": "ResourceNotFoundError",
            },
        )

        assert create_offer_requests_total == 1

    def test_event_with_address_extra_field_are_not_allowed(self):
        plain_api_key, venue_provider = self.setup_active_venue_provider(provider_has_ticketing_urls=False)
        payload = self._get_base_payload(venue_provider.venueId)
        address = geography_factories.AddressFactory()
        payload["location"] = {
            "type": "address",
            "venueId": venue_provider.venueId,
            "addressId": address.id,
            "adressLabel": "adressLabel should be addressLabel",
        }

        response = self.make_request(plain_api_key, json_body=payload)
        assert response.status_code == 400
        assert response.json["location.AddressLocation.adressLabel"] == ["extra fields not permitted"]

    @pytest.mark.parametrize(
        "url,error",
        [
            ("missing.something", "invalid or missing URL scheme"),
            ("https:///not/domain", "URL host invalid"),
            ("https://10.11.12.13", "IP address are forbidden."),
            ("https://example.com/../../etc/password", "Relative path are forbidden."),
            ("https://login:password@example.com", "Authenticated urls are forbidden."),
            ("https://[::1]", "IP address are forbidden."),
            ("https://missing", "URL host invalid, top level domain required"),
        ],
    )
    def test_event_with_address_bad_external_ticket_office_url(self, url, error):
        plain_api_key, venue_provider = self.setup_active_venue_provider(provider_has_ticketing_urls=False)
        payload = self._get_base_payload(venue_provider.venueId)
        payload["externalTicketOfficeUrl"] = url

        response = self.make_request(plain_api_key, json_body=payload)
        assert response.status_code == 400
        assert response.json["externalTicketOfficeUrl"] == [error]

    def test_event_without_ticket(self):
        plain_api_key, venue_provider = self.setup_active_venue_provider(provider_has_ticketing_urls=False)

        payload = {
            "categoryRelatedFields": {"category": "FESTIVAL_ART_VISUEL"},
            "accessibility": ACCESSIBILITY_FIELDS,
            "location": {"type": "physical", "venueId": venue_provider.venueId},
            "name": "Le champ des possibles",
            "hasTicket": False,
            "bookingContact": "booking@conta.ct",
        }

        response = self.make_request(plain_api_key, json_body=payload)

        assert response.status_code == 200
        created_offer = db.session.query(offers_models.Offer).one()
        assert created_offer.withdrawalType == offers_models.WithdrawalTypeEnum.NO_TICKET

    def test_event_with_has_ticket_to_true_and_ticketing_service_at_provider_level(self):
        plain_api_key, venue_provider = self.setup_active_venue_provider()

        payload = {
            "categoryRelatedFields": {"category": "FESTIVAL_ART_VISUEL"},
            "accessibility": ACCESSIBILITY_FIELDS,
            "location": {"type": "physical", "venueId": venue_provider.venueId},
            "name": "Le champ des possibles",
            "hasTicket": True,
            "bookingContact": "booking@conta.ct",
        }

        response = self.make_request(plain_api_key, json_body=payload)
        assert response.status_code == 200
        created_offer = db.session.query(offers_models.Offer).one()
        assert created_offer.withdrawalType == offers_models.WithdrawalTypeEnum.IN_APP

    def test_event_with_has_ticket_to_true_and_ticketing_service_at_venue_level(self):
        plain_api_key, venue_provider = self.setup_active_venue_provider()

        payload = {
            "categoryRelatedFields": {"category": "FESTIVAL_ART_VISUEL"},
            "accessibility": ACCESSIBILITY_FIELDS,
            "location": {"type": "physical", "venueId": venue_provider.venueId},
            "name": "Le champ des possibles",
            "hasTicket": True,
            "bookingContact": "booking@conta.ct",
        }

        response = self.make_request(plain_api_key, json_body=payload)

        assert response.status_code == 200
        created_offer = db.session.query(offers_models.Offer).one()
        assert created_offer.withdrawalType == offers_models.WithdrawalTypeEnum.IN_APP

    @pytest.mark.settings(YOUTUBE_API_BACKEND="pcapi.connectors.youtube.YoutubeNotFoundBackend")
    def test_video_metadata_not_found(self):
        plain_api_key, venue_provider = self.setup_active_venue_provider()
        payload = {
            "categoryRelatedFields": {"category": "FESTIVAL_ART_VISUEL"},
            "accessibility": ACCESSIBILITY_FIELDS,
            "location": {"type": "physical", "venueId": venue_provider.venueId},
            "name": "Faire et refaire",
            "hasTicket": True,
            "bookingContact": "booking@conta.ct",
            "videoUrl": "https://www.youtube.com/watch?v=Mm-KMkg_hgU",
        }

        response = self.make_request(plain_api_key, json_body=payload)
        assert response.status_code == 400, response.json

        assert response.json == {
            "videoUrl": [
                "This video cannot be found on youtube. It is most likely a private video. Please check your URL."
            ]
        }
        create_offer_requests_total = REGISTRY.get_sample_value(
            "create_offer_requests_total",
            labels={
                "origin": "provider_event",
                "provider_id": str(venue_provider.provider.id),
                "provider_label": str(venue_provider.provider.name),
                "subcategory_id": str(payload["categoryRelatedFields"]["category"]),
                "status": "failure",
                "error_type": "OfferException",
            },
        )

        assert create_offer_requests_total == 1

    @pytest.mark.parametrize(
        "partial_request_json, expected_response_json",
        [
            # errors on name
            (
                {"name": "Le Visible et l'invisible - Suivi de notes de travail - 9782070286256"},
                {"name": ["Le titre d'une offre ne peut contenir l'EAN"]},
            ),
            (
                {"name": "Jean Tartine est de retour", "description": "A" * 10_001},
                {"description": ["ensure this value has at most 10000 characters"]},
            ),
            ({"name": None}, {"name": ["none is not an allowed value"]}),
            # errors on datetimes
            (
                {"bookingAllowedDatetime": "2021-01-01T00:00:00"},
                {"bookingAllowedDatetime": ["The datetime must be timezone-aware."]},
            ),
            (
                {"bookingAllowedDatetime": "2021-01-01T00:00:00+00:00"},
                {"bookingAllowedDatetime": ["The datetime must be in the future."]},
            ),
            (
                {"publicationDatetime": "2021-01-01T00:00:00"},
                {"publicationDatetime": ["The datetime must be timezone-aware."]},
            ),
            (
                {"publicationDatetime": "2021-01-01T00:00:00+00:00"},
                {"publicationDatetime": ["The datetime must be in the future."]},
            ),
            (
                {"publicationDatetime": "NOW"},
                {"publicationDatetime": ["invalid datetime format", "unexpected value; permitted: 'now'"]},
            ),
            # `publicationDate` & `publicationDatetime` are both set
            (
                {
                    "publicationDatetime": "2021-01-01T00:00:00+00:00",
                    "publicationDate": "2021-01-01T00:00:00+00:00",
                },
                {
                    "__root__": [
                        "You cannot set both `publicationDate` and `publicationDatetime`. `publicationDate` is deprecated, please only use `publicationDatetime`."
                    ]
                },
            ),
            # errors on idAtProvider
            (
                {"idAtProvider": "a" * 71},
                {"idAtProvider": ["ensure this value has at most 70 characters"]},
            ),
            (
                {"idAtProvider": "c'est déjà pris :'("},
                {"idAtProvider": ["`c'est déjà pris :'(` is already taken by another venue offer"]},
            ),
            # errors on image
            (
                {
                    "image": {
                        "file": base64.b64encode(
                            (pathlib.Path(tests.__path__[0]) / "files" / "mouette_square.jpg").read_bytes()
                        ).decode()
                    }
                },
                {"imageFile": "Bad image ratio: expected 0.66, found 1.0"},
            ),
            (
                {"image": {"file": image_data.WRONG_IMAGE_SIZE}},
                {"imageFile": "The image is too small. It must be above 400x600 pixels."},
            ),
            # error on location
            (
                {"location": {"type": "address", "venueId": 1, "addressId": "coucou"}},
                {"location.AddressLocation.addressId": ["value is not a valid integer"]},
            ),
            (
                {"location": {"type": "address", "venueId": 1, "addressId": 1, "addressLabel": ""}},
                {"location.AddressLocation.addressLabel": ["ensure this value has at least 1 characters"]},
            ),
            (
                {"location": {"type": "address", "venueId": 1, "addressId": 1, "addressLabel": "a" * 201}},
                {"location.AddressLocation.addressLabel": ["ensure this value has at most 200 characters"]},
            ),
            # error on price categories
            (
                {"priceCategories": [{"price": i * 100, "label": f"Tarif {i}"} for i in range(51)]},
                {"priceCategories": ["ensure this value has at most 50 items"]},
            ),
            (
                {
                    "priceCategories": [
                        {"price": 2500, "label": "triangle or"},
                        {"price": 12, "label": "triangle argent"},
                        {"price": 100, "label": "triangle bronze"},
                        {"price": 2500, "label": "triangle or"},
                    ]
                },
                {"priceCategories": ["Price categories must be unique"]},
            ),
            (
                {
                    "priceCategories": [
                        {"price": 30000, "label": "triangle or", "idAtProvider": "comment_ça_ça_ne_marche_pas?"},
                        {"price": 15000, "label": "rond d'argent", "idAtProvider": "comment_ça_ça_ne_marche_pas?"},
                    ]
                },
                {
                    "priceCategories": [
                        "Price category `idAtProvider` must be unique. Duplicated value : comment_ça_ça_ne_marche_pas?"
                    ]
                },
            ),
            (
                {
                    "categoryRelatedFields": {"category": "FESTIVAL_ART_VISUEL"},
                    "accessibility": ACCESSIBILITY_FIELDS,
                    "name": "Le champ des possibles",
                    "hasTicket": True,
                },
                {"offer": ["Une offre qui a un ticket retirable doit avoir l'email du contact de réservation"]},
            ),
            # errors on videoUrl
            (
                {"videoUrl": "https://www.youtube.com/shorts/watch?v=WXFgNutNTN8"},
                {
                    "videoUrl": [
                        "Your video must be from the Youtube plateform, it should be public and should not be a short nor a user's profile"
                    ]
                },
            ),
            # additional properties not allowed
            ({"tkilol": ""}, {"tkilol": ["extra fields not permitted"]}),
            # category related fields
            (
                {"categoryRelatedFields": {"category": "CONCERT", "musicType": None}},
                {"categoryRelatedFields": ["If musicType is set, it cannot be NULL"]},
            ),
        ],
    )
    def test_incorrect_payload_should_return_400(self, partial_request_json, expected_response_json):
        plain_api_key, venue_provider = self.setup_active_venue_provider()
        existing_offer = offers_factories.OfferFactory(venue=venue_provider.venue, idAtProvider="c'est déjà pris :'(")

        payload = self._get_base_payload(venue_provider.venueId)

        payload.update(**partial_request_json)

        response = self.make_request(plain_api_key, json_body=payload)

        assert response.status_code == 400
        assert response.json == expected_response_json

        assert db.session.query(offers_models.Offer).filter(offers_models.Offer.id != existing_offer.id).first() is None
        assert db.session.query(offers_models.Stock).first() is None

    def test_error_when_event_with_has_ticket_to_true_and_no_ticketing_service_set(self):
        plain_api_key, venue_provider = self.setup_active_venue_provider(provider_has_ticketing_urls=False)

        payload = {
            "categoryRelatedFields": {"category": "FESTIVAL_ART_VISUEL"},
            "accessibility": ACCESSIBILITY_FIELDS,
            "location": {"type": "physical", "venueId": venue_provider.venueId},
            "name": "Le champ des possibles",
            "hasTicket": True,
            "bookingContact": "booking@conta.ct",
        }

        response = self.make_request(plain_api_key, json_body=payload)
        assert response.status_code == 400
        assert response.json == {
            "global": "You cannot create an event with `has_ticket=true` because you dont have a ticketing service enabled (neither at provider level nor at venue level)."
        }
        create_offer_requests_total = REGISTRY.get_sample_value(
            "create_offer_requests_total",
            labels={
                "origin": "provider_event",
                "provider_id": str(venue_provider.provider.id),
                "provider_label": str(venue_provider.provider.name),
                "subcategory_id": str(payload["categoryRelatedFields"]["category"]),
                "status": "failure",
                "error_type": "NoTiketingFound",
            },
        )

        assert create_offer_requests_total == 1

    def test_should_not_raise_if_id_at_provider_is_none(self):
        plain_api_key, venue_provider = self.setup_active_venue_provider()

        payload = self._get_base_payload(venue_provider.venueId)
        payload["priceCategories"] = [
            {"price": 30000, "label": "triangle or", "idAtProvider": None},
            {"price": 15000, "label": "rond d'argent", "idAtProvider": None},
        ]

        response = self.make_request(plain_api_key, json_body=payload)
        assert response.status_code == 200

    def test_should_raise_error_if_venue_is_soft_deleted(self):
        plain_api_key, venue_provider = self.setup_active_venue_provider()
        venue_id = venue_provider.venue.id
        venue = venue_provider.venue
        venue.isSoftDeleted = True
        db.session.add(venue)
        db.session.commit()

        response = self.make_request(plain_api_key, json_body=self._get_base_payload(venue_id=venue_id))

        assert response.status_code == 400
        assert response.json == {"location.venueId": ["Resource cannot be found"]}
        create_offer_requests_total = REGISTRY.get_sample_value(
            "create_offer_requests_total",
            labels={
                "origin": "provider_event",
                "provider_id": str(venue_provider.provider.id),
                "provider_label": str(venue_provider.provider.name),
                "subcategory_id": str(self._get_base_payload(venue_id=venue_id)["categoryRelatedFields"]["category"]),
                "status": "failure",
                "error_type": "VenueNotFound",
            },
        )

        assert create_offer_requests_total == 1

    def test_should_raise_error_if_duration_is_superior_to_twenty_four_hours(self):
        plain_api_key, venue_provider = self.setup_active_venue_provider()

        payload = self._get_base_payload(venue_provider.venueId)
        payload["eventDuration"] = 24 * 60

        response = self.make_request(plain_api_key, json_body=payload)
        assert response.status_code == 400
        assert response.json == {
            "eventDuration": [
                "The duration must be under 1440 minutes (24 hours). For events lasting 24 hours or more (e.g., a 3-day festival pass), please leave this field empty."
            ]
        }
        create_offer_requests_total = REGISTRY.get_sample_value(
            "create_offer_requests_total",
            labels={
                "origin": "provider_event",
                "provider_id": str(venue_provider.provider.id),
                "provider_label": str(venue_provider.provider.name),
                "subcategory_id": str(payload["categoryRelatedFields"]["category"]),
                "status": "failure",
                "error_type": "OfferException",
            },
        )

        assert create_offer_requests_total == 1

    def test_event_identifies_venue_location(self):
        plain_api_key, venue_provider = self.setup_active_venue_provider()

        venue = venue_provider.venue

        json_body = self._get_base_payload(venue_id=venue_provider.venue.id)
        json_body["location"] = {
            "type": "address",
            "venue_id": venue_provider.venueId,
            "address_id": venue.offererAddress.addressId,
            "address_label": venue.publicName,
        }

        db.session.flush()

        with testing.assert_num_queries(self.num_queries_location_type_address_creation + 3):  # +3 for the checks
            response = self.make_request(plain_api_key, json_body=json_body)

            assert response.status_code == 200
            assert db.session.query(offers_models.Offer).count() == 1
            assert db.session.query(offerers_models.OffererAddress).count() == 2
            created_offer = (
                db.session.query(offers_models.Offer)
                .options(
                    sa_orm.joinedload(offers_models.Offer.offererAddress),
                    sa_orm.joinedload(offers_models.Offer.venue).joinedload(offerers_models.Venue.offererAddress),
                )
                .order_by(sa.desc(offers_models.Offer.id))
                .first()
            )

            assert created_offer.offererAddress.type is offerers_models.LocationType.OFFER_LOCATION
            assert created_offer.offererAddressId != created_offer.venue.offererAddress.id
            assert created_offer.offererAddress.addressId == created_offer.venue.offererAddress.addressId
            assert created_offer.offererAddress.label is None

        with testing.assert_num_queries(self.num_queries_location_type_address_existing + 3):  # +3 for the checks
            response = self.make_request(plain_api_key, json_body=json_body)

            assert response.status_code == 200
            assert db.session.query(offers_models.Offer).count() == 2
            assert db.session.query(offerers_models.OffererAddress).count() == 2
            created_offer = (
                db.session.query(offers_models.Offer)
                .options(
                    sa_orm.joinedload(offers_models.Offer.offererAddress),
                    sa_orm.joinedload(offers_models.Offer.venue).joinedload(offerers_models.Venue.offererAddress),
                )
                .order_by(sa.desc(offers_models.Offer.id))
                .first()
            )

            assert created_offer.offererAddress.type is offerers_models.LocationType.OFFER_LOCATION
            assert created_offer.offererAddressId != created_offer.venue.offererAddress.id
            assert created_offer.offererAddress.addressId == created_offer.venue.offererAddress.addressId
            assert created_offer.offererAddress.label is None
