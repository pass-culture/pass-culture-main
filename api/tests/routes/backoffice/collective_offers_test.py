import datetime
import logging
from dataclasses import asdict
from decimal import Decimal
from unittest.mock import patch

import pytest
from flask import url_for

from pcapi import settings
from pcapi.core.categories.models import EacFormat
from pcapi.core.educational import constants as educational_constants
from pcapi.core.educational import exceptions as educational_exceptions
from pcapi.core.educational import factories as educational_factories
from pcapi.core.educational import models as educational_models
from pcapi.core.educational import testing as educational_testing
from pcapi.core.educational import utils as educational_utils
from pcapi.core.finance import api as finance_api
from pcapi.core.finance import conf as finance_conf
from pcapi.core.finance import factories as finance_factories
from pcapi.core.finance import models as finance_models
from pcapi.core.mails import testing as mails_testing
from pcapi.core.mails.transactional.brevo_template_ids import TransactionalEmail
from pcapi.core.offerers import constants as offerers_constants
from pcapi.core.offerers import factories as offerers_factories
from pcapi.core.offers import factories as offers_factories
from pcapi.core.offers import models as offers_models
from pcapi.core.permissions import factories as perm_factories
from pcapi.core.permissions import models as perm_models
from pcapi.core.providers import factories as providers_factories
from pcapi.core.testing import assert_num_queries
from pcapi.core.users import factories as users_factories
from pcapi.models import db
from pcapi.models.offer_mixin import OfferValidationStatus
from pcapi.models.offer_mixin import OfferValidationType
from pcapi.routes.backoffice.filters import format_date_time
from pcapi.utils import date as date_utils
from pcapi.utils import db as db_utils
from pcapi.utils.requests import exceptions as requests_exceptions

from .helpers import button as button_helpers
from .helpers import flash
from .helpers import html_parser
from .helpers.get import GetEndpointHelper
from .helpers.post import PostEndpointHelper


pytestmark = [
    pytest.mark.usefixtures("db_session"),
    pytest.mark.backoffice,
]


@pytest.fixture(scope="function", name="collective_offers")
def collective_offers_fixture() -> tuple:
    last_year = educational_factories.create_educational_year(
        date_utils.get_naive_utc_now() - datetime.timedelta(days=365)
    )
    current_year = educational_factories.create_educational_year(date_utils.get_naive_utc_now())
    next_year = educational_factories.create_educational_year(
        date_utils.get_naive_utc_now() + datetime.timedelta(days=365)
    )
    institution_1 = educational_factories.EducationalInstitutionFactory(postalCode="20100", city="SARTENE")
    institution_2 = educational_factories.EducationalInstitutionFactory(postalCode="97600", city="MAMOUDZOU")
    educational_factories.EducationalDepositFactory(
        educationalInstitution=institution_1,
        educationalYear=last_year,
        ministry=educational_models.Ministry.EDUCATION_NATIONALE.name,
    )
    educational_factories.EducationalDepositFactory(
        educationalInstitution=institution_1,
        educationalYear=current_year,
        ministry=educational_models.Ministry.EDUCATION_NATIONALE.name,
    )
    educational_factories.EducationalDepositFactory(
        educationalInstitution=institution_1,
        educationalYear=next_year,
        ministry=educational_models.Ministry.EDUCATION_NATIONALE.name,
    )
    educational_factories.EducationalDepositFactory(
        educationalInstitution=institution_2,
        educationalYear=current_year,
        ministry=educational_models.Ministry.MER.name,
    )

    collective_offer_1 = educational_factories.CollectiveStockFactory(
        startDatetime=datetime.date.today() + datetime.timedelta(days=1),
        collectiveOffer__author=users_factories.UserFactory(),
        collectiveOffer__institution=institution_1,
        collectiveOffer__formats=[EacFormat.ATELIER_DE_PRATIQUE],
        collectiveOffer__locationType=educational_models.CollectiveLocationType.ADDRESS,
        collectiveOffer__offererAddress=offerers_factories.OfferLocationFactory(
            address__postalCode="47000", address__departmentCode="47"
        ),
        collectiveOffer__provider=providers_factories.ProviderFactory(name="Cinéma Provider"),
        price=10.1,
    ).collectiveOffer
    collective_offer_2 = educational_factories.CollectiveStockFactory(
        startDatetime=date_utils.get_naive_utc_now() + datetime.timedelta(days=3),
        endDatetime=date_utils.get_naive_utc_now() + datetime.timedelta(days=24),
        collectiveOffer__institution=institution_1,
        collectiveOffer__name="A Very Specific Name",
        collectiveOffer__formats=[EacFormat.PROJECTION_AUDIOVISUELLE],
        collectiveOffer__locationType=educational_models.CollectiveLocationType.ADDRESS,
        collectiveOffer__offererAddress=offerers_factories.OfferLocationFactory(
            address__postalCode="97400", address__departmentCode="974"
        ),
        price=11,
    ).collectiveOffer
    collective_offer_3 = educational_factories.CollectiveStockFactory(
        startDatetime=date_utils.get_naive_utc_now(),
        endDatetime=date_utils.get_naive_utc_now(),
        collectiveOffer__dateCreated=datetime.date.today() - datetime.timedelta(days=2),
        collectiveOffer__institution=institution_2,
        collectiveOffer__name="A Very Specific Name That Is Longer",
        collectiveOffer__formats=[
            EacFormat.FESTIVAL_SALON_CONGRES,
            EacFormat.PROJECTION_AUDIOVISUELLE,
        ],
        collectiveOffer__validation=offers_models.OfferValidationStatus.REJECTED,
        collectiveOffer__rejectionReason=educational_models.CollectiveOfferRejectionReason.WRONG_DATE,
        collectiveOffer__locationType=educational_models.CollectiveLocationType.ADDRESS,
        collectiveOffer__offererAddress=offerers_factories.OfferLocationFactory(
            address__postalCode="74000", address__departmentCode="74"
        ),
        price=20,
    ).collectiveOffer
    return collective_offer_1, collective_offer_2, collective_offer_3


class ListCollectiveOffersTest(GetEndpointHelper):
    endpoint = "backoffice.collective_offer.list_collective_offers"
    needed_permission = perm_models.Permissions.READ_OFFERS

    # - fetch session + user (1 query)
    # - fetch collective offers with joinedload including extra data (1 query)
    expected_num_queries = 2
    # - fetch collective bookings (selectinload)
    expected_num_queries_with_bookings = 3
    # - fetch providers (selectinload)
    expected_num_queries_with_provider = 3
    # - fetch both bookings and provider
    expected_num_queries_with_selects = 4

    def _get_query_args_by_id(self, id_: int) -> dict[str, str]:
        return {
            "search-0-search_field": "ID",
            "search-0-operator": "IN",
            "search-0-string": str(id_),
        }

    def test_list_collective_offers_without_filter(self, authenticated_client, collective_offers):
        with assert_num_queries(self.expected_num_queries - 1):
            response = authenticated_client.get(url_for(self.endpoint))
            assert response.status_code == 200

        assert html_parser.count_table_rows(response.data) == 0

    def test_list_collective_offers_by_id(self, authenticated_client, collective_offers):
        query_args = self._get_query_args_by_id(collective_offers[0].id)
        with assert_num_queries(self.expected_num_queries_with_selects):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert len(rows) == 1
        assert rows[0]["ID"] == str(collective_offers[0].id)
        assert rows[0]["Nom de l'offre"] == collective_offers[0].name
        assert rows[0]["Créateur de l'offre"] == collective_offers[0].author.full_name
        assert rows[0]["Formats"] == ", ".join([fmt.value for fmt in collective_offers[0].formats])
        assert rows[0]["État"] == "Validée"
        assert rows[0]["Date de création"] == (datetime.date.today() - datetime.timedelta(days=5)).strftime("%d/%m/%Y")
        assert rows[0]["Date de l'évènement"] == (datetime.date.today() + datetime.timedelta(days=1)).strftime(
            "%d/%m/%Y"
        )
        assert rows[0]["Tarif"] == "10,10 €"
        assert rows[0]["Formats"] == ", ".join([fmt.value for fmt in collective_offers[0].formats])
        assert rows[0]["Entité juridique"] == collective_offers[0].venue.managingOfferer.name
        assert rows[0]["Partenaire culturel"] == collective_offers[0].venue.name
        assert rows[0]["Ministère"] == "MENjs"
        first_year = educational_factories.get_educational_first_civil_year(
            collective_offers[0].collectiveStock.startDatetime
        )
        assert rows[0]["Année"] == f"{first_year}-{first_year + 1}"
        assert rows[0]["Partenaire technique"] == "Cinéma Provider"

    def test_list_collective_offers_without_fraud_permission(
        self,
        client,
        read_only_bo_user,
        collective_offers,
    ):
        user = offerers_factories.UserOffererFactory().user

        response = client.with_bo_session_auth(read_only_bo_user).get(
            url_for(self.endpoint, user_id=user.id, **self._get_query_args_by_id(collective_offers[0].id))
        )
        assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert "Règles de conformité" not in rows[0]
        assert "Ministère" in rows[0]
        assert "Année" in rows[0]

    def test_list_collective_offers_by_name(self, authenticated_client, collective_offers):
        query_args = {
            "search-0-search_field": "NAME",
            "search-0-operator": "CONTAINS",
            "search-0-string": collective_offers[1].name,
        }
        with assert_num_queries(self.expected_num_queries_with_bookings):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        rows = sorted(rows, key=lambda row: row["Nom de l'offre"])
        assert len(rows) == 2
        assert rows[0]["ID"] == str(collective_offers[1].id)
        assert rows[0]["Nom de l'offre"] == collective_offers[1].name
        assert rows[0]["Formats"] == ", ".join([fmt.value for fmt in collective_offers[1].formats])
        assert rows[0]["État"] == "Validée"
        assert rows[0]["Date de création"] == (datetime.date.today() - datetime.timedelta(days=5)).strftime("%d/%m/%Y")
        assert (
            rows[0]["Date de l'évènement"]
            == f"{(datetime.date.today() + datetime.timedelta(days=3)).strftime('%d/%m/%Y')} → {(datetime.date.today() + datetime.timedelta(days=24)).strftime('%d/%m/%Y')}"
        )
        assert rows[0]["Tarif"] == "11,00 €"
        assert rows[0]["Entité juridique"] == collective_offers[1].venue.managingOfferer.name
        assert rows[0]["Partenaire culturel"] == collective_offers[1].venue.name
        assert rows[0]["Ministère"] == "MENjs"
        first_year = educational_factories.get_educational_first_civil_year(
            date_utils.get_naive_utc_now() + datetime.timedelta(days=3)
        )
        assert rows[0]["Année"] == f"{first_year}-{first_year + 1}"

    def test_list_collective_offers_by_several_filters(self, authenticated_client, collective_offers):
        collective_offer = collective_offers[2]

        query_args = {
            "search-0-search_field": "NAME",
            "search-0-operator": "CONTAINS",
            "search-0-string": "specific name",
            "search-1-search_field": "FORMATS",
            "search-1-operator": "INTERSECTS",
            "search-1-formats": collective_offer.formats[0].name,
            "search-2-search_field": "VENUE",
            "search-2-operator": "IN",
            "search-2-venue": collective_offer.venueId,
        }

        with assert_num_queries(self.expected_num_queries_with_bookings + 1):  # +1 because of reloading selected venue
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {int(row["ID"]) for row in rows} == {collective_offers[2].id}

    def test_list_collective_offers_by_creation_date(self, authenticated_client, collective_offers):
        query_args = {
            "search-0-search_field": "CREATION_DATE",
            "search-0-operator": "DATE_TO",
            "search-0-date": (datetime.date.today() - datetime.timedelta(days=1)).isoformat(),
            "search-2-search_field": "CREATION_DATE",
            "search-2-operator": "DATE_FROM",
            "search-2-date": (datetime.date.today() - datetime.timedelta(days=3)).isoformat(),
        }
        with assert_num_queries(self.expected_num_queries_with_bookings):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {int(row["ID"]) for row in rows} == {collective_offers[2].id}

    def test_list_collective_offers_by_status_and_event_date(self, authenticated_client, collective_offers):
        query_args = {
            "search-0-search_field": "STATUS",
            "search-0-operator": "IN",
            "search-0-status": educational_models.CollectiveOfferDisplayedStatus.PUBLISHED.value,
            "search-2-search_field": "EVENT_DATE",
            "search-2-operator": "DATE_TO",
            "search-2-date": (datetime.date.today() + datetime.timedelta(days=2)).isoformat(),
        }

        with assert_num_queries(self.expected_num_queries_with_selects):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {int(row["ID"]) for row in rows} == {collective_offers[0].id}

    def test_list_collective_offers_without_sort_should_not_have_created_date_sort_link(
        self, authenticated_client, collective_offers
    ):
        query_args = self._get_query_args_by_id(collective_offers[0].id)
        with assert_num_queries(self.expected_num_queries_with_selects):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        assert "sort=dateCreated&amp;order=desc" not in str(response.data)

    def test_list_collective_offers_with_sort_should_have_created_date_sort_link(
        self, authenticated_client, collective_offers
    ):
        query_args = self._get_query_args_by_id(collective_offers[0].id) | {
            "sort": "dateCreated",
            "order": "asc",
            "q": "e",
        }

        with assert_num_queries(self.expected_num_queries_with_selects):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        assert "sort=dateCreated&amp;order=desc" in str(response.data)

    def test_list_collective_offers_with_and_sort_should_have_created_date_sort_link(
        self, authenticated_client, collective_offers
    ):
        query_args = {
            "sort": "dateCreated",
            "order": "asc",
            "search-0-search_field": "NAME",
            "search-0-operator": "NAME_EQUALS",
            "search-0-string": "A Very Specific Name",
        }

        with assert_num_queries(self.expected_num_queries_with_bookings):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        expected_url = (
            "/pro/collective-offer?sort=dateCreated&amp;order=desc&amp;search-0-search_field=NAME&amp;"
            "search-0-operator=NAME_EQUALS&amp;search-0-string=A+Very+Specific+Name"
        )
        assert expected_url in str(response.data)

    @pytest.mark.parametrize(
        "operator,valid_date,not_valid_date",
        [
            (
                "DATE_FROM",
                date_utils.get_naive_utc_now() + datetime.timedelta(days=1),
                date_utils.get_naive_utc_now() - datetime.timedelta(days=1),
            ),
            (
                "DATE_TO",
                date_utils.get_naive_utc_now() - datetime.timedelta(days=1),
                date_utils.get_naive_utc_now() + datetime.timedelta(days=1),
            ),
        ],
    )
    def test_list_collective_offers_with_booking_limit_date_filter(
        self, authenticated_client, operator, valid_date, not_valid_date
    ):
        should_be_displayed_offer = educational_factories.CollectiveStockFactory(
            bookingLimitDatetime=valid_date
        ).collectiveOffer
        educational_factories.CollectiveStockFactory(bookingLimitDatetime=not_valid_date)

        query_args = {
            "order": "asc",
            "search-0-search_field": "BOOKING_LIMIT_DATE",
            "search-0-operator": operator,
            "search-0-date": datetime.date.today(),
        }

        with assert_num_queries(self.expected_num_queries_with_bookings):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert len(rows) == 1
        assert rows[0]["ID"] == str(should_be_displayed_offer.id)

    def test_list_collective_offers_by_event_date(self, authenticated_client):
        educational_factories.CollectiveStockFactory(startDatetime=datetime.date.today() + datetime.timedelta(days=1))
        stock = educational_factories.CollectiveStockFactory(startDatetime=datetime.date.today())
        educational_factories.CollectiveStockFactory(startDatetime=datetime.date.today() - datetime.timedelta(days=1))

        query_args = {
            "search-2-search_field": "EVENT_DATE",
            "search-2-operator": "DATE_EQUALS",
            "search-2-date": datetime.date.today().isoformat(),
        }
        with assert_num_queries(self.expected_num_queries_with_bookings):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {int(row["ID"]) for row in rows} == {stock.collectiveOffer.id}

    def test_list_collective_offers_by_event_date_gte_only(self, authenticated_client, collective_offers):
        # Query investigated for performance issue in PC-23801
        query_args = {
            "limit": "100",
            "search-0-search_field": "EVENT_DATE",
            "search-0-operator": "DATE_FROM",
            "search-0-status": educational_models.CollectiveOfferDisplayedStatus.PUBLISHED.value,
            "search-0-integer": "",
            "search-0-string": "",
            "search-0-date": (datetime.date.today() + datetime.timedelta(days=2)).isoformat(),
        }

        with assert_num_queries(self.expected_num_queries_with_bookings):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {int(row["ID"]) for row in rows} == {collective_offers[1].id}

    @pytest.mark.parametrize(
        "operator,formats,expected_offer_indexes,expected_queries",
        [
            ("INTERSECTS", [EacFormat.ATELIER_DE_PRATIQUE], [0], expected_num_queries_with_selects),
            (
                "INTERSECTS",
                [EacFormat.ATELIER_DE_PRATIQUE, EacFormat.PROJECTION_AUDIOVISUELLE],
                [0, 1, 2],
                expected_num_queries_with_selects,
            ),
            (
                "INTERSECTS",
                [EacFormat.FESTIVAL_SALON_CONGRES, EacFormat.PROJECTION_AUDIOVISUELLE],
                [1, 2],
                expected_num_queries_with_bookings,
            ),
            ("NOT_INTERSECTS", [EacFormat.PROJECTION_AUDIOVISUELLE], [0], expected_num_queries_with_selects),
            (
                "NOT_INTERSECTS",
                [EacFormat.ATELIER_DE_PRATIQUE, EacFormat.PROJECTION_AUDIOVISUELLE],
                [],
                expected_num_queries,
            ),
        ],
    )
    def test_list_collective_offers_by_formats(
        self, authenticated_client, collective_offers, operator, formats, expected_offer_indexes, expected_queries
    ):
        query_args = {
            "search-3-search_field": "FORMATS",
            "search-3-operator": operator,
            "search-3-formats": [format.name for format in formats],
        }

        with assert_num_queries(expected_queries):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {int(row["ID"]) for row in rows} == {collective_offers[index].id for index in expected_offer_indexes}

    def test_list_collective_offers_by_price(self, authenticated_client, collective_offers):
        query_args = {
            "search-3-search_field": "PRICE",
            "search-3-operator": "GREATER_THAN_OR_EQUAL_TO",
            "search-3-price": 12.20,
        }

        with assert_num_queries(self.expected_num_queries_with_bookings):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert len(rows) == 1
        assert rows[0]["ID"] == str(collective_offers[2].id)

    def test_list_collective_offers_by_price_no_offer_found(self, authenticated_client, collective_offers):
        query_args = {
            "search-3-search_field": "PRICE",
            "search-3-operator": "GREATER_THAN_OR_EQUAL_TO",
            "search-3-price": 21.20,
        }

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert len(rows) == 0

    def test_list_free_collective_offers(self, authenticated_client):
        free_collective_offer = educational_factories.CollectiveStockFactory(price=0).collectiveOffer
        offers_factories.StockFactory(price=0.1)

        query_args = {
            "search-0-search_field": "PRICE",
            "search-0-operator": "EQUALS",
            "search-0-price": 0,
        }
        with assert_num_queries(self.expected_num_queries_with_bookings):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert len(rows) == 1
        assert rows[0]["ID"] == str(free_collective_offer.id)

    def test_list_offers_by_in_and_not_in_formats(self, authenticated_client, collective_offers):
        query_args = {
            "search-0-search_field": "FORMATS",
            "search-0-operator": "INTERSECTS",
            "search-0-formats": [EacFormat.PROJECTION_AUDIOVISUELLE.name],
            "search-2-search_field": "FORMATS",
            "search-2-operator": "NOT_INTERSECTS",
            "search-2-formats": [EacFormat.FESTIVAL_SALON_CONGRES.name],
        }
        with assert_num_queries(self.expected_num_queries_with_bookings):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {int(row["ID"]) for row in rows} == {collective_offers[1].id}

    def test_list_offers_by_institution(self, authenticated_client, collective_offers):
        institution_id = collective_offers[0].institutionId
        query_args = {
            "search-3-search_field": "INSTITUTION",
            "search-3-operator": "IN",
            "search-3-institution": institution_id,
        }
        with assert_num_queries(
            self.expected_num_queries_with_selects + 1
        ):  # +1 because of reloading selected institution in the form
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {int(row["ID"]) for row in rows} == {collective_offers[0].id, collective_offers[1].id}

    def test_list_offers_by_institution_department(self, authenticated_client, collective_offers):
        query_args = {
            "search-1-search_field": "INSTITUTION_DEPT",
            "search-1-operator": "IN",
            "search-1-department": "976",
        }
        with assert_num_queries(self.expected_num_queries_with_bookings):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {int(row["ID"]) for row in rows} == {collective_offers[2].id}

    def test_list_offers_by_institution_department_in_corsica(self, authenticated_client, collective_offers):
        query_args = {
            "search-1-search_field": "INSTITUTION_DEPT",
            "search-1-operator": "IN",
            "search-1-department": "2A",
        }
        with assert_num_queries(self.expected_num_queries_with_selects):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {int(row["ID"]) for row in rows} == {collective_offers[0].id, collective_offers[1].id}

    @pytest.mark.parametrize(
        "ministry,expected_indexes,expected_queries",
        [
            ("EDUCATION_NATIONALE", [0, 1], expected_num_queries_with_selects),
            ("MER", [2], expected_num_queries_with_bookings),
            ("AGRICULTURE", [], expected_num_queries),
        ],
    )
    def test_list_offers_by_ministry(
        self, authenticated_client, collective_offers, ministry, expected_indexes, expected_queries
    ):
        query_args = {
            "search-1-search_field": "MINISTRY",
            "search-1-operator": "IN",
            "search-1-ministry": ministry,
        }
        with assert_num_queries(expected_queries):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {int(row["ID"]) for row in rows} == {
            collective_offers[expected_index].id for expected_index in expected_indexes
        }

    @pytest.mark.parametrize(
        "value,expected_indexes,check_ministry,has_provider",
        [
            ("false", [0, 1, 2, 4, 5], lambda ministry: "Marseille en grand" not in ministry, True),
            ("true", [3], lambda ministry: ministry == "MENjs Marseille en grand", False),
        ],
    )
    def test_list_offers_by_meg(
        self, authenticated_client, collective_offers, value, expected_indexes, check_ministry, has_provider
    ):
        # MEG program created in schema_init.sql
        meg_program = (
            db.session.query(educational_models.EducationalInstitutionProgram)
            .filter_by(name=educational_models.PROGRAM_MARSEILLE_EN_GRAND)
            .one()
        )
        other_program = educational_factories.EducationalInstitutionProgramFactory(name="other")
        meg_educational_institution = educational_factories.EducationalInstitutionFactory(
            programAssociations=[
                educational_factories.EducationalInstitutionProgramAssociationFactory(program=meg_program)
            ]
        )
        other_educational_institution = educational_factories.EducationalInstitutionFactory(
            programAssociations=[
                educational_factories.EducationalInstitutionProgramAssociationFactory(program=other_program)
            ]
        )
        one_year_ago = date_utils.get_naive_utc_now() - datetime.timedelta(days=365)
        two_years_ago = date_utils.get_naive_utc_now() - datetime.timedelta(days=365 * 2)
        leaving_meg_educational_institution = educational_factories.EducationalInstitutionFactory(
            programAssociations=[
                educational_factories.EducationalInstitutionProgramAssociationFactory(
                    program=meg_program, timespan=db_utils.make_timerange(start=two_years_ago, end=one_year_ago)
                )
            ]
        )

        meg_offer = educational_factories.CollectiveStockFactory(
            collectiveOffer__institution=meg_educational_institution
        ).collectiveOffer
        other_offer = educational_factories.CollectiveStockFactory(
            collectiveOffer__institution=other_educational_institution
        ).collectiveOffer
        leaving_meg_offer = educational_factories.CollectiveStockFactory(
            collectiveOffer__institution=leaving_meg_educational_institution
        ).collectiveOffer

        # educational year created in collective_offers_fixture
        educational_year = (
            db.session.query(educational_models.EducationalYear)
            .filter(
                educational_models.EducationalYear.beginningDate <= meg_offer.collectiveStock.startDatetime,
                meg_offer.collectiveStock.startDatetime <= educational_models.EducationalYear.expirationDate,
            )
            .one()
        )
        educational_factories.EducationalDepositFactory(
            educationalInstitution=meg_educational_institution, educationalYear=educational_year
        )
        educational_factories.EducationalDepositFactory(
            educationalInstitution=other_educational_institution, educationalYear=educational_year
        )
        educational_factories.EducationalDepositFactory(
            educationalInstitution=leaving_meg_educational_institution, educationalYear=educational_year
        )

        all_offers = list(collective_offers) + [meg_offer, leaving_meg_offer, other_offer]

        query_args = {
            "search-1-search_field": "MEG",
            "search-1-operator": "NULLABLE",
            "search-1-boolean": value,
        }
        with assert_num_queries(
            self.expected_num_queries_with_selects if has_provider else self.expected_num_queries_with_bookings
        ):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {int(row["ID"]) for row in rows} == {
            all_offers[expected_index].id for expected_index in expected_indexes
        }
        for row in rows:
            assert check_ministry(row["Ministère"])

    def test_list_collective_offers_by_department(self, authenticated_client, collective_offers):
        query_args = {
            "search-3-search_field": "DEPARTMENT",
            "search-3-operator": "IN",
            "search-3-department": ["74", "47", "971"],
        }

        with assert_num_queries(self.expected_num_queries_with_selects):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {int(row["ID"]) for row in rows} == {collective_offers[0].id, collective_offers[2].id}

    def test_list_collective_offers_by_region(self, authenticated_client, collective_offers):
        query_args = {
            "search-0-search_field": "REGION",
            "search-0-operator": "IN",
            "search-0-region": ["La Réunion", "Auvergne-Rhône-Alpes"],
        }
        with assert_num_queries(self.expected_num_queries_with_bookings):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {int(row["ID"]) for row in rows} == {collective_offers[1].id, collective_offers[2].id}

    def test_list_collective_offers_by_venue(self, authenticated_client, collective_offers):
        venue_id = collective_offers[1].venueId
        query_args = {
            "search-3-search_field": "VENUE",
            "search-3-operator": "IN",
            "search-3-venue": venue_id,
        }
        # +1 because of reloading selected venue in the form
        with assert_num_queries(self.expected_num_queries_with_bookings + 1):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {int(row["ID"]) for row in rows} == {collective_offers[1].id}

    def test_list_collective_offers_by_status(self, authenticated_client, collective_offers):
        offer = educational_factories.ReimbursedCollectiveOfferFactory()

        query_args = {
            "search-0-search_field": "STATUS",
            "search-0-operator": "IN",
            "search-0-status": educational_models.CollectiveOfferDisplayedStatus.REIMBURSED.value,
        }
        with assert_num_queries(self.expected_num_queries_with_bookings):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {int(row["ID"]) for row in rows} == {offer.id}
        assert rows[0]["État"] == "Validée"

    def test_list_collective_offers_by_each_status(self, authenticated_client):
        offer_by_status = {}
        for status in educational_models.CollectiveOfferDisplayedStatus:
            offer = educational_factories.create_collective_offer_by_status(status)
            offer_by_status[status] = offer

        status_values = set(educational_models.CollectiveOfferDisplayedStatus) - {
            educational_models.CollectiveOfferDisplayedStatus.HIDDEN
        }
        for status in status_values:
            query_args = {
                "search-0-search_field": "STATUS",
                "search-0-operator": "IN",
                "search-0-status": status.value,
            }
            offer = offer_by_status[status]
            num_queries = (
                self.expected_num_queries_with_bookings if offer.collectiveStock else self.expected_num_queries
            )
            with assert_num_queries(num_queries):
                response = authenticated_client.get(url_for(self.endpoint, **query_args))
                assert response.status_code == 200

            rows = html_parser.extract_table_rows(response.data)
            assert len(rows) == 1
            assert int(rows[0]["ID"]) == offer.id
            assert rows[0]["Statut"] == educational_utils.format_collective_offer_displayed_status(status)

    def test_list_collective_offers_status_not_in(self, authenticated_client):
        offer_by_status = {}
        for status in educational_models.CollectiveOfferDisplayedStatus:
            offer = educational_factories.create_collective_offer_by_status(status)
            offer_by_status[status] = offer

        query_args = {
            "search-0-search_field": "STATUS",
            "search-0-operator": "NOT_IN",
            "search-0-status": [
                educational_models.CollectiveOfferDisplayedStatus.PUBLISHED.value,
                educational_models.CollectiveOfferDisplayedStatus.EXPIRED.value,
            ],
        }
        with assert_num_queries(self.expected_num_queries_with_bookings):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        expected_offers = [
            offer
            for status, offer in offer_by_status.items()
            if status
            not in (
                educational_models.CollectiveOfferDisplayedStatus.PUBLISHED,
                educational_models.CollectiveOfferDisplayedStatus.EXPIRED,
                educational_models.CollectiveOfferDisplayedStatus.HIDDEN,
            )
        ]
        rows = html_parser.extract_table_rows(response.data)
        assert len(rows) == len(expected_offers)
        assert {int(row["ID"]) for row in rows} == {offer.id for offer in expected_offers}

    def test_list_collective_offers_by_offerer(self, authenticated_client, collective_offers):
        offerer_id = collective_offers[1].venue.managingOffererId
        query_args = {
            "search-3-search_field": "OFFERER",
            "search-3-operator": "IN",
            "search-3-offerer": offerer_id,
        }
        # +1 because of reloading selected offerer in the form
        with assert_num_queries(self.expected_num_queries_with_bookings + 1):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {int(row["ID"]) for row in rows} == {collective_offers[1].id}

    def test_list_collective_offers_by_validation(self, authenticated_client, collective_offers):
        status = collective_offers[2].validation
        query_args = {
            "search-3-search_field": "VALIDATION",
            "search-3-operator": "IN",
            "search-3-validation": status.value,
        }
        with assert_num_queries(self.expected_num_queries_with_bookings):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {int(row["ID"]) for row in rows} == {collective_offers[2].id}
        assert rows[0]["État"] == "Rejetée Date erronée"

    def test_list_collective_offers_by_instructor(self, authenticated_client):
        instructor = users_factories.UserFactory()
        instructor_id = instructor.id
        instructor_offer = educational_factories.CollectiveOfferFactory(instructor=instructor)
        educational_factories.CollectiveOfferFactory()

        query_args = {
            "search-0-search_field": "INSTRUCTOR",
            "search-0-operator": "IN",
            "search-0-instructor": instructor_id,
        }
        # +1 because of reloading selected instructor in the form
        with assert_num_queries(self.expected_num_queries + 1):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert len(rows) == 1
        assert rows[0]["ID"] == str(instructor_offer.id)
        assert rows[0]["Responsable"] == instructor.full_name

    def test_list_offers_without_instructor(self, authenticated_client):
        instructor = users_factories.UserFactory()
        instructor_id = instructor.id
        educational_factories.CollectiveOfferFactory(instructor=instructor)
        other_instructor_offer = educational_factories.CollectiveOfferFactory(instructor=users_factories.UserFactory())
        instructorless_offer = educational_factories.CollectiveOfferFactory()

        query_args = {
            "search-0-search_field": "INSTRUCTOR",
            "search-0-operator": "NOT_IN",
            "search-0-instructor": instructor_id,
        }
        # +1 because of reloading selected instructor in the form
        with assert_num_queries(self.expected_num_queries + 1):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert len(rows) == 2
        assert {row["ID"] for row in rows} == {str(other_instructor_offer.id), str(instructorless_offer.id)}

    def test_list_collective_offers_by_four_filters(self, authenticated_client, collective_offers):
        venue_id = collective_offers[2].venueId

        query_args = {
            "search-0-search_field": "INSTITUTION",
            "search-0-operator": "NOT_IN",
            "search-0-institution": collective_offers[0].institutionId,
            "search-1-search_field": "FORMATS",
            "search-1-operator": "INTERSECTS",
            "search-1-formats": [EacFormat.PROJECTION_AUDIOVISUELLE.name],
            "search-2-search_field": "DEPARTMENT",
            "search-2-operator": "IN",
            "search-2-department": "74",
            "search-3-search_field": "VENUE",
            "search-3-operator": "IN",
            "search-3-venue": venue_id,
        }
        # +2 because of reloading selected criterion and venue
        with assert_num_queries(self.expected_num_queries_with_bookings + 2):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {int(row["ID"]) for row in rows} == {collective_offers[2].id}

    @pytest.mark.parametrize(
        "order,expected_list",
        [
            ("", ["Offre collective 4", "Offre collective 3", "Offre collective 2", "Offre collective 1"]),
            ("asc", ["Offre collective 4", "Offre collective 3", "Offre collective 2", "Offre collective 1"]),
            ("desc", ["Offre collective 1", "Offre collective 2", "Offre collective 3", "Offre collective 4"]),
        ],
    )
    def test_list_collective_offers_pending_from_validated_offerers_sorted_by_date(
        self, authenticated_client, order, expected_list
    ):
        # test results when clicking on pending offers link (home page)
        educational_factories.CollectiveOfferFactory(
            validation=offers_models.OfferValidationStatus.PENDING,
            venue__managingOfferer=offerers_factories.NewOffererFactory(),
        )

        validated_venue = offerers_factories.VenueFactory()
        for days_ago in (2, 4, 1, 3):
            educational_factories.CollectiveOfferFactory(
                name=f"Offre collective {days_ago}",
                dateCreated=date_utils.get_naive_utc_now() - datetime.timedelta(days=days_ago),
                validation=offers_models.OfferValidationStatus.PENDING,
                venue=validated_venue,
            )

        query_args = {
            "sort": "dateCreated",
            "order": order,
            "search-3-search_field": "VALIDATION",
            "search-3-operator": "IN",
            "search-3-validation": offers_models.OfferValidationStatus.PENDING.value,
            "search-2-search_field": "VALIDATED_OFFERER",
            "search-2-operator": "EQUALS",
            "search-2-boolean": "true",
        }

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        # must be sorted, older first
        rows = html_parser.extract_table_rows(response.data)
        assert [row["Nom de l'offre"] for row in rows] == expected_list

    def test_list_collective_offers_with_flagging_rules(self, authenticated_client):
        rule_1 = offers_factories.OfferValidationRuleFactory(name="Règle magique")
        rule_2 = offers_factories.OfferValidationRuleFactory(name="Règle moldue")
        educational_factories.CollectiveOfferFactory(
            validation=offers_models.OfferValidationStatus.PENDING, flaggingValidationRules=[rule_1, rule_2]
        )

        query_args = {
            "search-0-search_field": "VALIDATION",
            "search-0-operator": "IN",
            "search-0-validation": offers_models.OfferValidationStatus.PENDING.value,
        }

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(
                url_for(
                    self.endpoint,
                    **query_args,
                )
            )
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert rows[0]["Règles de conformité"] == f"{rule_1.name}, {rule_2.name}"

    # === Error cases ===

    def test_list_offers_by_invalid_field(self, authenticated_client):
        query_args = {
            "search-0-search_field": "FARMOTS",
            "search-0-operator": "INTERSECTS",
            "search-0-formats": [EacFormat.PROJECTION_AUDIOVISUELLE.name],
        }
        with assert_num_queries(2):  # only session + rollback
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 400

        assert html_parser.extract_alert(response.data) == "Le filtre FARMOTS est invalide."

    def test_list_offers_by_invalid_operand(self, authenticated_client):
        query_args = {
            "search-0-search_field": "REGION",
            "search-0-operator": "EQUALS",
            "search-0-region": "Bretagne",
        }
        with assert_num_queries(2):  # only session + rollback
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 400

        assert (
            html_parser.extract_alert(response.data)
            == "L'opérateur « est égal à » n'est pas supporté par le filtre Région de l'offre."
        )

    @pytest.mark.parametrize(
        "search_field,operator,operand",
        [
            ("PRICE", "EQUALS", "price"),
            ("ID", "EQUALS", "string"),
            ("FORMATS", "INTERSECTS", "formats"),
            ("REGION", "IN", "region"),
        ],
    )
    def test_list_offers_by_empty_field(self, authenticated_client, search_field, operator, operand):
        query_args = {
            "search-0-search_field": search_field,
            "search-0-operator": operator,
            f"search-0-{operand}": "",
        }
        with assert_num_queries(2):  # only session + rollback
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 400

        assert "est vide" in html_parser.extract_alert(response.data)

    def test_list_offers_by_formats_and_missing_date(self, authenticated_client):
        query_args = {
            "search-0-search_field": "FORMATS",
            "search-0-operator": "INTERSECTS",
            "search-0-formats": [EacFormat.PROJECTION_AUDIOVISUELLE.name],
            "search-2-search_field": "CREATION_DATE",
            "search-2-operator": "DATE_FROM",
            "search-4-search_field": "BOOKING_LIMIT_DATE",
            "search-4-operator": "DATE_TO",
        }
        with assert_num_queries(2):  # only session + rollback
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 400

        assert (
            html_parser.extract_alert(response.data)
            == "Le filtre « Date de création » est vide. Le filtre « Date limite de réservation » est vide."
        )

    def test_list_offers_by_invalid_format(self, authenticated_client):
        query_args = {
            "search-0-search_field": "ID",
            "search-0-operator": "EQUALS",
            "search-0-string": "12, 34, A",
        }
        with assert_num_queries(2):  # only session + rollback
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 400

    def test_list_offers_with_offerer_confidence_rule(self, client, pro_fraud_admin):
        rule = offerers_factories.ManualReviewOffererConfidenceRuleFactory(offerer__name="Offerer")
        collective_offer = educational_factories.CollectiveOfferFactory(
            venue__managingOfferer=rule.offerer, venue__name="Venue"
        )

        client = client.with_bo_session_auth(pro_fraud_admin)
        query_args = self._get_query_args_by_id(collective_offer.id)
        with assert_num_queries(self.expected_num_queries):
            response = client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert rows[0]["Entité juridique"] == "Offerer Revue manuelle"
        assert rows[0]["Partenaire culturel"] == "Venue"

    def test_list_offers_with_venue_confidence_rule(self, client, pro_fraud_admin):
        rule = offerers_factories.ManualReviewVenueConfidenceRuleFactory(
            venue__name="Venue", venue__managingOfferer__name="Offerer"
        )
        collective_offer = educational_factories.CollectiveOfferFactory(venue=rule.venue)

        client = client.with_bo_session_auth(pro_fraud_admin)
        query_args = self._get_query_args_by_id(collective_offer.id)
        with assert_num_queries(self.expected_num_queries):
            response = client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert rows[0]["Entité juridique"] == "Offerer"
        assert rows[0]["Partenaire culturel"] == "Venue Revue manuelle"

    def test_list_collective_offers_with_top_acteur_offerer(self, client, pro_fraud_admin):
        top_acteur_tag = offerers_factories.OffererTagFactory(
            name=offerers_constants.TOP_ACTEUR_TAG_NAME, label="Top Acteur"
        )
        other_tag = offerers_factories.OffererTagFactory(name="test", label="Test")
        educational_factories.CollectiveOfferFactory()
        educational_factories.CollectiveOfferFactory(
            venue__managingOfferer__tags=[other_tag],
        )
        educational_factories.CollectiveOfferFactory(
            venue__managingOfferer__name="Offerer",
            venue__managingOfferer__tags=[top_acteur_tag, other_tag],
        )

        client = client.with_bo_session_auth(pro_fraud_admin)
        query_args = {
            "search-0-search_field": "TOP_ACTEUR",
            "search-0-operator": "NULLABLE",
            "search-0-string": "true",
        }
        with assert_num_queries(self.expected_num_queries):
            response = client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert len(rows) == 1
        assert rows[0]["Entité juridique"] == "Offerer Top Acteur"

    def test_list_collective_offers_has_provider(self, authenticated_client):
        provider = providers_factories.ProviderFactory()
        educational_factories.CollectiveOfferFactory(name="good", provider=provider)
        educational_factories.CollectiveOfferFactory(name="bad")
        query_args = {
            "search-0-search_field": "SYNCHRONIZED",
            "search-0-operator": "NULLABLE",
            "search-0-boolean": "true",
        }
        with assert_num_queries(self.expected_num_queries_with_provider):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert len(rows) == 1
        assert rows[0]["Nom de l'offre"] == "good"

    def test_list_collective_offers_has_no_provider(self, authenticated_client):
        provider = providers_factories.ProviderFactory()
        educational_factories.CollectiveOfferFactory(name="bad", provider=provider)
        educational_factories.CollectiveOfferFactory(name="good")
        query_args = {
            "search-0-search_field": "SYNCHRONIZED",
            "search-0-operator": "NULLABLE",
            "search-0-boolean": "false",
        }
        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url_for(self.endpoint, **query_args))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert len(rows) == 1
        assert rows[0]["Nom de l'offre"] == "good"


class ValidateCollectiveOfferTest(PostEndpointHelper):
    endpoint = "backoffice.collective_offer.validate_collective_offer"
    endpoint_kwargs = {"collective_offer_id": 1}
    needed_permission = perm_models.Permissions.PRO_FRAUD_ACTIONS

    def test_validate_collective_offer(self, legit_user, authenticated_client):
        collective_offer_to_validate = educational_factories.CollectiveOfferFactory(
            validation=OfferValidationStatus.PENDING, instructor=users_factories.UserFactory()
        )

        response = self.post_to_endpoint(authenticated_client, collective_offer_id=collective_offer_to_validate.id)
        assert response.status_code == 303

        expected_url = url_for("backoffice.collective_offer.list_collective_offers")
        assert response.location == expected_url

        collective_offer_list_url = url_for(
            "backoffice.collective_offer.list_collective_offers",
            q=collective_offer_to_validate.id,
        )
        response = authenticated_client.get(collective_offer_list_url)
        assert response.status_code == 200

        assert collective_offer_to_validate.isActive is True
        assert collective_offer_to_validate.validation == OfferValidationStatus.APPROVED
        assert collective_offer_to_validate.lastValidationType == OfferValidationType.MANUAL
        assert collective_offer_to_validate.instructor is None

    def test_validate_collective_offer_with_htmx(self, legit_user, authenticated_client):
        collective_offer_to_validate = educational_factories.CollectiveOfferFactory(
            validation=OfferValidationStatus.PENDING
        )

        response = self.post_to_endpoint(
            authenticated_client,
            collective_offer_id=collective_offer_to_validate.id,
            headers={"hx-request": "true"},
        )
        assert response.status_code == 200
        cells = html_parser.extract_plain_row(
            response.data,
            id=f"collective-offer-row-{collective_offer_to_validate.id}",
        )
        assert cells[2] == str(collective_offer_to_validate.id)
        assert cells[7] == "Validée"

    @pytest.mark.usefixtures("clean_database")
    def test_validate_collective_offer_with_institution_validated(self, legit_user, authenticated_client):
        collective_offer_to_validate = educational_factories.UnderReviewCollectiveOfferFactory()

        response = self.post_to_endpoint(authenticated_client, collective_offer_id=collective_offer_to_validate.id)
        assert response.status_code == 303
        assert educational_testing.adage_requests[0].keys() == {"url", "sent_data"}

        expected_url = url_for("backoffice.collective_offer.list_collective_offers")
        assert response.location == expected_url

        collective_offer_list_url = url_for(
            "backoffice.collective_offer.list_collective_offers",
            q=collective_offer_to_validate.id,
        )
        response = authenticated_client.get(collective_offer_list_url)
        assert response.status_code == 200

        assert collective_offer_to_validate.isActive is True
        assert collective_offer_to_validate.validation == OfferValidationStatus.APPROVED
        assert collective_offer_to_validate.lastValidationType == OfferValidationType.MANUAL

    @pytest.mark.settings(
        ADAGE_API_URL="https://adage_base_url",
        ADAGE_BACKEND="AdageHttpClient",
    )
    @pytest.mark.usefixtures("clean_database")
    def test_validate_collective_offer_with_institution_invalid_email_validated(
        self, legit_user, authenticated_client, requests_mock, caplog
    ):
        collective_offer_to_validate = educational_factories.UnderReviewCollectiveOfferFactory()

        adage_json = {
            "type": "http://www.w3.org/Protocols/rfc2616/rfc2616-sec10.html",
            "title": "Error",
            "status": 450,
            "detail": "EMAIL_ADRESS_INCORRECT",
        }
        endpoint = requests_mock.post("https://adage_base_url/v1/offre-assoc", status_code=450, json=adage_json)

        with caplog.at_level(logging.ERROR):
            response = self.post_to_endpoint(authenticated_client, collective_offer_id=collective_offer_to_validate.id)
        assert response.status_code == 303

        expected_url = url_for("backoffice.collective_offer.list_collective_offers")
        assert response.location == expected_url

        collective_offer_list_url = url_for(
            "backoffice.collective_offer.list_collective_offers",
            q=collective_offer_to_validate.id,
        )
        response = authenticated_client.get(collective_offer_list_url)
        assert response.status_code == 200

        assert endpoint.called
        assert collective_offer_to_validate.isActive is True
        assert collective_offer_to_validate.validation == OfferValidationStatus.APPROVED
        assert collective_offer_to_validate.lastValidationType == OfferValidationType.MANUAL

        assert len(caplog.records) == 1
        assert caplog.records[0].message == "Error on Adage notify when validating collective offer"
        assert caplog.records[0].extra["status_code"] == 450
        assert caplog.records[0].extra["collective_offer_id"] == collective_offer_to_validate.id

    @pytest.mark.settings(
        ADAGE_API_URL="https://adage_base_url",
        ADAGE_BACKEND="AdageHttpClient",
    )
    @pytest.mark.usefixtures("clean_database")
    def test_validate_collective_offer_with_institution_500_validated(
        self, legit_user, authenticated_client, requests_mock, caplog
    ):
        collective_offer_to_validate = educational_factories.UnderReviewCollectiveOfferFactory()

        adage_json = {
            "type": "http://www.w3.org/Protocols/rfc2616/rfc2616-sec10.html",
            "title": "Error",
            "status": 500,
            "detail": "ERROR",
        }
        endpoint = requests_mock.post("https://adage_base_url/v1/offre-assoc", status_code=500, json=adage_json)

        with caplog.at_level(logging.ERROR):
            response = self.post_to_endpoint(authenticated_client, collective_offer_id=collective_offer_to_validate.id)
        assert response.status_code == 303

        expected_url = url_for("backoffice.collective_offer.list_collective_offers")
        assert response.location == expected_url

        collective_offer_list_url = url_for(
            "backoffice.collective_offer.list_collective_offers",
            q=collective_offer_to_validate.id,
        )
        response = authenticated_client.get(collective_offer_list_url)
        assert response.status_code == 200

        assert endpoint.called
        assert collective_offer_to_validate.isActive is True
        assert collective_offer_to_validate.validation == OfferValidationStatus.APPROVED
        assert collective_offer_to_validate.lastValidationType == OfferValidationType.MANUAL

        assert len(caplog.records) == 1
        assert caplog.records[0].message == "Error on Adage notify when validating collective offer"
        assert caplog.records[0].extra["status_code"] == 500
        assert caplog.records[0].extra["collective_offer_id"] == collective_offer_to_validate.id

    @pytest.mark.settings(
        ADAGE_API_URL="https://adage_base_url",
        ADAGE_BACKEND="AdageHttpClient",
    )
    @pytest.mark.usefixtures("clean_database")
    def test_validate_collective_offer_adage_timeout_validated(
        self, legit_user, authenticated_client, requests_mock, caplog
    ):
        collective_offer = educational_factories.UnderReviewCollectiveOfferFactory()

        endpoint = requests_mock.post("https://adage_base_url/v1/offre-assoc", exc=requests_exceptions.ReadTimeout)

        with caplog.at_level(logging.ERROR):
            response = self.post_to_endpoint(
                authenticated_client, collective_offer_id=collective_offer.id, follow_redirects=True
            )
        assert response.status_code == 200

        assert (
            html_parser.extract_alert(response.data)
            == f"Offre validée mais erreur lors de la notification à ADAGE pour l'offre {collective_offer.id} : Cannot establish connection to omogen api"
        )

        assert endpoint.called

        db.session.refresh(collective_offer)
        assert collective_offer.isActive is True
        assert collective_offer.validation == OfferValidationStatus.APPROVED
        assert collective_offer.lastValidationType is OfferValidationType.MANUAL

        assert len(caplog.records) == 1
        assert caplog.records[0].message == "Error on Adage notify when validating collective offer"
        assert caplog.records[0].extra["status_code"] == 502
        assert caplog.records[0].extra["collective_offer_id"] == collective_offer.id

    def test_cant_validate_non_pending_offer(self, legit_user, authenticated_client):
        collective_offer_to_validate = educational_factories.CollectiveOfferFactory(
            validation=OfferValidationStatus.REJECTED
        )

        response = self.post_to_endpoint(authenticated_client, collective_offer_id=collective_offer_to_validate.id)
        assert response.status_code == 303

        expected_url = url_for("backoffice.collective_offer.list_collective_offers")
        assert response.location == expected_url

        collective_offer_list_url = url_for(
            "backoffice.collective_offer.list_collective_offers",
            q=collective_offer_to_validate.id,
        )
        response = authenticated_client.get(collective_offer_list_url)

        assert response.status_code == 200
        assert (
            html_parser.extract_alert(response.data) == "Seules les offres collectives en attente peuvent être validées"
        )
        db.session.refresh(collective_offer_to_validate)
        assert collective_offer_to_validate.validation == OfferValidationStatus.REJECTED


class ValidateCollectiveOfferFormTest(GetEndpointHelper):
    endpoint = "backoffice.collective_offer.get_validate_collective_offer_form"
    endpoint_kwargs = {"collective_offer_id": 1}
    needed_permission = perm_models.Permissions.PRO_FRAUD_ACTIONS

    def test_get_validate_form_test(self, legit_user, authenticated_client):
        collective_offer = educational_factories.CollectiveOfferFactory()

        form_url = url_for(self.endpoint, collective_offer_id=collective_offer.id)

        with assert_num_queries(2):  # session + collective offer
            response = authenticated_client.get(form_url)
            assert response.status_code == 200


class RejectCollectiveOfferTest(PostEndpointHelper):
    endpoint = "backoffice.collective_offer.reject_collective_offer"
    endpoint_kwargs = {"collective_offer_id": 1}
    needed_permission = perm_models.Permissions.PRO_FRAUD_ACTIONS

    def test_reject_collective_offer(self, legit_user, authenticated_client):
        collective_offer_to_reject = educational_factories.CollectiveOfferFactory(
            validation=OfferValidationStatus.PENDING, instructor=users_factories.UserFactory()
        )

        response = self.post_to_endpoint(
            authenticated_client,
            collective_offer_id=collective_offer_to_reject.id,
            form={"reason": educational_models.CollectiveOfferRejectionReason.WRONG_PRICE.value},
        )
        assert response.status_code == 303

        expected_url = url_for("backoffice.collective_offer.list_collective_offers")
        assert response.location == expected_url

        collective_offer_list_url = url_for(
            "backoffice.collective_offer.list_collective_offers", q=collective_offer_to_reject.id
        )
        response = authenticated_client.get(collective_offer_list_url)

        assert response.status_code == 200

        assert collective_offer_to_reject.isActive is False
        assert collective_offer_to_reject.validation == OfferValidationStatus.REJECTED
        assert collective_offer_to_reject.lastValidationType == OfferValidationType.MANUAL
        assert (
            collective_offer_to_reject.rejectionReason == educational_models.CollectiveOfferRejectionReason.WRONG_PRICE
        )
        assert collective_offer_to_reject.instructor is None

    def test_reject_collective_offer_with_htmx(self, legit_user, authenticated_client):
        collective_offer_to_reject = educational_factories.CollectiveOfferFactory(
            validation=OfferValidationStatus.PENDING
        )

        response = self.post_to_endpoint(
            authenticated_client,
            collective_offer_id=collective_offer_to_reject.id,
            form={"reason": educational_models.CollectiveOfferRejectionReason.WRONG_PRICE.value},
            headers={"hx-request": "true"},
        )
        assert response.status_code == 200

        cells = html_parser.extract_plain_row(response.data, id=f"collective-offer-row-{collective_offer_to_reject.id}")
        assert cells[2] == str(collective_offer_to_reject.id)
        assert cells[7] == "Rejetée Tarif erroné"

    def test_cant_reject_non_pending_offer(self, legit_user, authenticated_client):
        collective_offer_to_reject = educational_factories.CollectiveOfferFactory(
            validation=OfferValidationStatus.APPROVED
        )

        response = self.post_to_endpoint(
            authenticated_client,
            collective_offer_id=collective_offer_to_reject.id,
            form={"reason": educational_models.CollectiveOfferRejectionReason.WRONG_PRICE.value},
        )
        assert response.status_code == 303

        expected_url = url_for("backoffice.collective_offer.list_collective_offers")
        assert response.location == expected_url

        collective_offer_list_url = url_for(
            "backoffice.collective_offer.list_collective_offers", q=collective_offer_to_reject.id
        )
        response = authenticated_client.get(collective_offer_list_url)

        assert response.status_code == 200
        assert (
            html_parser.extract_alert(response.data) == "Seules les offres collectives en attente peuvent être rejetées"
        )
        db.session.refresh(collective_offer_to_reject)
        assert collective_offer_to_reject.validation == OfferValidationStatus.APPROVED


class RejectCollectiveOfferFormTest(GetEndpointHelper):
    endpoint = "backoffice.collective_offer.get_reject_collective_offer_form"
    endpoint_kwargs = {"collective_offer_id": 1}
    needed_permission = perm_models.Permissions.PRO_FRAUD_ACTIONS

    def test_get_reject_form_test(self, legit_user, authenticated_client):
        collective_offer = educational_factories.CollectiveOfferFactory()

        form_url = url_for(self.endpoint, collective_offer_id=collective_offer.id)

        with assert_num_queries(2):  # session + collective_offer
            response = authenticated_client.get(form_url)
            assert response.status_code == 200


class BatchCollectiveOffersValidateTest(PostEndpointHelper):
    endpoint = "backoffice.collective_offer.batch_validate_collective_offers"
    needed_permission = perm_models.Permissions.PRO_FRAUD_ACTIONS

    def test_batch_validate_collective_offers(self, legit_user, authenticated_client):
        collective_offer_with_email = educational_factories.CollectiveOfferFactory(
            validation=OfferValidationStatus.PENDING, bookingEmails=["one_email@example.com"]
        )
        collective_offer_with_emails = educational_factories.CollectiveOfferFactory(
            validation=OfferValidationStatus.PENDING, bookingEmails=["twin_email@example.com", "email_twin@example.com"]
        )
        collective_offer_with_no_email = educational_factories.CollectiveOfferFactory(
            validation=OfferValidationStatus.PENDING, bookingEmails=[]
        )
        collective_offers = [collective_offer_with_email, collective_offer_with_emails, collective_offer_with_no_email]

        parameter_ids = ",".join(str(collective_offer.id) for collective_offer in collective_offers)
        response = self.post_to_endpoint(
            authenticated_client,
            form={"object_ids": parameter_ids},
            headers={"hx-request": "true"},
        )

        assert response.status_code == 200

        for collective_offer in collective_offers:
            db.session.refresh(collective_offer)
            assert collective_offer.lastValidationDate.strftime("%d/%m/%Y") == datetime.date.today().strftime(
                "%d/%m/%Y"
            )
            assert collective_offer.isActive is True
            assert collective_offer.lastValidationType is OfferValidationType.MANUAL
            assert collective_offer.validation is OfferValidationStatus.APPROVED
            cells = html_parser.extract_plain_row(response.data, id=f"collective-offer-row-{collective_offer.id}")
            assert cells[2] == str(collective_offer.id)
            assert cells[7] == "Validée"

        assert len(mails_testing.outbox) == 3

        received_dict = {email["To"]: email["template"] for email in mails_testing.outbox}
        expected_dict = {
            collective_offer_with_email.bookingEmails[0]: asdict(TransactionalEmail.OFFER_APPROVAL_TO_PRO.value),
            ", ".join(
                [collective_offer_with_emails.bookingEmails[0], collective_offer_with_emails.bookingEmails[1]]
            ): asdict(TransactionalEmail.OFFER_APPROVAL_TO_PRO.value),
            collective_offer_with_no_email.venue.bookingEmail: asdict(TransactionalEmail.OFFER_APPROVAL_TO_PRO.value),
        }
        assert received_dict == expected_dict

    def test_batch_validate_collective_offers_wrong_id(self, legit_user, authenticated_client):
        fake_offer_ids = [123, 456]
        collective_offer = educational_factories.CollectiveOfferFactory(validation=OfferValidationStatus.PENDING)
        parameter_ids = f"{str(fake_offer_ids[0])}, {str(fake_offer_ids[1])}, {collective_offer}"
        response = self.post_to_endpoint(
            authenticated_client,
            form={"object_ids": parameter_ids},
            headers={"hx-request": "true"},
        )

        assert response.status_code == 200
        assert len(response.data) == 0

        assert collective_offer.validation == OfferValidationStatus.PENDING
        collective_offer = db.session.query(educational_models.CollectiveOffer).filter_by(id=collective_offer.id).one()
        assert collective_offer.validation == OfferValidationStatus.PENDING
        non_existing_collective_offers = (
            db.session.query(educational_models.CollectiveOffer)
            .filter(educational_models.CollectiveOffer.id.in_(fake_offer_ids))
            .all()
        )
        assert len(non_existing_collective_offers) == 0

    def test_batch_validate_collective_offers_adage_exception(self, legit_user, authenticated_client, caplog):
        institution = educational_factories.EducationalInstitutionFactory()
        collective_stock = educational_factories.CollectiveStockFactory(
            collectiveOffer__validation=OfferValidationStatus.PENDING,
            collectiveOffer__institution=institution,
        )
        collective_offer = collective_stock.collectiveOffer
        patched_function = "pcapi.core.educational.adage.client.notify_institution_association"
        adage_exception = educational_exceptions.AdageException(
            message="An error occured on adage side",
            status_code=400,
            response_text="some text",
        )

        with patch(patched_function, side_effect=adage_exception):
            with caplog.at_level(logging.ERROR):
                response = self.post_to_endpoint(
                    authenticated_client,
                    form={"object_ids": collective_offer.id},
                    headers={"hx-request": "true"},
                )

        assert response.status_code == 200
        alerts = flash.get_htmx_flash_messages(authenticated_client)
        assert (
            f"Offre validée mais erreur lors de la notification à ADAGE pour l'offre {collective_offer.id} : An error occured on adage side"
            in alerts["warning"]
        )

        assert len(caplog.records) == 1
        assert caplog.records[0].message == "Error on Adage notify when validating collective offer"
        assert caplog.records[0].extra["status_code"] == 400
        assert caplog.records[0].extra["collective_offer_id"] == collective_offer.id


class BatchCollectiveOffersRejectTest(PostEndpointHelper):
    endpoint = "backoffice.collective_offer.batch_reject_collective_offers"
    needed_permission = perm_models.Permissions.PRO_FRAUD_ACTIONS

    @pytest.mark.parametrize(
        "reason",
        [
            educational_models.CollectiveOfferRejectionReason.WRONG_PRICE,
            educational_models.CollectiveOfferRejectionReason.MAX_BUDGET_REACHED,
        ],
    )
    def test_batch_reject_offers(self, legit_user, authenticated_client, reason):
        collective_offer_with_email = educational_factories.CollectiveOfferFactory(
            validation=OfferValidationStatus.PENDING, bookingEmails=["one_email@example.com"]
        )
        collective_offer_with_emails = educational_factories.CollectiveOfferFactory(
            validation=OfferValidationStatus.PENDING, bookingEmails=["twin_email@example.com", "email_twin@example.com"]
        )
        collective_offer_with_no_email = educational_factories.CollectiveOfferFactory(
            validation=OfferValidationStatus.PENDING, bookingEmails=[]
        )
        collective_offers = [collective_offer_with_email, collective_offer_with_emails, collective_offer_with_no_email]

        parameter_ids = ",".join(str(collective_offer.id) for collective_offer in collective_offers)

        response = self.post_to_endpoint(
            authenticated_client,
            form={
                "object_ids": parameter_ids,
                "reason": reason.value,
            },
            headers={"hx-request": "true"},
        )

        assert response.status_code == 200

        for collective_offer in collective_offers:
            db.session.refresh(collective_offer)
            assert collective_offer.lastValidationDate.strftime("%d/%m/%Y") == datetime.date.today().strftime(
                "%d/%m/%Y"
            )
            assert collective_offer.isActive is False
            assert collective_offer.lastValidationType is OfferValidationType.MANUAL
            assert collective_offer.validation is OfferValidationStatus.REJECTED
            assert collective_offer.lastValidationAuthor == legit_user
            assert collective_offer.rejectionReason == reason
            cells = html_parser.extract_plain_row(response.data, id=f"collective-offer-row-{collective_offer.id}")
            assert cells[2] == str(collective_offer.id)
            assert "Rejetée" in cells[7]

        assert len(mails_testing.outbox) == 3

        assert {email["To"] for email in mails_testing.outbox} == {
            collective_offer_with_email.bookingEmails[0],
            ", ".join([collective_offer_with_emails.bookingEmails[0], collective_offer_with_emails.bookingEmails[1]]),
            collective_offer_with_no_email.venue.bookingEmail,
        }
        for email_sent in mails_testing.outbox:
            assert email_sent["template"] == asdict(TransactionalEmail.OFFER_PENDING_TO_REJECTED_TO_PRO.value)
            assert email_sent["params"]["REJECTION_REASON"] == reason.value

    def test_batch_reject_collective_offers_wrong_id(self, legit_user, authenticated_client):
        fake_offer_ids = [123, 456]
        collective_offer = educational_factories.CollectiveOfferFactory(validation=OfferValidationStatus.PENDING)
        parameter_ids = f"{str(fake_offer_ids[0])}, {str(fake_offer_ids[1])}, {collective_offer}"
        response = self.post_to_endpoint(
            authenticated_client,
            form={"object_ids": parameter_ids},
            headers={"hx-request": "true"},
        )

        assert response.status_code == 200
        assert len(response.data) == 0
        assert collective_offer.validation == OfferValidationStatus.PENDING
        collective_offer = db.session.query(educational_models.CollectiveOffer).filter_by(id=collective_offer.id).one()
        assert collective_offer.validation == OfferValidationStatus.PENDING
        non_existing_collective_offers = (
            db.session.query(educational_models.CollectiveOffer)
            .filter(educational_models.CollectiveOffer.id.in_(fake_offer_ids))
            .all()
        )
        assert len(non_existing_collective_offers) == 0


class GetBatchCollectiveOffersApproveFormTest(GetEndpointHelper):
    endpoint = "backoffice.collective_offer.get_batch_validate_collective_offers_form"
    needed_permission = perm_models.Permissions.PRO_FRAUD_ACTIONS

    def test_get_batch_collective_offers_approve_form(self, legit_user, authenticated_client):
        url = url_for(self.endpoint)

        with assert_num_queries(1):  # session
            response = authenticated_client.get(url)
            assert response.status_code == 200


class GetBatchCollectiveOffersRejectFormTest(GetEndpointHelper):
    endpoint = "backoffice.collective_offer.get_batch_reject_collective_offers_form"
    needed_permission = perm_models.Permissions.PRO_FRAUD_ACTIONS

    def test_get_batch_collective_offers_reject_form(self, legit_user, authenticated_client):
        url = url_for(self.endpoint)

        with assert_num_queries(1):  # session
            response = authenticated_client.get(url)
            assert response.status_code == 200


class GetCollectiveOfferPriceFormTest(GetEndpointHelper):
    endpoint = "backoffice.collective_offer.get_collective_offer_price_form"
    endpoint_kwargs = {"collective_offer_id": 1}
    needed_permission = perm_models.Permissions.ADVANCED_PRO_SUPPORT

    # session + offer + stock
    expected_num_queries = 3

    def test_get_collective_offer_price_form(self, legit_user, authenticated_client):
        collective_offer_id = educational_factories.CollectiveStockFactory().collectiveOfferId

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url_for(self.endpoint, collective_offer_id=collective_offer_id))
            assert response.status_code == 200


class PostEditCollectiveOfferPriceTest(PostEndpointHelper):
    endpoint = "backoffice.collective_offer.edit_collective_offer_price"
    endpoint_kwargs = {"collective_offer_id": 1}
    needed_permission = perm_models.Permissions.ADVANCED_PRO_SUPPORT

    def test_nominal(self, legit_user, authenticated_client):
        venue = offerers_factories.VenueFactory(pricing_point="self")
        date_used = date_utils.get_naive_utc_now() - datetime.timedelta(hours=72)
        collective_booking = educational_factories.UsedCollectiveBookingFactory(
            collectiveStock__price=Decimal("100.00"),
            collectiveStock__servicePrice=Decimal("100.00"),
            collectiveStock__numberOfTickets=25,
            collectiveStock__startDatetime=date_used,
            venue=venue,
            dateUsed=date_used,
        )
        finance_api.add_event(
            finance_models.FinanceEventMotive.BOOKING_USED,
            booking=collective_booking,
        )

        response = self.post_to_endpoint(
            authenticated_client,
            form={"numberOfTickets": 5, "numberOfTeachers": 2, "servicePrice": 1},
            collective_offer_id=collective_booking.collectiveStock.collectiveOffer.id,
        )

        assert response.status_code == 303
        assert collective_booking.collectiveStock.price == 1
        assert collective_booking.collectiveStock.servicePrice == 1
        assert collective_booking.collectiveStock.collectiveAdditionalFees == []
        assert collective_booking.collectiveStock.numberOfTickets == 5
        assert collective_booking.collectiveStock.numberOfTeachers == 2
        assert (
            html_parser.extract_alert(authenticated_client.get(response.location).data)
            == "L'offre collective a été mise à jour"
        )

    def test_with_additional_fees(self, legit_user, authenticated_client):
        venue = offerers_factories.VenueFactory(pricing_point="self")
        collective_stock = educational_factories.CollectiveStockFactory(
            price=Decimal("100.00"),
            servicePrice=Decimal("80.00"),
            collectiveAdditionalFees=[educational_factories.CollectiveAdditionalFeeFactory(amount=Decimal("20.00"))],
            numberOfTickets=25,
            numberOfTeachers=3,
            collectiveOffer__venue=venue,
        )

        response = self.post_to_endpoint(
            authenticated_client,
            form={"numberOfTickets": 25, "numberOfTeachers": 3, "servicePrice": 1},
            collective_offer_id=collective_stock.collectiveOffer.id,
        )

        assert response.status_code == 303
        # servicePrice and price updated, additional fees do not change
        assert collective_stock.price == 21
        assert collective_stock.servicePrice == 1
        [fee] = collective_stock.collectiveAdditionalFees
        assert fee.amount == 20
        assert collective_stock.numberOfTickets == 25
        assert collective_stock.numberOfTeachers == 3
        assert (
            html_parser.extract_alert(authenticated_client.get(response.location).data)
            == "L'offre collective a été mise à jour"
        )

    def test_processed_pricing(self, legit_user, authenticated_client):
        pricing = finance_factories.CollectivePricingFactory(
            status=finance_models.PricingStatus.PROCESSED,
            collectiveBooking__collectiveStock__price=Decimal("100.00"),
            collectiveBooking__collectiveStock__servicePrice=Decimal("100.00"),
            collectiveBooking__collectiveStock__numberOfTickets=25,
            collectiveBooking__collectiveStock__numberOfTeachers=3,
            collectiveBooking__collectiveStock__startDatetime=datetime.datetime(1970, 1, 1),
        )
        url = url_for(self.endpoint, collective_offer_id=pricing.collectiveBooking.collectiveStock.collectiveOffer.id)
        authenticated_client.get(url)

        response = self.post_to_endpoint(
            authenticated_client,
            form={"numberOfTickets": 5, "numberOfTeachers": 2, "servicePrice": 1},
            collective_offer_id=pricing.collectiveBooking.collectiveStock.collectiveOffer.id,
        )

        assert response.status_code == 303
        assert pricing.collectiveBooking.collectiveStock.price == 100
        assert pricing.collectiveBooking.collectiveStock.servicePrice == 100
        assert pricing.collectiveBooking.collectiveStock.collectiveAdditionalFees == []
        assert pricing.collectiveBooking.collectiveStock.numberOfTickets == 25
        assert pricing.collectiveBooking.collectiveStock.numberOfTeachers == 3
        assert (
            html_parser.extract_alert(authenticated_client.get(response.location).data)
            == "Cette offre n'est pas modifiable"
        )

    def test_invoiced_pricing(self, legit_user, authenticated_client):
        pricing = finance_factories.CollectivePricingFactory(
            status=finance_models.PricingStatus.INVOICED,
            collectiveBooking__collectiveStock__price=Decimal("100.00"),
            collectiveBooking__collectiveStock__servicePrice=Decimal("100.00"),
            collectiveBooking__collectiveStock__numberOfTickets=25,
            collectiveBooking__collectiveStock__startDatetime=datetime.datetime(1970, 1, 1),
        )
        url = url_for(self.endpoint, collective_offer_id=pricing.collectiveBooking.collectiveStock.collectiveOffer.id)
        authenticated_client.get(url)

        response = self.post_to_endpoint(
            authenticated_client,
            form={"numberOfTickets": 5, "numberOfTeachers": 2, "servicePrice": 1},
            collective_offer_id=pricing.collectiveBooking.collectiveStock.collectiveOffer.id,
        )

        assert response.status_code == 303
        assert pricing.collectiveBooking.collectiveStock.price == 100
        assert pricing.collectiveBooking.collectiveStock.servicePrice == 100
        assert pricing.collectiveBooking.collectiveStock.collectiveAdditionalFees == []
        assert pricing.collectiveBooking.collectiveStock.numberOfTickets == 25
        assert (
            html_parser.extract_alert(authenticated_client.get(response.location).data)
            == "Cette offre n'est pas modifiable"
        )

    @pytest.mark.parametrize(
        "pricing_status",
        [
            finance_models.PricingStatus.CANCELLED,
            finance_models.PricingStatus.VALIDATED,
        ],
    )
    def test_unprocessed_pricing(self, legit_user, authenticated_client, pricing_status):
        pricing = finance_factories.CollectivePricingFactory(
            status=pricing_status,
            collectiveBooking__collectiveStock__price=Decimal("100.00"),
            collectiveBooking__collectiveStock__servicePrice=Decimal("100.00"),
            collectiveBooking__collectiveStock__numberOfTickets=25,
            collectiveBooking__collectiveStock__startDatetime=datetime.datetime(1970, 1, 1),
        )

        response = self.post_to_endpoint(
            authenticated_client,
            form={"numberOfTickets": 5, "numberOfTeachers": 2, "servicePrice": 1},
            collective_offer_id=pricing.collectiveBooking.collectiveStock.collectiveOffer.id,
        )

        assert response.status_code == 303
        assert pricing.collectiveBooking.collectiveStock.price == 1
        assert pricing.collectiveBooking.collectiveStock.servicePrice == 1
        assert pricing.collectiveBooking.collectiveStock.collectiveAdditionalFees == []
        assert pricing.collectiveBooking.collectiveStock.numberOfTickets == 5
        assert (
            html_parser.extract_alert(authenticated_client.get(response.location).data)
            == "L'offre collective a été mise à jour"
        )

    def test_cashflow_pending(self, legit_user, authenticated_client, app):
        event_date = date_utils.get_naive_utc_now() + datetime.timedelta(days=1)
        collective_booking = educational_factories.CollectiveBookingFactory(
            collectiveStock__price=Decimal("100.00"),
            collectiveStock__servicePrice=Decimal("100.00"),
            collectiveStock__numberOfTickets=25,
            collectiveStock__startDatetime=event_date,
        )
        app.redis_client.set(finance_conf.REDIS_GENERATE_CASHFLOW_LOCK, "1", 600)
        try:
            response = self.post_to_endpoint(
                authenticated_client,
                form={"numberOfTickets": 5, "numberOfTeachers": 2, "servicePrice": 1},
                collective_offer_id=collective_booking.collectiveStock.collectiveOffer.id,
            )
        finally:
            app.redis_client.delete(finance_conf.REDIS_GENERATE_CASHFLOW_LOCK)

        assert response.status_code == 303
        assert collective_booking.collectiveStock.price == 100
        assert collective_booking.collectiveStock.servicePrice == 100
        assert collective_booking.collectiveStock.collectiveAdditionalFees == []
        assert collective_booking.collectiveStock.numberOfTickets == 25
        assert (
            html_parser.extract_alert(authenticated_client.get(response.location).data)
            == "Cette offre n'est pas modifiable"
        )

    @pytest.mark.parametrize(
        "booking_status",
        [
            educational_models.CollectiveBookingStatus.CANCELLED,
            educational_models.CollectiveBookingStatus.PENDING,
            educational_models.CollectiveBookingStatus.CONFIRMED,
            educational_models.CollectiveBookingStatus.USED,
        ],
    )
    def test_price_higher_than_previously(self, legit_user, authenticated_client, booking_status):
        now = date_utils.get_naive_utc_now()
        collective_booking = educational_factories.CollectiveBookingFactory(
            collectiveStock__price=Decimal("100.00"),
            collectiveStock__servicePrice=Decimal("100.00"),
            collectiveStock__numberOfTickets=25,
            collectiveStock__startDatetime=now,
            status=booking_status,
            dateUsed=now,
            confirmationDate=now,
        )
        response = self.post_to_endpoint(
            authenticated_client,
            form={"numberOfTickets": 5, "numberOfTeachers": 2, "servicePrice": 200},
            collective_offer_id=collective_booking.collectiveStock.collectiveOffer.id,
        )

        if booking_status in [
            educational_models.CollectiveBookingStatus.CONFIRMED,
            educational_models.CollectiveBookingStatus.USED,
        ]:
            assert response.status_code == 303
            assert collective_booking.collectiveStock.price == 100
            assert collective_booking.collectiveStock.servicePrice == 100
            assert collective_booking.collectiveStock.collectiveAdditionalFees == []
            assert collective_booking.collectiveStock.numberOfTickets == 25
            assert (
                html_parser.extract_alert(authenticated_client.get(response.location).data)
                == "Impossible d'augmenter le prix d'une offre confirmée"
            )
        else:
            assert response.status_code == 303
            assert collective_booking.collectiveStock.price == 200
            assert collective_booking.collectiveStock.servicePrice == 200
            assert collective_booking.collectiveStock.collectiveAdditionalFees == []
            assert collective_booking.collectiveStock.numberOfTickets == 5

    @pytest.mark.parametrize(
        "booking_status",
        [
            educational_models.CollectiveBookingStatus.CANCELLED,
            educational_models.CollectiveBookingStatus.PENDING,
            educational_models.CollectiveBookingStatus.CONFIRMED,
            educational_models.CollectiveBookingStatus.USED,
        ],
    )
    def test_number_of_tickets_higher_than_previously(self, legit_user, authenticated_client, booking_status):
        now = date_utils.get_naive_utc_now()
        collective_booking = educational_factories.CollectiveBookingFactory(
            collectiveStock__price=Decimal("100.00"),
            collectiveStock__servicePrice=Decimal("100.00"),
            collectiveStock__numberOfTickets=25,
            collectiveStock__startDatetime=now,
            status=booking_status,
            dateUsed=now,
            confirmationDate=now,
        )
        response = self.post_to_endpoint(
            authenticated_client,
            form={"numberOfTickets": 50, "numberOfTeachers": 2, "servicePrice": 1},
            collective_offer_id=collective_booking.collectiveStock.collectiveOffer.id,
        )

        if booking_status in [
            educational_models.CollectiveBookingStatus.CONFIRMED,
            educational_models.CollectiveBookingStatus.USED,
        ]:
            assert response.status_code == 303
            assert collective_booking.collectiveStock.price == 100
            assert collective_booking.collectiveStock.servicePrice == 100
            assert collective_booking.collectiveStock.collectiveAdditionalFees == []
            assert collective_booking.collectiveStock.numberOfTickets == 25
            assert (
                html_parser.extract_alert(authenticated_client.get(response.location).data)
                == "Impossible d'augmenter le nombre de participants d'une offre confirmée"
            )
        else:
            assert response.status_code == 303
            assert collective_booking.collectiveStock.price == 1
            assert collective_booking.collectiveStock.servicePrice == 1
            assert collective_booking.collectiveStock.collectiveAdditionalFees == []
            assert collective_booking.collectiveStock.numberOfTickets == 50

    @pytest.mark.parametrize(
        "payload,error",
        [
            (
                {"numberOfTickets": 10, "numberOfTeachers": 2},
                "Les données envoyées comportent des erreurs. Prix de la prestation : Information obligatoire ;",
            ),
            (
                {"numberOfTeachers": 2, "servicePrice": 10},
                "Les données envoyées comportent des erreurs. Nombre d'élèves : Information obligatoire ;",
            ),
            (
                {"numberOfTickets": 10, "servicePrice": 10},
                "Les données envoyées comportent des erreurs. Nombre d'accompagnants : Information obligatoire ;",
            ),
            (
                {"numberOfTickets": -1, "numberOfTeachers": 2, "servicePrice": 10},
                f"Les données envoyées comportent des erreurs. Nombre d'élèves : Doit être entre 0 et {settings.EAC_NUMBER_OF_TICKETS_LIMIT} ;",
            ),
            (
                {"numberOfTickets": 10, "numberOfTeachers": 2, "servicePrice": -1},
                "Les données envoyées comportent des erreurs. Prix de la prestation : Doit contenir un nombre positif ;",
            ),
            (
                {
                    "numberOfTickets": settings.EAC_NUMBER_OF_TICKETS_LIMIT + 1,
                    "numberOfTeachers": 2,
                    "servicePrice": 10,
                },
                f"Les données envoyées comportent des erreurs. Nombre d'élèves : Doit être entre 0 et {settings.EAC_NUMBER_OF_TICKETS_LIMIT} ;",
            ),
            (
                {
                    "numberOfTickets": 10,
                    "numberOfTeachers": educational_constants.MAX_COLLECTIVE_NUMBER_OF_TEACHERS + 1,
                    "servicePrice": 10,
                },
                f"Les données envoyées comportent des erreurs. Nombre d'accompagnants : Doit être entre 0 et {educational_constants.MAX_COLLECTIVE_NUMBER_OF_TEACHERS} ;",
            ),
            (
                {"numberOfTickets": 10, "numberOfTeachers": 2, "servicePrice": settings.EAC_OFFER_PRICE_LIMIT + 1},
                f"Les données envoyées comportent des erreurs. Prix de la prestation : Doit être inférieur à {settings.EAC_OFFER_PRICE_LIMIT} ;",
            ),
        ],
    )
    def test_invalid_value(self, legit_user, authenticated_client, payload, error):
        venue = offerers_factories.VenueFactory(pricing_point="self")
        date_used = date_utils.get_naive_utc_now() - datetime.timedelta(hours=72)
        collective_booking = educational_factories.UsedCollectiveBookingFactory(
            collectiveStock__price=Decimal("100.00"),
            collectiveStock__servicePrice=Decimal("100.00"),
            collectiveStock__numberOfTickets=25,
            collectiveStock__startDatetime=date_used,
            venue=venue,
            dateUsed=date_used,
        )
        finance_api.add_event(finance_models.FinanceEventMotive.BOOKING_USED, booking=collective_booking)

        response = self.post_to_endpoint(
            authenticated_client,
            form=payload,
            collective_offer_id=collective_booking.collectiveStock.collectiveOffer.id,
        )

        assert response.status_code == 303
        assert collective_booking.collectiveStock.price == 100
        assert collective_booking.collectiveStock.servicePrice == 100
        assert collective_booking.collectiveStock.collectiveAdditionalFees == []
        assert collective_booking.collectiveStock.numberOfTickets == 25
        assert html_parser.extract_alert(authenticated_client.get(response.location).data) == error


class GetCollectiveOfferDetailTest(GetEndpointHelper):
    endpoint = "backoffice.collective_offer.get_collective_offer_details"
    endpoint_kwargs = {"collective_offer_id": 1}
    needed_permission = perm_models.Permissions.READ_OFFERS
    # Use assert_num_queries() instead of assert_no_duplicated_queries() which does not detect one extra query caused
    # by a field added in the jinja template.
    # - fetch session + user (1 query)
    # - fetch CollectiveOffer
    # - _is_collective_offer_price_editable
    # - fetch ministry
    # - fetch last pricing
    # - fetch last incident
    # - fetch additional fees
    expected_num_queries = 7

    def test_nominal(self, legit_user, authenticated_client):
        start_date = date_utils.get_naive_utc_now() - datetime.timedelta(days=1)
        end_date = start_date + datetime.timedelta(days=28)
        provider = providers_factories.ProviderFactory(name="Cinéma Provider")
        domain = educational_factories.EducationalDomainFactory()
        national_program = educational_factories.NationalProgramFactory()
        collective_booking = educational_factories.CollectiveBookingFactory(
            collectiveStock__price=Decimal("150.00"),
            collectiveStock__startDatetime=start_date,
            collectiveStock__endDatetime=end_date,
            collectiveStock__collectiveAdditionalFees=[educational_factories.CollectiveAdditionalFeeFactory()],
            collectiveStock__bookingLimitDatetime=date_utils.get_naive_utc_now() - datetime.timedelta(days=2),
            collectiveStock__collectiveOffer__additionalDetails="C'est une bonne situation ça, offre collective ?",
            collectiveStock__collectiveOffer__durationMinutes=300,
            collectiveStock__collectiveOffer__description="My super offer description",
            collectiveStock__collectiveOffer__teacher=educational_factories.EducationalRedactorFactory(
                firstName="Pacôme", lastName="De Champignac"
            ),
            collectiveStock__collectiveOffer__institution=educational_factories.EducationalInstitutionFactory(
                name="Ecole de Marcinelle"
            ),
            collectiveStock__collectiveOffer__template=educational_factories.CollectiveOfferTemplateFactory(
                name="offre Vito Cortizone pour lieu que l'on ne peut refuser"
            ),
            collectiveStock__collectiveOffer__provider=provider,
            collectiveStock__collectiveOffer__domains=[domain],
            collectiveStock__collectiveOffer__nationalProgram=national_program,
        )
        url = url_for(self.endpoint, collective_offer_id=collective_booking.collectiveStock.collectiveOffer.id)
        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url)
            assert response.status_code == 200

        badges = html_parser.extract_badges(response.data)
        assert "Validée" in badges
        assert "Cinéma Provider" in badges

        descriptions = html_parser.extract_descriptions(response.data)
        buttons = html_parser.extract_details_actions(response.data)
        # actions
        assert "Annuler" in buttons
        assert "Ajuster le prix" in buttons
        # details
        # info
        assert descriptions["Date de l'évènement"] == f"{format_date_time(start_date)} → {format_date_time(end_date)}"
        assert descriptions["Date limite de réservation"] == format_date_time(
            collective_booking.collectiveStock.bookingLimitDatetime
        )
        assert descriptions["Lieu"] == "À déterminer"
        assert descriptions["Nombre d'élèves"] == f"{collective_booking.collectiveStock.numberOfTickets} personnes"
        assert descriptions["Accompagnants"] == "5 personnes"
        assert descriptions["Durée"] == "5 heures"
        assert descriptions["Description"] == "My super offer description"
        # finance
        assert descriptions["Tarif de la prestation"] == "100,00 €"
        assert descriptions["Frais annexes"] == "Déplacement de l'intervenant•e : 50,00 €"
        assert descriptions["Prix total"] == "150,00 € (6,00 € par participant)"
        assert descriptions["Informations pratiques"] == "C'est une bonne situation ça, offre collective ?"
        assert descriptions["Statut de la réservation"] == "Confirmée"
        # public
        assert descriptions["Niveau scolaire"] == "Lycée - Seconde"
        assert "Accessibilité" in descriptions
        # contact
        assert descriptions["Téléphone"] == "+33199006328"
        assert descriptions["Email de contact"] == "collectiveofferfactory+contact@example.com"
        assert (
            descriptions["Email auquel envoyer les notifications"]
            == "collectiveofferfactory+booking@example.com collectiveofferfactory+booking@example2.com"
        )
        # column
        # section 1
        assert descriptions["ID Offre collective"] == str(collective_booking.collectiveStock.collectiveOffer.id)
        assert descriptions["Format"] == "Projection audiovisuelle"
        assert descriptions["Domaine artistique"] == domain.name
        assert descriptions["Dispositif national"] == national_program.name
        # section 2
        assert (
            descriptions["Entité juridique"]
            == collective_booking.collectiveStock.collectiveOffer.venue.managingOfferer.name
        )
        assert descriptions["Partenaire culturel"] == collective_booking.collectiveStock.collectiveOffer.venue.name
        assert descriptions["Offre vitrine liée"] == "offre Vito Cortizone pour lieu que l'on ne peut refuser"
        # section 3
        assert descriptions["Établissement"] == "COLLEGE Ecole de Marcinelle"
        assert descriptions["UAI"] == collective_booking.collectiveStock.collectiveOffer.institution.institutionId
        assert descriptions["Département de l'établissement"] == "Paris (75)"
        # section 4
        assert descriptions["Date de création"] == format_date_time(
            collective_booking.collectiveStock.collectiveOffer.dateCreated
        )
        assert descriptions["Date de dernière validation"] == format_date_time(
            collective_booking.collectiveStock.collectiveOffer.lastValidationDate
        )
        assert "Utilisateur de la dernière validation" not in descriptions

    def test_processed_pricing(self, legit_user, authenticated_client):
        pricing = finance_factories.CollectivePricingFactory(
            status=finance_models.PricingStatus.PROCESSED,
            collectiveBooking__collectiveStock__startDatetime=datetime.datetime(1970, 1, 1),
            collectiveBooking__collectiveStock__collectiveOffer__institution=educational_factories.EducationalInstitutionFactory(),
        )
        url = url_for(self.endpoint, collective_offer_id=pricing.collectiveBooking.collectiveStock.collectiveOffer.id)

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url)
            assert response.status_code == 200

        buttons = html_parser.extract_details_actions(response.data)
        assert "Ajuster le prix" not in buttons

    def test_invoiced_pricing(self, legit_user, authenticated_client):
        pricing = finance_factories.CollectivePricingFactory(
            status=finance_models.PricingStatus.INVOICED,
            collectiveBooking__collectiveStock__startDatetime=datetime.datetime(1970, 1, 1),
            collectiveBooking__collectiveStock__collectiveOffer__institution=educational_factories.EducationalInstitutionFactory(),
        )
        url = url_for(self.endpoint, collective_offer_id=pricing.collectiveBooking.collectiveStock.collectiveOffer.id)

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url)
            assert response.status_code == 200

        buttons = html_parser.extract_details_actions(response.data)
        assert "Ajuster le prix" not in buttons

    def test_cashflow_pending(self, legit_user, authenticated_client, app):
        pricing = finance_factories.CollectivePricingFactory(
            collectiveBooking__collectiveStock__startDatetime=datetime.datetime(1970, 1, 1),
            collectiveBooking__collectiveStock__collectiveOffer__institution=educational_factories.EducationalInstitutionFactory(),
        )
        url = url_for(self.endpoint, collective_offer_id=pricing.collectiveBooking.collectiveStock.collectiveOffer.id)
        app.redis_client.set(finance_conf.REDIS_GENERATE_CASHFLOW_LOCK, "1", 600)
        try:
            with assert_num_queries(self.expected_num_queries - 1):  #  no _is_collective_offer_price_editable
                response = authenticated_client.get(url)
                assert response.status_code == 200
        finally:
            app.redis_client.delete(finance_conf.REDIS_GENERATE_CASHFLOW_LOCK)

        buttons = html_parser.extract_details_actions(response.data)
        assert "Ajuster le prix" not in buttons

    def test_get_validated_offer(self, legit_user, authenticated_client):
        event_date = date_utils.get_naive_utc_now() - datetime.timedelta(days=1)
        validation_date = date_utils.get_naive_utc_now()
        collective_booking = educational_factories.CollectiveBookingFactory(
            collectiveStock__startDatetime=event_date,
            collectiveStock__collectiveOffer__lastValidationDate=validation_date,
            collectiveStock__collectiveOffer__validation=offers_models.OfferValidationStatus.APPROVED,
            collectiveStock__collectiveOffer__lastValidationAuthor=legit_user,
            collectiveStock__collectiveOffer__institution=educational_factories.EducationalInstitutionFactory(),
        )
        url = url_for(self.endpoint, collective_offer_id=collective_booking.collectiveStock.collectiveOffer.id)
        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url)
            assert response.status_code == 200

        descriptions = html_parser.extract_descriptions(response.data)
        assert descriptions["Utilisateur de la dernière validation"] == legit_user.full_name
        assert descriptions["Date de dernière validation"] == format_date_time(validation_date)

    def test_get_rejected_offer(self, legit_user, authenticated_client):
        event_date = date_utils.get_naive_utc_now() - datetime.timedelta(days=1)
        validation_date = date_utils.get_naive_utc_now()
        collective_booking = educational_factories.CollectiveBookingFactory(
            collectiveStock__startDatetime=event_date,
            collectiveStock__collectiveOffer__lastValidationDate=validation_date,
            collectiveStock__collectiveOffer__validation=offers_models.OfferValidationStatus.REJECTED,
            collectiveStock__collectiveOffer__lastValidationAuthor=legit_user,
            collectiveStock__collectiveOffer__rejectionReason=educational_models.CollectiveOfferRejectionReason.MISSING_DESCRIPTION,
            collectiveStock__collectiveOffer__institution=educational_factories.EducationalInstitutionFactory(),
        )
        url = url_for(self.endpoint, collective_offer_id=collective_booking.collectiveStock.collectiveOffer.id)
        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url)
            assert response.status_code == 200

        descriptions = html_parser.extract_descriptions(response.data)
        assert descriptions["Utilisateur de la dernière validation"] == legit_user.full_name
        assert descriptions["Date de dernière validation"] == format_date_time(validation_date)
        assert descriptions["Raison de rejet"] == "Description manquante"

    def test_collective_offer_with_offerer_confidence_rule(self, authenticated_client):
        rule = offerers_factories.ManualReviewOffererConfidenceRuleFactory(offerer__name="Offerer")
        collective_offer = educational_factories.CollectiveOfferFactory(venue__managingOfferer=rule.offerer)

        url = url_for(self.endpoint, collective_offer_id=collective_offer.id)
        expected_num_queries = 1  # retreive user + session
        expected_num_queries += 1  # retrieve offer+  dependencies
        with assert_num_queries(expected_num_queries):
            response = authenticated_client.get(url)
            assert response.status_code == 200

        descriptions = html_parser.extract_descriptions(response.data)
        assert descriptions["Entité juridique"] == "Offerer Revue manuelle"

    def test_collective_offer_with_venue_confidence_rule(self, authenticated_client):
        rule = offerers_factories.ManualReviewVenueConfidenceRuleFactory(venue__name="Venue")
        collective_offer = educational_factories.CollectiveOfferFactory(venue=rule.venue)

        url = url_for(self.endpoint, collective_offer_id=collective_offer.id)
        expected_num_queries = 1  # retreive user + session
        expected_num_queries += 1  # retrieve offer+  dependencies
        with assert_num_queries(expected_num_queries):
            response = authenticated_client.get(url)
            assert response.status_code == 200

        descriptions = html_parser.extract_descriptions(response.data)
        assert descriptions["Partenaire culturel"] == "Venue Revue manuelle"

    def test_collective_offer_with_top_acteur_offerer(self, authenticated_client):
        collective_offer = educational_factories.CollectiveOfferFactory(
            venue__managingOfferer__name="Offerer",
            venue__managingOfferer__tags=[
                offerers_factories.OffererTagFactory(name=offerers_constants.TOP_ACTEUR_TAG_NAME, label="Top Acteur"),
                offerers_factories.OffererTagFactory(name="test", label="Test"),
            ],
        )

        url = url_for(self.endpoint, collective_offer_id=collective_offer.id)
        expected_num_queries = 1  # retreive user + session
        expected_num_queries += 1  # retrieve collective_offer
        with assert_num_queries(expected_num_queries):
            response = authenticated_client.get(url)
            assert response.status_code == 200

        descriptions = html_parser.extract_descriptions(response.data)
        assert descriptions["Entité juridique"] == "Offerer Top Acteur"

    def test_institution_with_multiple_deposits(self, authenticated_client):
        year = educational_factories.EducationalYearFactory(adageId=str(2**24 + 12))
        institution = educational_factories.EducationalInstitutionFactory()
        educational_factories.EducationalDepositFactory(
            educationalInstitution=institution,
            educationalYear=year,
            period=educational_utils.get_educational_year_first_period(year),
        )
        educational_factories.EducationalDepositFactory(
            educationalInstitution=institution,
            educationalYear=year,
            period=educational_utils.get_educational_year_second_period(year),
        )
        collective_booking = educational_factories.CollectiveBookingFactory(
            collectiveStock__collectiveOffer__institution=institution,
            collectiveStock__startDatetime=year.beginningDate + datetime.timedelta(days=30),
        )

        url = url_for(self.endpoint, collective_offer_id=collective_booking.collectiveStock.collectiveOffer.id)
        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url)
            assert response.status_code == 200


class RejectCollectiveOfferFromDetailsButtonTest(button_helpers.ButtonHelper):
    needed_permission = perm_models.Permissions.PRO_FRAUD_ACTIONS
    button_label = "Rejeter"
    endpoint = "backoffice.collective_offer.get_collective_offer_details"

    @property
    def path(self):
        stock = educational_factories.CollectiveStockFactory(
            collectiveOffer__validation=OfferValidationStatus.PENDING,
        )
        return url_for(self.endpoint, collective_offer_id=stock.collectiveOffer.id)


class ValidateCollectiveOfferFromDetailsButtonTest(button_helpers.ButtonHelper):
    needed_permission = perm_models.Permissions.PRO_FRAUD_ACTIONS
    button_label = "Valider"
    endpoint = "backoffice.collective_offer.get_collective_offer_details"

    @property
    def path(self):
        stock = educational_factories.CollectiveStockFactory(
            collectiveOffer__validation=OfferValidationStatus.PENDING,
        )
        return url_for(self.endpoint, collective_offer_id=stock.collectiveOffer.id)


class GetMoveCollectiveOfferFormTest(GetEndpointHelper):
    endpoint = "backoffice.collective_offer.get_move_collective_offer_form"
    endpoint_kwargs = {"collective_offer_id": 1}
    needed_permission = perm_models.Permissions.MOVE_COLLECTIVE_OFFER

    # session
    expected_num_queries = 1

    def test_get_move_collective_offer_form(self, legit_user, authenticated_client):
        collective_offer_id = educational_factories.CollectiveStockFactory().collectiveOfferId

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url_for(self.endpoint, collective_offer_id=collective_offer_id))
            assert response.status_code == 200


class MoveCollectiveOfferTest(PostEndpointHelper):
    endpoint = "backoffice.collective_offer.move_collective_offer"
    endpoint_kwargs = {"collective_offer_id": 1}
    needed_permission = perm_models.Permissions.MOVE_COLLECTIVE_OFFER

    @patch("pcapi.core.educational.api.offer.move_collective_offer")
    def test_move_collective_offer(self, mock_move_offer, authenticated_client):
        collective_booking = educational_factories.PendingCollectiveBookingFactory()
        destination_venue = offerers_factories.VenueFactory(pricing_point="self")

        response = self.post_to_endpoint(
            authenticated_client,
            form={"venue": destination_venue.id},
            collective_offer_id=collective_booking.collectiveStock.collectiveOffer.id,
            follow_redirects=True,
        )

        assert response.status_code == 200  # after redirect
        assert (
            html_parser.extract_alert(response.data)
            == "L'offre collective a été transférée vers le nouveau partenaire culturel"
        )
        mock_move_offer.assert_called_once_with(
            collective_booking.collectiveStock.collectiveOffer.id, destination_venue.id
        )

    @pytest.mark.parametrize(
        "exception,expected_error",
        [
            (
                educational_exceptions.OffererNotAllowedOnAdage,
                "L'entité juridique cible ne peut pas créer d'offre EAC",
            ),
            (
                educational_exceptions.BookingIsAlreadyRefunded,
                "La réservation de l'offre collective est déjà remboursée",
            ),
        ],
    )
    @patch("pcapi.core.educational.api.offer.move_collective_offer")
    def test_cant_move_collective_offer(self, mock_move_offer, exception, expected_error, authenticated_client):
        collective_booking = educational_factories.PendingCollectiveBookingFactory()
        destination_venue = offerers_factories.VenueFactory(pricing_point="self")

        mock_move_offer.side_effect = exception()

        response = self.post_to_endpoint(
            authenticated_client,
            form={"venue": destination_venue.id},
            collective_offer_id=collective_booking.collectiveStock.collectiveOffer.id,
            follow_redirects=True,
        )

        assert response.status_code == 200  # after redirect
        assert html_parser.extract_alert(response.data) == expected_error
        mock_move_offer.assert_called_once_with(
            collective_booking.collectiveStock.collectiveOffer.id, destination_venue.id
        )

    def test_cant_move_collective_offer_not_found(self, authenticated_client):
        destination_venue = offerers_factories.VenueFactory(pricing_point="self")

        response = self.post_to_endpoint(
            authenticated_client, form={"venue": destination_venue.id}, collective_offer_id=99999
        )

        assert response.status_code == 404


class SetInstructorCollectiveOfferTest(PostEndpointHelper):
    endpoint = "backoffice.collective_offer.set_instructor"
    endpoint_kwargs = {"collective_offer_id": 1}
    needed_permission = perm_models.Permissions.MANAGE_OFFER_INSTRUCTOR

    def test_set_instructor_collective_offer(self, legit_user, authenticated_client):
        permission = db.session.query(perm_models.Permission).filter_by(name=self.needed_permission.name).one()
        role = perm_factories.RoleFactory(permissions=[permission])

        old_instructor = users_factories.AdminFactory(backoffice_profile__roles=[role])
        collective_offer = educational_factories.CollectiveOfferFactory(
            validation=OfferValidationStatus.PENDING, instructor=old_instructor
        )

        new_instructor = users_factories.AdminFactory(backoffice_profile__roles=[role])

        response = self.post_to_endpoint(
            authenticated_client,
            collective_offer_id=collective_offer.id,
            form={"instructor": new_instructor.id},
        )
        assert response.status_code == 303

        expected_url = url_for("backoffice.collective_offer.list_collective_offers")
        assert response.location == expected_url

        collective_offer_list_url = url_for(
            "backoffice.collective_offer.list_collective_offers",
            q=collective_offer.id,
        )
        response = authenticated_client.get(collective_offer_list_url)

        assert response.status_code == 200

        assert collective_offer.instructor == new_instructor

    def test_set_instructor_collective_offer_with_htmx(self, legit_user, authenticated_client):
        permission = db.session.query(perm_models.Permission).filter_by(name=self.needed_permission.name).one()
        role = perm_factories.RoleFactory(permissions=[permission])

        collective_offer = educational_factories.CollectiveOfferFactory(validation=OfferValidationStatus.PENDING)

        new_instructor = users_factories.AdminFactory(backoffice_profile__roles=[role])

        response = self.post_to_endpoint(
            authenticated_client,
            collective_offer_id=collective_offer.id,
            form={"instructor": new_instructor.id},
            headers={"hx-request": "true"},
        )

        assert response.status_code == 200
        cells = html_parser.extract_plain_row(
            response.data,
            id=f"collective-offer-row-{collective_offer.id}",
        )
        assert cells[2] == str(collective_offer.id)
        assert cells[6] == new_instructor.full_name

        assert collective_offer.instructor == new_instructor

    def test_remove_instructor_collective_offer(self, legit_user, authenticated_client):
        permission = db.session.query(perm_models.Permission).filter_by(name=self.needed_permission.name).one()
        role = perm_factories.RoleFactory(permissions=[permission])

        old_instructor = users_factories.AdminFactory(backoffice_profile__roles=[role])
        collective_offer = educational_factories.CollectiveOfferFactory(
            validation=OfferValidationStatus.PENDING, instructor=old_instructor
        )

        response = self.post_to_endpoint(
            authenticated_client,
            collective_offer_id=collective_offer.id,
            form={"instructor": ""},
        )
        assert response.status_code == 303

        expected_url = url_for("backoffice.collective_offer.list_collective_offers")
        assert response.location == expected_url

        collective_offer_list_url = url_for(
            "backoffice.collective_offer.list_collective_offers",
            q=collective_offer.id,
        )
        response = authenticated_client.get(collective_offer_list_url)

        assert response.status_code == 200

        assert collective_offer.instructor is None

    def test_cant_set_instructor_on_non_pending_offer(self, legit_user, authenticated_client):
        permission = db.session.query(perm_models.Permission).filter_by(name=self.needed_permission.name).one()
        role = perm_factories.RoleFactory(permissions=[permission])

        collective_offer = educational_factories.CollectiveOfferFactory(validation=OfferValidationStatus.APPROVED)

        new_instructor = users_factories.AdminFactory(backoffice_profile__roles=[role])

        response = self.post_to_endpoint(
            authenticated_client,
            collective_offer_id=collective_offer.id,
            form={"instructor": new_instructor.id},
        )
        assert response.status_code == 303

        expected_url = url_for("backoffice.collective_offer.list_collective_offers")
        assert response.location == expected_url

        collective_offer_list_url = url_for(
            "backoffice.collective_offer.list_collective_offers",
            q=collective_offer.id,
        )
        response = authenticated_client.get(collective_offer_list_url)

        assert response.status_code == 200
        assert "Seules les offres collectives en attente peuvent avoir un responsable" in response.data.decode("utf-8")

        assert collective_offer.instructor is None


class GetSetInstructorCollectiveOfferFormTest(GetEndpointHelper):
    endpoint = "backoffice.collective_offer.get_set_instructor_form"
    endpoint_kwargs = {"collective_offer_id": 1}
    needed_permission = perm_models.Permissions.MANAGE_OFFER_INSTRUCTOR

    def test_get_set_instructor_form_test(self, legit_user, authenticated_client):
        collective_offer = educational_factories.CollectiveOfferFactory()

        form_url = url_for(self.endpoint, collective_offer_id=collective_offer.id)

        with assert_num_queries(3):  # session + collective offer + bo users with permission
            response = authenticated_client.get(form_url)
            assert response.status_code == 200


class BatchSetInstructorCollectiveOffersTest(PostEndpointHelper):
    endpoint = "backoffice.collective_offer.batch_set_instructor"
    needed_permission = perm_models.Permissions.MANAGE_OFFER_INSTRUCTOR

    def test_batch_set_instructor_offers(self, legit_user, authenticated_client):
        permission = db.session.query(perm_models.Permission).filter_by(name=self.needed_permission.name).one()
        role = perm_factories.RoleFactory(permissions=[permission])
        old_instructor = users_factories.AdminFactory(backoffice_profile__roles=[role])
        new_instructor = users_factories.AdminFactory(backoffice_profile__roles=[role])

        no_instructor_offer = educational_factories.CollectiveOfferFactory(validation=OfferValidationStatus.PENDING)
        old_instructor_offer = educational_factories.CollectiveOfferFactory(
            validation=OfferValidationStatus.PENDING, instructor=old_instructor
        )
        collective_offers = [no_instructor_offer, old_instructor_offer]

        parameter_ids = ", ".join(str(collective_offer.id) for collective_offer in collective_offers)

        response = self.post_to_endpoint(
            authenticated_client,
            form={
                "object_ids": parameter_ids,
                "instructor": new_instructor.id,
            },
            headers={"hx-request": "true"},
        )

        for collective_offer in collective_offers:
            db.session.refresh(collective_offer)
            assert collective_offer.instructor == new_instructor

            cells = html_parser.extract_plain_row(
                response.data,
                id=f"collective-offer-row-{collective_offer.id}",
            )
            assert cells[2] == str(collective_offer.id)
            assert cells[6] == new_instructor.full_name

    def test_batch_set_instructor_collective_offers_wrong_id(self, legit_user, authenticated_client):
        fake_offer_ids = [123, 456]
        collective_offer = educational_factories.CollectiveOfferFactory(validation=OfferValidationStatus.PENDING)
        parameter_ids = f"{str(fake_offer_ids[0])}, {str(fake_offer_ids[1])}, {collective_offer}"

        permission = db.session.query(perm_models.Permission).filter_by(name=self.needed_permission.name).one()
        role = perm_factories.RoleFactory(permissions=[permission])
        new_instructor = users_factories.AdminFactory(backoffice_profile__roles=[role])

        response = self.post_to_endpoint(
            authenticated_client,
            form={
                "object_ids": parameter_ids,
                "instructor": new_instructor.id,
            },
        )

        assert response.status_code == 200
        assert len(response.data) == 0
        assert collective_offer.instructor is None
        collective_offer = db.session.query(educational_models.CollectiveOffer).filter_by(id=collective_offer.id).one()
        assert collective_offer.instructor is None
        non_existing_collective_offers = (
            db.session.query(educational_models.CollectiveOffer)
            .filter(educational_models.CollectiveOffer.id.in_(fake_offer_ids))
            .all()
        )
        assert len(non_existing_collective_offers) == 0


class GetBatchSetInstructorCollectiveOffersTest(GetEndpointHelper):
    endpoint = "backoffice.collective_offer.get_batch_set_instructor_form"
    needed_permission = perm_models.Permissions.MANAGE_OFFER_INSTRUCTOR

    def test_get_batch_set_instructor_form(self, legit_user, authenticated_client):
        url = url_for(self.endpoint)

        with assert_num_queries(2):  # session + bo users with permission
            response = authenticated_client.get(url)
            assert response.status_code == 200
