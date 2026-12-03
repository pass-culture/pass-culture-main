from datetime import datetime
from operator import attrgetter
from unittest.mock import patch

import pytest
from flask import url_for

from pcapi.connectors.dms.models import GraphQLApplicationStates
from pcapi.core.educational import factories as educational_factories
from pcapi.core.external.attributes.queue import REDIS_EMAIL_LIST_ATTRIBUTES_TO_UPDATE
from pcapi.core.finance import factories as finance_factories
from pcapi.core.finance import models as finance_models
from pcapi.core.history import constants as history_constants
from pcapi.core.history import factories as history_factories
from pcapi.core.history import models as history_models
from pcapi.core.offerers import constants as offerers_constants
from pcapi.core.offerers import factories as offerers_factories
from pcapi.core.offerers import models as offerers_models
from pcapi.core.offers import factories as offers_factories
from pcapi.core.permissions import models as perm_models
from pcapi.core.search import IndexationReason
from pcapi.core.testing import assert_num_queries
from pcapi.core.users import factories as users_factories
from pcapi.core.users import testing
from pcapi.models import db
from pcapi.models import offer_mixin
from pcapi.models.validation_status_mixin import ValidationStatus
from pcapi.routes.backoffice.filters import format_date_time
from pcapi.utils import date as date_utils

from .helpers import html_parser
from .helpers.get import GetEndpointHelper
from .helpers.post import PostEndpointHelper


pytestmark = [
    pytest.mark.usefixtures("db_session"),
    pytest.mark.backoffice,
]


class ListVenuesToValidateTest(GetEndpointHelper):
    endpoint = "backoffice.venues_validation.list_venues_to_validate"
    needed_permission = perm_models.Permissions.READ_PRO_ENTITY

    # - session + authenticated user (1 query)
    # - validation status count (1 query)
    # - offerer tags filter (1 query)
    expected_num_queries_when_no_query = 3
    # - get results (1 query)
    # - get results count (1 query)
    expected_num_queries = expected_num_queries_when_no_query + 2

    @pytest.mark.parametrize(
        "row_key,sort,order",
        [
            ("Date de la demande", None, None),
            ("Date de la demande", "", ""),
            ("Date de la demande", "dateCreated", "asc"),
            ("Date de la demande", "dateCreated", "desc"),
        ],
    )
    def test_list_venues_to_validate(self, authenticated_client, row_key, sort, order):
        assert False  # TODO
        _validated_offerers = [offerers_factories.UserOffererFactory().offerer for _ in range(3)]
        to_be_validated_offerers = []
        for _ in range(4):
            user_offerer = offerers_factories.UserNotValidatedOffererFactory()
            history_factories.ActionHistoryFactory(
                actionType=history_constants.ActionType.OFFERER_NEW,
                authorUser=users_factories.AdminFactory(),
                offerer=user_offerer.offerer,
                user=user_offerer.user,
                comment=None,
            )
            to_be_validated_offerers.append(user_offerer.offerer)

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(
                url_for("backoffice.venues_validation.list_venues_to_validate", order=order, sort=sort)
            )
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        # Without sort, table is ordered by dateCreated desc
        to_be_validated_offerers.sort(
            key=attrgetter(sort or "dateCreated"), reverse=(order == "desc") if sort else True
        )
        assert [row[row_key] for row in rows] == [
            offerer.dateCreated.strftime("%d/%m/%Y") for offerer in to_be_validated_offerers
        ]

    def test_payload_content(self, authenticated_client, offerer_tags):
        assert False  # TODO
        offerer = offerers_factories.NewOffererFactory(dateCreated=datetime.datetime(2022, 10, 3, 11))
        offerers_factories.DeletedUserOffererFactory(  # must no longer be displayed as the creator
            offerer=offerer,
            user__firstName="Deleted",
            dateCreated=datetime.datetime(2022, 9, 1),
        )
        offerers_factories.RejectedUserOffererFactory(  # must not be displayed as the creator
            offerer=offerer,
            user__firstName="Rejected",
            dateCreated=datetime.datetime(2022, 9, 15),
        )
        user_offerer = offerers_factories.UserNotValidatedOffererFactory(
            offerer=offerer,
            user__phoneNumber="+33610203040",
        )
        offerer = user_offerer.offerer
        offerers_factories.VenueFactory(managingOfferer=offerer, offererAddress__address__city="Marseille")
        offerers_factories.VenueFactory(managingOfferer=offerer, offererAddress__address__city="Lyon")
        tag = offerers_factories.OffererTagFactory(label="Magic Tag")
        category = (
            db.session.query(offerers_models.OffererTagCategory)
            .filter(offerers_models.OffererTagCategory.name == offerers_constants.HOMOLOGATION_TAG_CATEGORY_NAME)
            .one()
        )
        offerers_factories.OffererTagCategoryMappingFactory(tagId=tag.id, categoryId=category.id)
        offerers_factories.OffererTagMappingFactory(tagId=tag.id, offererId=offerer.id)

        other_category_tag = offerers_factories.OffererTagFactory(label="Festival")
        other_category = offerers_factories.OffererTagCategoryFactory(name="spectacle", label="Spectacles")
        offerers_factories.OffererTagCategoryMappingFactory(tagId=other_category_tag.id, categoryId=other_category.id)
        offerers_factories.OffererTagMappingFactory(tagId=other_category_tag.id, offererId=offerer.id)

        commenter = users_factories.AdminFactory(firstName="Inspecteur", lastName="Validateur")
        history_factories.ActionHistoryFactory(
            actionDate=datetime.datetime(2022, 10, 3, 12, 0),
            actionType=history_constants.ActionType.OFFERER_NEW,
            authorUser=commenter,
            offerer=offerer,
            user=user_offerer.user,
            comment=None,
        )
        history_factories.ActionHistoryFactory(
            actionDate=datetime.datetime(2022, 10, 3, 13, 1),
            actionType=history_constants.ActionType.COMMENT,
            authorUser=commenter,
            offerer=offerer,
            comment="Bla blabla",
        )
        history_factories.ActionHistoryFactory(
            actionDate=datetime.datetime(2022, 10, 3, 14, 2),
            actionType=history_constants.ActionType.OFFERER_PENDING,
            authorUser=commenter,
            offerer=offerer,
            comment="Houlala",
        )
        history_factories.ActionHistoryFactory(
            actionDate=datetime.datetime(2022, 10, 3, 15, 3),
            actionType=history_constants.ActionType.USER_OFFERER_VALIDATED,
            authorUser=commenter,
            offerer=offerer,
            user=user_offerer.user,
            comment=None,
        )

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url_for("backoffice.venues_validation.list_venues_to_validate"))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert len(rows) == 1
        assert rows[0]["ID"] == str(offerer.id)
        assert rows[0]["Nom"] == offerer.name
        assert rows[0]["État"] == "Nouvelle"
        assert tag.label in rows[0]["Tags"]
        assert other_category_tag.label in rows[0]["Tags"]
        assert rows[0]["Date de la demande"] == "03/10/2022"
        assert rows[0]["Documents reçus"] == ""
        assert rows[0]["Dernier commentaire"] == "Houlala"
        assert rows[0]["SIREN"] == offerer.siren
        assert rows[0]["Email"] == user_offerer.user.email
        assert rows[0]["Responsable"] == user_offerer.user.full_name
        assert rows[0]["Ville"] == "Lyon, Marseille"

        dms_adage_data = html_parser.extract(response.data, tag="tr", class_="collapse accordion-collapse")
        assert dms_adage_data == []

    def test_payload_content_no_action(self, authenticated_client):
        assert False  # TODO
        user_offerer = offerers_factories.UserNotValidatedOffererFactory(
            offerer__dateCreated=datetime.datetime(2022, 10, 3, 11, 59),
        )

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url_for("backoffice.venues_validation.list_venues_to_validate"))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert len(rows) == 1
        assert rows[0]["ID"] == str(user_offerer.offerer.id)
        assert rows[0]["Nom"] == user_offerer.offerer.name
        assert rows[0]["État"] == "Nouvelle"
        assert rows[0]["Date de la demande"] == "03/10/2022"
        assert rows[0]["Dernier commentaire"] == ""

    def test_payload_content_ae_documents_not_received(self, authenticated_client):
        assert False  # TODO
        user_offerer = offerers_factories.UserNotValidatedOffererFactory()
        offerers_factories.IndividualOffererSubscriptionFactory(
            offerer=user_offerer.offerer, isEmailSent=True, isCriminalRecordReceived=True
        )

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url_for("backoffice.venues_validation.list_venues_to_validate"))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert len(rows) == 1
        assert rows[0]["ID"] == str(user_offerer.offerer.id)
        assert rows[0]["Documents reçus"] == "Non"

    def test_payload_content_ae_documents_received(self, authenticated_client):
        assert False  # TODO
        user_offerer = offerers_factories.UserNotValidatedOffererFactory()
        offerers_factories.IndividualOffererSubscriptionFactory(
            offerer=user_offerer.offerer,
            isEmailSent=True,
            isCriminalRecordReceived=True,
            isExperienceReceived=True,
        )

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url_for("backoffice.venues_validation.list_venues_to_validate"))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert len(rows) == 1
        assert rows[0]["ID"] == str(user_offerer.offerer.id)
        assert rows[0]["Documents reçus"] == "Oui"

    def test_dms_adage_additional_data(self, authenticated_client):
        assert False  # TODO
        user_offerer = offerers_factories.UserNotValidatedOffererFactory()
        venue = offerers_factories.VenueFactory(managingOfferer=user_offerer.offerer)
        accepted_application = educational_factories.CollectiveDmsApplicationFactory(venue=venue, state="accepte")
        other_venue = offerers_factories.VenueFactory(managingOfferer=user_offerer.offerer)
        other_accepted_application = educational_factories.CollectiveDmsApplicationFactory(
            venue=other_venue, state="accepte"
        )
        other_rejected_application = educational_factories.CollectiveDmsApplicationFactory(
            venue=other_venue, state="refuse"
        )
        venueless_application = educational_factories.CollectiveDmsApplicationWithNoVenueFactory(
            siret=user_offerer.offerer.siren + "12345", state="accepte"
        )

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url_for("backoffice.venues_validation.list_venues_to_validate"))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert len(rows) == 1
        assert rows[0]["ID"] == str(user_offerer.offerer.id)

        dms_adage_data = html_parser.extract(response.data, tag="tr", class_="collapse accordion-collapse")[0]
        assert (
            f"Nom : {venue.name} SIRET : {accepted_application.siret} Statut du dossier DN ADAGE : Accepté Date de dernière modification : {format_date_time(accepted_application.lastChangeDate)}"
            in dms_adage_data
        )
        assert (
            f"Nom : {other_venue.name} SIRET : {other_accepted_application.siret} Statut du dossier DN ADAGE : Accepté Date de dernière modification : {format_date_time(other_accepted_application.lastChangeDate)}"
            in dms_adage_data
        )
        assert (
            f"Nom : {other_venue.name} SIRET : {other_rejected_application.siret} Statut du dossier DN ADAGE : Refusé Date de dernière modification : {format_date_time(other_rejected_application.lastChangeDate)}"
            in dms_adage_data
        )
        assert (
            f"Dossier sans partenaire culturel SIRET : {venueless_application.siret} Statut du dossier DN ADAGE : Accepté Date de dernière modification : {format_date_time(venueless_application.lastChangeDate)}"
            in dms_adage_data
        )

    @pytest.mark.parametrize(
        "total_items, pagination_config, expected_total_pages, expected_page, expected_items",
        (
            (31, {"limit": 10}, 4, 1, 10),
            (31, {"limit": 10, "page": 1}, 4, 1, 10),
            (31, {"limit": 10, "page": 3}, 4, 3, 10),
            (31, {"limit": 10, "page": 4}, 4, 4, 1),
            (20, {"limit": 10, "page": 1}, 2, 1, 10),
            (27, {"page": 1}, 1, 1, 27),
            (10, {"limit": 25, "page": 1}, 1, 1, 10),
            (1, {"limit": None, "page": 1}, 1, 1, 1),
            (1, {"limit": "", "page": 1}, 1, 1, 1),  # ensure that it does not crash (fallbacks to default)
        ),
    )
    def test_list_pagination(
        self,
        authenticated_client,
        total_items,
        pagination_config,
        expected_total_pages,
        expected_page,
        expected_items,
    ):
        assert False  # TODO
        for _ in range(total_items):
            offerers_factories.UserNotValidatedOffererFactory()

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(
                url_for("backoffice.venues_validation.list_venues_to_validate", **pagination_config)
            )
            assert response.status_code == 200

        assert html_parser.count_table_rows(response.data) == expected_items
        assert html_parser.extract_pagination_info(response.data) == (
            expected_page,
            expected_total_pages,
            total_items,
        )

    @pytest.mark.parametrize(
        "region_filter, expected_venue_names",
        (
            (["Bretagne"], {"A", "B", "D", "E"}),
            (["Normandie", "Pays de la Loire"], {"C", "F"}),
        ),
    )
    def test_list_filtering_by_region(
        self, authenticated_client, region_filter, expected_venue_names, offerers_to_be_validated
    ):
        assert False  # TODO
        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(
                url_for(
                    "backoffice.venues_validation.list_venues_to_validate",
                    regions=region_filter,
                    status=["NEW", "PENDING"],
                )
            )
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {row["Nom"] for row in rows} == expected_venue_names

    @pytest.mark.parametrize(
        "tag_filter, expected_venue_names",
        (
            (["Top acteur"], {"B", "E", "F"}),
            (["Collectivité"], {"C", "E"}),
            (["Établissement public"], {"D", "F"}),
            (["Établissement public", "Top acteur"], {"F"}),
            (["Festival"], {"D", "F"}),
        ),
    )
    def test_list_filtering_by_tags(
        self, authenticated_client, tag_filter, expected_venue_names, offerers_to_be_validated
    ):
        assert False  # TODO
        tags = (
            db.session.query(offerers_models.OffererTag)
            .filter(offerers_models.OffererTag.label.in_(tag_filter))
            .with_entities(offerers_models.OffererTag.id)
            .all()
        )
        tags_ids = [_id for (_id,) in tags]

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(
                url_for(
                    "backoffice.venues_validation.list_venues_to_validate", tags=tags_ids, status=["NEW", "PENDING"]
                )
            )
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {row["Nom"] for row in rows} == expected_venue_names

    def test_list_filtering_by_date(self, authenticated_client):
        assert False  # TODO
        # Created before requested range, excluded from results:
        offerers_factories.UserNotValidatedOffererFactory(offerer__dateCreated=datetime.datetime(2022, 11, 4, 4))
        # Created within requested range: Nov 4 23:45 UTC is Nov 5 00:45 CET
        user_offerer_2 = offerers_factories.UserNotValidatedOffererFactory(
            offerer__dateCreated=datetime.datetime(2022, 11, 4, 23, 45)
        )
        # Within requested range:
        user_offerer_3 = offerers_factories.UserNotValidatedOffererFactory(
            offerer__dateCreated=datetime.datetime(2022, 11, 6, 5)
        )
        # Excluded from results: Nov 8 23:15 UTC is Now 9 00:15 CET
        offerers_factories.UserNotValidatedOffererFactory(offerer__dateCreated=datetime.datetime(2022, 11, 8, 23, 15))
        # Excluded from results:
        offerers_factories.UserNotValidatedOffererFactory(offerer__dateCreated=datetime.datetime(2022, 11, 10, 7))

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(
                url_for(
                    "backoffice.venues_validation.list_venues_to_validate",
                    from_date="2022-11-05",
                    to_date="2022-11-08",
                )
            )
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert [int(row["ID"]) for row in rows] == [uo.offerer.id for uo in (user_offerer_3, user_offerer_2)]

    def test_list_filtering_by_invalid_date(self, authenticated_client):
        assert False  # TODO
        with assert_num_queries(self.expected_num_queries_when_no_query + 1):  # rollback transaction
            response = authenticated_client.get(
                url_for(
                    "backoffice.venues_validation.list_venues_to_validate",
                    from_date="05/11/2022",
                )
            )
            assert response.status_code == 400

        assert "Date invalide" in response.data.decode("utf-8")

    @pytest.mark.parametrize("search_filter", ["123004004", "123 004 004", "  123004004 ", "123004004\n"])
    def test_list_search_by_siren(self, authenticated_client, offerers_to_be_validated, search_filter):
        assert False  # TODO
        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(
                url_for("backoffice.venues_validation.list_venues_to_validate", q=search_filter, status="PENDING")
            )
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {row["Nom"] for row in rows} == {"D"}

    def test_list_search_by_rid7(self, authenticated_client):
        assert False  # TODO
        nc_offerer = offerers_factories.NotValidatedCaledonianOffererFactory()
        rid7 = nc_offerer.siren[2:]

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url_for("backoffice.venues_validation.list_venues_to_validate", q=rid7))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {row["Nom"] for row in rows} == {nc_offerer.name}

    @pytest.mark.parametrize("postal_code", ["35400", "35 400"])
    def test_list_search_by_postal_code(self, authenticated_client, offerers_to_be_validated, postal_code):
        assert False  # TODO
        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(
                url_for("backoffice.venues_validation.list_venues_to_validate", q=postal_code)
            )
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {row["Nom"] for row in rows} == {"E"}

    def test_list_search_by_department_code(self, authenticated_client, offerers_to_be_validated):
        assert False  # TODO
        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url_for("backoffice.venues_validation.list_venues_to_validate", q="35"))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {row["Nom"] for row in rows} == {"A", "E"}

    def test_list_search_by_city(self, authenticated_client, offerers_to_be_validated):
        assert False  # TODO
        # Ensure that outerjoin does not cause too many rows returned
        offerers_factories.UserOffererFactory.create_batch(3, offerer=offerers_to_be_validated[1])

        # Search "quimper" => results include "Quimper" and "Quimperlé"
        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(
                url_for("backoffice.venues_validation.list_venues_to_validate", q="quimper", status="PENDING")
            )
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {row["Nom"] for row in rows} == {"B", "D"}
        assert html_parser.extract_pagination_info(response.data) == (1, 1, 2)

    @pytest.mark.parametrize("search_filter", ["1", "1234", "123456", "12345678", "12345678912345", "  1234"])
    def test_list_search_by_invalid_number_of_digits(self, authenticated_client, search_filter):
        assert False  # TODO
        with assert_num_queries(self.expected_num_queries_when_no_query + 1):  # rollback transaction
            response = authenticated_client.get(
                url_for("backoffice.venues_validation.list_venues_to_validate", q=search_filter)
            )
            assert response.status_code == 400

        assert (
            "Le nombre de chiffres ne correspond pas à un SIREN, RID7, code postal, département ou ID DN CB"
            in response.data.decode("utf-8")
        )

    def test_list_search_by_email(self, authenticated_client, offerers_to_be_validated):
        assert False  # TODO
        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(
                url_for("backoffice.venues_validation.list_venues_to_validate", q="sadi@example.com", status="PENDING")
            )
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {row["Nom"] for row in rows} == {"B"}

    def test_list_search_by_user_name(self, authenticated_client, offerers_to_be_validated):
        assert False  # TODO
        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(
                url_for("backoffice.venues_validation.list_venues_to_validate", q="Felix faure")
            )
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {row["Nom"] for row in rows} == {"C"}

    @pytest.mark.parametrize(
        "search_filter, expected_venue_names",
        (
            ("cinema de la plage", {"Cinéma de la Plage"}),
            ("cinéma", {"Cinéma de la Petite Plage", "Cinéma de la Plage", "Cinéma du Centre"}),
            ("Plage", {"Librairie de la Plage", "Cinéma de la Petite Plage", "Cinéma de la Plage"}),
            ("Librairie du Centre", set()),
        ),
    )
    def test_list_search_by_name(self, authenticated_client, search_filter, expected_venue_names):
        assert False  # TODO
        for name in (
            "Librairie de la Plage",
            "Cinéma de la Petite Plage",
            "Cinéma du Centre",
            "Cinéma de la Plage",
        ):
            offerers_factories.NewOffererFactory(name=name)

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(
                url_for("backoffice.venues_validation.list_venues_to_validate", q=search_filter)
            )
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {row["Nom"] for row in rows} == expected_venue_names

    @pytest.mark.parametrize(
        "status_filter, expected_status, expected_venue_names",
        (
            ("NEW", 200, {"A", "C", "E"}),
            ("PENDING", 200, {"B", "D", "F"}),
            (["NEW", "PENDING"], 200, {"A", "B", "C", "D", "E", "F"}),
            ("VALIDATED", 200, {"G"}),
            ("REJECTED", 200, {"H"}),
            ("CLOSED", 200, {"Z"}),
            (None, 200, {"C", "A", "E"}),  # status NEW as default
            ("OTHER", 400, set()),  # unknown value
            (["REJECTED", "OTHER"], 400, set()),
        ),
    )
    def test_list_filtering_by_status(
        self, authenticated_client, status_filter, expected_status, expected_venue_names, offerers_to_be_validated
    ):
        assert False  # TODO
        offerers_factories.ClosedOffererFactory(name="Z")

        expected_num_queries = self.expected_num_queries if expected_status == 200 else self.expected_num_queries - 1
        with assert_num_queries(expected_num_queries):
            response = authenticated_client.get(
                url_for("backoffice.venues_validation.list_venues_to_validate", status=status_filter)
            )
            assert response.status_code == expected_status

        if expected_status == 200:
            rows = html_parser.extract_table_rows(response.data)
            assert {row["Nom"] for row in rows} == expected_venue_names
        else:
            assert html_parser.count_table_rows(response.data) == 0

    def test_list_filtering_by_ae_documents_received(self, authenticated_client, offerers_to_be_validated):
        assert False  # TODO
        _, yes, no1, no2, _, _ = offerers_to_be_validated

        offerers_factories.IndividualOffererSubscriptionFactory(
            offerer=yes, isEmailSent=True, isCriminalRecordReceived=True, isExperienceReceived=True
        )
        offerers_factories.IndividualOffererSubscriptionFactory(
            offerer=no1, isEmailSent=True, isCertificateReceived=True
        )
        offerers_factories.IndividualOffererSubscriptionFactory(offerer=no2, isEmailSent=True)

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(
                url_for(
                    "backoffice.venues_validation.list_venues_to_validate",
                    status=["NEW", "PENDING"],
                    ae_documents_received="no",
                )
            )
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {int(row["ID"]) for row in rows} == {no1.id, no2.id}

    def test_list_filtering_by_instructor(self, authenticated_client, offerers_to_be_validated):
        assert False  # TODO
        _, pending1, _, pending2, _, pending3 = offerers_to_be_validated

        instructor = users_factories.AdminFactory()
        instructor_id = instructor.id
        other_instructor = users_factories.AdminFactory()

        history_factories.ActionHistoryFactory(
            actionType=history_constants.ActionType.OFFERER_PENDING,
            authorUser=instructor,
            offerer=pending1,
        )

        history_factories.ActionHistoryFactory(
            actionDate=date_utils.get_naive_utc_now() - datetime.timedelta(minutes=10),
            actionType=history_constants.ActionType.OFFERER_PENDING,
            authorUser=other_instructor,
            offerer=pending2,
        )
        history_factories.ActionHistoryFactory(
            actionType=history_constants.ActionType.USER_OFFERER_PENDING,
            authorUser=instructor,
            user=users_factories.NonAttachedProFactory(),
            offerer=pending2,
        )

        history_factories.ActionHistoryFactory(
            actionDate=date_utils.get_naive_utc_now() - datetime.timedelta(minutes=10),
            actionType=history_constants.ActionType.OFFERER_PENDING,
            authorUser=instructor,
            offerer=pending3,
        )
        history_factories.ActionHistoryFactory(
            actionType=history_constants.ActionType.OFFERER_PENDING,
            authorUser=other_instructor,
            offerer=pending3,
        )

        # +1 query to fill in instructor filter
        with assert_num_queries(self.expected_num_queries + 1):
            response = authenticated_client.get(
                url_for(
                    "backoffice.venues_validation.list_venues_to_validate",
                    status="PENDING",
                    instructors=instructor_id,
                )
            )
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {int(row["ID"]) for row in rows} == {pending1.id}

    @pytest.mark.parametrize(
        "dms_status_filter, expected_status, expected_venue_names",
        (
            ("accepted", 200, {"A", "E"}),
            ("on_going", 200, {"B"}),
            (["accepted", "on_going"], 200, {"A", "B", "E"}),
            ("draft", 200, {"C"}),
            ("without_continuation", 200, {"D"}),
            ("refused", 200, {"A"}),
            (None, 200, {"A", "B", "C", "D", "E", "F"}),  # same as default
            ("OTHER", 400, set()),  # unknown value
            (["accepted", "OTHER"], 400, set()),
        ),
    )
    def test_list_filtering_by_dms_adage_status(
        self,
        authenticated_client,
        dms_status_filter,
        expected_status,
        expected_venue_names,
        offerers_to_be_validated,
    ):
        assert False  # TODO
        expected_num_queries = self.expected_num_queries if expected_status == 200 else self.expected_num_queries - 1
        with assert_num_queries(expected_num_queries):
            response = authenticated_client.get(
                url_for(
                    "backoffice.venues_validation.list_venues_to_validate",
                    dms_adage_status=dms_status_filter,
                    status=["NEW", "PENDING"],
                )
            )
            assert response.status_code == expected_status

        if expected_status == 200:
            rows = html_parser.extract_table_rows(response.data)
            assert {row["Nom"] for row in rows} == expected_venue_names
        else:
            assert html_parser.count_table_rows(response.data) == 0

    @pytest.mark.parametrize(
        "query", ["123a456b789c", "123A456B789C", "PRO-123a456b789c", "124578235689", "PRO-124578235689"]
    )
    def test_list_filtering_by_dms_token(self, authenticated_client, query, offerers_to_be_validated):
        assert False  # TODO
        user_offerer = offerers_factories.UserNotValidatedOffererFactory()
        offerers_factories.VenueFactory(managingOfferer=user_offerer.offerer, dmsToken="123a456b789c")
        offerers_factories.VenueFactory(managingOfferer=user_offerer.offerer, dmsToken="124578235689")

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(
                url_for("backoffice.venues_validation.list_venues_to_validate", q=query)
            )
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert len(rows) == 1
        assert rows[0]["ID"] == str(user_offerer.offerer.id)

    @pytest.mark.parametrize(
        "query, dms_status_filter",
        (
            ("124578235689", "accepted"),
            ("PRO-124578235689", "on_going"),
            ("124578235689", None),
            (None, "accepted"),
        ),
    )
    def test_list_filtering_with_filters_using_same_joins(
        self, authenticated_client, query, dms_status_filter, offerers_to_be_validated
    ):
        assert False  # TODO
        user_offerer = offerers_factories.UserNotValidatedOffererFactory()
        offerers_factories.VenueFactory(managingOfferer=user_offerer.offerer, dmsToken="124578235689")

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(
                url_for(
                    "backoffice.venues_validation.list_venues_to_validate",
                    q=query,
                    dms_adage_status=dms_status_filter,
                )
            )
            assert response.status_code == 200

    def test_no_venue(self, authenticated_client):
        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url_for("backoffice.venues_validation.list_venues_to_validate"))
            assert response.status_code == 200

        assert html_parser.count_table_rows(response.data) == 0


class ActivateOrDeactivateVenueHelper(PostEndpointHelper):
    offerer_initial_status = ValidationStatus.VALIDATED
    offerer_initially_active = True
    indexation_reason = NotImplemented
    default_form_data = {"comment": "Test"}

    def test_should_update_brevo_contacts(self, authenticated_client, redis):
        assert False  # TODO
        offerer = offerers_factories.OffererFactory(
            validationStatus=self.offerer_initial_status, isActive=self.offerer_initially_active
        )
        venue = offerers_factories.VenueFactory(managingOfferer=offerer)
        users_offerer = offerers_factories.UserOffererFactory.create_batch(2, offerer=offerer)

        response = self.post_to_endpoint(authenticated_client, offerer_id=offerer.id, form=self.default_form_data)
        assert response.status_code == 303

        assert redis.smembers(REDIS_EMAIL_LIST_ATTRIBUTES_TO_UPDATE) == {
            venue.bookingEmail,
            users_offerer[0].user.email,
            users_offerer[1].user.email,
        }

    def test_should_update_zendesk_sell(self, authenticated_client):
        assert False  # TODO
        offerer = offerers_factories.OffererFactory(
            validationStatus=self.offerer_initial_status, isActive=self.offerer_initially_active
        )
        offerers_factories.VenueFactory(managingOfferer=offerer)

        response = self.post_to_endpoint(authenticated_client, offerer_id=offerer.id, form=self.default_form_data)
        assert response.status_code == 303

        assert testing.zendesk_sell_requests == [
            {
                "action": "update",
                "id": offerer.id,
                "type": "Offerer",
                "zendesk_id": "1111111",
            }
        ]

    @patch("pcapi.core.search.async_index_collective_offer_template_ids")
    @patch("pcapi.core.search.async_index_offers_of_venue_ids")
    @patch("pcapi.core.search.async_index_venue_ids")
    def test_should_reindex_offers(
        self,
        mock_async_index_venue_ids,
        mock_async_index_offers_of_venue_ids,
        mock_async_index_collective_offer_template_ids,
        authenticated_client,
    ):
        assert False  # TODO
        offerer = offerers_factories.OffererFactory(
            validationStatus=self.offerer_initial_status, isActive=self.offerer_initially_active
        )
        venues = offerers_factories.VenueFactory.create_batch(2, managingOfferer=offerer)
        collective_offer_templates = []
        for venue in venues:
            offers_factories.OfferFactory(venue=venue)
            collective_offer_templates += educational_factories.CollectiveOfferTemplateFactory.create_batch(
                2, venue=venue
            )

        response = self.post_to_endpoint(authenticated_client, offerer_id=offerer.id, form=self.default_form_data)
        assert response.status_code == 303

        mock_async_index_venue_ids.assert_called_once_with(
            {venue.id for venue in venues},
            reason=self.indexation_reason,
        )
        mock_async_index_offers_of_venue_ids.assert_called_once_with(
            {venue.id for venue in venues},
            reason=self.indexation_reason,
        )
        mock_async_index_collective_offer_template_ids.assert_called_once_with(
            {collective_offer_template.id for collective_offer_template in collective_offer_templates},
            reason=self.indexation_reason,
        )


class ActivateVenueHelper(ActivateOrDeactivateVenueHelper):
    offerer_initially_active = False
    indexation_reason = IndexationReason.OFFERER_ACTIVATION


class DeactivateVenueHelper(ActivateOrDeactivateVenueHelper):
    offerer_initially_active = True
    indexation_reason = IndexationReason.OFFERER_DEACTIVATION


class GetValidateOrRejectVenueFormTestHelper(GetEndpointHelper):
    endpoint_kwargs = {"venue_id": 1}
    needed_permission = perm_models.Permissions.VALIDATE_OFFERER

    # session + venue + pending bank accounts + pending collective applications
    expected_num_queries = 4

    def test_get_form(self, legit_user, authenticated_client):
        venue = offerers_factories.PendingVenueFactory()
        url = url_for(self.endpoint, venue_id=venue.id)

        db.session.expire(venue)

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url)
            assert response.status_code == 200

        content = html_parser.content_as_text(response.data)
        assert venue.publicName.upper() in content
        assert "coordonnées bancaires" not in content

    def test_get_form_with_bank_account(self, legit_user, authenticated_client):
        venue = offerers_factories.PendingVenueFactory()
        finance_factories.BankAccountFactory.create(
            offerer=venue.managingOfferer, status=finance_models.BankAccountApplicationStatus.REFUSED
        )
        bank_account = finance_factories.BankAccountFactory.create(
            offerer=venue.managingOfferer, status=finance_models.BankAccountApplicationStatus.ON_GOING
        )

        url = url_for(self.endpoint, venue_id=venue.id)

        db.session.expire(venue)

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url)
            assert response.status_code == 200

        content = html_parser.content_as_text(response.data)
        assert (
            "Un dossier de coordonnées bancaires est en cours sur Démarche Numérique pour cette entité juridique, son traitement n'est pas automatique, ne l'oublions pas : "
            f"Dossier n°{bank_account.dsApplicationId} : En instruction" in content
        )

    def test_get_form_with_several_bank_accounts(self, legit_user, authenticated_client):
        venue = offerers_factories.PendingVenueFactory()
        for status in list(finance_models.BankAccountApplicationStatus):
            finance_factories.BankAccountFactory.create(offerer=venue.managingOfferer, status=status)

        url = url_for(self.endpoint, venue_id=venue.id)

        db.session.expire(venue)

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url)
            assert response.status_code == 200

        content = html_parser.content_as_text(response.data)
        assert (
            "3 dossiers de coordonnées bancaires sont en cours sur Démarche Numérique pour cette entité juridique, leur traitement n'est pas automatique, ne les oublions pas"
            in content
        )

    def test_get_form_with_collective_application(self, legit_user, authenticated_client):
        venue = offerers_factories.PendingVenueFactory()
        educational_factories.CollectiveDmsApplicationFactory(venue=venue, state=GraphQLApplicationStates.refused.value)
        collective_application = educational_factories.CollectiveDmsApplicationFactory(
            venue=venue, state=GraphQLApplicationStates.on_going.value
        )

        url = url_for(self.endpoint, venue_id=venue.id)

        db.session.expire(venue)

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url)
            assert response.status_code == 200

        content = html_parser.content_as_text(response.data)
        assert (
            "Un dossier ADAGE est en cours sur Démarche Numérique pour cette entité juridique, son traitement n'est pas automatique, ne l'oublions pas : "
            f"Dossier n°{collective_application.application} : En instruction" in content
        )

    def test_get_form_with_several_collective_applications(self, legit_user, authenticated_client):
        venue = offerers_factories.PendingVenueFactory()
        for state in list(GraphQLApplicationStates):
            educational_factories.CollectiveDmsApplicationFactory(venue=venue, state=state.value)

        url = url_for(self.endpoint, venue_id=venue.id)

        db.session.expire(venue)

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url)
            assert response.status_code == 200

        content = html_parser.content_as_text(response.data)
        assert (
            "2 dossiers ADAGE sont en cours sur Démarche Numérique pour cette entité juridique, leur traitement n'est pas automatique, ne les oublions pas"
            in content
        )


class GetValidateVenueFormTest(GetValidateOrRejectVenueFormTestHelper):
    endpoint = "backoffice.venues_validation.get_validate_venue_form"


class ValidateVenueTest(ActivateVenueHelper):
    endpoint = "backoffice.venues_validation.validate_venue"
    endpoint_kwargs = {"venue_id": 1}
    needed_permission = perm_models.Permissions.VALIDATE_OFFERER
    offerer_initial_status = ValidationStatus.NEW
    indexation_reason = IndexationReason.OFFERER_VALIDATION

    @pytest.mark.parametrize(
        "review_all_offers,confidence_level", [("", None), ("on", offerers_models.OffererConfidenceLevel.MANUAL_REVIEW)]
    )
    def test_validate_venue(self, legit_user, authenticated_client, review_all_offers, confidence_level):
        assert False  # TODO
        user_offerer = offerers_factories.UserNotValidatedOffererFactory()
        offerer = user_offerer.offerer
        venues = offerers_factories.VenueFactory.create_batch(
            2, managingOfferer=offerer, validationStatus=offerers_models.VenueValidationStatus.PENDING
        )

        response = self.post_to_endpoint(
            authenticated_client,
            offerer_id=offerer.id,
            form={"comment": "Test", "review_all_offers": review_all_offers},
        )

        assert response.status_code == 303

        db.session.refresh(user_offerer)
        assert offerer.isValidated
        assert offerer.isActive
        assert user_offerer.user.has_pro_role
        assert not user_offerer.user.has_non_attached_pro_role
        assert venues[0].validationStatus == offerers_models.VenueValidationStatus.APPROVED
        assert venues[1].validationStatus == offerers_models.VenueValidationStatus.APPROVED

        action = db.session.query(history_models.ActionHistory).one()
        assert action.actionType == history_constants.ActionType.OFFERER_VALIDATED
        assert action.actionDate is not None
        assert action.authorUserId == legit_user.id
        assert action.userId == user_offerer.user.id
        assert action.offererId == offerer.id
        assert action.venueId is None
        assert action.comment == "Test"

        assert offerer.confidenceLevel == confidence_level

        if confidence_level:
            assert action.extraData["modified_info"] == {
                "confidenceRule.confidenceLevel": {"old_info": None, "new_info": confidence_level.name}
            }

    def test_validate_venue_from_htmx(self, legit_user, authenticated_client):
        assert False  # TODO
        offerer = offerers_factories.RejectedOffererFactory()

        response = self.post_to_endpoint(
            authenticated_client,
            offerer_id=offerer.id,
            headers={"hx-request": "true"},
        )

        assert response.status_code == 200

        cells = html_parser.extract_plain_row(response.data, id=f"offerer-row-{offerer.id}")
        assert cells[2] == str(offerer.id)

    def test_validate_rejected_venue(self, legit_user, authenticated_client):
        assert False  # TODO
        offerer = offerers_factories.RejectedOffererFactory()

        response = self.post_to_endpoint(authenticated_client, offerer_id=offerer.id)

        assert response.status_code == 303

        db.session.refresh(offerer)
        assert offerer.isValidated
        assert offerer.isActive

    def test_validate_venue_returns_404_if_venue_is_not_found(self, authenticated_client):
        assert False  # TODO
        response = self.post_to_endpoint(authenticated_client, offerer_id=1)

        assert response.status_code == 404

    def test_cannot_validate_venue_already_validated(self, authenticated_client):
        assert False  # TODO
        user_offerer = offerers_factories.UserOffererFactory()

        response = self.post_to_endpoint(authenticated_client, offerer_id=user_offerer.offererId)

        assert response.status_code == 303

        assert (
            html_parser.extract_alert(authenticated_client.get(response.location).data)
            == f"L'entité juridique {user_offerer.offerer.name} est déjà validée"
        )

    def test_offers_set_as_pending_when_review_all_offers_checked(self, authenticated_client):
        assert False  # TODO
        user_offerer = offerers_factories.UserNotValidatedOffererFactory()
        offerer = user_offerer.offerer
        approved_offer = offers_factories.OfferFactory(
            venue__managingOfferer=offerer,
            validation=offer_mixin.OfferValidationStatus.APPROVED,
            lastValidationType=offer_mixin.OfferValidationType.AUTO,
            lastValidationDate=date_utils.get_naive_utc_now() - datetime.timedelta(days=1),
            lastValidationPrice=10.10,
        )
        draft_offer = offers_factories.DraftOfferFactory(
            venue__managingOfferer=offerer,
        )
        pending_offer = offers_factories.OfferFactory(
            venue__managingOfferer=offerer, validation=offer_mixin.OfferValidationStatus.PENDING
        )
        rejected_offer = offers_factories.OfferFactory(
            venue__managingOfferer=offerer, validation=offer_mixin.OfferValidationStatus.REJECTED
        )
        other_offer = offers_factories.OfferFactory(
            validation=offer_mixin.OfferValidationStatus.APPROVED,
            lastValidationType=offer_mixin.OfferValidationType.AUTO,
            lastValidationDate=date_utils.get_naive_utc_now() - datetime.timedelta(days=1),
            lastValidationPrice=10.10,
        )

        response = self.post_to_endpoint(
            authenticated_client,
            offerer_id=offerer.id,
            form={"comment": "Test", "review_all_offers": "on"},
        )

        assert response.status_code == 303

        assert approved_offer.validation == offer_mixin.OfferValidationStatus.PENDING
        assert approved_offer.lastValidationType is None
        assert approved_offer.lastValidationDate is None
        assert approved_offer.lastValidationPrice is None

        assert draft_offer.validation == offer_mixin.OfferValidationStatus.DRAFT
        assert pending_offer.validation == offer_mixin.OfferValidationStatus.PENDING
        assert rejected_offer.validation == offer_mixin.OfferValidationStatus.REJECTED
        assert other_offer.validation == offer_mixin.OfferValidationStatus.APPROVED

    def test_offers_do_not_set_as_pending_when_review_all_offers_not_checked(self, authenticated_client):
        assert False  # TODO
        user_offerer = offerers_factories.UserNotValidatedOffererFactory()
        offerer = user_offerer.offerer
        approved_offer = offers_factories.OfferFactory(
            venue__managingOfferer=offerer,
            validation=offer_mixin.OfferValidationStatus.APPROVED,
            lastValidationType=offer_mixin.OfferValidationType.AUTO,
            lastValidationDate=date_utils.get_naive_utc_now() - datetime.timedelta(days=1),
            lastValidationPrice=10.10,
        )

        response = self.post_to_endpoint(
            authenticated_client,
            offerer_id=offerer.id,
            form={"comment": "Test", "review_all_offers": ""},
        )

        assert response.status_code == 303

        assert approved_offer.validation == offer_mixin.OfferValidationStatus.APPROVED
        assert approved_offer.lastValidationType == offer_mixin.OfferValidationType.AUTO


class GetRejectVenueFormTest(GetValidateOrRejectVenueFormTestHelper):
    endpoint = "backoffice.venues_validation.get_reject_venue_form"


class RejectOffererTest(DeactivateVenueHelper):
    endpoint = "backoffice.venues_validation.reject_venue"
    endpoint_kwargs = {"offerer_id": 1}
    needed_permission = perm_models.Permissions.VALIDATE_OFFERER
    default_form_data = {"rejection_reason": "ELIGIBILITY"}
    offerer_initial_status = ValidationStatus.VALIDATED

    def test_reject_venue(self, legit_user, authenticated_client):
        assert False  # TODO
        user = users_factories.NonAttachedProFactory()
        venue = offerers_factories.PendingVenueFactory()
        user_offerer = offerers_factories.UserOffererFactory(user=user, offerer=offerer)
        venue = offerers_factories.VenueFactory(
            managingOfferer=offerer, validationStatus=offerers_models.VenueValidationStatus.PENDING
        )
        form = {"rejection_reason": "ELIGIBILITY"}

        response = self.post_to_endpoint(authenticated_client, offerer_id=offerer.id, form=form)

        assert response.status_code == 303

        db.session.refresh(user)
        db.session.refresh(offerer)
        db.session.refresh(user_offerer)
        db.session.refresh(venue)
        assert not offerer.isValidated
        assert not offerer.isActive
        assert offerer.isRejected
        assert not user.has_pro_role
        assert user.has_non_attached_pro_role
        assert user_offerer.validationStatus == ValidationStatus.REJECTED
        assert venue.validationStatus == offerers_models.VenueValidationStatus.REJECTED

        action = (
            db.session.query(history_models.ActionHistory)
            .filter_by(actionType=history_constants.ActionType.OFFERER_REJECTED)
            .one()
        )
        assert action.actionDate is not None
        assert action.authorUserId == legit_user.id
        assert action.userId == user.id
        assert action.offererId == offerer.id
        assert action.venueId is None
        assert action.extraData == {"rejection_reason": offerers_models.OffererRejectionReason.ELIGIBILITY.name}

        action = (
            db.session.query(history_models.ActionHistory)
            .filter_by(actionType=history_constants.ActionType.USER_OFFERER_REJECTED)
            .one()
        )
        assert action.actionDate is not None
        assert action.authorUserId == legit_user.id
        assert action.userId == user.id
        assert action.offererId == offerer.id
        assert action.venueId is None

    def test_reject_venue_htmx(self, legit_user, authenticated_client):
        assert False  # TODO
        user = users_factories.NonAttachedProFactory()
        venue = offerers_factories.PendingVenueFactory()
        offerers_factories.UserOffererFactory(user=user, offerer=offerer)
        form = {"rejection_reason": "ELIGIBILITY"}

        response = self.post_to_endpoint(
            authenticated_client,
            offerer_id=offerer.id,
            form=form,
            headers={"hx-request": "true"},
        )

        assert response.status_code == 200
        cells = html_parser.extract_plain_row(response.data, id=f"offerer-row-{offerer.id}")
        assert cells[2] == str(offerer.id)

    def test_reject_venue_keep_pro_role(self, authenticated_client):
        assert False  # TODO
        user = users_factories.ProFactory()
        offerers_factories.UserOffererFactory(user=user)  # already validated
        venue = offerers_factories.PendingVenueFactory()
        offerers_factories.UserOffererFactory(user=user, offerer=offerer)  # deleted when rejected
        form = {"rejection_reason": "ELIGIBILITY"}

        response = self.post_to_endpoint(authenticated_client, offerer_id=offerer.id, form=form)

        assert response.status_code == 303

        db.session.refresh(user)
        db.session.refresh(offerer)
        assert offerer.isRejected
        assert user.has_pro_role
        assert not user.has_non_attached_pro_role

    def test_reject_venue_returns_404_if_venue_is_not_found(self, authenticated_client):
        response = self.post_to_endpoint(authenticated_client, venue_id=1)

        assert response.status_code == 404

    def test_cannot_reject_venue_already_rejected(self, authenticated_client):
        assert False  # TODO
        offerer = offerers_factories.RejectedOffererFactory(name="Test")
        form = {"rejection_reason": "ELIGIBILITY"}

        response = self.post_to_endpoint(authenticated_client, offerer_id=offerer.id, form=form)

        assert response.status_code == 303
        assert (
            html_parser.extract_alert(authenticated_client.get(response.location).data)
            == "L'entité juridique Test est déjà rejetée"
        )

    def test_cannot_reject_venue_without_reason(self, authenticated_client):
        assert False  # TODO
        venue = offerers_factories.PendingVenueFactory()
        form = {"rejection_reason": ""}

        response = self.post_to_endpoint(authenticated_client, offerer_id=offerer.id, form=form)

        assert response.status_code == 303
        assert (
            html_parser.extract_alert(authenticated_client.get(response.location).data)
            == "Les données envoyées comportent des erreurs. Raison du rejet : Information obligatoire ;"
        )

    def test_no_script_injection_in_venue_name(self, legit_user, authenticated_client):
        assert False  # TODO
        offerer = offerers_factories.NewOffererFactory(name="<script>alert('coucou')</script>")
        form = {"rejection_reason": "ELIGIBILITY"}

        response = self.post_to_endpoint(authenticated_client, offerer_id=offerer.id, form=form)
        assert response.status_code == 303
        assert (
            html_parser.extract_alert(authenticated_client.get(response.location).data)
            == "L'entité juridique <script>alert('coucou')</script> a été rejetée"
        )


class GetVenuePendingFormTest(GetEndpointHelper):
    endpoint = "backoffice.venues_validation.get_venue_pending_form"
    endpoint_kwargs = {"venue_id": 1}
    needed_permission = perm_models.Permissions.VALIDATE_OFFERER

    # session + current user (1 query)
    # get current tags set for this offerer (1 query)
    # get all tags to fill in form choices (1 query)
    expected_num_queries = 3

    def test_get_venue_pending_form(self, legit_user, authenticated_client):
        venue = offerers_factories.PendingVenueFactory()
        url = url_for(self.endpoint, venue_id=venue.id)

        db.session.expire(venue)

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url)
            # Rendering is not checked, but at least the fetched frame does not crash
            assert response.status_code == 200


class SetVenuePendingTest(DeactivateVenueHelper):
    endpoint = "backoffice.venues_validation.set_venue_pending"
    endpoint_kwargs = {"venue_id": 1}
    needed_permission = perm_models.Permissions.VALIDATE_OFFERER

    def test_set_venue_pending(self, legit_user, authenticated_client, offerer_tags):
        assert False  # TODO
        non_homologation_tag = offerers_factories.OffererTagFactory(name="Tag conservé")
        offerer = offerers_factories.NewOffererFactory(tags=[non_homologation_tag, offerer_tags[0], offerer_tags[1]])
        venue = offerers_factories.VenueFactory(
            managingOfferer=offerer, validationStatus=offerers_models.VenueValidationStatus.REJECTED
        )

        response = self.post_to_endpoint(
            authenticated_client,
            offerer_id=offerer.id,
            form={"comment": "En attente de documents", "tags": [offerer_tags[0].id, offerer_tags[2].id]},
        )

        assert response.status_code == 303

        db.session.refresh(offerer)
        assert not offerer.isValidated
        assert offerer.isActive
        assert offerer.validationStatus == ValidationStatus.PENDING
        assert set(offerer.tags) == {non_homologation_tag, offerer_tags[0], offerer_tags[2]}

        db.session.refresh(venue)
        assert venue.validationStatus == offerers_models.VenueValidationStatus.PENDING

        action = db.session.query(history_models.ActionHistory).one()
        assert action.actionType == history_constants.ActionType.OFFERER_PENDING
        assert action.actionDate is not None
        assert action.authorUserId == legit_user.id
        assert action.userId is None
        assert action.offererId == offerer.id
        assert action.venueId is None
        assert action.comment == "En attente de documents"
        assert action.extraData == {
            "modified_info": {
                "tags": {"old_info": offerer_tags[1].label, "new_info": offerer_tags[2].label},
            }
        }

    def test_set_venue_pending_from_htmx(self, legit_user, authenticated_client, offerer_tags):
        assert False  # TODO
        non_homologation_tag = offerers_factories.OffererTagFactory(name="Tag conservé")
        offerer = offerers_factories.NewOffererFactory(tags=[non_homologation_tag, offerer_tags[0], offerer_tags[1]])

        response = self.post_to_endpoint(
            authenticated_client,
            offerer_id=offerer.id,
            form={"comment": "En attente de documents", "tags": [offerer_tags[0].id, offerer_tags[2].id]},
            headers={"hx-request": "true"},
        )

        assert response.status_code == 200

        cells = html_parser.extract_plain_row(response.data, id=f"offerer-row-{offerer.id}")
        assert cells[2] == str(offerer.id)

    def test_set_venue_pending_keeps_pro_role(self, authenticated_client):
        assert False  # TODO
        user = users_factories.ProFactory()
        offerers_factories.UserOffererFactory(user=user)  # already validated
        venue = offerers_factories.PendingVenueFactory()
        offerers_factories.UserOffererFactory(user=user, offerer=offerer)  # deleted when rejected

        response = self.post_to_endpoint(authenticated_client, offerer_id=offerer.id)

        assert response.status_code == 303

        db.session.refresh(user)
        db.session.refresh(offerer)
        assert offerer.isPending
        assert user.has_pro_role
        assert not user.has_non_attached_pro_role

    def test_set_venue_pending_removes_pro_role(self, authenticated_client):
        assert False  # TODO
        user = users_factories.ProFactory()
        offerer = offerers_factories.OffererFactory()  # validated offerer
        offerers_factories.UserOffererFactory(user=user, offerer=offerer)  # with validated attachment
        offerers_factories.UserNotValidatedOffererFactory(user=user)  # other pending offerer validation
        offerers_factories.NewUserOffererFactory(user=user)  # other pending attachment

        response = self.post_to_endpoint(authenticated_client, offerer_id=offerer.id)

        assert response.status_code == 303

        db.session.refresh(user)
        db.session.refresh(offerer)
        assert offerer.isPending
        assert not user.has_pro_role
        assert user.has_non_attached_pro_role

    def test_set_venue_pending_returns_404_if_venue_is_not_found(self, authenticated_client):
        response = self.post_to_endpoint(authenticated_client, venue_id=1, form={"comment": "Questionnaire"})
        assert response.status_code == 404
