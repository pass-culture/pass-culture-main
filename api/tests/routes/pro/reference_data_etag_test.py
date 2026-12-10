import pytest

import pcapi.core.users.factories as users_factories


REFERENCE_DATA_URLS = ["/offers/categories", "/offers/music-types", "/nature-format-domain"]


@pytest.mark.usefixtures("db_session")
@pytest.mark.parametrize("url", REFERENCE_DATA_URLS)
class ReferenceDataEtagTest:
    def test_response_must_be_revalidated(self, client, url):
        user = users_factories.ProFactory()

        response = client.with_session_auth(user.email).get(url)

        assert response.status_code == 200
        assert response.headers["ETag"]
        assert response.headers["Cache-Control"] == "private, no-cache"

    def test_returns_304_when_etag_matches(self, client, url):
        user = users_factories.ProFactory()
        client = client.with_session_auth(user.email)
        etag = client.get(url).headers["ETag"]

        response = client.get(url, headers={"If-None-Match": etag})

        assert response.status_code == 304
        assert response.data == b""
        assert response.headers["ETag"] == etag

    def test_returns_full_response_when_etag_differs(self, client, url):
        user = users_factories.ProFactory()
        client = client.with_session_auth(user.email)

        response = client.get(url, headers={"If-None-Match": '"outdated"'})

        assert response.status_code == 200
        assert response.json

    def test_unauthenticated_user_never_gets_a_304(self, client, url):
        response = client.get(url, headers={"If-None-Match": "*"})

        assert response.status_code == 401
