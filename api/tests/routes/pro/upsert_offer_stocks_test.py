import datetime
import decimal

import pytest

import pcapi.core.offerers.factories as offerers_factories
import pcapi.core.offers.factories as offers_factories
import pcapi.core.offers.models as offers_models
import pcapi.core.providers.factories as providers_factories
import pcapi.core.users.factories as users_factories
from pcapi.core.categories import subcategories
from pcapi.core.offerers import models as offerers_models
from pcapi.models import db
from pcapi.models.api_errors import OBJECT_NOT_FOUND_ERROR_MESSAGE
from pcapi.utils import date as date_utils
from pcapi.utils.date import format_into_utc_date


@pytest.mark.usefixtures("db_session")
class Returns200Test:
    def test_create_single_stock(self, client):
        offer = offers_factories.ThingOfferFactory()
        user = users_factories.UserFactory()
        offerers_factories.UserOffererFactory(user=user, offerer=offer.venue.managingOfferer)

        payload = {
            "stocks": [
                {
                    "id": None,
                    "offerId": offer.id,
                    "activationCodes": None,
                    "activationCodesExpirationDatetime": None,
                    "bookingLimitDatetime": None,
                    "price": 12.5,
                    "quantity": 5,
                }
            ]
        }
        response = client.with_session_auth(user.email).patch(f"/offers/{offer.id}/stocks/", json=payload)
        db.session.refresh(offer)

        assert response.status_code == 200
        assert len(offer.activeStocks) == 1
        created_stock = offer.activeStocks[0]
        assert created_stock.price == decimal.Decimal("12.5")
        assert created_stock.quantity == 5

    def test_update_and_delete_and_create(self, client):
        offer = offers_factories.ThingOfferFactory()
        user = users_factories.UserFactory()
        offerers_factories.UserOffererFactory(user=user, offerer=offer.venue.managingOfferer)
        stock_to_update = offers_factories.ThingStockFactory(offer=offer, price=decimal.Decimal(5), quantity=10)
        stock_to_delete = offers_factories.ThingStockFactory(offer=offer, price=decimal.Decimal(7), quantity=3)

        updated_stock_booking_limit_datetime = date_utils.get_naive_utc_now() + datetime.timedelta(days=2)
        payload = {
            "stocks": [
                {
                    "id": stock_to_update.id,
                    "offerId": offer.id,
                    "activationCodes": None,
                    "activationCodesExpirationDatetime": None,
                    "bookingLimitDatetime": format_into_utc_date(updated_stock_booking_limit_datetime),
                    "price": 9.99,
                    "quantity": 15,
                },
                {
                    "id": None,
                    "offerId": offer.id,
                    "activationCodes": None,
                    "activationCodesExpirationDatetime": None,
                    "bookingLimitDatetime": None,
                    "price": 3,
                    "quantity": None,
                },
            ]
        }
        response = client.with_session_auth(user.email).patch(f"/offers/{offer.id}/stocks/", json=payload)
        db.session.refresh(offer)

        assert response.status_code == 200
        updated_stock = db.session.get(offers_models.Stock, stock_to_update.id)
        deleted_stock = db.session.get(offers_models.Stock, stock_to_delete.id)

        assert not deleted_stock
        assert updated_stock.price == decimal.Decimal("9.99") and updated_stock.quantity == 15
        assert updated_stock.bookingLimitDatetime == updated_stock_booking_limit_datetime.replace(tzinfo=None)
        created_stocks = [s for s in offer.activeStocks if s.id not in (stock_to_update.id, stock_to_delete.id)]
        assert len(created_stocks) == 1
        assert created_stocks[0].quantity is None  # unlimited because quantity=None and no activation codes

    def test_updating_stock_quantity_only_with_booking_limit_datetime_keeping_date_value(self, client):
        """
        This test reproduces an issue where we had a 400 error when updating a stock's quantity for synchronized offers
        The root cause was the value of the bookingLimitDatetime
        It is set to a value during the day, but the frontend handles a date, not a datetime. It is converted to a datetime before sending the request, with the time set to 22:59:59.
        This test emulates that behavior

        The error was:
        400 Bad Request - Les offres importées ne sont pas modifiables

        Which is raised by validation.check_can_edit_synchronized_stock when a field other than `quantity` is updated
        """

        provider = providers_factories.PublicApiProviderFactory()
        offer = offers_factories.ThingOfferFactory(lastProvider=provider, idAtProvider="1")
        user = users_factories.UserFactory()
        offerers_factories.UserOffererFactory(user=user, offerer=offer.venue.managingOfferer)

        stock_to_update = offers_factories.ThingStockFactory(
            offer=offer,
            price=decimal.Decimal("14.5"),
            quantity=1,
            bookingLimitDatetime=datetime.datetime(2027, 2, 18, 6, 12, 12),  # set by the provider
        )

        payload = {
            "stocks": [
                {
                    "id": stock_to_update.id,
                    "activationCodes": None,
                    "activationCodesExpirationDatetime": None,
                    # the front uses a date picker, that has no idea of the time.Then the code takes the date and adds 22:59:59
                    "bookingLimitDatetime": "2027-02-18T22:59:59Z",
                    "offerId": offer.id,
                    "price": 14.5,
                    "quantity": 3,
                }
            ]
        }

        response = client.with_session_auth(user.email).patch(f"/offers/{offer.id}/stocks/", json=payload)

        assert response.status_code == 200
        updated_stock = db.session.get(offers_models.Stock, stock_to_update.id)
        assert updated_stock.price == 14.5
        assert updated_stock.quantity == 3

    @pytest.mark.parametrize(
        "timezone,expected_booking_limit_datetime",
        [
            ("Europe/Paris", datetime.datetime(2030, 1, 15, 22, 59, 59)),
            ("Pacific/Noumea", datetime.datetime(2030, 1, 15, 12, 59, 59)),
        ],
    )
    def test_create_stock_with_booking_limit_date(self, client, timezone, expected_booking_limit_datetime):
        offer = offers_factories.ThingOfferFactory()
        offer.offererAddress.address.timezone = timezone
        user = users_factories.UserFactory()
        offerers_factories.UserOffererFactory(user=user, offerer=offer.venue.managingOfferer)

        payload = {
            "stocks": [
                {
                    "offerId": offer.id,
                    "bookingLimitDatetime": "2030-01-15",
                    "price": 10,
                    "quantity": 5,
                }
            ]
        }
        response = client.with_session_auth(user.email).patch(f"/offers/{offer.id}/stocks/", json=payload)

        assert response.status_code == 200
        db.session.refresh(offer)
        assert offer.activeStocks[0].bookingLimitDatetime == expected_booking_limit_datetime

    def test_create_with_activation_codes_sets_quantity(self, client):
        offer = offers_factories.DigitalOfferFactory()
        user = users_factories.UserFactory()
        offerers_factories.UserOffererFactory(user=user, offerer=offer.venue.managingOfferer)

        activation_codes = ["CODE1", "CODE2", "CODE3"]
        booking_limit_datetime = datetime.datetime.now() + datetime.timedelta(days=2)
        activation_codes_expiration_datetime = booking_limit_datetime + datetime.timedelta(days=7)
        payload = {
            "stocks": [
                {
                    "id": None,
                    "offerId": offer.id,
                    "activationCodes": activation_codes,
                    "activationCodesExpirationDatetime": format_into_utc_date(activation_codes_expiration_datetime),
                    "bookingLimitDatetime": format_into_utc_date(booking_limit_datetime),
                    "price": 0,
                    "quantity": None,  # server should set to len(activation_codes)
                }
            ]
        }
        response = client.with_session_auth(user.email).patch(f"/offers/{offer.id}/stocks/", json=payload)

        assert response.status_code == 200
        db.session.refresh(offer)
        assert len(offer.activeStocks) == 1
        created_stock = offer.activeStocks[0]
        assert created_stock.quantity == len(activation_codes)
        assert {ac.code for ac in created_stock.activationCodes} == set(activation_codes)

    @pytest.mark.parametrize(
        "initial_validation_price, final_validation_price",
        [
            (decimal.Decimal(100), decimal.Decimal(100)),
            (None, decimal.Decimal(120)),
        ],
    )
    def test_creating_stock_with_limitation_rule(self, client, initial_validation_price, final_validation_price):
        offers_factories.OfferPriceLimitationRuleFactory(
            subcategoryId=subcategories.ACHAT_INSTRUMENT.id,
            rate=decimal.Decimal("0.5"),
        )
        offer = offers_factories.ThingOfferFactory(
            subcategoryId=subcategories.ACHAT_INSTRUMENT.id,
            validation=offers_models.OfferValidationStatus.APPROVED,
            lastValidationPrice=initial_validation_price,
        )
        offers_factories.ThingStockFactory(offer=offer, price=decimal.Decimal(120))
        offers_factories.ThingStockFactory(offer=offer, price=decimal.Decimal(140))
        user = users_factories.UserFactory()
        offerers_factories.UserOffererFactory(user=user, offerer=offer.venue.managingOfferer)

        payload = {
            "stocks": [
                {
                    "id": None,
                    "offerId": offer.id,
                    "activationCodes": None,
                    "activationCodesExpirationDatetime": None,
                    "bookingLimitDatetime": None,
                    "price": 149,
                    "quantity": 1,
                }
            ]
        }

        response = client.with_session_auth(user.email).patch(f"/offers/{offer.id}/stocks/", json=payload)

        assert response.status_code == 200
        db.session.refresh(offer)
        assert offer.lastValidationPrice == final_validation_price

    @pytest.mark.parametrize(
        "initial_validation_price, final_validation_price",
        [
            (decimal.Decimal(100), decimal.Decimal(100)),
            (None, decimal.Decimal(120)),
        ],
    )
    def test_updating_stock_with_limitation_rule(self, client, initial_validation_price, final_validation_price):
        offers_factories.OfferPriceLimitationRuleFactory(
            subcategoryId=subcategories.ACHAT_INSTRUMENT.id,
            rate=decimal.Decimal("0.5"),
        )
        offer = offers_factories.ThingOfferFactory(
            subcategoryId=subcategories.ACHAT_INSTRUMENT.id,
            validation=offers_models.OfferValidationStatus.APPROVED,
            lastValidationPrice=initial_validation_price,
        )
        existing_stock = offers_factories.ThingStockFactory(offer=offer, price=decimal.Decimal(120), quantity=1)
        user = users_factories.UserFactory()
        offerers_factories.UserOffererFactory(user=user, offerer=offer.venue.managingOfferer)

        payload = {
            "stocks": [
                {
                    "id": existing_stock.id,
                    "offerId": offer.id,
                    "activationCodes": None,
                    "activationCodesExpirationDatetime": None,
                    "bookingLimitDatetime": None,
                    "price": 60,
                    "quantity": 1,
                }
            ]
        }

        response = client.with_session_auth(user.email).patch(f"/offers/{offer.id}/stocks/", json=payload)

        assert response.status_code == 200
        db.session.refresh(offer)
        assert offer.lastValidationPrice == final_validation_price
        assert len(offer.activeStocks) == 1
        assert existing_stock.price == decimal.Decimal(60)
        assert offer.lastValidationPrice == final_validation_price


@pytest.mark.usefixtures("db_session")
class Returns400Test:
    def test_error_on_event_offer(self, client):
        offer = offers_factories.EventOfferFactory()
        user = users_factories.UserFactory()
        offerers_factories.UserOffererFactory(user=user, offerer=offer.venue.managingOfferer)

        payload = {"stocks": []}
        response = client.with_session_auth(user.email).patch(f"/offers/{offer.id}/stocks/", json=payload)

        assert response.status_code == 400
        assert response.json == {"global": "Offer is an event."}

    def test_error_trying_to_update_non_existing_stock(self, client):
        offer = offers_factories.ThingOfferFactory()
        user = users_factories.UserFactory()
        offerers_factories.UserOffererFactory(user=user, offerer=offer.venue.managingOfferer)

        payload = {
            "stocks": [
                {
                    "id": 999999,
                    "offerId": offer.id,
                    "activationCodes": None,
                    "activationCodesExpirationDatetime": None,
                    "bookingLimitDatetime": None,
                    "price": 1,
                    "quantity": 1,
                }
            ]
        }
        response = client.with_session_auth(user.email).patch(f"/offers/{offer.id}/stocks/", json=payload)

        assert response.status_code == 400
        assert response.json == {"global": "Trying to update a non-existing stock."}

    @pytest.mark.parametrize("last_validation_price", [None, decimal.Decimal(100)])
    def test_creating_stock_with_invalid_price(self, client, last_validation_price):
        offers_factories.OfferPriceLimitationRuleFactory(
            subcategoryId=subcategories.ACHAT_INSTRUMENT.id,
            rate=decimal.Decimal("0.5"),
        )
        offer = offers_factories.ThingOfferFactory(
            subcategoryId=subcategories.ACHAT_INSTRUMENT.id,
            validation=offers_models.OfferValidationStatus.APPROVED,
            lastValidationPrice=last_validation_price,
        )
        offers_factories.ThingStockFactory(offer=offer, price=decimal.Decimal(100))
        user = users_factories.UserFactory()
        offerers_factories.UserOffererFactory(user=user, offerer=offer.venue.managingOfferer)

        payload = {
            "stocks": [
                {
                    "id": None,
                    "offerId": offer.id,
                    "activationCodes": None,
                    "activationCodesExpirationDatetime": None,
                    "bookingLimitDatetime": None,
                    "price": 49,
                    "quantity": 1,
                }
            ]
        }

        response = client.with_session_auth(user.email).patch(f"/offers/{offer.id}/stocks/", json=payload)

        assert response.status_code == 400
        assert response.json == {"priceCategories.0.price": ["Prix invalide"]}

    @pytest.mark.parametrize("last_validation_price", [None, decimal.Decimal(100)])
    def test_updating_stock_with_invalid_price(self, client, last_validation_price):
        offers_factories.OfferPriceLimitationRuleFactory(
            subcategoryId=subcategories.ACHAT_INSTRUMENT.id,
            rate=decimal.Decimal("0.5"),
        )
        offer = offers_factories.ThingOfferFactory(
            subcategoryId=subcategories.ACHAT_INSTRUMENT.id,
            validation=offers_models.OfferValidationStatus.APPROVED,
            lastValidationPrice=last_validation_price,
        )
        existing_stock = offers_factories.ThingStockFactory(offer=offer, price=decimal.Decimal(100), quantity=1)
        user = users_factories.UserFactory()
        offerers_factories.UserOffererFactory(user=user, offerer=offer.venue.managingOfferer)

        payload = {
            "stocks": [
                {
                    "id": existing_stock.id,
                    "offerId": offer.id,
                    "activationCodes": None,
                    "activationCodesExpirationDatetime": None,
                    "bookingLimitDatetime": None,
                    "price": 49,
                    "quantity": 1,
                }
            ]
        }

        response = client.with_session_auth(user.email).patch(f"/offers/{offer.id}/stocks/", json=payload)

        assert response.status_code == 400
        assert response.json == {"priceCategories.0.price": ["Prix invalide"]}

    def test_creating_stock_with_quantity_above_maximum(self, client):
        offer = offers_factories.ThingOfferFactory()
        user = users_factories.UserFactory()
        offerers_factories.UserOffererFactory(user=user, offerer=offer.venue.managingOfferer)

        payload = {
            "stocks": [
                {
                    "id": None,
                    "offerId": offer.id,
                    "activationCodes": None,
                    "activationCodesExpirationDatetime": None,
                    "bookingLimitDatetime": None,
                    "price": 10,
                    "quantity": offers_models.Stock.MAX_STOCK_QUANTITY + 1,
                }
            ]
        }

        response = client.with_session_auth(user.email).patch(f"/offers/{offer.id}/stocks/", json=payload)

        assert response.status_code == 400
        assert response.json == {
            "stocks.0.quantity": [f"Saisissez un nombre inférieur ou égal à {offers_models.Stock.MAX_STOCK_QUANTITY}"]
        }

    def test_create_stock_with_past_booking_limit_date(self, client):
        offer = offers_factories.ThingOfferFactory()
        user = users_factories.UserFactory()
        offerers_factories.UserOffererFactory(user=user, offerer=offer.venue.managingOfferer)
        past_date = datetime.date.today() - datetime.timedelta(days=2)

        payload = {
            "stocks": [
                {
                    "offerId": offer.id,
                    "bookingLimitDatetime": past_date.isoformat(),
                    "price": 10,
                    "quantity": 5,
                }
            ]
        }
        response = client.with_session_auth(user.email).patch(f"/offers/{offer.id}/stocks/", json=payload)

        assert response.status_code == 400
        assert response.json == {"stocks.0.bookingLimitDatetime": ["The date must be in the future."]}
        db.session.refresh(offer)
        assert len(offer.activeStocks) == 0

    @pytest.mark.parametrize("activation_code", ("CODE;", ".CODE", "CO,DE", "C;O.D,E"))
    def test_create_with_invalid_activation_codes(self, client, activation_code):
        offer = offers_factories.DigitalOfferFactory()
        user = users_factories.UserFactory()
        offerers_factories.UserOffererFactory(user=user, offerer=offer.venue.managingOfferer)

        activation_codes = [activation_code]
        booking_limit_datetime = datetime.datetime.now() + datetime.timedelta(days=2)
        activation_codes_expiration_datetime = booking_limit_datetime + datetime.timedelta(days=7)
        payload = {
            "stocks": [
                {
                    "id": None,
                    "offerId": offer.id,
                    "activationCodes": activation_codes,
                    "activationCodesExpirationDatetime": format_into_utc_date(activation_codes_expiration_datetime),
                    "bookingLimitDatetime": format_into_utc_date(booking_limit_datetime),
                    "price": 0,
                    "quantity": None,  # server should set to len(activation_codes)
                }
            ]
        }
        response = client.with_session_auth(user.email).patch(f"/offers/{offer.id}/stocks/", json=payload)

        assert response.status_code == 400
        assert response.json == {"stocks.0.activationCodes.0": ["String should match pattern '^[^,;.]+$'"]}
        db.session.refresh(offer)
        assert len(offer.activeStocks) == 0


@pytest.mark.usefixtures("db_session")
class Returns403Test:
    def test_error_if_venue_is_closed(self, client):
        offer = offers_factories.ThingOfferFactory(venue__state=offerers_models.VenueState.CLOSED)
        user = users_factories.UserFactory()
        offerers_factories.UserOffererFactory(user=user, offerer=offer.venue.managingOfferer)

        payload = {
            "stocks": [
                {
                    "offerId": offer.id,
                    "price": 12.5,
                }
            ]
        }
        response = client.with_session_auth(user.email).patch(f"/offers/{offer.id}/stocks/", json=payload)
        db.session.refresh(offer)

        assert response.status_code == 403


@pytest.mark.usefixtures("db_session")
class Returns401Test:
    def test_not_authenticated(self, client):
        offer = offers_factories.ThingOfferFactory()

        payload = {"stocks": []}
        response = client.patch(f"/offers/{offer.id}/stocks/", json=payload)

        assert response.status_code == 401


@pytest.mark.usefixtures("db_session")
class Returns404Test:
    def test_user_without_rights(self, client):
        offer = offers_factories.ThingOfferFactory()
        unauthorized_pro = users_factories.ProFactory()
        offerers_factories.UserOffererFactory()

        payload = {"stocks": []}
        response = client.with_session_auth(unauthorized_pro.email).patch(f"/offers/{offer.id}/stocks/", json=payload)

        assert response.status_code == 404
        assert response.json == {"global": [OBJECT_NOT_FOUND_ERROR_MESSAGE]}

    def test_offer_not_found(self, client):
        user = users_factories.UserFactory()
        offerers_factories.UserOffererFactory(user=user)

        payload = {"stocks": []}
        response = client.with_session_auth(user.email).patch("/offers/999999/stocks/", json=payload)

        assert response.status_code == 404
        assert response.json == {"global": [OBJECT_NOT_FOUND_ERROR_MESSAGE]}
