import pytest

from pcapi.core.educational import factories as educational_factories
from pcapi.core.offerers import factories as offerers_factories
from pcapi.models import db

from tests.conftest import TestClient


pytestmark = pytest.mark.usefixtures("db_session")


class Returns200Test:
    def test_get_venues_from_name(self, client: TestClient):
        venue1 = offerers_factories.VenueWithoutSiretFactory(
            name="a beautiful name",
            isPermanent=True,
        )
        venue2 = offerers_factories.VenueFactory(
            publicName="a beautiful name",
            isPermanent=True,
        )
        offerers_factories.VenueFactory(
            name="not the same",
            isPermanent=True,
        )
        # Former virtual venue are now without siret & soft deleted.
        # They should still not appear in the results.
        former_virtual_venue = offerers_factories.VenueWithoutSiretFactory(
            name="a beautiful name",
        )
        former_virtual_venue.isSoftDeleted = True
        db.session.add(former_virtual_venue)
        db.session.commit()

        client.with_eac_token()
        response = client.get("/adage/v1/venues/name/utiful%20name")

        assert response.status_code == 200
        response_venues = response.json["venues"]
        assert len(response_venues) == 2
        assert {venue["id"] for venue in response_venues} == {venue1.id, venue2.id}

    def test_get_venues_from_name_case_incensitive(self, client: TestClient):
        venue = offerers_factories.VenueWithoutSiretFactory(
            name="a beautifUl name",
            isPermanent=True,
        )
        offerers_factories.VenueFactory(
            name="not the same",
            isPermanent=True,
        )
        # Former virtual venue are now without siret & soft deleted.
        # They should still not appear in the results.
        former_virtual_venue = offerers_factories.VenueWithoutSiretFactory(
            name="a beautiful name",
        )
        former_virtual_venue.isSoftDeleted = True
        db.session.add(former_virtual_venue)
        db.session.commit()

        client.with_eac_token()
        response = client.get("/adage/v1/venues/name/utiful%20Name")

        assert response.status_code == 200
        response_venues = response.json["venues"]
        assert len(response_venues) == 1
        assert response_venues[0]["id"] == venue.id

    def test_get_venues_from_name_serialization(self, client: TestClient):
        domain1 = educational_factories.EducationalDomainFactory()
        domain2 = educational_factories.EducationalDomainFactory()
        venue1 = offerers_factories.VenueWithoutSiretFactory(
            name="a beautiful name",
            collectiveDomains=[domain1, domain2],
            collectiveInterventionArea=["mainland"],
            collectiveNetwork=["1"],
            isPermanent=True,
            bannerUrl="http://example.com/image_cropped.png",
            bannerMeta={
                "image_credit": "test",
                "random": "content",
                "should": "be_ignored",
            },
        )

        client.with_eac_token()
        response = client.get("/adage/v1/venues/name/utiful%20name")

        assert response.status_code == 200
        venue_address = venue1.offererAddress.address
        assert response.json == {
            "venues": [
                {
                    "id": venue1.id,
                    "adageId": venue1.adageId,
                    "name": venue1.name,
                    "address": venue_address.street,
                    "latitude": float(venue_address.latitude),
                    "longitude": float(venue_address.longitude),
                    "city": venue_address.city,
                    "inseeCode": venue_address.inseeCode,
                    "siret": venue1.siret,
                    "publicName": venue1.publicName,
                    "description": venue1.description,
                    "collectiveDescription": venue1.collectiveDescription,
                    "phoneNumber": venue1.contact.phone_number,
                    "email": venue1.contact.email,
                    "website": venue1.contact.website,
                    "audioDisabilityCompliant": False,
                    "mentalDisabilityCompliant": False,
                    "motorDisabilityCompliant": False,
                    "visualDisabilityCompliant": False,
                    "domains": [{"id": domain1.id, "name": domain1.name}, {"id": domain2.id, "name": domain2.name}],
                    "interventionArea": ["mainland"],
                    "network": ["1"],
                    "statusId": None,
                    "label": None,
                    "siren": venue1.managingOfferer.siren,
                    "isPermanent": venue1.isPermanent,
                    "offerer": {"id": venue1.managingOfferer.id, "name": venue1.managingOfferer.name},
                    "bannerUrl": "http://example.com/image_cropped.png",
                    "bannerMeta": {
                        "image_credit": "test",
                        "random": "content",
                        "should": "be_ignored",
                    },
                }
            ]
        }

    def test_get_venues_from_name_with_diacritic_in_name_in_db(self, client: TestClient):
        venue = offerers_factories.VenueWithoutSiretFactory(
            name="à ñÅmé wïth ç",
            isPermanent=True,
        )
        offerers_factories.VenueFactory(
            name="not the same",
            isPermanent=True,
        )

        client.with_eac_token()
        response = client.get("/adage/v1/venues/name/a%20name%20with%20c")

        assert response.status_code == 200
        response_venues = response.json["venues"]
        assert len(response_venues) == 1
        assert response_venues[0]["id"] == venue.id

    def test_get_venues_from_name_with_diacritic_in_public_name_in_db(self, client: TestClient):
        venue = offerers_factories.VenueWithoutSiretFactory(
            name="pouet",
            publicName="à ñÅmé wïth ç",
            isPermanent=True,
        )
        offerers_factories.VenueFactory(
            name="not the same",
            isPermanent=True,
        )

        client.with_eac_token()
        response = client.get("/adage/v1/venues/name/a%20name%20with%20c")

        assert response.status_code == 200
        response_venues = response.json["venues"]
        assert len(response_venues) == 1
        assert response_venues[0]["id"] == venue.id

    def test_get_venues_from_name_with_diacritic_in_name_in_request(self, client: TestClient):
        venue = offerers_factories.VenueWithoutSiretFactory(
            name="a name with c",
            isPermanent=True,
        )
        offerers_factories.VenueFactory(
            name="not the same",
            isPermanent=True,
        )

        client.with_eac_token()
        response = client.get("/adage/v1/venues/name/%C3%A0%20%C3%B1%C3%85m%C3%A9%20w%C3%AFth%20%C3%A7")

        assert response.status_code == 200
        response_venues = response.json["venues"]
        assert len(response_venues) == 1
        assert response_venues[0]["id"] == venue.id

    def test_get_venues_from_name_with_diacritic_in_name_in_request_and_db(self, client: TestClient):
        venue = offerers_factories.VenueWithoutSiretFactory(
            name="à ñÅmé wïth ç",
            isPermanent=True,
        )
        offerers_factories.VenueFactory(
            name="not the same",
            isPermanent=True,
        )

        client.with_eac_token()
        response = client.get("/adage/v1/venues/name/%C3%A0%20%C3%B1%C3%85m%C3%A9%20w%C3%AFth%20%C3%A7")

        assert response.status_code == 200
        response_venues = response.json["venues"]
        assert len(response_venues) == 1
        assert response_venues[0]["id"] == venue.id

    def test_get_venues_ignore_union_request(self, client: TestClient):
        venue = offerers_factories.VenueWithoutSiretFactory(
            name="a-composed-name",
            isPermanent=True,
        )
        offerers_factories.VenueFactory(
            name="not the same",
            isPermanent=True,
        )

        client.with_eac_token()
        response = client.get("/adage/v1/venues/name/a-composed-name")

        assert response.status_code == 200
        response_venues = response.json["venues"]
        assert len(response_venues) == 1
        assert response_venues[0]["id"] == venue.id

    def test_get_venues_ignore_union_db(self, client: TestClient):
        venue = offerers_factories.VenueWithoutSiretFactory(
            name="a-composed-name",
            isPermanent=True,
        )
        offerers_factories.VenueFactory(
            name="not the same",
            isPermanent=True,
        )

        client.with_eac_token()
        response = client.get("/adage/v1/venues/name/a%20composed%20name")

        assert response.status_code == 200
        response_venues = response.json["venues"]
        assert len(response_venues) == 1
        assert response_venues[0]["id"] == venue.id

    def test_get_relative_venues_from_name(self, client: TestClient):
        offerer = offerers_factories.OffererFactory()
        venue1 = offerers_factories.VenueFactory(managingOfferer=offerer, name="azerty", isPermanent=True)
        venue2 = offerers_factories.VenueFactory(managingOfferer=offerer, name="z123", isPermanent=False)
        # same offerer but soft deleted -> should not appear in the result
        venue3 = offerers_factories.VenueFactory(managingOfferer=offerer, name="z124", isPermanent=True)
        venue3.isSoftDeleted = True
        db.session.add(venue3)
        db.session.commit()
        offerers_factories.VenueFactory(isPermanent=True)

        client.with_eac_token()
        response = client.get("/adage/v1/venues/name/azerty?getRelative=true")

        assert response.status_code == 200
        venue1_address = venue1.offererAddress.address
        venue2_address = venue2.offererAddress.address
        assert response.json == {
            "venues": [
                {
                    "id": venue1.id,
                    "adageId": venue1.adageId,
                    "name": venue1.name,
                    "address": venue1_address.street,
                    "latitude": float(venue1_address.latitude),
                    "longitude": float(venue1_address.longitude),
                    "city": venue1_address.city,
                    "inseeCode": venue1_address.inseeCode,
                    "siret": venue1.siret,
                    "publicName": venue1.publicName,
                    "description": venue1.description,
                    "collectiveDescription": venue1.collectiveDescription,
                    "phoneNumber": venue1.contact.phone_number,
                    "email": venue1.contact.email,
                    "website": venue1.contact.website,
                    "audioDisabilityCompliant": False,
                    "mentalDisabilityCompliant": False,
                    "motorDisabilityCompliant": False,
                    "visualDisabilityCompliant": False,
                    "domains": [],
                    "interventionArea": [],
                    "network": None,
                    "statusId": None,
                    "label": None,
                    "siren": venue1.managingOfferer.siren,
                    "isPermanent": venue1.isPermanent,
                    "offerer": {"id": venue1.managingOfferer.id, "name": venue1.managingOfferer.name},
                    "bannerUrl": None,
                    "bannerMeta": None,
                },
                {
                    "id": venue2.id,
                    "adageId": venue2.adageId,
                    "name": venue2.name,
                    "address": venue2_address.street,
                    "latitude": float(venue2_address.latitude),
                    "longitude": float(venue2_address.longitude),
                    "city": venue2_address.city,
                    "inseeCode": venue2_address.inseeCode,
                    "siret": venue2.siret,
                    "publicName": venue2.publicName,
                    "description": venue2.description,
                    "collectiveDescription": venue2.collectiveDescription,
                    "phoneNumber": venue2.contact.phone_number,
                    "email": venue2.contact.email,
                    "website": venue2.contact.website,
                    "audioDisabilityCompliant": False,
                    "mentalDisabilityCompliant": False,
                    "motorDisabilityCompliant": False,
                    "visualDisabilityCompliant": False,
                    "domains": [
                        {
                            "id": venue2.collectiveDomains[0].id,
                            "name": venue2.collectiveDomains[0].name,
                        }
                    ],
                    "interventionArea": [],
                    "network": None,
                    "statusId": None,
                    "label": None,
                    "siren": venue2.managingOfferer.siren,
                    "isPermanent": venue2.isPermanent,
                    "offerer": {"id": venue2.managingOfferer.id, "name": venue2.managingOfferer.name},
                    "bannerUrl": None,
                    "bannerMeta": None,
                },
            ]
        }


class Returns404Test:
    def test_when_no_venue_is_found(self, client: TestClient):
        offerers_factories.VenueFactory(name="not the same")

        client.with_eac_token()
        response = client.get("/adage/v1/venues/name/utiful")

        assert response.status_code == 404
        assert response.json == {"code": "VENUES_NOT_FOUND"}

    def test_when_no_venue_is_found_soft_deleted(self, client: TestClient):
        venue = offerers_factories.CollectiveVenueFactory(name="a beautiful name")
        venue.isSoftDeleted = True
        db.session.add(venue)
        db.session.commit()

        client.with_eac_token()
        response = client.get("/adage/v1/venues/name/utiful%20name")

        assert response.status_code == 404
        assert response.json == {"code": "VENUES_NOT_FOUND"}
