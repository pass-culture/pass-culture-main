import datetime
import decimal

import pytest

from pcapi.core.educational import factories as educational_factories
from pcapi.core.offerers import factories as offerers_factories
from pcapi.core.offers import factories
from pcapi.core.offers import models
from pcapi.core.offers import schemas
from pcapi.core.offers import tasks
from pcapi.core.providers import factories as providers_factories
from pcapi.models import db
from pcapi.models import offer_mixin
from pcapi.utils import date as utils_date


NOW = datetime.datetime.now(datetime.UTC)
ONE_DAY_AGO = NOW - datetime.timedelta(days=1)
ONE_DAY_FROM_NOW = NOW + datetime.timedelta(days=1)


@pytest.mark.usefixtures("db_session")
def test_update_all_venue_offers_email_task():
    venue = offerers_factories.VenueFactory(bookingEmail="old.venue@email.com")
    offer1 = factories.OfferFactory(bookingEmail="old.offer@email.com", venue=venue)
    offer1_id = offer1.id
    offer2 = factories.OfferFactory(bookingEmail="old.offer@email.com", venue=venue)
    offer2_id = offer2.id
    new_email = "new.venue@email.com"

    tasks.update_all_venue_offers_email_task.delay(
        tasks.UpdateAllVenueOffersEmailPayload(venue_id=venue.id, email=new_email).model_dump()
    )
    offer1 = db.session.query(models.Offer).filter_by(id=offer1_id).one()
    offer2 = db.session.query(models.Offer).filter_by(id=offer2_id).one()

    assert offer1.bookingEmail == new_email
    assert offer2.bookingEmail == new_email


@pytest.mark.usefixtures("db_session")
def test_update_all_venue_offers_accessibility_task() -> None:
    venue = offerers_factories.VenueFactory(bookingEmail="old.venue@email.com")
    offer1 = factories.OfferFactory(venue=venue)
    offer2 = factories.OfferFactory(venue=venue)

    collective_offer = educational_factories.CollectiveOfferFactory(venue=venue, audioDisabilityCompliant=False)
    collective_offer_template = educational_factories.CollectiveOfferTemplateFactory(
        venue=venue, audioDisabilityCompliant=False
    )
    new_accessibility = {
        "audioDisabilityCompliant": True,
        "mentalDisabilityCompliant": False,
        "motorDisabilityCompliant": True,
        "visualDisabilityCompliant": False,
    }

    tasks.update_all_venue_offers_accessibility_task(
        tasks.UpdateAllVenueOffersAccessibilityPayload(venue_id=venue.id, accessibility=new_accessibility).model_dump()
    )

    assert offer1.audioDisabilityCompliant == new_accessibility["audioDisabilityCompliant"]
    assert offer1.mentalDisabilityCompliant == new_accessibility["mentalDisabilityCompliant"]
    assert offer1.motorDisabilityCompliant == new_accessibility["motorDisabilityCompliant"]
    assert offer1.visualDisabilityCompliant == new_accessibility["visualDisabilityCompliant"]

    assert offer2.audioDisabilityCompliant == new_accessibility["audioDisabilityCompliant"]
    assert offer2.mentalDisabilityCompliant == new_accessibility["mentalDisabilityCompliant"]
    assert offer2.motorDisabilityCompliant == new_accessibility["motorDisabilityCompliant"]
    assert offer2.visualDisabilityCompliant == new_accessibility["visualDisabilityCompliant"]

    assert collective_offer.audioDisabilityCompliant == new_accessibility["audioDisabilityCompliant"]
    assert collective_offer.mentalDisabilityCompliant == new_accessibility["mentalDisabilityCompliant"]
    assert collective_offer.motorDisabilityCompliant == new_accessibility["motorDisabilityCompliant"]
    assert collective_offer.visualDisabilityCompliant == new_accessibility["visualDisabilityCompliant"]

    assert collective_offer_template.audioDisabilityCompliant == new_accessibility["audioDisabilityCompliant"]
    assert collective_offer_template.mentalDisabilityCompliant == new_accessibility["mentalDisabilityCompliant"]
    assert collective_offer_template.motorDisabilityCompliant == new_accessibility["motorDisabilityCompliant"]
    assert collective_offer_template.visualDisabilityCompliant == new_accessibility["visualDisabilityCompliant"]


@pytest.mark.usefixtures("db_session")
class UpdateOfferAndRelatedStockTest:
    def _get_serialized_stock_dict(
        self, stock: models.Stock, partial_dict: dict | None = None
    ) -> schemas.SerializedProductsStock:
        partial_dict = partial_dict or {}

        base_dict = {
            "quantity": stock.remainingQuantity,
            "price": int(stock.price * 100),
            "booking_limit_datetime": stock.bookingLimitDatetime,
            "publication_datetime": stock.offer.publicationDatetime,
            "booking_allowed_datetime": stock.offer.bookingAllowedDatetime,
            "external_ticket_office_url": stock.offer.externalTicketOfficeUrl,
        }
        base_dict.update(**partial_dict)

        return base_dict

    def test_should_update_offer_provider(self):
        provider_1 = providers_factories.PublicApiProviderFactory()
        provider_2 = providers_factories.PublicApiProviderFactory()
        stock = factories.ThingStockFactory(offer__lastProvider=provider_1)
        has_been_updated, updated_offer = tasks._update_offer_and_related_stock(
            stock.offer,
            self._get_serialized_stock_dict(stock),
            provider=provider_2,
            offerer_address=stock.offer.offererAddress,
        )
        assert has_been_updated
        assert updated_offer.lastProvider == provider_2

    def test_should_update_offer_address(self):
        provider_1 = providers_factories.PublicApiProviderFactory()
        offerer_address = offerers_factories.OfferLocationFactory()

        stock = factories.ThingStockFactory(offer__lastProvider=provider_1)
        has_been_updated, updated_offer = tasks._update_offer_and_related_stock(
            stock.offer,
            self._get_serialized_stock_dict(stock),
            provider=provider_1,
            offerer_address=offerer_address,
        )
        assert has_been_updated
        assert updated_offer.offererAddress == offerer_address

    @pytest.mark.parametrize(
        "initial_publication_datetime,input_publication_datetime,final_publication_datetime",
        [
            (None, NOW, NOW),
            (ONE_DAY_AGO, NOW, ONE_DAY_AGO),
            (ONE_DAY_AGO, None, None),
            (ONE_DAY_FROM_NOW, NOW, NOW),
            (NOW, ONE_DAY_FROM_NOW, ONE_DAY_FROM_NOW),
        ],
    )
    def test_should_update_offer_publication_datetime(
        self,
        initial_publication_datetime,
        input_publication_datetime,
        final_publication_datetime,
    ):
        provider_1 = providers_factories.PublicApiProviderFactory()
        stock = factories.ThingStockFactory(
            offer__lastProvider=provider_1,
            offer__publicationDatetime=initial_publication_datetime,
        )
        _, updated_offer = tasks._update_offer_and_related_stock(
            stock.offer,
            self._get_serialized_stock_dict(stock, {"publication_datetime": input_publication_datetime}),
            provider=provider_1,
            offerer_address=stock.offer.offererAddress,
        )
        assert updated_offer.publicationDatetime == final_publication_datetime

    @pytest.mark.parametrize(
        "initial_booking_allowed_datetime,input_booking_allowed_datetime,final_booking_allowed_datetime",
        [
            (None, NOW, NOW),
            (ONE_DAY_AGO, NOW, NOW),
            (ONE_DAY_AGO, None, None),
            (ONE_DAY_FROM_NOW, NOW, NOW),
            (NOW, ONE_DAY_FROM_NOW, ONE_DAY_FROM_NOW),
        ],
    )
    def test_should_update_offer_booking_allowed_datetime(
        self,
        initial_booking_allowed_datetime,
        input_booking_allowed_datetime,
        final_booking_allowed_datetime,
    ):
        provider_1 = providers_factories.PublicApiProviderFactory()
        stock = factories.ThingStockFactory(
            offer__lastProvider=provider_1,
            offer__bookingAllowedDatetime=initial_booking_allowed_datetime,
        )
        _, updated_offer = tasks._update_offer_and_related_stock(
            stock.offer,
            self._get_serialized_stock_dict(stock, {"booking_allowed_datetime": input_booking_allowed_datetime}),
            provider=provider_1,
            offerer_address=stock.offer.offererAddress,
        )
        assert updated_offer.bookingAllowedDatetime == final_booking_allowed_datetime

    def test_should_create_stock(self):
        provider_1 = providers_factories.PublicApiProviderFactory()
        offer = factories.OfferFactory(lastProvider=provider_1)
        has_been_updated, update_offer = tasks._update_offer_and_related_stock(
            offer,
            {
                "quantity": 10,
                "price": 550,
                "booking_limit_datetime": None,
                "publication_datetime": offer.publicationDatetime,
                "booking_allowed_datetime": offer.bookingAllowedDatetime,
                "external_ticket_office_url": offer.externalTicketOfficeUrl,
            },
            provider=provider_1,
            offerer_address=offer.offererAddress,
        )
        assert has_been_updated
        stock = db.session.query(models.Stock).first()
        assert stock.offer == update_offer
        assert stock.price == decimal.Decimal("5.50")
        assert stock.bookingLimitDatetime is None
        assert stock.quantity == 10

    @pytest.mark.parametrize(
        "initial_url,input_url,final_url",
        [
            (None, None, None),
            (None, "https://bloup.com", "https://bloup.com"),
            ("https://bloup.com", None, None),
            ("https://bloup.com", "https://blip.com", "https://blip.com"),
        ],
    )
    def test_should_update_offer_external_ticket_office_url(self, initial_url, input_url, final_url):
        provider_1 = providers_factories.PublicApiProviderFactory()
        stock = factories.ThingStockFactory(
            offer__lastProvider=provider_1,
            offer__externalTicketOfficeUrl=initial_url,
        )
        _, updated_offer = tasks._update_offer_and_related_stock(
            stock.offer,
            self._get_serialized_stock_dict(stock, {"external_ticket_office_url": input_url}),
            provider=provider_1,
            offerer_address=stock.offer.offererAddress,
        )
        assert updated_offer.externalTicketOfficeUrl == final_url

    def test_should_update_stock_price(self):
        provider_1 = providers_factories.PublicApiProviderFactory()
        stock = factories.ThingStockFactory(offer__lastProvider=provider_1)
        has_been_updated, _ = tasks._update_offer_and_related_stock(
            stock.offer,
            self._get_serialized_stock_dict(stock, {"price": 550}),
            provider=provider_1,
            offerer_address=stock.offer.offererAddress,
        )
        assert has_been_updated
        assert stock.price == decimal.Decimal("5.50")

    @pytest.mark.parametrize(
        "quantity, expected_quantity",
        [(None, None), (0, 5), (10, 15)],
    )
    def test_should_update_stock_quantity(self, quantity, expected_quantity):
        provider_1 = providers_factories.PublicApiProviderFactory()
        stock = factories.ThingStockFactory(quantity=20, dnBookedQuantity=5, offer__lastProvider=provider_1)
        has_been_updated, _ = tasks._update_offer_and_related_stock(
            stock.offer,
            self._get_serialized_stock_dict(stock, {"quantity": quantity}),
            provider=provider_1,
            offerer_address=stock.offer.offererAddress,
        )
        assert has_been_updated
        assert stock.quantity == expected_quantity

    def test_should_update_stock_quantity_from_unlimited_to_0(self):
        provider_1 = providers_factories.PublicApiProviderFactory()
        stock = factories.ThingStockFactory(quantity=None, dnBookedQuantity=5, offer__lastProvider=provider_1)
        has_been_updated, _ = tasks._update_offer_and_related_stock(
            stock.offer,
            self._get_serialized_stock_dict(stock, {"quantity": 0}),
            provider=provider_1,
            offerer_address=stock.offer.offererAddress,
        )
        assert has_been_updated
        assert stock.quantity == 5

    def test_should_update_stock_booking_limit_datetime(self):
        provider_1 = providers_factories.PublicApiProviderFactory()
        new_booking_limit_datetime = utils_date.get_naive_utc_now() + datetime.timedelta(days=1)
        stock = factories.ThingStockFactory(offer__lastProvider=provider_1)
        has_been_updated, _ = tasks._update_offer_and_related_stock(
            stock.offer,
            self._get_serialized_stock_dict(stock, {"booking_limit_datetime": new_booking_limit_datetime}),
            provider=provider_1,
            offerer_address=stock.offer.offererAddress,
        )
        assert has_been_updated
        assert stock.bookingLimitDatetime == new_booking_limit_datetime

    def test_should_not_update(self):
        provider_1 = providers_factories.PublicApiProviderFactory()
        stock = factories.ThingStockFactory(offer__lastProvider=provider_1)
        has_been_updated, _ = tasks._update_offer_and_related_stock(
            stock.offer,
            self._get_serialized_stock_dict(stock),
            provider=provider_1,
            offerer_address=stock.offer.offererAddress,
        )
        assert not has_been_updated


@pytest.mark.usefixtures("db_session")
def test_deactivate_offers_task():
    venue = offerers_factories.VenueFactory()
    offer = factories.ThingOfferFactory(venue=venue)
    factories.ThingStockFactory(offer=offer)
    excluded_offer = factories.ThingOfferFactory(venue=venue)
    factories.ThingStockFactory(offer=excluded_offer)

    tasks.deactivate_offers_task.delay(
        schemas.DeactivateOffersSelection(
            venue_id=venue.id,
            is_event=False,
            all_offers=True,
            excluded_offer_ids=[excluded_offer.id],
            status=offer_mixin.OfferStatus.ACTIVE,
        ).model_dump()
    )

    db.session.refresh(offer)
    db.session.refresh(excluded_offer)
    assert offer.publicationDatetime is None
    assert excluded_offer.publicationDatetime is not None


@pytest.mark.usefixtures("db_session")
def test_publish_offers_task():
    venue = offerers_factories.VenueFactory()
    offer = factories.ThingOfferFactory(venue=venue, publicationDatetime=None)

    tasks.publish_offers_task.delay(
        schemas.OffersSelection(venue_id=venue.id, is_event=False, all_offers=True).model_dump()
    )

    db.session.refresh(offer)
    assert offer.publicationDatetime is not None


@pytest.mark.usefixtures("db_session")
def test_delete_draft_offers_task():
    venue = offerers_factories.VenueFactory()
    draft_offer = factories.ThingOfferFactory(venue=venue, validation=models.OfferValidationStatus.DRAFT)
    draft_offer_id = draft_offer.id

    tasks.delete_draft_offers_task.delay(
        schemas.OffersSelection(venue_id=venue.id, is_event=False, all_offers=True).model_dump()
    )

    assert db.session.query(models.Offer).filter_by(id=draft_offer_id).count() == 0
