import datetime
import threading
from decimal import Decimal

import flask
import pytest
import time_machine

from pcapi.core.educational import factories
from pcapi.core.educational import models
from pcapi.core.offerers import factories as offerers_factories
from pcapi.models import db

from tests.conftest import TestClient


def confirm_booking_thread_safely(
    app: flask.Flask,
    booking_id: int,
    barrier: threading.Barrier,
    event_to_set: threading.Event | None = None,
    event_to_wait: threading.Event | None = None,
    results: dict | None = None,
) -> None:
    with app.app_context():
        # Flask-SQLAlchemy sessions are already thread-safe because they are scoped to the current Flask context
        booking = db.session.query(models.CollectiveBooking).filter(models.CollectiveBooking.id == booking_id).one()

        barrier.wait(2)

        if event_to_wait:
            event_to_wait.wait(2)

        client = TestClient(app.test_client()).with_eac_token()
        response = client.post(f"/adage/v1/prebookings/{booking.id}/confirm")
        if results is not None:
            results["confirm"] = response

        if event_to_set:
            event_to_set.set()


def patch_stock_thread_safely(
    app: flask.Flask,
    stock_id: int,
    user_email: str,
    payload: dict,
    barrier: threading.Barrier,
    event_to_set: threading.Event | None = None,
    event_to_wait: threading.Event | None = None,
    results: dict | None = None,
) -> None:
    with app.app_context():
        stock = db.session.query(models.CollectiveStock).filter(models.CollectiveStock.id == stock_id).one()

        barrier.wait(2)

        if event_to_wait:
            event_to_wait.wait(2)

        client = TestClient(app.test_client()).with_session_auth(user_email)
        response = client.patch(f"/collective/stocks/{stock.id}", json=payload)
        if results is not None:
            results["patch"] = response

        if event_to_set:
            event_to_set.set()


@pytest.mark.usefixtures("clean_database")
class CollectiveStockBookingRaceConditionTest:
    @time_machine.travel("2021-10-15 09:00:00", tick=False)
    def test_price_edit_is_rejected_when_confirm_acquires_lock_first(self, app) -> None:
        educational_institution = factories.EducationalInstitutionFactory()
        educational_year = factories.EducationalYearFactory()
        factories.EducationalDepositFactory(
            educationalInstitution=educational_institution,
            educationalYear=educational_year,
            amount=Decimal("100.00"),
            isFinal=True,
        )
        booking = factories.PendingCollectiveBookingFactory(
            collectiveStock__price=Decimal("10.00"),
            educationalInstitution=educational_institution,
            educationalYear=educational_year,
            confirmationLimitDate=datetime.datetime(2021, 10, 15, 10),
        )
        user_offerer = offerers_factories.UserOffererFactory(
            offerer=booking.collectiveStock.collectiveOffer.venue.managingOfferer,
        )

        booking_id = booking.id
        stock_id = booking.collectiveStockId
        user_email = user_offerer.user.email

        barrier = threading.Barrier(2)
        first_done_event = threading.Event()
        results: dict = {}

        confirm_thread = threading.Thread(
            target=confirm_booking_thread_safely,
            args=[app, booking_id],
            kwargs={
                "barrier": barrier,
                "event_to_set": first_done_event,
                "results": results,
            },
        )
        patch_thread = threading.Thread(
            target=patch_stock_thread_safely,
            args=[
                app,
                stock_id,
                user_email,
                {"price": "5000.00", "servicePrice": "5000.00", "collectiveAdditionalFees": []},
            ],
            kwargs={
                "barrier": barrier,
                "event_to_wait": first_done_event,
                "results": results,
            },
        )

        confirm_thread.start()
        patch_thread.start()

        confirm_thread.join()
        patch_thread.join()

        assert results["confirm"].status_code == 200, results["confirm"].json
        assert results["patch"].status_code == 403, results["patch"].json

        db.session.expire_all()
        assert db.session.get(models.CollectiveBooking, booking_id).status == models.CollectiveBookingStatus.CONFIRMED
        assert db.session.get(models.CollectiveStock, stock_id).price == Decimal("10.00")
