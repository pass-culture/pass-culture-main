import pytest

import pcapi.core.offerers.factories as offerers_factories
import pcapi.core.offers.factories as offers_factories
import pcapi.core.offers.models as offer_models
import pcapi.core.users.factories as users_factories
from pcapi.core import token as token_utils
from pcapi.core.bookings import factories as booking_factory
from pcapi.core.offerers import models as offerers_models
from pcapi.core.token.serialization import ConnectAsInternalModel
from pcapi.models import db
from pcapi.models.api_errors import OBJECT_NOT_FOUND_ERROR_MESSAGE


@pytest.mark.usefixtures("db_session")
class DeleteDraftOfferStocksTest:
    def test_delete_all_draft_stocks_without_listing_ids(self, client):
        draft = offers_factories.DraftOfferFactory()
        user_offerer = offerers_factories.UserOffererFactory(offerer=draft.venue.managingOfferer)
        offers_factories.StockFactory.create_batch(3, offer=draft)
        other_stock = offers_factories.StockFactory(offer__venue=draft.venue)
        auth_client = client.with_session_auth(user_offerer.user.email)

        response = auth_client.delete(f"/offers/{draft.id}/stocks/")

        assert response.status_code == 204
        assert db.session.query(offer_models.Stock).one() == other_stock

    def test_can_delete_draft_stocks_twice(self, client):
        stock = offers_factories.StockFactory(offer=offers_factories.DraftOfferFactory())
        user_offerer = offerers_factories.UserOffererFactory(offerer=stock.offer.venue.managingOfferer)
        auth_client = client.with_session_auth(user_offerer.user.email)

        assert auth_client.delete(f"/offers/{stock.offerId}/stocks/").status_code == 204
        assert auth_client.delete(f"/offers/{stock.offerId}/stocks/").status_code == 204

    def test_cannot_delete_all_stocks_of_a_published_offer(self, client):
        stock = offers_factories.StockFactory()
        user_offerer = offerers_factories.UserOffererFactory(offerer=stock.offer.venue.managingOfferer)

        response = client.with_session_auth(user_offerer.user.email).delete(f"/offers/{stock.offerId}/stocks/")

        assert response.status_code == 400
        assert response.json == {"global": ["Seuls les stocks d’une offre en brouillon peuvent être réinitialisés."]}
        assert db.session.query(offer_models.Stock).one() == stock


@pytest.mark.usefixtures("db_session")
class Returns200Test:
    def test_delete_multiple_stocks_by_offer_id(self, client):
        # Given
        offer = offers_factories.OfferFactory()
        user = users_factories.UserFactory()
        offerers_factories.UserOffererFactory(user=user, offerer=offer.venue.managingOfferer)

        batch_stocks = offers_factories.StockFactory.create_batch(3, offer=offer)
        booking_1 = booking_factory.BookingFactory(stock=batch_stocks[0])
        booking_2 = booking_factory.BookingFactory(stock=batch_stocks[1])
        data = {"ids_to_delete": [stock.id for stock in batch_stocks]}

        # When
        response = client.with_session_auth(user.email).post(f"/offers/{offer.id}/stocks/delete", json=data)

        # Then
        assert response.status_code == 200
        assert all(stock.isSoftDeleted for stock in db.session.query(offer_models.Stock).all())
        assert booking_1.cancellationUser == user
        assert booking_2.cancellationUser == user

    def test_delete_multiple_stocks_by_offer_id_with_connect_as(self, client):
        # Given
        offer = offers_factories.OfferFactory()
        user = users_factories.ProFactory()
        user_offerer = offerers_factories.UserOffererFactory(user=user, offerer=offer.venue.managingOfferer)

        batch_stocks = offers_factories.StockFactory.create_batch(3, offer=offer)
        booking_1 = booking_factory.BookingFactory(stock=batch_stocks[0])
        booking_2 = booking_factory.BookingFactory(stock=batch_stocks[1])
        data = {"ids_to_delete": [stock.id for stock in batch_stocks]}
        admin = users_factories.AdminFactory(email="admin@example.com")
        secure_token = token_utils.create_token(
            token_type=token_utils.TokenType.CONNECT_AS,
            data=ConnectAsInternalModel(
                redirect_link="https://example.com",
                user_id=user_offerer.user.id,
                internal_admin_email=admin.email,
                internal_admin_id=admin.id,
            ).model_dump(),
            ttl=20,
        )

        response_token = client.get(f"/users/connect-as/{secure_token}")
        assert response_token.status_code == 302

        # When
        response = client.with_session_auth(user.email).post(f"/offers/{offer.id}/stocks/delete", json=data)

        # Then
        assert response.status_code == 200
        assert all(stock.isSoftDeleted for stock in db.session.query(offer_models.Stock).all())
        assert booking_1.cancellationUser == admin
        assert booking_2.cancellationUser == admin

    def test_delete_unaccessible_stocks(self, client):
        # Given
        offer = offers_factories.OfferFactory()
        another_offer = offers_factories.OfferFactory()
        user = users_factories.UserFactory()
        offerers_factories.UserOffererFactory(user=user, offerer=offer.venue.managingOfferer)

        another_offer_stocks = offers_factories.StockFactory.create_batch(3, offer=another_offer)

        # When
        response = client.with_session_auth(user.email).post(
            f"/offers/{offer.id}/stocks/delete", json={"ids_to_delete": [stock.id for stock in another_offer_stocks]}
        )

        # Then
        assert response.status_code == 200

        assert all(not stock.isSoftDeleted for stock in db.session.query(offer_models.Stock).all())


@pytest.mark.usefixtures("db_session")
class Returns401Test:
    def test_delete_stocks_not_connected(self, client):
        # Given
        offer = offers_factories.OfferFactory()
        user = users_factories.UserFactory()
        offerers_factories.UserOffererFactory(user=user, offerer=offer.venue.managingOfferer)
        stock = offers_factories.StockFactory(offer=offer)
        data = {"ids_to_delete": [stock.id]}

        # When
        response = client.post(f"/offers/{offer.id}/stocks/delete", json=data)

        # Then
        assert response.status_code == 401


@pytest.mark.usefixtures("db_session")
class Returns403Test:
    def test_error_if_venue_is_closed(self, client):
        # Given
        offer = offers_factories.OfferFactory(venue__state=offerers_models.VenueState.CLOSED)
        user = users_factories.UserFactory()
        offerers_factories.UserOffererFactory(user=user, offerer=offer.venue.managingOfferer)

        booking = booking_factory.BookingFactory(stock__offer=offer)
        data = {"ids_to_delete": [booking.stockId]}

        response = client.with_session_auth(user.email).post(f"/offers/{offer.id}/stocks/delete", json=data)

        assert response.status_code == 403


@pytest.mark.usefixtures("db_session")
class Returns404Test:
    def test_delete_stocks_when_current_user_has_no_rights_on_offer(self, client):
        # given
        offer = offers_factories.OfferFactory()
        pro = users_factories.ProFactory()
        offerer = offerers_factories.OffererFactory()
        offerers_factories.UserOffererFactory(user=pro, offerer=offerer)
        stock = offers_factories.StockFactory(offer=offer)
        data = {"ids_to_delete": [stock.id]}

        # when
        response = client.with_session_auth(pro.email).post(f"/offers/{offer.id}/stocks/delete", json=data)

        # then
        assert response.status_code == 404
        assert response.json == {"global": [OBJECT_NOT_FOUND_ERROR_MESSAGE]}


@pytest.mark.usefixtures("db_session")
class Returns400Test:
    def test_delete_stocks_when_offer_is_pending(self, client):
        offer = offers_factories.OfferFactory(validation=offer_models.OfferValidationStatus.PENDING)
        user = users_factories.UserFactory()
        offerers_factories.UserOffererFactory(user=user, offerer=offer.venue.managingOfferer)
        stock = offers_factories.StockFactory(offer=offer)

        response = client.with_session_auth(user.email).post(
            f"/offers/{offer.id}/stocks/delete", json={"ids_to_delete": [stock.id]}
        )

        assert response.status_code == 400
        assert response.json == {"global": ["Les offres refusées ou en attente de validation ne sont pas modifiables"]}

    def test_delete_stocks_when_offer_not_found(self, client):
        pro = users_factories.ProFactory()
        response = client.with_session_auth(pro.email).post(
            "/offers/123456789/stocks/delete", json={"ids_to_delete": []}
        )
        assert response.status_code == 404
        assert response.json == {"global": [OBJECT_NOT_FOUND_ERROR_MESSAGE]}
