import datetime

import pytest
import sqlalchemy as sa
import time_machine
from sqlalchemy import exc as sa_exc

import pcapi.core.bookings.constants as bookings_constants
import pcapi.core.bookings.factories as bookings_factories
import pcapi.core.offerers.schemas as offerers_schemas
import pcapi.core.providers.factories as providers_factories
from pcapi.core.artist import factories as artist_factories
from pcapi.core.artist import models as artist_models
from pcapi.core.categories import subcategories
from pcapi.core.offerers import factories as offerers_factories
from pcapi.core.offers import constants as offers_constants
from pcapi.core.offers import factories
from pcapi.core.offers import models
from pcapi.models import db
from pcapi.models import offer_mixin
from pcapi.models.validation_status_mixin import ValidationStatus
from pcapi.utils import date as date_utils
from pcapi.utils import human_ids


pytestmark = pytest.mark.usefixtures("db_session")


class ProductModelTest:
    def test_thumb_url(self):
        product = factories.ProductFactory(thumbCount=1)
        human_id = human_ids.humanize(product.id)
        assert product.thumbUrl == f"http://localhost/storage/thumbs/products/{human_id}"

    def test_no_thumb_url(self):
        product = models.Product(thumbCount=0)
        assert product.thumbUrl is None

    @pytest.mark.parametrize(
        "gcu_compatible, can_be_synchronized, product_count",
        [
            (models.GcuCompatibilityType.COMPATIBLE, True, 1),
            (models.GcuCompatibilityType.PROVIDER_INCOMPATIBLE, False, 0),
            (models.GcuCompatibilityType.FRAUD_INCOMPATIBLE, False, 0),
        ],
    )
    def test_gcu_compatible(self, gcu_compatible, can_be_synchronized, product_count):
        product = factories.ProductFactory(gcuCompatibilityType=gcu_compatible)

        assert product.can_be_synchronized == can_be_synchronized
        assert db.session.query(models.Product).filter(models.Product.can_be_synchronized).count() == product_count
        db.session.query(models.Product).delete()


class OfferIsDigitalTest:
    def test_is_digital(self):
        offer = models.Offer(url="")
        assert not offer.hasUrl
        offer.url = "http://example.com/offer"
        assert offer.hasUrl


class OfferHasBookingLimitDatetimesPassedTest:
    def test_with_stock_with_no_booking_limit_datetime(self):
        stock = factories.StockFactory(bookingLimitDatetime=None)
        offer = stock.offer
        past = date_utils.get_naive_utc_now() - datetime.timedelta(days=1)
        stock = factories.StockFactory(offer=offer, isSoftDeleted=True, bookingLimitDatetime=past)
        assert not offer.hasBookingLimitDatetimesPassed

    def test_with_stocks_with_booking_limit_datetime(self):
        past = date_utils.get_naive_utc_now() - datetime.timedelta(days=1)
        stock = factories.StockFactory(bookingLimitDatetime=past)
        assert stock.offer.hasBookingLimitDatetimesPassed

    def test_expression_with_stock_with_no_booking_limit_datetime(self):
        stock = factories.StockFactory(bookingLimitDatetime=None)
        offer = stock.offer

        assert db.session.query(models.Offer).filter(models.Offer.hasBookingLimitDatetimesPassed.is_(True)).all() == []
        assert db.session.query(models.Offer).filter(models.Offer.hasBookingLimitDatetimesPassed.is_(False)).all() == [
            offer
        ]

    def test_expression_with_stock_with_booking_limit_datetime_passed(self):
        past = date_utils.get_naive_utc_now() - datetime.timedelta(days=1)
        stock = factories.StockFactory(bookingLimitDatetime=past)
        offer = stock.offer

        assert db.session.query(models.Offer).filter(models.Offer.hasBookingLimitDatetimesPassed.is_(True)).all() == [
            offer
        ]
        assert db.session.query(models.Offer).filter(models.Offer.hasBookingLimitDatetimesPassed.is_(False)).all() == []

    def test_expression_with_stock_with_booking_limit_datetime_in_the_future(self):
        future = date_utils.get_naive_utc_now() + datetime.timedelta(days=2)
        stock = factories.StockFactory(bookingLimitDatetime=future)
        offer = stock.offer

        assert db.session.query(models.Offer).filter(models.Offer.hasBookingLimitDatetimesPassed.is_(True)).all() == []
        assert db.session.query(models.Offer).filter(models.Offer.hasBookingLimitDatetimesPassed.is_(False)).all() == [
            offer
        ]

    def test_expression_with_no_stock(self):
        offer = factories.OfferFactory()

        assert db.session.query(models.Offer).filter(models.Offer.hasBookingLimitDatetimesPassed.is_(True)).all() == []
        assert db.session.query(models.Offer).filter(models.Offer.hasBookingLimitDatetimesPassed.is_(False)).all() == [
            offer
        ]

    def test_expression_with_soft_deleted_stock(self):
        past = date_utils.get_naive_utc_now() - datetime.timedelta(days=2)
        stock = factories.StockFactory(bookingLimitDatetime=past, isSoftDeleted=True)
        offer = stock.offer

        assert db.session.query(models.Offer).filter(models.Offer.hasBookingLimitDatetimesPassed.is_(True)).all() == []
        assert db.session.query(models.Offer).filter(models.Offer.hasBookingLimitDatetimesPassed.is_(False)).all() == [
            offer
        ]


@pytest.mark.parametrize("expression", [models.Offer.isSoldOut, models.Offer.hasBookingLimitDatetimesPassed])
def test_stock_status_expressions_use_is_not_true_on_is_soft_deleted(expression):
    # "isSoftDeleted" IS false makes PostgreSQL 18 vastly overestimate the cost of ix_stock_bookability
    sql = str(expression.compile(dialect=db.engine.dialect))

    assert 'stock."isSoftDeleted" IS NOT true' in sql
    assert 'stock."isSoftDeleted" IS false' not in sql


class OfferActiveMediationTest:
    def test_active_mediation(self):
        mediation1 = factories.MediationFactory()
        offer = mediation1.offer
        mediation2 = factories.MediationFactory(offer=offer)
        assert offer.activeMediation == mediation2

    def test_ignore_inactive_mediations(self):
        mediation = factories.MediationFactory(isActive=False)
        assert mediation.offer.activeMediation is None


class OfferIsEditableTest:
    def test_editable_if_not_from_provider(self):
        offer = factories.OfferFactory()
        assert offer.isEditable

    def test_editable_if_from_allocine(self):
        provider = providers_factories.AllocineProviderFactory(localClass="AllocineStocks")
        offer = factories.OfferFactory(lastProvider=provider)
        assert offer.isEditable

    def test_not_editabe_if_from_another_provider(self):
        provider = providers_factories.PublicApiProviderFactory()
        offer = factories.OfferFactory(lastProvider=provider)
        assert not offer.isEditable


class OfferThumbUrlTest:
    def test_use_mediation(self):
        mediation = factories.MediationFactory(thumbCount=1)
        offer = mediation.offer
        assert offer.thumbUrl.startswith("http")
        assert offer.thumbUrl == mediation.thumbUrl

    def test_use_product(self):
        product = factories.ProductFactory(thumbCount=1)
        offer = factories.OfferFactory(product=product)
        assert offer.thumbUrl.startswith("http")
        assert offer.thumbUrl == product.thumbUrl

    def test_defaults_to_none(self):
        offer = models.Offer()
        assert offer.thumbUrl is None


class OfferValidationTest:
    def test_factory_object_defaults_to_approved(self):
        offer = factories.OfferFactory()
        assert offer.validation == models.OfferValidationStatus.APPROVED


class OfferStatusTest:
    def test_rejected(self):
        rejected_offer = factories.OfferFactory(validation=models.OfferValidationStatus.REJECTED, isActive=False)

        assert rejected_offer.status == offer_mixin.OfferStatus.REJECTED

    def test_expression_rejected(self):
        rejected_offer = factories.OfferFactory(validation=models.OfferValidationStatus.REJECTED, isActive=False)
        approved_offer = factories.OfferFactory()

        assert db.session.query(models.Offer).filter(
            models.Offer.status == offer_mixin.OfferStatus.REJECTED.name
        ).all() == [rejected_offer]
        assert db.session.query(models.Offer).filter(
            models.Offer.status != offer_mixin.OfferStatus.REJECTED.name
        ).all() == [approved_offer]

    def test_pending(self):
        pending_offer = factories.OfferFactory(validation=models.OfferValidationStatus.PENDING)

        assert pending_offer.status == offer_mixin.OfferStatus.PENDING

    def test_expression_pending(self):
        pending_offer = factories.OfferFactory(validation=models.OfferValidationStatus.PENDING, isActive=False)
        approved_offer = factories.OfferFactory()

        assert db.session.query(models.Offer).filter(
            models.Offer.status == offer_mixin.OfferStatus.PENDING.name
        ).all() == [pending_offer]
        assert db.session.query(models.Offer).filter(
            models.Offer.status != offer_mixin.OfferStatus.PENDING.name
        ).all() == [approved_offer]

    def test_active(self):
        yesterday = datetime.datetime.now() - datetime.timedelta(days=1)
        approved_offer = factories.OfferFactory(publicationDatetime=yesterday, isActive=True)
        approved_offer_with_bookingAllowedDatetime = factories.OfferFactory(
            publicationDatetime=yesterday,
            bookingAllowedDatetime=yesterday,
            isActive=True,
        )
        factories.StockFactory(offer=approved_offer)
        factories.StockFactory(offer=approved_offer_with_bookingAllowedDatetime)

        assert approved_offer.status == offer_mixin.OfferStatus.ACTIVE
        assert approved_offer_with_bookingAllowedDatetime.status == offer_mixin.OfferStatus.ACTIVE

    def test_expression_active(self):
        yesterday = datetime.datetime.now() - datetime.timedelta(days=1)
        approved_offer = factories.OfferFactory(publicationDatetime=yesterday, isActive=True)
        approved_offer_with_bookingAllowedDatetime = factories.OfferFactory(
            publicationDatetime=yesterday,
            bookingAllowedDatetime=yesterday,
            isActive=True,
        )
        factories.StockFactory(offer=approved_offer)
        factories.StockFactory(offer=approved_offer_with_bookingAllowedDatetime)
        active_offers = (
            db.session.query(models.Offer).filter(models.Offer.status == offer_mixin.OfferStatus.ACTIVE.name).all()
        )
        assert len(active_offers) == 2
        assert approved_offer in active_offers
        assert approved_offer_with_bookingAllowedDatetime in active_offers

        assert (
            db.session.query(models.Offer).filter(models.Offer.status != offer_mixin.OfferStatus.ACTIVE.name).all()
            == []
        )

    def test_inactive(self):
        inactive_offer = factories.OfferFactory(
            validation=models.OfferValidationStatus.APPROVED,
            stocks=[factories.StockFactory()],
            publicationDatetime=None,
        )

        assert inactive_offer.status == offer_mixin.OfferStatus.INACTIVE

    def test_expression_inactive(self):
        yesterday = datetime.datetime.now() - datetime.timedelta(days=1)
        inactive_offer = factories.OfferFactory(
            validation=models.OfferValidationStatus.APPROVED,
            publicationDatetime=None,
        )
        approved_offer = factories.OfferFactory(publicationDatetime=yesterday)

        assert db.session.query(models.Offer).filter(
            models.Offer.status == offer_mixin.OfferStatus.INACTIVE.name
        ).all() == [inactive_offer]
        assert db.session.query(models.Offer).filter(
            models.Offer.status != offer_mixin.OfferStatus.INACTIVE.name
        ).all() == [approved_offer]

    def test_scheduled(self):
        tomorrow = datetime.datetime.now() + datetime.timedelta(days=1)
        scheduled_offer = factories.OfferFactory(
            validation=models.OfferValidationStatus.APPROVED,
            publicationDatetime=tomorrow,
        )

        assert scheduled_offer.status == offer_mixin.OfferStatus.SCHEDULED

    def test_expression_scheduled(self):
        yesterday = datetime.datetime.now() - datetime.timedelta(days=1)
        tomorrow = datetime.datetime.now() + datetime.timedelta(days=1)
        published_offer = factories.OfferFactory(publicationDatetime=yesterday)
        scheduled_offer = factories.OfferFactory(publicationDatetime=tomorrow)

        assert db.session.query(models.Offer).filter(
            models.Offer.status == offer_mixin.OfferStatus.SCHEDULED.name
        ).all() == [scheduled_offer]
        assert db.session.query(models.Offer).filter(
            models.Offer.status != offer_mixin.OfferStatus.SCHEDULED.name
        ).all() == [published_offer]

    def test_published(self):
        yesterday = datetime.datetime.now() - datetime.timedelta(days=1)
        tomorrow = datetime.datetime.now() + datetime.timedelta(days=1)
        published_offer = factories.OfferFactory(
            validation=models.OfferValidationStatus.APPROVED,
            publicationDatetime=yesterday,
            bookingAllowedDatetime=tomorrow,
        )

        assert published_offer.status == offer_mixin.OfferStatus.PUBLISHED

    def test_expression_published(self):
        yesterday = datetime.datetime.now() - datetime.timedelta(days=1)
        tomorrow = datetime.datetime.now() + datetime.timedelta(days=1)
        published_offer = factories.OfferFactory(
            publicationDatetime=yesterday,
            bookingAllowedDatetime=tomorrow,
        )
        active_offer = factories.OfferFactory(publicationDatetime=tomorrow)

        assert db.session.query(models.Offer).filter(
            models.Offer.status == offer_mixin.OfferStatus.PUBLISHED.name
        ).all() == [published_offer]
        assert db.session.query(models.Offer).filter(
            models.Offer.status != offer_mixin.OfferStatus.PUBLISHED.name
        ).all() == [active_offer]

    def test_expired(self):
        yesterday = datetime.datetime.now() - datetime.timedelta(days=1)
        past = date_utils.get_naive_utc_now() - datetime.timedelta(days=2)
        expired_stock = factories.StockFactory(bookingLimitDatetime=past)
        expired_offer = factories.OfferFactory(
            validation=models.OfferValidationStatus.APPROVED,
            isActive=True,
            publicationDatetime=yesterday,
            stocks=[expired_stock],
        )

        assert expired_offer.status == offer_mixin.OfferStatus.EXPIRED

    def test_expression_expired(self):
        yesterday = datetime.datetime.now() - datetime.timedelta(days=1)
        expired_stock = factories.StockFactory(
            bookingLimitDatetime=date_utils.get_naive_utc_now() - datetime.timedelta(minutes=1),
            offer__publicationDatetime=yesterday,
        )
        expired_offer = expired_stock.offer
        approved_offer = factories.OfferFactory(publicationDatetime=yesterday)

        assert db.session.query(models.Offer).filter(
            models.Offer.status == offer_mixin.OfferStatus.EXPIRED.name
        ).all() == [expired_offer]
        assert db.session.query(models.Offer).filter(
            models.Offer.status != offer_mixin.OfferStatus.EXPIRED.name
        ).all() == [approved_offer]

    def test_sold_out(self):
        yesterday = datetime.datetime.now() - datetime.timedelta(days=1)
        sold_out_offer = factories.OfferFactory(
            validation=models.OfferValidationStatus.APPROVED,
            publicationDatetime=yesterday,
        )

        assert sold_out_offer.status == offer_mixin.OfferStatus.SOLD_OUT

    def test_expression_sold_out(self):
        yesterday = datetime.datetime.now() - datetime.timedelta(days=1)
        sold_out_stock = factories.StockFactory(
            quantity=0,
            offer__publicationDatetime=yesterday,
        )
        sold_out_offer = sold_out_stock.offer
        not_sold_out_stock = factories.StockFactory(
            quantity=10,
            offer__publicationDatetime=yesterday,
        )
        not_sold_out_offer = not_sold_out_stock.offer

        assert db.session.query(models.Offer).filter(
            models.Offer.status == offer_mixin.OfferStatus.SOLD_OUT.name
        ).all() == [sold_out_offer]
        assert db.session.query(models.Offer).filter(
            models.Offer.status != offer_mixin.OfferStatus.SOLD_OUT.name
        ).all() == [not_sold_out_offer]

    def test_expression_sold_out_offer_without_stock(self):
        yesterday = datetime.datetime.now() - datetime.timedelta(days=1)
        offer = factories.OfferFactory(publicationDatetime=yesterday)

        assert db.session.query(models.Offer).filter(
            models.Offer.status == offer_mixin.OfferStatus.SOLD_OUT.name
        ).all() == [offer]
        assert (
            db.session.query(models.Offer).filter(models.Offer.status != offer_mixin.OfferStatus.SOLD_OUT.name).count()
            == 0
        )

    def test_expression_sold_out_offer_with_passed_stock(self):
        yesterday = datetime.datetime.now() - datetime.timedelta(days=1)
        past = date_utils.get_naive_utc_now() - datetime.timedelta(days=2)
        future = date_utils.get_naive_utc_now() + datetime.timedelta(days=2)
        offer = factories.OfferFactory(publicationDatetime=yesterday)
        factories.StockFactory(offer=offer, quantity=10, beginningDatetime=past, bookingLimitDatetime=past)
        factories.StockFactory(offer=offer, quantity=0, beginningDatetime=future, bookingLimitDatetime=future)

        assert db.session.query(models.Offer).filter(
            models.Offer.status == offer_mixin.OfferStatus.SOLD_OUT.name
        ).all() == [offer]
        assert (
            db.session.query(models.Offer).filter(models.Offer.status != offer_mixin.OfferStatus.SOLD_OUT.name).count()
            == 0
        )


class OfferShowSubTypeTest:
    def test_show_sub_type_property(self):
        offer_without_showsubtype = factories.OfferFactory()
        offer_with_showsubtype = factories.OfferFactory(extraData={"showSubType": "1101"})

        assert offer_without_showsubtype.showSubType is None
        assert offer_with_showsubtype.showSubType == "1101"


class StockBookingsQuantityTest:
    def test_bookings_quantity_without_bookings(self):
        offer = factories.OfferFactory()
        stock = factories.StockFactory(offer=offer, quantity=None)

        assert db.session.query(models.Stock).filter(models.Stock.dnBookedQuantity == 0).one() == stock

    def test_bookings_quantity_with_booking(self):
        offer = factories.OfferFactory(subcategoryId=subcategories.ACHAT_INSTRUMENT.id)
        stock = factories.StockFactory(offer=offer, quantity=5)
        bookings_factories.BookingFactory(stock=stock)

        assert db.session.query(models.Stock).filter(models.Stock.dnBookedQuantity == 0).count() == 0
        assert db.session.query(models.Stock).filter(models.Stock.dnBookedQuantity == 1).one() == stock

    def test_bookings_quantity_with_a_cancelled_booking(self):
        offer = factories.OfferFactory(subcategoryId=subcategories.ACHAT_INSTRUMENT.id)
        stock = factories.StockFactory(offer=offer, quantity=5)
        bookings_factories.BookingFactory(stock=stock)
        bookings_factories.CancelledBookingFactory(stock=stock)

        assert db.session.query(models.Stock).filter(models.Stock.dnBookedQuantity == 1).one() == stock


class OfferIsSoldOutTest:
    def test_offer_with_stock_quantity_is_not_sold_out(self):
        offer = factories.OfferFactory()
        factories.StockFactory(offer=offer, quantity=5)

        assert offer.isSoldOut is False
        assert db.session.query(models.Offer).filter(models.Offer.isSoldOut.is_(True)).count() == 0
        assert db.session.query(models.Offer).filter(models.Offer.isSoldOut.is_(False)).all() == [offer]

    def test_offer_with_unlimited_stock_is_not_sold_out(self):
        offer = factories.OfferFactory()
        factories.StockFactory(offer=offer, quantity=None)

        assert not offer.isSoldOut
        assert db.session.query(models.Offer).filter(models.Offer.isSoldOut.is_(True)).count() == 0
        assert db.session.query(models.Offer).filter(models.Offer.isSoldOut.is_(False)).one() == offer

    def test_offer_with_fully_booked_stock(self):
        offer = factories.OfferFactory()
        stock = factories.StockFactory(offer=offer, quantity=1)
        bookings_factories.BookingFactory(stock=stock)

        assert offer.isSoldOut
        assert db.session.query(models.Offer).filter(models.Offer.isSoldOut.is_(True)).one() == offer
        assert db.session.query(models.Offer).filter(models.Offer.isSoldOut.is_(False)).count() == 0

    def test_offer_without_stocks(self):
        offer = factories.OfferFactory()

        assert offer.isSoldOut
        assert db.session.query(models.Offer).filter(models.Offer.isSoldOut.is_(True)).one() == offer
        assert db.session.query(models.Offer).filter(models.Offer.isSoldOut.is_(False)).count() == 0

    def test_offer_with_passed_stock_date(self):
        past = date_utils.get_naive_utc_now() - datetime.timedelta(days=2)
        stock = factories.StockFactory(quantity=10, beginningDatetime=past)
        offer = stock.offer

        assert offer.isSoldOut
        assert db.session.query(models.Offer).filter(models.Offer.isSoldOut.is_(True)).one() == offer
        assert db.session.query(models.Offer).filter(models.Offer.isSoldOut.is_(False)).count() == 0

    def test_offer_with_soft_deleted_stock(self):
        stock = factories.StockFactory(quantity=10, isSoftDeleted=True)
        offer = stock.offer

        assert offer.isSoldOut
        assert db.session.query(models.Offer).filter(models.Offer.isSoldOut.is_(True)).one() == offer
        assert db.session.query(models.Offer).filter(models.Offer.isSoldOut.is_(False)).count() == 0


class StockRemainingQuantityTest:
    def test_stock_with_unlimited_remaining_quantity(self):
        offer = factories.OfferFactory()
        stock = factories.StockFactory(offer=offer, quantity=None)

        assert stock.remainingQuantity == "unlimited"
        assert db.session.query(models.Stock).filter(models.Stock.remainingQuantity.is_(None)).one() == stock

    def test_stock_with_unlimited_remaining_quantity_after_booking(self):
        offer = factories.OfferFactory()
        stock = factories.StockFactory(offer=offer, quantity=None)

        bookings_factories.BookingFactory(stock=stock)

        assert stock.remainingQuantity == "unlimited"
        assert db.session.query(models.Stock).filter(models.Stock.remainingQuantity.is_(None)).one() == stock

    def test_stock_with_positive_remaining_quantity(self):
        offer = factories.OfferFactory()
        stock = factories.StockFactory(offer=offer, quantity=5)

        assert stock.remainingQuantity == 5
        assert db.session.query(models.Stock).filter(models.Stock.remainingQuantity == 5).one() == stock

    def test_stock_with_positive_remaining_quantity_after_some_bookings(self):
        offer = factories.OfferFactory()
        stock = factories.StockFactory(offer=offer, quantity=5)

        bookings_factories.BookingFactory(stock=stock, quantity=2)

        assert stock.remainingQuantity == 3
        assert db.session.query(models.Stock).filter(models.Stock.remainingQuantity == 3).one() == stock

    def test_stock_with_zero_remaining_quantity_after_booking(self):
        offer = factories.OfferFactory()
        stock = factories.StockFactory(offer=offer, quantity=1)

        bookings_factories.BookingFactory(stock=stock)

        assert stock.remainingQuantity == 0
        assert db.session.query(models.Stock).filter(models.Stock.remainingQuantity == 0).one() == stock

    def test_stock_with_positive_remaining_quantity_after_cancelled_booking(self):
        offer = factories.OfferFactory()
        stock = factories.StockFactory(offer=offer, quantity=5)

        bookings_factories.CancelledBookingFactory(stock=stock)

        assert stock.remainingQuantity == 5
        assert db.session.query(models.Stock).filter(models.Stock.remainingQuantity == 5).one() == stock


class StockDateModifiedTest:
    def test_update_dateModified_if_quantity_changes(self):
        stock = factories.StockFactory(dateModified=datetime.datetime(2018, 2, 12), quantity=1)
        stock.quantity = 10
        db.session.add(stock)
        db.session.commit()
        stock = db.session.query(models.Stock).one()
        assert stock.dateModified.timestamp() == pytest.approx(date_utils.get_naive_utc_now().timestamp())

    def test_do_not_update_dateModified_if_price_changes(self):
        initial_dt = datetime.datetime(2018, 2, 12)
        stock = factories.StockFactory(dateModified=initial_dt, price=1)
        stock.price = 10
        db.session.add(stock)
        db.session.commit()
        stock = db.session.query(models.Stock).one()
        assert stock.dateModified == initial_dt


def test_queryNotSoftDeleted():
    alive = factories.StockFactory()
    deleted = factories.StockFactory(isSoftDeleted=True)
    stocks = models.Stock.queryNotSoftDeleted().all()
    assert len(stocks) == 1
    assert alive in stocks
    assert deleted not in stocks


class StockQuantityTest:
    def test_stock_can_have_an_quantity_stock_equal_to_zero(self):
        stock = factories.StockFactory(quantity=0)
        assert stock.quantity == 0

    def test_quantity_update_with_cancellations_exceed_quantity(self):
        stock = factories.ThingStockFactory(quantity=2)
        bookings_factories.CancelledBookingFactory(stock=stock)
        bookings_factories.CancelledBookingFactory(stock=stock)
        bookings_factories.BookingFactory(stock=stock)
        bookings_factories.BookingFactory(stock=stock)

        stock.quantity = 3
        db.session.add(stock)
        db.session.commit()

        assert db.session.get(models.Stock, stock.id).quantity == 3

    def test_quantity_update_with_more_than_sum_of_bookings(self):
        stock = factories.StockFactory(quantity=2)
        bookings_factories.BookingFactory(stock=stock)

        stock.quantity = 3
        db.session.add(stock)
        db.session.commit()

        assert db.session.get(models.Stock, stock.id).quantity == 3


class StockIsBookableTest:
    def test_not_bookable_if_booking_limit_datetime_has_passed(self):
        past = date_utils.get_naive_utc_now() - datetime.timedelta(days=2)
        stock = factories.StockFactory(bookingLimitDatetime=past)
        assert not stock.isBookable

    @pytest.mark.parametrize(
        "validation_status",
        [ValidationStatus.NEW, ValidationStatus.PENDING, ValidationStatus.REJECTED, ValidationStatus.CLOSED],
    )
    def test_not_bookable_if_offerer_is_not_validated(self, validation_status):
        stock = factories.StockFactory(offer__venue__managingOfferer__validationStatus=validation_status)
        assert not stock.isBookable

    def test_not_bookable_if_offerer_is_not_active(self):
        stock = factories.StockFactory(offer__venue__managingOfferer__isActive=False)
        assert not stock.isBookable

    def test_not_bookable_if_offer_is_not_active(self):
        stock = factories.StockFactory(offer__isActive=False)
        assert not stock.isBookable

    def test_not_bookable_if_stock_is_soft_deleted(self):
        stock = factories.StockFactory(isSoftDeleted=True)
        assert not stock.isBookable

    def test_not_bookable_if_offer_is_event_with_passed_begining_datetime(self):
        past = date_utils.get_naive_utc_now() - datetime.timedelta(days=2)
        stock = factories.EventStockFactory(beginningDatetime=past)
        assert not stock.isBookable

    def test_not_bookable_if_no_remaining_stock(self):
        stock = factories.StockFactory(quantity=1)
        bookings_factories.BookingFactory(stock=stock)
        assert not stock.isBookable

    def test_bookable_if_stock_is_unlimited(self):
        stock = factories.ThingStockFactory(quantity=None)
        bookings_factories.BookingFactory(stock=stock)
        assert stock.isBookable

    def test_bookable(self):
        stock = factories.StockFactory()
        assert stock.isBookable

    def test_is_forbidden_to_underage(self):
        stock = factories.StockFactory(offer__subcategoryId=subcategories.ABO_JEU_VIDEO.id, price=10)

        assert stock.is_forbidden_to_underage

    def test_is_forbidden_to_underage_when_free(self):
        not_free_stock = factories.StockFactory(offer__subcategoryId=subcategories.VISITE_VIRTUELLE.id, price=10)
        free_stock = factories.StockFactory(offer__subcategoryId=subcategories.VISITE_VIRTUELLE.id, price=0)

        assert not_free_stock.is_forbidden_to_underage
        assert not free_stock.is_forbidden_to_underage


class StockIsEventExpiredTest:
    def test_is_not_expired_when_stock_is_not_an_event(self):
        stock = factories.ThingStockFactory()
        assert not stock.isEventExpired

    def test_is_not_expired_when_stock_is_an_event_in_the_future(self):
        future = date_utils.get_naive_utc_now() + datetime.timedelta(hours=72)
        stock = factories.EventStockFactory(beginningDatetime=future)
        assert not stock.isEventExpired

    def test_is_expired_when_stock_is_an_event_in_the_past(self):
        past = date_utils.get_naive_utc_now() - datetime.timedelta(hours=24)
        stock = factories.EventStockFactory(beginningDatetime=past)
        assert stock.isEventExpired


class StockIsEventDeletableTest:
    def test_is_deletable_when_stock_is_not_an_event(self):
        stock = factories.ThingStockFactory()
        assert stock.isEventDeletable

    def test_is_deletable_when_stock_is_an_event_in_the_future(self):
        future = date_utils.get_naive_utc_now() + datetime.timedelta(hours=72)
        stock = factories.EventStockFactory(beginningDatetime=future)
        assert stock.isEventDeletable

    def test_is_deletable_when_stock_is_expired_since_less_than_event_automatic_refund_delay(self):
        dt = date_utils.get_naive_utc_now() - bookings_constants.AUTO_USE_AFTER_EVENT_TIME_DELAY + datetime.timedelta(1)
        stock = factories.EventStockFactory(beginningDatetime=dt)
        assert stock.isEventDeletable

    def test_is_not_deletable_when_stock_is_expired_since_more_than_event_automatic_refund_delay(self):
        dt = date_utils.get_naive_utc_now() - bookings_constants.AUTO_USE_AFTER_EVENT_TIME_DELAY
        stock = factories.EventStockFactory(beginningDatetime=dt)
        bookings_factories.BookingFactory(stock=stock)
        assert not stock.isEventDeletable

    def test_is_deletable_when_stock_is_expired_since_more_than_event_automatic_refund_delay_but_is_draft(self):
        dt = date_utils.get_naive_utc_now() - bookings_constants.AUTO_USE_AFTER_EVENT_TIME_DELAY
        stock = factories.EventStockFactory(beginningDatetime=dt, offer__validation=models.OfferValidationStatus.DRAFT)
        assert stock.isEventDeletable

    def test_is_deletable_when_stock_has_no_bookings(self):
        stock = factories.EventStockFactory()
        assert stock.isEventDeletable


class OfferMinPriceTest:
    def should_be_smallest_stock_price(self):
        offer = factories.OfferFactory()
        factories.StockFactory(offer=offer, price=5)
        factories.StockFactory(offer=offer, price=10)

        assert offer.min_price == 5

    def should_be_none_when_no_stocks(self):
        offer = factories.OfferFactory()

        assert offer.min_price is None

    def should_be_smallest_stock_price_including_soft_deleted_stocks(self):
        offer = factories.OfferFactory()
        factories.StockFactory(offer=offer, isSoftDeleted=True, price=10)

        assert offer.min_price == 10


class OfferfullAddressTest:
    @pytest.mark.parametrize(
        "label,street,expected_full_address",
        [
            ("label", "street of the full address", "label - street of the full address 75000 Paris"),
            (None, "street of the full address", "street of the full address 75000 Paris"),
        ],
    )
    def test_full_address(self, label, street, expected_full_address):
        location = offerers_factories.OfferLocationFactory(
            label=label,
            address__street=street,
            address__postalCode="75000",
            address__city="Paris",
        )
        offer = factories.OfferFactory(location=location)
        assert offer.fullAddress == expected_full_address


class HeadlineOfferTest:
    today = date_utils.get_naive_utc_now()
    tomorrow = today + datetime.timedelta(days=1)
    day_after_tomorrow = today + datetime.timedelta(days=2)
    next_month = today + datetime.timedelta(days=30)

    def test_headline_offer_is_active(self):
        headline_offer = factories.HeadlineOfferFactory(timespan=(self.today, None))
        assert headline_offer.isActive
        assert (
            db.session.query(models.HeadlineOffer).filter(models.HeadlineOffer.isActive.is_(True)).one()
            == headline_offer
        )
        assert db.session.query(models.HeadlineOffer).filter(models.HeadlineOffer.isActive.is_(False)).first() is None

    def test_headline_offer_with_ending_time_in_the_future_is_active(self):
        headline_offer = factories.HeadlineOfferFactory(timespan=(self.today, self.day_after_tomorrow))
        assert headline_offer.isActive
        assert (
            db.session.query(models.HeadlineOffer).filter(models.HeadlineOffer.isActive.is_(True)).one()
            == headline_offer
        )
        assert db.session.query(models.HeadlineOffer).filter(models.HeadlineOffer.isActive.is_(False)).first() is None

    def test_headline_offer_with_ending_time_in_the_past_is_not_active(self):
        headline_offer = factories.HeadlineOfferFactory(timespan=(self.today, self.day_after_tomorrow))
        with time_machine.travel(self.next_month):
            assert not headline_offer.isActive
            # note: it is not possible to test the sql expression here
            # as time_machine affects only python time, not sql's

    def test_headline_offer_without_any_mediation_is_not_active(self):
        headline_offer = factories.HeadlineOfferFactory(
            timespan=(self.today, self.day_after_tomorrow), without_mediation=True
        )
        assert not headline_offer.isActive
        assert db.session.query(models.HeadlineOffer).filter(models.HeadlineOffer.isActive.is_(True)).first() is None
        assert (
            db.session.query(models.HeadlineOffer).filter(models.HeadlineOffer.isActive.is_(False)).one()
            == headline_offer
        )

    def test_headline_offer_with_product_mediation_is_active(self):
        product = factories.ProductFactory(
            name="Capitale du sud-est",
            description="La cité c'est le sang",
            subcategoryId=subcategories.LIVRE_PAPIER.id,
            gcuCompatibilityType=models.GcuCompatibilityType.COMPATIBLE,
        )
        factories.ProductMediationFactory(product=product, imageType=models.ImageType.RECTO)
        factories.ProductMediationFactory(product=product, imageType=models.ImageType.VERSO)

        offer = factories.OfferFactory(product=product)
        headline_offer = factories.HeadlineOfferFactory(offer=offer, without_mediation=True)

        assert headline_offer.isActive
        assert (
            db.session.query(models.HeadlineOffer).filter(models.HeadlineOffer.isActive.is_(True)).one()
            == headline_offer
        )
        assert db.session.query(models.HeadlineOffer).filter(models.HeadlineOffer.isActive.is_(False)).first() is None

    def test_headline_offer_with_product_thumb_is_not_active(self):
        product = factories.ProductFactory(thumbCount=1)
        offer = factories.OfferFactory(product=product)
        headline_offer = factories.HeadlineOfferFactory(offer=offer, without_mediation=True)

        assert not headline_offer.isActive
        assert db.session.query(models.HeadlineOffer).filter(models.HeadlineOffer.isActive.is_(True)).first() is None
        assert (
            db.session.query(models.HeadlineOffer).filter(models.HeadlineOffer.isActive.is_(False)).one()
            == headline_offer
        )

    def test_headline_offer_with_inactive_mediation_is_not_active(self):
        offer = factories.OfferFactory()
        factories.MediationFactory(offer=offer, isActive=False)
        headline_offer = factories.HeadlineOfferFactory(offer=offer, without_mediation=True)

        assert not headline_offer.isActive
        assert db.session.query(models.HeadlineOffer).filter(models.HeadlineOffer.isActive.is_(True)).first() is None
        assert (
            db.session.query(models.HeadlineOffer).filter(models.HeadlineOffer.isActive.is_(False)).one()
            == headline_offer
        )

    @pytest.mark.parametrize(
        "timespan,overlaping_timespan",
        [
            ((today, None), (tomorrow, None)),
            ((today, None), (tomorrow, next_month)),
            ((today, day_after_tomorrow), (tomorrow, None)),
            ((today, day_after_tomorrow), (tomorrow, next_month)),
        ],
    )
    def test_unicity_headline_offer(self, timespan, overlaping_timespan):
        offer = factories.OfferFactory(isActive=True)
        factories.HeadlineOfferFactory(offer=offer, timespan=timespan)
        with pytest.raises(sa_exc.IntegrityError):
            factories.HeadlineOfferFactory(offer=offer, timespan=overlaping_timespan)

    def test_unicity_headline_offer_by_venue(self):
        venue = offerers_factories.VenueFactory()
        offer = factories.OfferFactory(isActive=True, venue=venue)
        another_offer_on_the_same_venue = factories.OfferFactory(isActive=True, venue=venue)
        factories.HeadlineOfferFactory(offer=offer)
        with pytest.raises(sa_exc.IntegrityError):
            factories.HeadlineOfferFactory(offer=another_offer_on_the_same_venue)


class OfferHasActiveImageTest:
    def test_active_offer_mediation(self):
        offer = factories.MediationFactory().offer
        assert offer.hasActiveImage is True

        # hybrid property: also check SQL expression
        assert db.session.query(models.Offer).filter(models.Offer.hasActiveImage.is_(True)).all() == [offer]

    def test_inactive_offer_mediation(self):
        offer = factories.MediationFactory(isActive=False).offer
        assert offer.hasActiveImage is False

        # hybrid property: also check SQL expression
        assert db.session.query(models.Offer).filter(models.Offer.hasActiveImage.is_(False)).all() == [offer]

    def test_product_mediation(self):
        offer = factories.OfferFactory(product=factories.ProductFactory())
        factories.ProductMediationFactory(product=offer.product)
        assert offer.hasActiveImage is True

        # hybrid property: also check SQL expression
        assert db.session.query(models.Offer).filter(models.Offer.hasActiveImage.is_(True)).all() == [offer]

    def test_product_thumb(self):
        # product.thumbCount is a legacy column and no longer counts as a displayable image
        offer = factories.OfferFactory(product=factories.ProductFactory(thumbCount=1))
        assert offer.hasActiveImage is False

        # hybrid property: also check SQL expression
        assert db.session.query(models.Offer).filter(models.Offer.hasActiveImage.is_(False)).all() == [offer]

    def test_no_image(self):
        offer = factories.OfferFactory()
        assert offer.hasActiveImage is False

        # hybrid property: also check SQL expression
        assert db.session.query(models.Offer).filter(models.Offer.hasActiveImage.is_(False)).all() == [offer]


class OfferIsHeadlineTest:
    today = date_utils.get_naive_utc_now()
    day_before_yesterday = today - datetime.timedelta(days=2)
    day_after_tomorrow = today + datetime.timedelta(days=2)

    def test_is_headline(self):
        active_headline_offer = factories.HeadlineOfferFactory(timespan=(self.today, self.day_after_tomorrow))
        eternally_active_headline_offer = factories.HeadlineOfferFactory(timespan=(self.today, None))
        inactive_headline_offer = factories.HeadlineOfferFactory(timespan=(self.day_before_yesterday, self.today))
        reactivated_headline_offer = factories.HeadlineOfferFactory(timespan=(self.today, self.day_after_tomorrow))
        factories.HeadlineOfferFactory(
            timespan=(self.day_before_yesterday, self.today), offer=reactivated_headline_offer.offer
        )
        assert active_headline_offer.isActive
        assert not inactive_headline_offer.isActive

        assert active_headline_offer.offer.is_headline_offer
        assert not inactive_headline_offer.offer.is_headline_offer

        expected_active_headline_offers = [
            active_headline_offer.offer,
            eternally_active_headline_offer.offer,
            reactivated_headline_offer.offer,
        ]
        expected_active_headline_offers.sort(key=lambda o: o.id)

        assert (
            db.session.query(models.Offer)
            .filter(models.Offer.is_headline_offer.is_(True))
            .order_by(models.Offer.id)
            .all()
            == expected_active_headline_offers
        )
        assert db.session.query(models.Offer).filter(models.Offer.is_headline_offer.is_(False)).all() == [
            inactive_headline_offer.offer
        ]


class OfferIsSearchableTest:
    def test_offer_is_future(self):
        future_publication_date = date_utils.get_naive_utc_now() + datetime.timedelta(days=30)
        past_publication_date = date_utils.get_naive_utc_now() - datetime.timedelta(days=30)

        future_booking_allowed_dt = date_utils.get_naive_utc_now() + datetime.timedelta(days=50)
        past_booking_allowed_dt = date_utils.get_naive_utc_now() - datetime.timedelta(days=50)

        offer_1 = factories.OfferFactory(
            isActive=False,
            publicationDatetime=future_publication_date,
            bookingAllowedDatetime=future_booking_allowed_dt,
        )

        offer_2 = factories.OfferFactory(
            isActive=False,
            publicationDatetime=past_publication_date,
            bookingAllowedDatetime=future_booking_allowed_dt,
        )

        offer_3 = factories.OfferFactory(
            isActive=True,
            publicationDatetime=None,
            bookingAllowedDatetime=None,
        )

        offer_4 = factories.OfferFactory(
            isActive=True,
            publicationDatetime=past_publication_date,
            bookingAllowedDatetime=future_booking_allowed_dt,
        )

        offer_5 = factories.OfferFactory(
            isActive=True,
            publicationDatetime=past_publication_date,
            bookingAllowedDatetime=past_booking_allowed_dt,
        )

        factories.StockFactory(offer=offer_4)
        factories.StockFactory(offer=offer_5)

        # inactive, not published nor bookable yet
        # -> uneligible for search
        assert not offer_1.is_eligible_for_search

        # inactive and published but not bookable yet
        # -> uneligible for search
        assert not offer_2.is_eligible_for_search

        # draft offer (no publication date set)
        # -> uneligible for search
        assert not offer_3.is_eligible_for_search

        # active, published, bookable date not past yest and bookable (has stock)
        # -> eligible for search
        assert offer_4.is_eligible_for_search

        # active, published, bookable date passed and bookable (has stock)
        # eligible for search
        assert offer_5.is_eligible_for_search

        # hybrid property: also check SQL expression
        results = (
            db.session.query(models.Offer)
            .outerjoin(models.Stock)
            .filter(models.Offer.is_eligible_for_search)
            .order_by(models.Offer.id)
            .all()
        )
        assert len(results) == 2
        assert {res.id for res in results} == {offer_4.id, offer_5.id}

    def test_offer_is_bookable(self):
        offer_1 = factories.OfferFactory(isActive=True)
        offer_2 = factories.OfferFactory(isActive=False)
        factories.StockFactory(offer=offer_1)

        assert offer_1.is_eligible_for_search
        assert not offer_2.is_eligible_for_search

        # hybrid property: also check SQL expression
        results = (
            db.session.query(models.Offer).outerjoin(models.Stock).filter(models.Offer.is_eligible_for_search).all()
        )

        assert len(results) == 1
        assert results[0].id == offer_1.id

    @pytest.mark.parametrize(
        "validation_status,is_eligible_for_search",
        [
            (ValidationStatus.NEW, False),
            (ValidationStatus.PENDING, False),
            (ValidationStatus.VALIDATED, True),
            (ValidationStatus.REJECTED, False),
            (ValidationStatus.CLOSED, False),
        ],
    )
    def test_offerer_validation_status(self, validation_status, is_eligible_for_search):
        offer = factories.OfferFactory(isActive=True, venue__managingOfferer__validationStatus=validation_status)
        factories.StockFactory(offer=offer)

        assert offer.is_eligible_for_search is is_eligible_for_search

    def test_caledonian_venue_is_eligible_for_search(self):
        venue = offerers_factories.CaledonianVenueFactory(venueTypeCode=offerers_schemas.VenueTypeCode.BOOKSTORE)
        offer = factories.StockFactory(offer__venue=venue).offer

        assert offer.is_eligible_for_search is True


class ArtistOfferLinkTest:
    def test_offer_can_have_same_artist_with_different_types(self):
        offer = factories.OfferFactory()
        artist = artist_factories.ArtistFactory()

        artist_performer = artist_models.ArtistOfferLink(
            offer_id=offer.id,
            artist_id=artist.id,
            artist_type=artist_models.ArtistType.PERFORMER,
        )
        artist_author = artist_models.ArtistOfferLink(
            offer_id=offer.id,
            artist_id=artist.id,
            artist_type=artist_models.ArtistType.AUTHOR,
        )
        db.session.add_all([artist_performer, artist_author])
        db.session.flush()

    def test_offer_can_have_same_artist_when_custom_name(self):
        offer = factories.OfferFactory()
        artist = artist_factories.ArtistFactory()

        artist_performer = artist_models.ArtistOfferLink(
            offer_id=offer.id,
            artist_id=artist.id,
            artist_type=artist_models.ArtistType.PERFORMER,
        )
        custom_performer = artist_models.ArtistOfferLink(
            offer_id=offer.id,
            artist_id=None,
            custom_name=artist.name,
            artist_type=artist_models.ArtistType.PERFORMER,
        )
        db.session.add_all([artist_performer, custom_performer])
        db.session.flush()

    def test_offer_can_not_have_same_artist_id_twice(self):
        offer = factories.OfferFactory()
        artist = artist_factories.ArtistFactory()

        artist_performer = artist_models.ArtistOfferLink(
            offer_id=offer.id,
            artist_id=artist.id,
            artist_type=artist_models.ArtistType.PERFORMER,
        )
        artist_performer_again = artist_models.ArtistOfferLink(
            offer_id=offer.id,
            artist_id=artist.id,
            artist_type=artist_models.ArtistType.PERFORMER,
        )
        db.session.add_all([artist_performer_again, artist_performer])
        with pytest.raises(sa_exc.IntegrityError):
            db.session.flush()

    def test_offer_can_not_have_same_custom_name_twice(self):
        offer = factories.OfferFactory()

        artist_performer = artist_models.ArtistOfferLink(
            offer_id=offer.id,
            custom_name="custom_name",
            artist_type=artist_models.ArtistType.PERFORMER,
        )
        artist_performer_again = artist_models.ArtistOfferLink(
            offer_id=offer.id,
            custom_name="custom_name",
            artist_type=artist_models.ArtistType.PERFORMER,
        )
        db.session.add_all([artist_performer_again, artist_performer])
        with pytest.raises(sa_exc.IntegrityError):
            db.session.flush()

    def test_offer_can_not_have_empty_artist_name_and_id(self):
        offer = factories.OfferFactory()
        artist_link_empty = artist_models.ArtistOfferLink(
            offer_id=offer.id,
            artist_id=None,
            custom_name=None,
            artist_type=artist_models.ArtistType.PERFORMER,
        )
        db.session.add(artist_link_empty)
        with pytest.raises(sa_exc.IntegrityError):
            db.session.flush()


class AccessibilityFeaturesTest:
    def test_accessibility_features_matches_associated_enums(self):
        assert {item.name for item in offers_constants.AccessibilityFeatures} == {
            item.name
            for _enum in [
                offers_constants.VisualAccessbilityFeatures,
                offers_constants.AudioAccessbilityFeatures,
                offers_constants.MentalAccessbilityFeatures,
                offers_constants.MotorAccessbilityFeatures,
            ]
            for item in _enum
        }


class ScreeningTest:
    def test_video_format_round_trip(self):
        stock = factories.EventStockFactory()
        db.session.add(
            models.Screening(
                stock=stock,
                language=offers_constants.LanguageFeatures.VF,
                videoFormat=offers_constants.VideoFeatures.THREE_D,
                accessibility=[offers_constants.AccessibilityFeatures.AD_CINE_ACCESS],
                specialEventType=offers_constants.SpecialEventFeatures.PLEIN_AIR,
            )
        )
        db.session.flush()
        db.session.expire_all()

        screening = db.session.query(models.Screening).one()
        assert screening.language == offers_constants.LanguageFeatures.VF
        assert screening.videoFormat == offers_constants.VideoFeatures.THREE_D
        assert screening.accessibility == [offers_constants.AccessibilityFeatures.AD_CINE_ACCESS]
        assert screening.specialEventType == offers_constants.SpecialEventFeatures.PLEIN_AIR
        raw_video_format = db.session.execute(sa.text('SELECT "videoFormat" FROM screening')).scalar_one()
        assert raw_video_format == "3D"
