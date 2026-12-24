import concurrent
import hashlib
import hmac
import json
import re
import threading
from datetime import UTC
from datetime import date
from datetime import datetime
from datetime import timedelta
from unittest.mock import patch

import pytest
import time_machine
from prometheus_client import REGISTRY
from pytest import approx

import pcapi.core.mails.testing as mails_testing
import pcapi.core.offers.factories as offers_factories
import pcapi.core.providers.factories as providers_factories
import pcapi.core.providers.repository as providers_api
from pcapi.core.bookings import factories as booking_factories
from pcapi.core.bookings import models as bookings_models
from pcapi.core.bookings.models import Booking
from pcapi.core.bookings.models import BookingCancellationReasons
from pcapi.core.bookings.models import BookingStatus
from pcapi.core.categories import subcategories
from pcapi.core.external.batch import testing as push_testing
from pcapi.core.external_bookings.exceptions import TimeoutException
from pcapi.core.finance import utils as finance_utils
from pcapi.core.offerers import factories as offerers_factories
from pcapi.core.offers import models as offer_models
from pcapi.core.offers.exceptions import UnexpectedCinemaProvider
from pcapi.core.providers import models as providers_models
from pcapi.core.providers.exceptions import InactiveProvider
from pcapi.core.providers.repository import get_provider_by_local_class
from pcapi.core.providers.tasks import BookingAction
from pcapi.core.testing import assert_num_queries
from pcapi.core.users import factories as users_factories
from pcapi.models import db
from pcapi.models.validation_status_mixin import ValidationStatus
from pcapi.utils import date as date_utils

from tests.conftest import TestClient
from tests.connectors.cgr import soap_definitions
from tests.core.providers.cinema_providers.cgr import fixtures as cgr_fixtures


pytestmark = pytest.mark.usefixtures("db_session")


class PostBookingTest:
    identifier = "pascal.ture@example.com"

    def test_post_bookings(self, client):
        yesterday = datetime.now(UTC) - timedelta(days=1)
        stock = offers_factories.StockFactory(offer__bookingAllowedDatetime=yesterday)
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier)

        client = client.with_token(user)
        response = client.post("/native/v1/bookings", json={"stockId": stock.id, "quantity": 1})

        assert response.status_code == 200

        booking = db.session.query(Booking).filter(Booking.stockId == stock.id).first()
        assert booking.userId == user.id
        assert response.json["bookingId"] == booking.id
        assert booking.status == BookingStatus.CONFIRMED

    def test_no_stock_found(self, client):
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier)

        client = client.with_token(user)
        response = client.post("/native/v1/bookings", json={"stockId": 400, "quantity": 1})

        assert response.status_code == 400

    def test_insufficient_credit(self, client):
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier)
        stock = offers_factories.StockFactory(price=501)

        client = client.with_token(user)
        response = client.post("/native/v1/bookings", json={"stockId": stock.id, "quantity": 1})

        assert response.status_code == 400
        assert response.json["code"] == "INSUFFICIENT_CREDIT"

    def test_already_booked(self, client):
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier)
        booking = booking_factories.BookingFactory(user=user)

        client = client.with_token(user)
        response = client.post("/native/v1/bookings", json={"stockId": booking.stock.id, "quantity": 1})

        assert response.status_code == 400
        assert response.json["code"] == "ALREADY_BOOKED"

    def test_category_forbidden(self, client):
        stock = offers_factories.StockFactory(
            offer__subcategoryId=subcategories.VISITE_VIRTUELLE.id, offer__url="affreuse-offer.com"
        )
        user = users_factories.UnderageBeneficiaryFactory(email=self.identifier)

        client.with_token(user)

        response = client.post("/native/v1/bookings", json={"stockId": stock.id, "quantity": 1})

        assert response.status_code == 400
        assert response.json == {"code": "OFFER_CATEGORY_NOT_BOOKABLE_BY_USER"}

    @patch("pcapi.core.bookings.api.book_offer")
    def test_unexpected_offer_provider(self, mocked_book_offer, client):
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier)
        stock = offers_factories.EventStockFactory()
        mocked_book_offer.side_effect = InactiveProvider()

        client = client.with_token(user)
        response = client.post("/native/v1/bookings", json={"stockId": stock.id, "quantity": 1})

        assert response.status_code == 400
        assert response.json["code"] == "CINEMA_PROVIDER_INACTIVE"

    @patch("pcapi.core.bookings.api.book_offer")
    def test_inactive_provider(self, mocked_book_offer, client):
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier)
        stock = offers_factories.EventStockFactory()
        mocked_book_offer.side_effect = InactiveProvider()

        client = client.with_token(user)
        response = client.post("/native/v1/bookings", json={"stockId": stock.id, "quantity": 1})

        assert response.status_code == 400
        assert response.json["code"] == "CINEMA_PROVIDER_INACTIVE"

    @patch("pcapi.core.bookings.api.book_offer")
    def test_provider_timeout(self, mocked_book_offer, client):
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier)
        stock = offers_factories.EventStockFactory()
        mocked_book_offer.side_effect = TimeoutException()

        client = client.with_token(user)
        response = client.post("/native/v1/bookings", json={"stockId": stock.id, "quantity": 1})

        assert response.status_code == 400
        assert response.json["code"] == "PROVIDER_BOOKING_TIMEOUT"

    @pytest.mark.parametrize(
        "subcategoryId,price",
        [(subcategoryId, 0) for subcategoryId in offer_models.Stock.AUTOMATICALLY_USED_SUBCATEGORIES],
    )
    def test_post_free_bookings_from_subcategories_with_archive(self, client, subcategoryId, price):
        stock = offers_factories.StockFactory(price=price, offer__subcategoryId=subcategoryId)
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier)

        client = client.with_token(user)
        response = client.post("/native/v1/bookings", json={"stockId": stock.id, "quantity": 1})

        assert response.status_code == 200

        booking = db.session.query(Booking).filter(Booking.stockId == stock.id).first()
        assert booking.userId == user.id
        assert response.json["bookingId"] == booking.id
        assert booking.status == BookingStatus.USED
        assert booking.dateUsed.strftime("%d/%m/%Y") == datetime.today().strftime("%d/%m/%Y")

    @pytest.mark.parametrize(
        "subcategory,price,status",
        [
            (subcategories.ABO_MEDIATHEQUE, 10, BookingStatus.CONFIRMED),
            (subcategories.ACTIVATION_THING, 0, BookingStatus.CONFIRMED),
        ],
    )
    def test_post_non_free_bookings_or_from_wrong_subcategories_without_archive(
        self, client, subcategory, price, status
    ):
        stock = offers_factories.StockFactory(price=price, offer__subcategoryId=subcategory.id)
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier)

        client = client.with_token(user)
        response = client.post("/native/v1/bookings", json={"stockId": stock.id, "quantity": 1})

        assert response.status_code == 200

        booking = db.session.query(Booking).filter(Booking.stockId == stock.id).first()
        assert booking.userId == user.id
        assert response.json["bookingId"] == booking.id
        assert booking.status == BookingStatus.CONFIRMED
        assert not booking.dateUsed

    @patch("pcapi.core.providers.tasks.external_api_booking_notification_task.delay")
    def test_bookings_send_notification_to_external_api_with_external_event_booking(self, mocked_task, client):
        base_url = "https://book_my_offer.com"
        external_notification_url = base_url + "/notify"

        eighteen_years_ago = datetime(date.today().year - 18, 1, 1)
        user = users_factories.BeneficiaryGrant18Factory(
            email=self.identifier, dateOfBirth=eighteen_years_ago, phoneNumber="+33101010101"
        )
        provider = providers_factories.ProviderFactory(
            name="Technical provider",
            localClass=None,
            notificationExternalUrl=external_notification_url,
        )
        providers_factories.OffererProviderFactory(provider=provider)
        stock = offers_factories.EventStockFactory(
            lastProvider=provider,
            priceCategory__price=2,
            offer__subcategoryId=subcategories.SEANCE_ESSAI_PRATIQUE_ART.id,
            offer__lastProvider=provider,
            offer__ean="1234567890123",
            idAtProviders="",
            dnBookedQuantity=14,
            quantity=20,
        )

        response = client.with_token(user).post(
            "/native/v1/bookings",
            json={"stockId": stock.id, "quantity": 1},
        )

        assert response.status_code == 200

        booking = db.session.query(Booking).filter(Booking.stockId == stock.id).first()
        assert booking.userId == user.id
        assert response.json["bookingId"] == booking.id
        assert booking.status == BookingStatus.CONFIRMED
        assert not booking.dateUsed

        assert mocked_task.call_count == 1
        notification = mocked_task.call_args.args[0]["data"]
        assert notification["offer_ean"] == "1234567890123"
        assert notification["offer_id"] == stock.offer.id
        assert notification["offer_name"] == stock.offer.name
        assert notification["offer_price"] == 200
        assert notification["stock_id"] == stock.id
        assert notification["booking_quantity"] == booking.quantity
        assert notification["booking_creation_date"] == booking.dateCreated
        assert notification["venue_address"] == stock.offer.venue.offererAddress.address.street
        assert notification["user_email"] == user.email
        assert notification["user_first_name"] == user.firstName
        assert notification["user_last_name"] == user.lastName
        assert notification["user_phone"] == user.phoneNumber
        assert notification["action"] == BookingAction.BOOK

        assert mocked_task.call_args.args[0]["notificationUrl"] == external_notification_url

    def test_bookings_with_external_event_booking_infos(self, client, requests_mock):
        external_booking_url = "https://book_my_offer.com/confirm"

        eighteen_years_ago = datetime(date.today().year - 18, 1, 1)
        user = users_factories.BeneficiaryGrant18Factory(
            email=self.identifier, dateOfBirth=eighteen_years_ago, phoneNumber="+33101010101"
        )
        provider = providers_factories.ProviderFactory(
            name="Technical provider",
            localClass=None,
            bookingExternalUrl=external_booking_url,
            cancelExternalUrl=external_booking_url,
        )
        providers_factories.OffererProviderFactory(provider=provider)
        stock = offers_factories.EventStockFactory(
            lastProvider=provider,
            priceCategory__price=2,
            offer__subcategoryId=subcategories.SEANCE_ESSAI_PRATIQUE_ART.id,
            offer__lastProvider=provider,
            offer__withdrawalType=offer_models.WithdrawalTypeEnum.IN_APP,
            offer__ean="1234567890123",
            idAtProviders="",
            dnBookedQuantity=14,
            quantity=20,
        )

        requests_mock.post(
            external_booking_url,
            json={"tickets": [{"barcode": "12123932898127", "seat": "A12"}], "remainingQuantity": 50},
            status_code=201,
        )

        response = client.with_token(user).post(
            "/native/v1/bookings",
            json={"stockId": stock.id, "quantity": 1},
        )

        assert response.status_code == 200

        json_data = json.loads(requests_mock.last_request.json())

        assert (
            requests_mock.last_request.headers["PassCulture-Signature"]
            == hmac.new(provider.hmacKey.encode(), json.dumps(json_data).encode(), hashlib.sha256).hexdigest()
        )

        now = date_utils.get_naive_utc_now()
        json_confirmation_date = datetime.fromisoformat(json_data.pop("booking_confirmation_date"))
        json_creation_date = datetime.fromisoformat(json_data.pop("booking_creation_date"))

        assert json_confirmation_date.timestamp() == approx(now.timestamp(), rel=1)
        assert json_creation_date.timestamp() == approx(now.timestamp(), rel=1)

        assert json_data == {
            "booking_quantity": 1,
            "offer_ean": "1234567890123",
            "offer_id": stock.offer.id,
            "offer_id_at_provider": stock.offer.idAtProvider,
            "offer_name": stock.offer.name,
            "offer_price": finance_utils.to_cents(stock.priceCategory.price),
            "price_category_id": stock.priceCategoryId,
            "price_category_id_at_provider": stock.priceCategory.idAtProvider,
            "price_category_label": stock.priceCategory.label,
            "stock_id": stock.id,
            "stock_id_at_provider": "",
            "user_birth_date": f"{eighteen_years_ago.year}-01-01",
            "user_email": user.email,
            "user_first_name": user.firstName,
            "user_last_name": user.lastName,
            "user_phone": user.phoneNumber,
            "venue_address": stock.offer.venue.offererAddress.address.street,
            "venue_department_code": stock.offer.venue.offererAddress.address.departmentCode,
            "venue_id": stock.offer.venue.id,
            "venue_name": stock.offer.venue.name,
        }
        external_bookings = db.session.query(bookings_models.ExternalBooking).one()
        assert external_bookings.bookingId == response.json["bookingId"]
        assert external_bookings.barcode == "12123932898127"
        assert external_bookings.seat == "A12"
        assert stock.quantity == 50 + 15  # remainingQuantity + dnBookedQuantity after new booking
        assert stock.dnBookedQuantity == 15

    def test_bookings_with_external_event_booking_and_remaining_quantity_unlimited(self, client, requests_mock):
        external_booking_url = "https://book_my_offer.com/confirm"
        eighteen_years_ago = datetime(date.today().year - 18, 1, 1)
        user = users_factories.BeneficiaryGrant18Factory(
            email=self.identifier, dateOfBirth=eighteen_years_ago, phoneNumber="+33101010101"
        )
        provider = providers_factories.ProviderFactory(
            name="Technical provider",
            localClass=None,
            bookingExternalUrl=external_booking_url,
            cancelExternalUrl=external_booking_url,
        )
        providers_factories.OffererProviderFactory(provider=provider)
        stock = offers_factories.EventStockFactory(
            lastProvider=provider,
            priceCategory__price=2,
            offer__subcategoryId=subcategories.SEANCE_ESSAI_PRATIQUE_ART.id,
            offer__lastProvider=provider,
            offer__withdrawalType=offer_models.WithdrawalTypeEnum.IN_APP,
            offer__ean="1234567890123",
            idAtProviders="",
            dnBookedQuantity=14,
            quantity=20,
        )

        requests_mock.post(
            external_booking_url,
            json={"tickets": [{"barcode": "12123932898127", "seat": "A12"}], "remainingQuantity": None},
            status_code=201,
        )

        response = client.with_token(user).post(
            "/native/v1/bookings",
            json={"stockId": stock.id, "quantity": 1},
        )

        assert response.status_code == 200
        json_data = json.loads(requests_mock.last_request.json())

        now = date_utils.get_naive_utc_now()
        json_confirmation_date = datetime.fromisoformat(json_data.pop("booking_confirmation_date"))
        json_creation_date = datetime.fromisoformat(json_data.pop("booking_creation_date"))

        assert json_confirmation_date.timestamp() == approx(now.timestamp(), rel=1)
        assert json_creation_date.timestamp() == approx(now.timestamp(), rel=1)

        assert json_data == {
            "booking_quantity": 1,
            "offer_ean": "1234567890123",
            "offer_id": stock.offer.id,
            "offer_id_at_provider": stock.offer.idAtProvider,
            "offer_name": stock.offer.name,
            "offer_price": finance_utils.to_cents(stock.priceCategory.price),
            "price_category_id": stock.priceCategoryId,
            "price_category_id_at_provider": stock.priceCategory.idAtProvider,
            "price_category_label": stock.priceCategory.label,
            "stock_id": stock.id,
            "stock_id_at_provider": "",
            "user_birth_date": eighteen_years_ago.strftime("%Y-%m-%d"),
            "user_email": user.email,
            "user_first_name": user.firstName,
            "user_last_name": user.lastName,
            "user_phone": user.phoneNumber,
            "venue_address": stock.offer.venue.offererAddress.address.street,
            "venue_department_code": stock.offer.venue.offererAddress.address.departmentCode,
            "venue_id": stock.offer.venue.id,
            "venue_name": stock.offer.venue.name,
        }
        external_bookings = db.session.query(bookings_models.ExternalBooking).one()
        assert external_bookings.bookingId == response.json["bookingId"]
        assert external_bookings.barcode == "12123932898127"
        assert external_bookings.seat == "A12"
        assert stock.quantity is None  # stock quantity is unlimited the value is None in the database
        assert stock.remainingQuantity == "unlimited"
        assert stock.dnBookedQuantity == 15

    @time_machine.travel("2022-10-12 17:09:25")
    def test_bookings_with_external_event_booking_sold_out(self, client, requests_mock):
        external_booking_url = "https://book_my_offer.com/confirm"
        user = users_factories.BeneficiaryGrant18Factory(
            email=self.identifier, dateOfBirth=datetime(2007, 1, 1), phoneNumber="+33101010101"
        )
        provider = providers_factories.ProviderFactory(
            name="Technical provider",
            localClass=None,
            bookingExternalUrl=external_booking_url,
            cancelExternalUrl=external_booking_url,
        )
        providers_factories.OffererProviderFactory(provider=provider)
        stock = offers_factories.EventStockFactory(
            lastProvider=provider,
            offer__subcategoryId=subcategories.SEANCE_ESSAI_PRATIQUE_ART.id,
            offer__lastProvider=provider,
            offer__withdrawalType=offer_models.WithdrawalTypeEnum.IN_APP,
            idAtProviders="",
            quantity=25,
            dnBookedQuantity=10,
        )

        requests_mock.post(external_booking_url, json={"error": "sold_out", "remainingQuantity": 0}, status_code=409)

        response = client.with_token(user).post("/native/v1/bookings", json={"stockId": stock.id, "quantity": 1})

        assert response.status_code == 400
        assert response.json == {"code": "PROVIDER_STOCK_NOT_ENOUGH_SEATS"}
        assert stock.quantity == 10
        assert len(db.session.query(bookings_models.ExternalBooking).all()) == 0
        assert len(db.session.query(bookings_models.Booking).all()) == 0

    @time_machine.travel("2022-10-12 17:09:25")
    def test_bookings_with_unexpected_error_on_provider_side_does_not_update_stock_quantity(
        self, client, requests_mock
    ):
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier, dateOfBirth=datetime(2007, 1, 1))
        requests_mock.get("http://example.com/web_service?wsdl", text=soap_definitions.WEB_SERVICE_DEFINITION)
        id_at_provider = "test_id_at_provider"

        provider = db.session.query(providers_models.Provider).filter_by(localClass="CGRStocks").first()
        venue_provider = providers_factories.VenueProviderFactory(
            provider=provider, venueIdAtOfferProvider=id_at_provider
        )
        pivot = providers_factories.CinemaProviderPivotFactory(
            venue=venue_provider.venue, provider=provider, idAtProvider=id_at_provider
        )
        providers_factories.CGRCinemaDetailsFactory(
            cinemaProviderPivot=pivot,
            cinemaUrl="http://example.com/web_service",
        )

        providers_factories.OffererProviderFactory(provider=provider)
        stock = offers_factories.EventStockFactory(
            lastProvider=provider,
            offer__subcategoryId=subcategories.SEANCE_CINE.id,
            offer__lastProvider=provider,
            offer__withdrawalType=offer_models.WithdrawalTypeEnum.IN_APP,
            offer__venue=venue_provider.venue,
            quantity=1,
            idAtProviders="#1",
        )

        with patch("pcapi.core.providers.clients.cgr_client.CGRAPIClient.book_ticket") as mock_book_ticket:
            mock_book_ticket.side_effect = Exception("test")

            response = client.with_token(user).post("/native/v1/bookings", json={"stockId": stock.id, "quantity": 1})

        assert response.status_code == 500
        assert response.json == {
            "global": ["Il semble que nous ayons des problèmes techniques :( On répare ça au plus vite."]
        }
        assert stock.quantity == 1

    @time_machine.travel("2022-10-12 17:09:25")
    def test_bookings_with_external_event_booking_not_enough_quantity(self, client, requests_mock):
        external_booking_url = "https://book_my_offer.com/confirm"
        user = users_factories.BeneficiaryGrant18Factory(
            email=self.identifier, dateOfBirth=datetime(2007, 1, 1), phoneNumber="+33101010101", deposit__amount=500
        )
        provider = providers_factories.ProviderFactory(
            name="Technical provider",
            localClass=None,
            bookingExternalUrl=external_booking_url,
            cancelExternalUrl=external_booking_url,
        )
        providers_factories.OffererProviderFactory(provider=provider)
        stock = offers_factories.EventStockFactory(
            lastProvider=provider,
            offer__subcategoryId=subcategories.SEANCE_ESSAI_PRATIQUE_ART.id,
            offer__lastProvider=provider,
            offer__withdrawalType=offer_models.WithdrawalTypeEnum.IN_APP,
            offer__isDuo=True,
            idAtProviders="",
            quantity=25,
            dnBookedQuantity=10,
        )

        requests_mock.post(
            external_booking_url, json={"error": "not_enough_seats", "remainingQuantity": 1}, status_code=409
        )

        response = client.with_token(user).post("/native/v1/bookings", json={"stockId": stock.id, "quantity": 2})

        assert response.status_code == 400
        assert response.json == {"code": "PROVIDER_STOCK_NOT_ENOUGH_SEATS"}
        assert stock.quantity == 11
        assert len(db.session.query(bookings_models.ExternalBooking).all()) == 0
        assert len(db.session.query(bookings_models.Booking).all()) == 0

    @time_machine.travel("2022-10-12 17:09:25")
    def test_bookings_with_external_event_booking_when_response_fields_are_too_long(self, client, requests_mock):
        external_booking_url = "https://book_my_offer.com/confirm"
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier)
        provider = providers_factories.ProviderFactory(
            bookingExternalUrl=external_booking_url,
            cancelExternalUrl=external_booking_url,
        )
        providers_factories.OffererProviderFactory(provider=provider)
        stock = offers_factories.EventStockFactory(
            lastProvider=provider,
            offer__lastProvider=provider,
            offer__withdrawalType=offer_models.WithdrawalTypeEnum.IN_APP,
            idAtProviders="",
        )

        barcode = "1" * 101
        seat = "A" * 151

        requests_mock.post(
            external_booking_url,
            json={"tickets": [{"barcode": barcode, "seat": seat}], "remainingQuantity": 50},
            status_code=201,
        )

        response = client.with_token(user).post(
            "/native/v1/bookings",
            json={"stockId": stock.id, "quantity": 1},
        )

        assert response.status_code == 400
        assert response.json == {"code": "PROVIDER_BOOKING_FAILED"}

    @pytest.mark.features(ENABLE_EMS_INTEGRATION=True)
    @pytest.mark.parametrize(
        "error_payload",
        [
            {"statut": 0, "code_erreur": 104, "message_erreur": "Il n'y a plus de séance disponible pour ce film"},
            {"statut": 0, "code_erreur": 106, "message_erreur": "La séance n'est plus disponible à la vente"},
        ],
    )
    def test_handle_ems_showtime_fully_booked_cases(self, error_payload, client, requests_mock):
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier)
        ems_provider = get_provider_by_local_class("EMSStocks")
        venue_provider = providers_factories.VenueProviderFactory(provider=ems_provider)
        cinema_provider_pivot = providers_factories.CinemaProviderPivotFactory(venue=venue_provider.venue)
        offer = offers_factories.EventOfferFactory(
            name="Film",
            venue=venue_provider.venue,
            subcategoryId=subcategories.SEANCE_CINE.id,
            lastProviderId=cinema_provider_pivot.provider.id,
        )
        stock = offers_factories.EventStockFactory(offer=offer, idAtProviders="1111%2222%EMS#3333")

        requests_mock.post(
            url=re.compile(r"https://fake_url.com/VENTE/*"),
            json=error_payload,
        )

        response = client.with_token(user).post(
            "/native/v1/bookings",
            json={"stockId": stock.id, "quantity": 1},
        )

        assert response.status_code == 400
        assert response.json["code"] == "PROVIDER_STOCK_NOT_ENOUGH_SEATS"

    @pytest.mark.features(ENABLE_EMS_INTEGRATION=True)
    def test_handle_ems_showtime_does_not_exist_case(self, client, requests_mock):
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier)
        ems_provider = get_provider_by_local_class("EMSStocks")
        venue_provider = providers_factories.VenueProviderFactory(provider=ems_provider)
        cinema_provider_pivot = providers_factories.CinemaProviderPivotFactory(venue=venue_provider.venue)
        offer = offers_factories.EventOfferFactory(
            name="Film",
            venue=venue_provider.venue,
            subcategoryId=subcategories.SEANCE_CINE.id,
            lastProviderId=cinema_provider_pivot.provider.id,
        )
        stock = offers_factories.EventStockFactory(offer=offer, idAtProviders="1111%2222%EMS#3333")

        requests_mock.post(
            url=re.compile(r"https://fake_url.com/VENTE/*"),
            json={"statut": 0, "code_erreur": 105, "message_erreur": "La séance n'a pas été trouvée"},
        )

        response = client.with_token(user).post(
            "/native/v1/bookings",
            json={"stockId": stock.id, "quantity": 1},
        )

        assert response.status_code == 400
        assert response.json["code"] == "PROVIDER_SHOW_DOES_NOT_EXIST"
        assert stock.isSoftDeleted
        assert len(db.session.query(bookings_models.Booking).all()) == 0

    @time_machine.travel("2022-10-12 17:09:25")
    @pytest.mark.parametrize(
        "error_message",
        [
            "Séance inconnue.",
            # the white space at the beginning is part of the actual error message sent by CGR
            " PASS CULTURE IMPOSSIBLE erreur création résa (site) : IdSeance(528581) inconnu",
        ],
    )
    def test_handle_cgr_showtime_does_not_exist_case(self, error_message, client, requests_mock):
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier, dateOfBirth=datetime(2007, 1, 1))
        requests_mock.get("http://example.com/web_service?wsdl", text=soap_definitions.WEB_SERVICE_DEFINITION)
        requests_mock.post(
            "http://example.com/web_service",
            text=cgr_fixtures.cgr_reservation_error_response_template(
                99,  # not sure this is the actual error code for this error
                error_message,
            ),
        )
        id_at_provider = "test_id_at_provider"

        provider = db.session.query(providers_models.Provider).filter_by(localClass="CGRStocks").first()
        venue_provider = providers_factories.VenueProviderFactory(
            provider=provider, venueIdAtOfferProvider=id_at_provider
        )
        pivot = providers_factories.CinemaProviderPivotFactory(
            venue=venue_provider.venue, provider=provider, idAtProvider=id_at_provider
        )
        providers_factories.CGRCinemaDetailsFactory(
            cinemaProviderPivot=pivot,
            cinemaUrl="http://example.com/web_service",
        )

        providers_factories.OffererProviderFactory(provider=provider)
        stock = offers_factories.EventStockFactory(
            lastProvider=provider,
            offer__subcategoryId=subcategories.SEANCE_CINE.id,
            offer__lastProvider=provider,
            offer__withdrawalType=offer_models.WithdrawalTypeEnum.IN_APP,
            offer__venue=venue_provider.venue,
            quantity=1,
            idAtProviders="#1",
        )

        response = client.with_token(user).post("/native/v1/bookings", json={"stockId": stock.id, "quantity": 1})

        assert response.status_code == 400
        assert response.json == {"code": "PROVIDER_SHOW_DOES_NOT_EXIST"}
        assert stock.isSoftDeleted
        assert len(db.session.query(bookings_models.Booking).all()) == 0

    @time_machine.travel("2022-10-12 17:09:25")
    def test_handle_boost_showtime_does_not_exist_case(self, client, requests_mock):
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier, dateOfBirth=datetime(2007, 1, 1))

        id_at_provider = "test_id_at_provider"

        provider = db.session.query(providers_models.Provider).filter_by(localClass="BoostStocks").first()
        venue_provider = providers_factories.VenueProviderFactory(
            provider=provider, venueIdAtOfferProvider=id_at_provider
        )
        pivot = providers_factories.CinemaProviderPivotFactory(
            venue=venue_provider.venue, provider=provider, idAtProvider=id_at_provider
        )
        providers_factories.BoostCinemaDetailsFactory(
            cinemaUrl="https://cinema-0.example.com/", cinemaProviderPivot=pivot
        )

        providers_factories.OffererProviderFactory(provider=provider)
        stock = offers_factories.EventStockFactory(
            lastProvider=provider,
            offer__subcategoryId=subcategories.SEANCE_CINE.id,
            offer__lastProvider=provider,
            offer__withdrawalType=offer_models.WithdrawalTypeEnum.IN_APP,
            offer__venue=venue_provider.venue,
            quantity=1,
            idAtProviders="#1",
        )
        requests_mock.get(
            "https://cinema-0.example.com/api/showtimes/1",
            status_code=400,
            json={"code": 400, "message": "No showtime found"},
        )
        post_adapter = requests_mock.post("https://cinema-0.example.com/api/sale/complete")

        response = client.with_token(user).post("/native/v1/bookings", json={"stockId": stock.id, "quantity": 1})

        assert response.status_code == 400
        assert response.json == {"code": "PROVIDER_SHOW_DOES_NOT_EXIST"}
        assert stock.isSoftDeleted
        assert len(db.session.query(bookings_models.Booking).all()) == 0
        assert post_adapter.last_request is None

    @time_machine.travel("2022-10-12 17:09:25")
    @pytest.mark.settings(CDS_API_URL="apiUrl_test/")
    def test_handle_cds_showtime_does_not_exist_case(
        self,
        client,
        requests_mock,
    ):
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier, dateOfBirth=datetime(2007, 1, 1))

        id_at_provider = "test_id_at_provider"

        provider = db.session.query(providers_models.Provider).filter_by(localClass="CDSStocks").first()
        venue_provider = providers_factories.VenueProviderFactory(
            provider=provider, venueIdAtOfferProvider=id_at_provider
        )
        pivot = providers_factories.CinemaProviderPivotFactory(
            venue=venue_provider.venue, provider=provider, idAtProvider=id_at_provider
        )
        providers_factories.CDSCinemaDetailsFactory(
            accountId="accountid_test",
            cinemaProviderPivot=pivot,
            cinemaApiToken="token_test",
        )
        stock = offers_factories.EventStockFactory(
            lastProvider=provider,
            offer__subcategoryId=subcategories.SEANCE_CINE.id,
            offer__lastProvider=provider,
            offer__withdrawalType=offer_models.WithdrawalTypeEnum.IN_APP,
            offer__venue=venue_provider.venue,
            quantity=1,
            idAtProviders="#1",
        )
        requests_mock.get(
            "https://accountid_test.apiUrl_test/shows",
            status_code=200,
            json=[
                {
                    "id": 123456,  # id does not match
                    "remaining_place": 88,
                    "internet_remaining_place": 10,
                    "disableseatmap": False,
                    "is_empty_seatmap": False,
                    "showtime": "2022-03-28T12:00:00.000+0200",
                    "is_cancelled": False,
                    "is_deleted": False,
                    "showsTariffPostypeCollection": [{"tariffid": {"id": 96}}],
                    "screenid": {"id": 10},
                    "mediaid": {"id": 52},
                    "showsMediaoptionsCollection": [
                        {"mediaoptionsid": {"id": 12}},
                    ],
                },
            ],
        )

        post_adapter = requests_mock.post(
            "https://accountid_test.apiUrl_test/transaction/create?api_token=token_test",
            json={},
        )

        response = client.with_token(user).post("/native/v1/bookings", json={"stockId": stock.id, "quantity": 1})

        assert response.status_code == 400
        assert response.json == {"code": "PROVIDER_SHOW_DOES_NOT_EXIST"}
        assert stock.isSoftDeleted
        assert len(db.session.query(bookings_models.Booking).all()) == 0
        assert post_adapter.last_request is None

    @time_machine.travel("2022-10-12 17:09:25")
    def test_bookings_with_external_event_api_return_less_tickets_than_quantity(self, client, requests_mock):
        external_booking_url = "https://book_my_offer.com/confirm"
        cancel_booking_url = "https://book_my_offer.com/cancel"
        user = users_factories.BeneficiaryGrant18Factory(
            email=self.identifier, dateOfBirth=datetime(2007, 1, 1), phoneNumber="+33101010101", deposit__amount=500
        )
        provider = providers_factories.ProviderFactory(
            name="Technical provider",
            localClass=None,
            bookingExternalUrl=external_booking_url,
            cancelExternalUrl=cancel_booking_url,
        )
        providers_factories.OffererProviderFactory(provider=provider)
        stock = offers_factories.EventStockFactory(
            lastProvider=provider,
            offer__subcategoryId=subcategories.SEANCE_ESSAI_PRATIQUE_ART.id,
            offer__lastProvider=provider,
            offer__withdrawalType=offer_models.WithdrawalTypeEnum.IN_APP,
            offer__isDuo=True,
            dnBookedQuantity=12,
            quantity=15,
            idAtProviders="",
        )

        requests_mock.post(
            external_booking_url,
            json={"tickets": [{"barcode": "12123932898127", "seat": "A12"}], "remainingQuantity": 100},
            status_code=201,
        )

        requests_mock.post(
            cancel_booking_url,
            json={"remainingQuantity": 50},
            status_code=200,
        )

        response = client.with_token(user).post("/native/v1/bookings", json={"stockId": stock.id, "quantity": 2})

        assert response.status_code == 400
        assert response.json == {"code": "PROVIDER_BOOKING_FAILED"}
        assert stock.quantity == 15
        assert len(db.session.query(bookings_models.ExternalBooking).all()) == 0
        assert len(db.session.query(bookings_models.Booking).all()) == 0

    @time_machine.travel("2022-10-12 17:09:25")
    def test_bookings_with_external_event_api_return_nothing(self, client, requests_mock):
        external_booking_url = "https://book_my_offer.com/confirm"
        cancel_booking_url = "https://book_my_offer.com/cancel"
        user = users_factories.BeneficiaryGrant18Factory(
            email=self.identifier, dateOfBirth=datetime(2007, 1, 1), phoneNumber="+33101010101", deposit__amount=500
        )
        provider = providers_factories.ProviderFactory(
            name="Technical provider",
            localClass=None,
            bookingExternalUrl=external_booking_url,
            cancelExternalUrl=cancel_booking_url,
        )
        providers_factories.OffererProviderFactory(provider=provider)
        stock = offers_factories.EventStockFactory(
            lastProvider=provider,
            offer__lastProvider=provider,
            offer__withdrawalType=offer_models.WithdrawalTypeEnum.IN_APP,
            idAtProviders="",
        )

        requests_mock.post(
            external_booking_url,
            json=None,
            status_code=201,
        )

        response = client.with_token(user).post("/native/v1/bookings", json={"stockId": stock.id, "quantity": 1})

        assert response.status_code == 400
        assert response.json == {"code": "PROVIDER_BOOKING_FAILED"}
        assert len(db.session.query(bookings_models.ExternalBooking).all()) == 0
        assert len(db.session.query(bookings_models.Booking).all()) == 0

    def test_bookings_with_external_event_api_return_more_tickets_than_quantity(self, client, requests_mock):
        external_booking_url = "https://book_my_offer.com/confirm"
        cancel_booking_url = "https://book_my_offer.com/cancel"
        eighteen_years_ago = datetime(date.today().year - 18, 1, 1)
        user = users_factories.BeneficiaryGrant18Factory(
            email=self.identifier, dateOfBirth=eighteen_years_ago, phoneNumber="+33101010101", deposit__amount=500
        )
        provider = providers_factories.ProviderFactory(
            name="Technical provider",
            localClass=None,
            bookingExternalUrl=external_booking_url,
            cancelExternalUrl=cancel_booking_url,
        )
        providers_factories.OffererProviderFactory(provider=provider)
        stock = offers_factories.EventStockFactory(
            lastProvider=provider,
            offer__subcategoryId=subcategories.SEANCE_ESSAI_PRATIQUE_ART.id,
            offer__lastProvider=provider,
            offer__withdrawalType=offer_models.WithdrawalTypeEnum.IN_APP,
            dnBookedQuantity=10,
            idAtProviders="",
        )

        requests_mock.post(
            external_booking_url,
            json={
                "tickets": [{"barcode": "12123932898127", "seat": "A12"}, {"barcode": "12123932898117", "seat": "A13"}],
                "remainingQuantity": 50,
            },
            status_code=201,
        )

        requests_mock.post(
            cancel_booking_url,
            json={"remainingQuantity": 50},
            status_code=200,
        )

        response = client.with_token(user).post("/native/v1/bookings", json={"stockId": stock.id, "quantity": 1})

        assert response.status_code == 200
        external_booking = db.session.query(bookings_models.ExternalBooking).one()
        assert external_booking.bookingId == response.json["bookingId"]
        assert stock.quantity == 50 + 11  # remainingQuantity + dnBookedQuantity after new booking
        assert stock.dnBookedQuantity == 11

        assert external_booking.barcode in ["12123932898127", "12123932898117"]
        assert external_booking.seat in ["A12", "A13"]

    @pytest.mark.parametrize(
        "validation_status",
        [ValidationStatus.NEW, ValidationStatus.PENDING, ValidationStatus.REJECTED, ValidationStatus.CLOSED],
    )
    def test_offerer_not_validated(self, client, validation_status):
        stock = offers_factories.StockFactory(offer__venue__managingOfferer__validationStatus=validation_status)
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier)

        client = client.with_token(user)
        response = client.post("/native/v1/bookings", json={"stockId": stock.id, "quantity": 1})

        assert response.status_code == 400
        assert response.json == {"code": "STOCK_NOT_BOOKABLE"}
        assert db.session.query(Booking).count() == 0

    def test_offer_cannot_be_booked_if_not_bookable_yet(self, client):
        later = datetime.now(UTC) + timedelta(days=64)
        stock = offers_factories.StockFactory(offer__bookingAllowedDatetime=later)
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier)

        client = client.with_token(user)
        response = client.post("/native/v1/bookings", json={"stockId": stock.id, "quantity": 1})

        assert response.status_code == 400
        assert response.json == {"code": "STOCK_NOT_BOOKABLE"}
        assert db.session.query(Booking).count() == 0

    def test_offer_without_allowed_booking_dt_set_can_be_booked(self, client):
        stock = offers_factories.StockFactory(offer__bookingAllowedDatetime=None)
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier)

        client = client.with_token(user)
        response = client.post("/native/v1/bookings", json={"stockId": stock.id, "quantity": 1})

        assert response.status_code == 200

        booking = db.session.query(Booking).filter(Booking.stockId == stock.id).first()
        assert booking.userId == user.id
        assert response.json["bookingId"] == booking.id
        assert booking.status == BookingStatus.CONFIRMED

    def test_increment_bookings_succeeded_counter_metric(self, client):
        stock = offers_factories.StockFactory(offer__subcategoryId=subcategories.CONCERT.id)
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier)

        client = client.with_token(user)
        response = client.post("/native/v1/bookings", json={"stockId": stock.id, "quantity": 1})

        assert response.status_code == 200
        booking_requests_counter_value = REGISTRY.get_sample_value(
            "booking_requests_total",
            labels={
                "provider_id": "None",
                "provider_label": "None",
                "subcategory_id": str(subcategories.CONCERT.id),
                "status": "success",
                "error_code": "None",
            },
        )
        assert booking_requests_counter_value == 1

    def test_increment_bookings_failed_counter_metric(self, client):
        later = datetime.now(UTC) + timedelta(days=64)
        stock = offers_factories.StockFactory(
            offer__bookingAllowedDatetime=later, offer__subcategoryId=subcategories.CONCERT.id
        )
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier)

        client = client.with_token(user)
        response = client.post("/native/v1/bookings", json={"stockId": stock.id, "quantity": 1})

        assert response.status_code == 400
        booking_requests_counter_value = REGISTRY.get_sample_value(
            "booking_requests_total",
            labels={
                "provider_id": "None",
                "provider_label": "None",
                "subcategory_id": str(subcategories.CONCERT.id),
                "status": "failure",
                "error_code": "STOCK_NOT_BOOKABLE",
            },
        )
        assert booking_requests_counter_value == 1

    def test_external_bookings_execution_time_metric(self, client, requests_mock):
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier)
        external_booking_url = "https://book_my_offer.com/confirm"
        cancel_booking_url = "https://book_my_offer.com/cancel"
        provider = providers_factories.ProviderFactory(
            name="Technical provider",
            localClass=None,
            bookingExternalUrl=external_booking_url,
            cancelExternalUrl=cancel_booking_url,
        )
        providers_factories.OffererProviderFactory(provider=provider)
        stock = offers_factories.EventStockFactory(
            lastProvider=provider,
            offer__subcategoryId=subcategories.CONCERT.id,
            offer__lastProvider=provider,
            offer__withdrawalType=offer_models.WithdrawalTypeEnum.IN_APP,
            dnBookedQuantity=10,
            idAtProviders="",
        )

        requests_mock.post(
            external_booking_url,
            json={
                "tickets": [{"barcode": "12123932898127", "seat": "A12"}, {"barcode": "12123932898117", "seat": "A13"}],
                "remainingQuantity": 50,
            },
            status_code=201,
        )

        client = client.with_token(user)
        response = client.post("/native/v1/bookings", json={"stockId": stock.id, "quantity": 1})

        assert response.status_code == 200
        execution_time_metric_count_value = REGISTRY.get_sample_value(
            "external_bookings_execution_time_count",
            labels={
                "provider_id": str(provider.id),
                "provider_label": provider.name,
                "subcategory_id": str(subcategories.CONCERT.id),
                "status": "success",
            },
        )
        assert execution_time_metric_count_value == 1


class CancelBookingTest:
    identifier = "pascal.ture@example.com"

    def test_cancel_booking(self, client):
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier)
        booking = booking_factories.BookingFactory(user=user)

        client = client.with_token(user)
        with assert_num_queries(22):
            response = client.post(f"/native/v1/bookings/{booking.id}/cancel")

        assert response.status_code == 204

        booking = db.session.get(Booking, booking.id)
        assert booking.status == BookingStatus.CANCELLED
        assert booking.cancellationReason == BookingCancellationReasons.BENEFICIARY
        assert len(mails_testing.outbox) == 1

    def test_cancel_booking_trigger_recredit_event(self, client):
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier)
        booking = booking_factories.BookingFactory(user=user)

        client = client.with_token(user)
        with assert_num_queries(22):
            response = client.post(f"/native/v1/bookings/{booking.id}/cancel")

        assert response.status_code == 204

        booking = db.session.get(Booking, booking.id)
        assert len(push_testing.requests) == 3
        assert push_testing.requests[0] == {
            "can_be_asynchronously_retried": True,
            "event_name": "recredit_account_cancellation",
            "event_payload": {
                "credit": "150.00",
                "formatted_credit": "150 €",
                "offer_id": booking.stock.offer.id,
                "offer_name": booking.stock.offer.name,
                "offer_price": "10.10",
                "formatted_offer_price": "10,10 €",
            },
            "user_id": user.id,
        }

    def test_cancel_booking_trigger_recredit_event_for_caledonian_user(self, client):
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier, postalCode="98818")
        booking = booking_factories.BookingFactory(user=user)

        client = client.with_token(user)
        with assert_num_queries(22):
            response = client.post(f"/native/v1/bookings/{booking.id}/cancel")

        assert response.status_code == 204

        booking = db.session.get(Booking, booking.id)
        assert len(push_testing.requests) == 3
        assert push_testing.requests[0] == {
            "can_be_asynchronously_retried": True,
            "event_name": "recredit_account_cancellation",
            "event_payload": {
                "credit": "150.00",
                "formatted_credit": "17900 F",
                "offer_id": booking.stock.offer.id,
                "offer_name": booking.stock.offer.name,
                "offer_price": "10.10",
                "formatted_offer_price": "1205 F",
            },
            "user_id": user.id,
        }

    def test_cancel_others_booking(self, client):
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier)
        booking = booking_factories.BookingFactory()

        client = client.with_token(user)
        # fetch booking
        # fetch user
        # fetch booking (by email cloud task)
        with assert_num_queries(3):
            response = client.post(f"/native/v1/bookings/{booking.id}/cancel")

        assert response.status_code == 404

    def test_cancel_confirmed_booking(self, client):
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier)
        booking = booking_factories.BookingFactory(
            user=user, cancellation_limit_date=date_utils.get_naive_utc_now() - timedelta(days=1)
        )

        client = client.with_token(user)
        # fetch booking
        # fetch user
        # fetch booking (by email cloud task)
        with assert_num_queries(3):
            response = client.post(f"/native/v1/bookings/{booking.id}/cancel")

        assert response.status_code == 400
        assert response.json == {
            "code": "CONFIRMED_BOOKING",
            "message": "La date limite d'annulation est dépassée.",
        }

    def test_cancel_cancelled_booking(self, client):
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier)
        booking = booking_factories.BookingFactory(
            user=user,
            status=BookingStatus.CANCELLED,
            cancellationReason=BookingCancellationReasons.BENEFICIARY,
        )

        client = client.with_token(user)
        # fetch booking
        # fetch user
        # fetch booking (by email cloud task)
        with assert_num_queries(3):
            response = client.post(f"/native/v1/bookings/{booking.id}/cancel")

        # successful but it does nothing, so it does not send a new cancellation email
        assert response.status_code == 204
        assert len(mails_testing.outbox) == 0

    @patch("pcapi.core.external_bookings.api.cancel_tickets")
    def test_unexpected_offer_provider(self, mocked_cancel_tickets, client):
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier)
        cds_provider = providers_api.get_provider_by_local_class("CDSStocks")
        venue_provider = providers_factories.VenueProviderFactory(provider=cds_provider)
        providers_factories.CinemaProviderPivotFactory(
            venue=venue_provider.venue,
            provider=venue_provider.provider,
            idAtProvider=venue_provider.venueIdAtOfferProvider,
        )
        offer = offers_factories.EventOfferFactory(
            name="Séance ciné solo",
            venue=venue_provider.venue,
            subcategoryId=subcategories.SEANCE_CINE.id,
            lastProviderId=cds_provider.id,
        )
        stock = offers_factories.EventStockFactory(offer=offer, idAtProviders="1111%4444#111/datetime")
        booking = booking_factories.BookingFactory(user=user, stock=stock)
        booking_factories.ExternalBookingFactory(booking=booking)
        mocked_cancel_tickets.side_effect = UnexpectedCinemaProvider("Unknown Provider: Toto")

        client = client.with_token(user)
        response = client.post(f"/native/v1/bookings/{booking.id}/cancel")

        assert response.status_code == 400
        assert response.json == {
            "code": "FAILED_TO_CANCEL_EXTERNAL_BOOKING",
            "message": "L'annulation de réservation a échoué.",
        }

    @patch("pcapi.core.external_bookings.api.cancel_tickets")
    def test_inactive_provider(self, mocked_cancel_tickets, client):
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier)
        cds_provider = providers_api.get_provider_by_local_class("CDSStocks")
        venue_provider = providers_factories.VenueProviderFactory(provider=cds_provider)
        providers_factories.CinemaProviderPivotFactory(
            venue=venue_provider.venue,
            provider=venue_provider.provider,
            idAtProvider=venue_provider.venueIdAtOfferProvider,
        )
        offer = offers_factories.EventOfferFactory(
            name="Séance ciné solo",
            venue=venue_provider.venue,
            subcategoryId=subcategories.SEANCE_CINE.id,
            lastProviderId=cds_provider.id,
        )
        stock = offers_factories.EventStockFactory(offer=offer, idAtProviders="1111%4444#111/datetime")
        booking = booking_factories.BookingFactory(user=user, stock=stock)
        booking_factories.ExternalBookingFactory(booking=booking)

        mocked_cancel_tickets.side_effect = InactiveProvider(
            f"No active cinema venue provider found for venue #{venue_provider.venue.id}"
        )

        client = client.with_token(user)
        response = client.post(f"/native/v1/bookings/{booking.id}/cancel")

        assert response.status_code == 400
        assert response.json == {
            "code": "FAILED_TO_CANCEL_EXTERNAL_BOOKING",
            "message": "L'annulation de réservation a échoué.",
        }

    @patch("pcapi.routes.native.v1.bookings.cancel_booking_requests_counter")
    def test_increment_cancel_booking_succeeded_counter_metric(self, mocked_counter, client):
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier)
        booking = booking_factories.BookingFactory(user=user)

        client = client.with_token(user)
        response = client.post(f"/native/v1/bookings/{booking.id}/cancel")

        assert response.status_code == 204
        mocked_counter.labels.assert_called_once_with(
            provider_id=None,
            provider_label=None,
            subcategory_id=subcategories.SUPPORT_PHYSIQUE_FILM.id,
            status="success",
            error_code=None,
        )
        mocked_counter.labels.return_value.inc.assert_called_once_with()

    @patch("pcapi.routes.native.v1.bookings.cancel_booking_requests_counter")
    def test_increment_cancel_booking_failed_counter_metric(self, mocked_counter, client):
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier)
        already_confirmed_booking = booking_factories.BookingFactory(
            user=user, cancellation_limit_date=date_utils.get_naive_utc_now() - timedelta(days=1)
        )

        client = client.with_token(user)
        response = client.post(f"/native/v1/bookings/{already_confirmed_booking.id}/cancel")

        assert response.status_code == 400
        mocked_counter.labels.assert_called_once_with(
            provider_id=None,
            provider_label=None,
            subcategory_id=subcategories.SUPPORT_PHYSIQUE_FILM.id,
            status="failure",
            error_code="CONFIRMED_BOOKING",
        )
        mocked_counter.labels.return_value.inc.assert_called_once_with()

    def test_external_cancel_booking_execution_time_metric(self, client, requests_mock):
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier)
        external_booking_url = "https://book_my_offer.com/confirm"
        cancel_booking_url = "https://book_my_offer.com/cancel"
        provider = providers_factories.ProviderFactory(
            name="Technical provider",
            localClass=None,
            bookingExternalUrl=external_booking_url,
            cancelExternalUrl=cancel_booking_url,
        )
        providers_factories.OffererProviderFactory(provider=provider)
        stock = offers_factories.EventStockFactory(
            lastProvider=provider,
            offer__subcategoryId=subcategories.CONCERT.id,
            offer__lastProvider=provider,
            offer__withdrawalType=offer_models.WithdrawalTypeEnum.IN_APP,
            dnBookedQuantity=10,
            idAtProviders="",
        )
        booking = booking_factories.BookingFactory(user=user, stock=stock)
        booking_factories.ExternalBookingFactory(booking=booking)

        requests_mock.post(
            cancel_booking_url,
            json={"remainingQuantity": 50},
            status_code=200,
        )

        client = client.with_token(user)
        response = client.post(f"/native/v1/bookings/{booking.id}/cancel")

        assert response.status_code == 204
        execution_time_metric_count_value = REGISTRY.get_sample_value(
            "cancel_external_bookings_execution_time_count",
            labels={
                "provider_id": str(provider.id),
                "provider_label": provider.name,
                "subcategory_id": str(subcategories.CONCERT.id),
                "status": "success",
            },
        )
        assert execution_time_metric_count_value == 1


class ToggleBookingVisibilityTest:
    identifier = "pascal.ture@example.com"

    def test_toggle_visibility(self, client):
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier)

        booking = booking_factories.BookingFactory(user=user, displayAsEnded=None)
        booking_id = booking.id

        client = client.with_token(user)
        response = client.post(f"/native/v1/bookings/{booking_id}/toggle_display", json={"ended": True})

        assert response.status_code == 204
        db.session.refresh(booking)
        assert booking.displayAsEnded

        response = client.post(f"/native/v1/bookings/{booking_id}/toggle_display", json={"ended": False})

        assert response.status_code == 204
        db.session.refresh(booking)
        assert not booking.displayAsEnded

    def test_integration_toggle_visibility(self, client):
        user = users_factories.BeneficiaryGrant18Factory(email=self.identifier)

        stock = offers_factories.StockWithActivationCodesFactory()
        activation_code = stock.activationCodes[0]
        booking = booking_factories.UsedBookingFactory(
            user=user,
            displayAsEnded=None,
            dateUsed=date_utils.get_naive_utc_now(),
            stock=stock,
            activationCode=activation_code,
        )

        client = client.with_token(user)
        with assert_num_queries(2):  # user + booking
            response = client.get("/native/v2/bookings")
            assert response.status_code == 200

        print(response.json)
        assert [b["id"] for b in response.json["ongoingBookings"]] == [booking.id]
        assert [b["id"] for b in response.json["endedBookings"]] == []

        response = client.post(f"/native/v1/bookings/{booking.id}/toggle_display", json={"ended": True})

        assert response.status_code == 204

        response = client.get("/native/v2/bookings")
        assert response.status_code == 200

        assert [b["id"] for b in response.json["ongoingBookings"]] == []
        assert [b["id"] for b in response.json["endedBookings"]] == [booking.id]

        response = client.post(f"/native/v1/bookings/{booking.id}/toggle_display", json={"ended": False})

        assert response.status_code == 204

        response = client.get("/native/v2/bookings")
        assert response.status_code == 200

        assert [b["id"] for b in response.json["ongoingBookings"]] == [booking.id]
        assert [b["id"] for b in response.json["endedBookings"]] == []


@pytest.mark.usefixtures("clean_database")
def test_validation_is_refused_during_slow_cancellation(app, client, monkeypatch):
    """
    The beneficiary cancels a booking while the pro validates it, and the cancellation is slow:

    1. cancellation: locks the stock and the booking, reads it (CONFIRMED), then pauses
    2. validation: tries to lock the booking and waits
    3. cancellation: resumes, writes CANCELLED and commits
    4. validation: gets the lock, reads CANCELLED and refuses the booking
    """
    original_cancel_booking = Booking.cancel_booking
    # The events are used to force the order of the two requests
    cancel_is_paused = threading.Event()
    validation_is_done = threading.Event()

    # `Booking.cancel_booking` is called after the booking has been read, but before it is modified
    def slow_cancel_booking(self, *args, **kwargs):
        cancel_is_paused.set()
        # The validation waits for the lock, so the pause has to end by itself, before `DATABASE_LOCK_TIMEOUT`
        # (500ms in tests). Without the lock, the validation would finish and end the pause.
        validation_is_done.wait(timeout=0.2)
        return original_cancel_booking(self, *args, **kwargs)

    monkeypatch.setattr(Booking, "cancel_booking", slow_cancel_booking)

    # Offer setup
    yesterday = datetime.now(UTC) - timedelta(days=1)
    stock = offers_factories.StockFactory(offer__bookingAllowedDatetime=yesterday, price=1)
    beneficiary = users_factories.BeneficiaryGrant18Factory()
    initial_wallet_balance = beneficiary.wallet_balance

    # Create an offer and a beneficiary user and book the offer through the `/native/v1/bookings` endpoint
    native_client = client.with_token(beneficiary)
    response = native_client.post("/native/v1/bookings", json={"stockId": stock.id, "quantity": 1})
    assert response.status_code == 200

    booking = db.session.query(Booking).filter(Booking.stockId == stock.id).first()
    assert booking.userId == beneficiary.id
    assert response.json["bookingId"] == booking.id
    assert booking.status == BookingStatus.CONFIRMED
    assert beneficiary.wallet_balance == initial_wallet_balance - stock.price
    # Threads have their own database session: give them plain values, not ORM objects
    booking_id, token = booking.id, booking.token

    # Create a pro user in the main thread to validate the booking
    pro_user = users_factories.ProFactory(email="pro@example.com")
    offerers_factories.UserOffererFactory(user=pro_user, offerer=booking.offerer)
    # Instantiate a different object for pro client
    pro_client = TestClient(app.test_client()).with_session_auth("pro@example.com")

    def _validate_booking():
        # Use the app context in the new thread
        app.app_context().push()
        # Do not start before the cancellation is paused
        assert cancel_is_paused.wait(timeout=5)
        response = pro_client.patch(f"/bookings/use/token/{token}")
        # Let the cancellation resume
        validation_is_done.set()
        return response.status_code

    def _cancel_booking():
        app.app_context().push()
        response = native_client.post(f"/native/v1/bookings/{booking_id}/cancel")
        return response.status_code

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(_cancel_booking), executor.submit(_validate_booking)]
        results = [future.result() for future in futures]

    assert results == [204, 410]
    # Reload the objects modified by the other threads
    db.session.refresh(beneficiary)
    db.session.refresh(booking)
    assert beneficiary.wallet_balance == initial_wallet_balance
    assert booking.status == BookingStatus.CANCELLED


@pytest.mark.usefixtures("clean_database")
def test_cancellation_is_refused_during_slow_validation(app, client, monkeypatch):
    """
    The pro validates a booking while the beneficiary cancels it, and the validation is slow:

    1. validation: locks the booking, reads it (CONFIRMED), checks that it is usable, then pauses
    2. cancellation: tries to lock the booking and waits
    3. validation: resumes, writes USED and commits
    4. cancellation: gets the lock, reads USED and refuses to cancel
    """
    original_mark_as_used = Booking.mark_as_used
    # The events are used to force the order of the two requests
    validation_is_paused = threading.Event()
    cancel_is_done = threading.Event()

    # `Booking.mark_as_used` is called after the booking status has been checked, but before it is written
    def slow_mark_as_used(self, *args, **kwargs):
        validation_is_paused.set()
        # The cancellation waits for the lock, so the pause has to end by itself, before `DATABASE_LOCK_TIMEOUT`
        # (500ms in tests). Without the lock, the cancellation would finish and end the pause.
        cancel_is_done.wait(timeout=0.2)
        return original_mark_as_used(self, *args, **kwargs)

    monkeypatch.setattr(Booking, "mark_as_used", slow_mark_as_used)

    # Offer setup
    yesterday = datetime.now(UTC) - timedelta(days=1)
    stock = offers_factories.StockFactory(offer__bookingAllowedDatetime=yesterday, price=1)
    beneficiary = users_factories.BeneficiaryGrant18Factory()
    initial_wallet_balance = beneficiary.wallet_balance

    # Book the offer through the `/native/v1/bookings` endpoint
    native_client = client.with_token(beneficiary)
    response = native_client.post("/native/v1/bookings", json={"stockId": stock.id, "quantity": 1})
    assert response.status_code == 200

    booking = db.session.query(Booking).filter(Booking.stockId == stock.id).one()
    # Threads have their own database session: give them plain values, not ORM objects
    booking_id, token = booking.id, booking.token

    # Create a pro user in the main thread to validate the booking
    pro_user = users_factories.ProFactory(email="pro@example.com")
    offerers_factories.UserOffererFactory(user=pro_user, offerer=booking.offerer)
    # A separate client, so that the pro and the beneficiary do not share headers and cookies
    pro_client = TestClient(app.test_client()).with_session_auth("pro@example.com")

    def _validate_booking():
        # Use the app context in the new thread
        app.app_context().push()
        response = pro_client.patch(f"/bookings/use/token/{token}")
        return response.status_code

    def _cancel_booking():
        app.app_context().push()
        # Hold the validation
        assert validation_is_paused.wait(timeout=5)
        response = native_client.post(f"/native/v1/bookings/{booking_id}/cancel")
        # Let the validation resume
        cancel_is_done.set()
        return response.status_code

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(_validate_booking), executor.submit(_cancel_booking)]
        results = [future.result() for future in futures]

    assert results == [204, 400]
    # Reload the objects modified by the other threads
    db.session.refresh(beneficiary)
    db.session.refresh(booking)
    assert booking.status == BookingStatus.USED
    assert booking.cancellationReason is None
    assert beneficiary.wallet_balance == initial_wallet_balance - stock.price
