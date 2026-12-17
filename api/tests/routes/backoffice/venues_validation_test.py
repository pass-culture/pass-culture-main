import datetime
from operator import attrgetter

import pytest
from flask import url_for

from pcapi.core.educational import factories as educational_factories
from pcapi.core.history import constants as history_constants
from pcapi.core.history import factories as history_factories
from pcapi.core.offerers import constants as offerers_constants
from pcapi.core.offerers import factories as offerers_factories
from pcapi.core.offerers import models as offerers_models
from pcapi.core.permissions import models as perm_models
from pcapi.core.testing import assert_num_queries
from pcapi.core.users import factories as users_factories
from pcapi.models import db
from pcapi.routes.backoffice.filters import format_date_time
from pcapi.utils import date as date_utils
from pcapi.utils import siren as siren_utils

from .helpers import html_parser
from .helpers.get import GetEndpointHelper


pytestmark = [
    pytest.mark.usefixtures("db_session"),
    pytest.mark.backoffice,
    pytest.mark.features(WIP_VALIDATE_VENUES=True),
]


class ListVenuesToValidateTest(GetEndpointHelper):
    endpoint = "backoffice.venues_validation.list_venues_to_validate"
    needed_permission = perm_models.Permissions.READ_PRO_ENTITY

    # - session + authenticated user (1 query)
    # - offerer tags filter (1 query)
    expected_num_queries_when_no_query = 2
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
        _validated_venues = [offerers_factories.VenueFactory() for _ in range(3)]
        pending_venues = []
        for _ in range(4):
            venue = offerers_factories.PendingVenueFactory()
            history_factories.ActionHistoryFactory(
                actionType=history_constants.ActionType.VENUE_CREATED,
                authorUser=users_factories.AdminFactory(),
                offerer=venue.managingOfferer,
                venue=venue,
                user=None,
                comment=None,
            )
            pending_venues.append(venue)

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url_for(self.endpoint, order=order, sort=sort))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        # Without sort, table is ordered by dateCreated desc
        pending_venues.sort(key=attrgetter(sort or "dateCreated"), reverse=(order == "desc") if sort else True)
        assert [row[row_key] for row in rows] == [
            offerer.dateCreated.strftime("%d/%m/%Y") for offerer in pending_venues
        ]

    def test_payload_content(self, authenticated_client, offerer_tags):
        venue = offerers_factories.PendingVenueFactory(dateCreated=datetime.datetime(2022, 10, 3, 11))
        offerers_factories.DeletedUserOffererFactory(  # must no longer be displayed as the creator
            offerer=venue.managingOfferer,
            user__firstName="Deleted",
            dateCreated=datetime.datetime(2022, 9, 1),
        )
        offerers_factories.RejectedUserOffererFactory(  # must not be displayed as the creator
            offerer=venue.managingOfferer,
            user__firstName="Rejected",
            dateCreated=datetime.datetime(2022, 9, 15),
        )
        user_offerer = offerers_factories.UserNotValidatedOffererFactory(
            offerer=venue.managingOfferer,
            user__phoneNumber="+33610203040",
        )
        offerer = user_offerer.offerer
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
            actionType=history_constants.ActionType.VENUE_CREATED,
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
            actionType=history_constants.ActionType.VENUE_PENDING,
            authorUser=commenter,
            offerer=offerer,
            comment="Houlala",
        )
        history_factories.ActionHistoryFactory(
            actionDate=datetime.datetime(2022, 10, 3, 15, 3),
            actionType=history_constants.ActionType.VENUE_PENDING,
            authorUser=commenter,
            offerer=offerer,
            user=user_offerer.user,
            comment=None,
        )

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url_for(self.endpoint))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert len(rows) == 1
        assert rows[0]["ID"] == str(venue.id)
        assert rows[0]["Nom"] == venue.name
        assert rows[0]["État"] == "En attente"
        assert tag.label in rows[0]["Tags entité juridique"]
        assert other_category_tag.label in rows[0]["Tags entité juridique"]
        assert rows[0]["Date de la demande"] == "03/10/2022"
        assert rows[0]["Documents reçus"] == ""
        assert rows[0]["Dernier commentaire"] == "Houlala"
        assert rows[0]["SIRET"] == venue.siret
        assert rows[0]["Email"] == user_offerer.user.email
        assert rows[0]["Responsable entité juridique"] == user_offerer.user.full_name
        assert rows[0]["Ville"] == "Paris"

        dms_adage_data = html_parser.extract(response.data, tag="tr", class_="collapse accordion-collapse")
        assert dms_adage_data == []

    def test_payload_content_no_action(self, authenticated_client):
        venue = offerers_factories.PendingVenueFactory(dateCreated=datetime.datetime(2022, 10, 3, 11, 59))

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url_for(self.endpoint))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert len(rows) == 1
        assert rows[0]["ID"] == str(venue.id)
        assert rows[0]["Nom"] == venue.name
        assert rows[0]["État"] == "En attente"
        assert rows[0]["Date de la demande"] == "03/10/2022"
        assert rows[0]["Dernier commentaire"] == ""

    @pytest.mark.parametrize("is_received, cell_content", [(True, "Oui"), (False, "Non")])
    def test_payload_content_ae_documents(self, authenticated_client, is_received, cell_content):
        venue = offerers_factories.PendingVenueFactory()
        offerers_factories.IndividualOffererSubscriptionFactory(
            offerer=venue.managingOfferer,
            isEmailSent=True,
            isCriminalRecordReceived=True,
            isExperienceReceived=is_received,
        )

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url_for(self.endpoint))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert len(rows) == 1
        assert rows[0]["ID"] == str(venue.id)
        assert rows[0]["Documents reçus"] == cell_content

    def test_dms_adage_additional_data(self, authenticated_client):
        venue = offerers_factories.PendingVenueFactory()
        accepted_application = educational_factories.CollectiveDmsApplicationFactory(venue=venue, state="accepte")
        other_venue = offerers_factories.VenueFactory(managingOfferer=venue.managingOfferer)
        other_accepted_application = educational_factories.CollectiveDmsApplicationFactory(
            venue=other_venue, state="accepte"
        )
        other_rejected_application = educational_factories.CollectiveDmsApplicationFactory(
            venue=other_venue, state="refuse"
        )
        venueless_application = educational_factories.CollectiveDmsApplicationWithNoVenueFactory(
            siret=venue.managingOfferer.siren + "12345", state="accepte"
        )

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url_for(self.endpoint))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert len(rows) == 1
        assert rows[0]["ID"] == str(venue.id)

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
        for _ in range(total_items):
            offerers_factories.PendingVenueFactory()

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url_for(self.endpoint, **pagination_config))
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
        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(
                url_for(
                    self.endpoint,
                    regions=region_filter,
                    status="PENDING",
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
        tags = (
            db.session.query(offerers_models.OffererTag)
            .filter(offerers_models.OffererTag.label.in_(tag_filter))
            .with_entities(offerers_models.OffererTag.id)
            .all()
        )
        tags_ids = [_id for (_id,) in tags]

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url_for(self.endpoint, tags=tags_ids, status="PENDING"))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {row["Nom"] for row in rows} == expected_venue_names

    def test_list_filtering_by_date(self, authenticated_client):
        # Created before requested range, excluded from results:
        offerers_factories.PendingVenueFactory(dateCreated=datetime.datetime(2022, 11, 4, 4))
        # Created within requested range: Nov 4 23:45 UTC is Nov 5 00:45 CET
        venue_2 = offerers_factories.PendingVenueFactory(dateCreated=datetime.datetime(2022, 11, 4, 23, 45))
        # Within requested range:
        venue_3 = offerers_factories.PendingVenueFactory(dateCreated=datetime.datetime(2022, 11, 6, 5))
        # Excluded from results: Nov 8 23:15 UTC is Now 9 00:15 CET
        offerers_factories.PendingVenueFactory(dateCreated=datetime.datetime(2022, 11, 8, 23, 15))
        # Excluded from results:
        offerers_factories.PendingVenueFactory(dateCreated=datetime.datetime(2022, 11, 10, 7))

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(
                url_for(
                    self.endpoint,
                    from_date="2022-11-05",
                    to_date="2022-11-08",
                )
            )
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert [int(row["ID"]) for row in rows] == [venue_3.id, venue_2.id]

    def test_list_filtering_by_invalid_date(self, authenticated_client):
        with assert_num_queries(self.expected_num_queries_when_no_query + 1):  # rollback transaction
            response = authenticated_client.get(url_for(self.endpoint, from_date="05/11/2022"))
            assert response.status_code == 400

        assert "Date invalide" in response.data.decode("utf-8")

    @pytest.mark.parametrize("search_filter", ["123004004", "123 004 004", "  123004004 ", "123004004\n"])
    def test_list_search_by_siren(self, authenticated_client, offerers_to_be_validated, search_filter):
        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url_for(self.endpoint, q=search_filter, status="PENDING"))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {row["Nom"] for row in rows} == {"D"}

    @pytest.mark.parametrize("search_filter", ["12300400400016", "123 004 004", "  123004004 ", "123004004\n"])
    def test_list_search_by_siret(self, authenticated_client, offerers_to_be_validated, search_filter):
        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url_for(self.endpoint, q=search_filter, status="PENDING"))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {row["Nom"] for row in rows} == {"D"}

    @pytest.mark.parametrize("query", ["1234567", "1234567001"])
    def test_list_search_by_rid7_or_ridet(self, authenticated_client, query):
        nc_venue = offerers_factories.PendingCaledonianVenueFactory(
            siret=siren_utils.ridet_to_siret("1234567001"),
            managingOfferer__siren=siren_utils.rid7_to_siren("1234567"),
        )

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url_for(self.endpoint, q=query))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {row["ID"] for row in rows} == {str(nc_venue.id)}

    @pytest.mark.parametrize("postal_code", ["35400", "35 400"])
    def test_list_search_by_postal_code(self, authenticated_client, offerers_to_be_validated, postal_code):
        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url_for(self.endpoint, q=postal_code))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {row["Nom"] for row in rows} == {"E"}

    def test_list_search_by_department_code(self, authenticated_client, offerers_to_be_validated):
        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url_for(self.endpoint, q="35"))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {row["Nom"] for row in rows} == {"A", "E"}

    def test_list_search_by_city(self, authenticated_client, offerers_to_be_validated):
        # Ensure that outerjoin does not cause too many rows returned
        offerers_factories.UserOffererFactory.create_batch(3, offerer=offerers_to_be_validated[1])

        # Search "quimper" => results include "Quimper" and "Quimperlé"
        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url_for(self.endpoint, q="quimper", status="PENDING"))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {row["Nom"] for row in rows} == {"B", "D"}
        assert html_parser.extract_pagination_info(response.data) == (1, 1, 2)

    @pytest.mark.parametrize("search_filter", ["1", "1234", "123456", "12345678", "1234567891234", "  1234"])
    def test_list_search_by_invalid_number_of_digits(self, authenticated_client, search_filter):
        with assert_num_queries(self.expected_num_queries_when_no_query + 1):  # rollback transaction
            response = authenticated_client.get(url_for(self.endpoint, q=search_filter))
            assert response.status_code == 400

        assert (
            "Le nombre de chiffres ne correspond pas à un SIREN, SIRET, RIDET, code postal, département ou ID DN CB"
            in response.data.decode("utf-8")
        )

    def test_list_search_by_email(self, authenticated_client, offerers_to_be_validated):
        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url_for(self.endpoint, q="sadi@example.com", status="PENDING"))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {row["Nom"] for row in rows} == {"B"}

    def test_list_search_by_user_name(self, authenticated_client, offerers_to_be_validated):
        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url_for(self.endpoint, q="Felix faure"))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {row["Nom"] for row in rows} == {"C"}

    @pytest.mark.parametrize("column", ["publicName", "name"])
    @pytest.mark.parametrize(
        "search_filter, expected_venue_names",
        (
            ("cinema de la plage", {"Cinéma de la Plage"}),
            ("cinéma", {"Cinéma de la Petite Plage", "Cinéma de la Plage", "Cinéma du Centre"}),
            ("Plage", {"Librairie de la Plage", "Cinéma de la Petite Plage", "Cinéma de la Plage"}),
            ("Librairie du Centre", set()),
        ),
    )
    def test_list_search_by_name(self, authenticated_client, search_filter, column, expected_venue_names):
        for name in (
            "Librairie de la Plage",
            "Cinéma de la Petite Plage",
            "Cinéma du Centre",
            "Cinéma de la Plage",
        ):
            offerers_factories.PendingVenueFactory(**{column: name})

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url_for(self.endpoint, q=search_filter))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {row["Nom"] for row in rows} == expected_venue_names

    @pytest.mark.parametrize(
        "status_filter, expected_status, expected_venue_names",
        (
            ("PENDING", 200, {"A", "B", "C", "D", "E", "F"}),
            ("APPROVED", 200, {"G", "A2", "A3", "B2", "C2", "D2", "E2"}),
            ("REJECTED", 200, {"H"}),
            (None, 200, {"A", "B", "C", "D", "E", "F"}),  # status PENDING as default
            ("NEW", 400, set()),  # unknown value
            ("CLOSED", 400, set()),  # unknown value
            (["REJECTED", "NEW"], 400, set()),
        ),
    )
    def test_list_filtering_by_status(
        self, authenticated_client, status_filter, expected_status, expected_venue_names, offerers_to_be_validated
    ):
        offerers_factories.ClosedOffererFactory(name="Z")

        expected_num_queries = self.expected_num_queries if expected_status == 200 else self.expected_num_queries - 1
        with assert_num_queries(expected_num_queries):
            response = authenticated_client.get(url_for(self.endpoint, status=status_filter))
            assert response.status_code == expected_status

        if expected_status == 200:
            rows = html_parser.extract_table_rows(response.data)
            assert {row["Nom"] for row in rows} == expected_venue_names
        else:
            assert html_parser.count_table_rows(response.data) == 0

    def test_list_filtering_by_ae_documents_received(self, authenticated_client, offerers_to_be_validated):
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
                    self.endpoint,
                    status="PENDING",
                    ae_documents_received="no",
                )
            )
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert {row["SIRET"] for row in rows} == {"12300300600012", "12300400400016"}

    def test_list_filtering_by_instructor(self, authenticated_client, offerers_to_be_validated):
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
                    self.endpoint,
                    status="PENDING",
                    instructors=instructor_id,
                )
            )
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert len(rows) == 1
        assert rows[0]["SIRET"] == "12300200800019"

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
        expected_num_queries = self.expected_num_queries if expected_status == 200 else self.expected_num_queries - 1
        with assert_num_queries(expected_num_queries):
            response = authenticated_client.get(
                url_for(
                    self.endpoint,
                    dms_adage_status=dms_status_filter,
                    status=["PENDING"],
                )
            )
            assert response.status_code == expected_status

        if expected_status == 200:
            rows = html_parser.extract_table_rows(response.data)
            assert {row["Nom"] for row in rows} == expected_venue_names
        else:
            assert html_parser.count_table_rows(response.data) == 0

    @pytest.mark.parametrize(
        "query, expected_index",
        [
            ("123a456b789c", 0),
            ("123A456B789C", 0),
            ("PRO-123a456b789c", 0),
            ("124578235689", 1),
            ("PRO-124578235689", 1),
        ],
    )
    def test_list_filtering_by_dms_token(self, authenticated_client, query, expected_index):
        user_offerer = offerers_factories.UserNotValidatedOffererFactory()
        venues = [
            offerers_factories.PendingVenueFactory(managingOfferer=user_offerer.offerer, dmsToken="123a456b789c"),
            offerers_factories.PendingVenueFactory(managingOfferer=user_offerer.offerer, dmsToken="124578235689"),
        ]

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url_for(self.endpoint, q=query))
            assert response.status_code == 200

        rows = html_parser.extract_table_rows(response.data)
        assert len(rows) == 1
        assert rows[0]["ID"] == str(venues[expected_index].id)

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
        user_offerer = offerers_factories.UserNotValidatedOffererFactory()
        offerers_factories.VenueFactory(managingOfferer=user_offerer.offerer, dmsToken="124578235689")

        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(
                url_for(
                    self.endpoint,
                    q=query,
                    dms_adage_status=dms_status_filter,
                )
            )
            assert response.status_code == 200

    def test_no_venue(self, authenticated_client):
        with assert_num_queries(self.expected_num_queries):
            response = authenticated_client.get(url_for(self.endpoint))
            assert response.status_code == 200

        assert html_parser.count_table_rows(response.data) == 0
