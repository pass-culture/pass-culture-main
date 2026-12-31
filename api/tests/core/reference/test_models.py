import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
import sqlalchemy as sa
import sqlalchemy.sql as sa_sql

from pcapi.core.reference import exceptions
from pcapi.core.reference import factories
from pcapi.core.reference import models
from pcapi.models import db


class ReferenceSchemeTest:
    @pytest.mark.usefixtures("db_session")
    def test_format_reference_with_year(self):
        scheme = factories.ReferenceSchemeFactory(year=None)
        assert scheme.formatted_reference == "F0000001"

    @pytest.mark.usefixtures("db_session")
    def test_format_reference_without_year(self):
        scheme = factories.ReferenceSchemeFactory(year=2023)
        assert scheme.formatted_reference == "F230000001"

    @pytest.mark.usefixtures("db_session")
    def test_increment_after_use(self):
        scheme = factories.ReferenceSchemeFactory()
        scheme.nextNumber = 1
        db.session.add(scheme)
        db.session.flush()

        scheme.increment_after_use()
        db.session.refresh(scheme)
        assert scheme.nextNumber == 2

    @pytest.mark.usefixtures("clean_database")
    def test_usage_on_first_insert(self):
        assert (
            db.session.query(models.ReferenceScheme)
            .filter(models.ReferenceScheme.name == "x", models.ReferenceScheme.year == 2027)
            .one_or_none()
        ) is None

        scheme = models.ReferenceScheme.get_and_lock("x", 2027)
        db.session.flush()

        assert scheme.prefix == "F"
        assert scheme.nextNumber == 1
        assert scheme.year == 2027

    @pytest.mark.usefixtures("clean_database")
    def test_usage_on_first_insert_with_conflict(self, app):
        assert (
            db.session.query(models.ReferenceScheme)
            .filter(
                models.ReferenceScheme.prefix == "F",
                models.ReferenceScheme.name == "x",
                models.ReferenceScheme.year == 2027,
            )
            .one_or_none()
        ) is None

        start = threading.Barrier(2, timeout=5)

        def call():
            start.wait()
            scheme = models.ReferenceScheme.get_and_lock("invoice.reference", year)
            reference = scheme.formatted_reference
            scheme.increment_after_use()
            db.session.commit()
            return reference

        with ThreadPoolExecutor(2) as pool:
            # Generate a conflict (2 txs with same prefix + name + year)
            futures = [
                pool.submit(call),
                pool.submit(call),
            ]

            [f.result() for f in futures]

        assert (
            db.session.query(models.ReferenceScheme)
            .filter(
                models.ReferenceScheme.prefix == "F",
                models.ReferenceScheme.name == "x",
                models.ReferenceScheme.year == 2027,
            )
            .one_or_none()
        ) is not None

    @pytest.mark.usefixtures("db_session")
    def test_usage_on_existing_increment(self):
        scheme = factories.ReferenceSchemeFactory(name="x", year=2023)
        scheme.nextNumber = 1
        db.session.add(scheme)
        db.session.flush()

        scheme = models.ReferenceScheme.get_and_lock("x", 2023)
        scheme.increment_after_use()
        db.session.flush()

        db.session.refresh(scheme)
        assert scheme.nextNumber == 2

    @pytest.mark.usefixtures("clean_database")
    def test_usage_without_proper_lock(self, app):
        scheme = factories.ReferenceSchemeFactory()
        scheme.nextNumber = 1
        db.session.add(scheme)
        db.session.flush()

        # Simulate another transaction locking the reference.
        engine = sa.create_engine(app.config["SQLALCHEMY_DATABASE_URI"])
        with engine.connect() as connection:
            res = connection.execute(
                sa_sql.text("""SELECT * FROM reference_scheme WHERE id = :scheme_id FOR UPDATE"""),
                {"scheme_id": scheme.id},
            )
            assert len(res.fetchall()) == 1

            # Now we'll use another connection/transaction that forgot
            # to lock the reference before trying to increment it.
            try:
                with pytest.raises(exceptions.ReferenceIncrementWithoutLock):
                    scheme.increment_after_use()
            finally:
                # Rollback otherwise `clean_database()` fails because
                # "current transaction is aborted, commands ignored
                # until end of transaction block".
                db.session.rollback()
