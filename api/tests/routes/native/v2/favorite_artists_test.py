import pytest

from pcapi.core.artist.factories import ArtistFactory
from pcapi.core.external.batch import models as batch_models
from pcapi.core.external.batch import testing as push_testing
from pcapi.core.favorites import factories as favorite_factories
from pcapi.core.favorites.factories import FavoriteArtistFactory
from pcapi.core.favorites.models import FavoriteArtist
from pcapi.core.testing import assert_num_queries
from pcapi.core.users import factories as users_factories
from pcapi.core.users import testing as users_testing
from pcapi.models import db


pytestmark = pytest.mark.usefixtures("db_session")

FAVORITES_BASE_URL = "/native/v2/me/favorites/artists"


class GetTest:
    class Returns200Test:
        def when_user_is_logged_in_but_has_no_favorites(self, client):
            # Given
            user = users_factories.UserFactory()

            # When
            response = client.with_token(user).get(FAVORITES_BASE_URL)
            assert response.status_code == 200

            # Then
            assert response.json == {"page": 1, "nbFavorites": 0, "favorites": []}

        def when_user_is_logged_in_and_has_favorite_artists(self, client):
            # Given
            user = users_factories.UserFactory()

            artists = []
            for _ in range(6):
                artists.append(ArtistFactory())

            for artist in artists:
                FavoriteArtistFactory(user=user, artist=artist)

            # When
            response = client.with_token(user).get(FAVORITES_BASE_URL)

            # Then
            assert response.status_code == 200
            favorites = response.json["favorites"]
            assert len(favorites) == 6

    class Returns401Test:
        def when_user_is_not_logged_in(self, client):
            # When
            with assert_num_queries(0):
                response = client.get(FAVORITES_BASE_URL)

            # Then
            assert response.status_code == 401


class CreateFavoriteTest:
    def when_user_creates_a_favorite(self, client):
        # Given
        user = users_factories.UserFactory()
        artist = ArtistFactory()

        # When
        response = client.with_token(user).post(FAVORITES_BASE_URL, json={"artistId": artist.id})

        # Then
        assert response.status_code == 200

        favorite = db.session.query(FavoriteArtist).first()
        assert favorite
        assert favorite.userId == user.id
        assert favorite.artist.id == artist.id

    def when_user_creates_a_favorite_twice(self, client):
        # Given
        user = users_factories.UserFactory()
        artist = ArtistFactory()

        # When
        response = client.with_token(user).post(FAVORITES_BASE_URL, json={"artistId": artist.id})
        assert response.status_code == 200
        assert db.session.query(FavoriteArtist).count() == 1

        # Then
        response = client.with_token(user).post(FAVORITES_BASE_URL, json={"artistId": artist.id})
        assert response.status_code == 200
        assert db.session.query(FavoriteArtist).count() == 1

    def when_user_creates_a_favorite_it_updates_external_user_and_tracks_event(self, client):
        user = users_factories.UserFactory()
        artist = ArtistFactory(name="Un artiste avec un nom vraiment très long qui dépasse la limite de Batch")

        response = client.with_token(user).post(FAVORITES_BASE_URL, json={"artistId": artist.id})

        assert response.status_code == 200
        expected_push_counts = (
            1  # for user attribute update in android
            + 1  # for user attribute update in iOS
            + 1  # for favorite tracking
        )
        assert len(push_testing.requests) == expected_push_counts
        assert len(users_testing.brevo_requests) == 1

        tracking_event = next(
            event
            for event in push_testing.requests
            if event.get("event_name") == batch_models.BatchEvent.HAS_ADDED_ARTIST_TO_FAVORITES.value
        )
        assert tracking_event["user_id"] == user.id
        assert tracking_event["event_payload"] == {
            "artist_id": artist.id,
            "artist_name": "Un artiste avec un nom vraiment très long qui dépasse la...",
        }

    def when_user_creates_a_favorite_twice_it_tracks_event_once(self, client):
        user = users_factories.UserFactory()
        artist = ArtistFactory()
        client = client.with_token(user)

        client.post(FAVORITES_BASE_URL, json={"artistId": artist.id})
        response = client.post(FAVORITES_BASE_URL, json={"artistId": artist.id})

        assert response.status_code == 200
        tracking_events = [
            event
            for event in push_testing.requests
            if event.get("event_name") == batch_models.BatchEvent.HAS_ADDED_ARTIST_TO_FAVORITES.value
        ]
        assert len(tracking_events) == 1
        assert len(push_testing.requests) == 3
        assert len(users_testing.brevo_requests) == 1

    def test_artist_does_not_exist_nothing_is_tracked(self, client):
        user = users_factories.UserFactory()

        response = client.with_token(user).post(FAVORITES_BASE_URL, json={"artistId": "unknown"})

        assert response.status_code == 404
        assert push_testing.requests == []
        assert users_testing.brevo_requests == []

    @pytest.mark.settings(MAX_FAVORITES=1)
    def when_user_creates_one_favorite_above_the_limit(self, client):
        # Given
        user = users_factories.UserFactory()
        artist = ArtistFactory()
        artist2 = ArtistFactory()

        # When
        response = client.with_token(user).post(FAVORITES_BASE_URL, json={"artistId": artist.id})
        assert response.status_code == 200
        assert db.session.query(FavoriteArtist).count() == 1

        # Then
        response = client.with_token(user).post(FAVORITES_BASE_URL, json={"artistId": artist2.id})
        assert response.status_code == 400

    def test_artist_does_not_exist(self, client):
        # Given
        user = users_factories.UserFactory()

        # When
        response = client.with_token(user).post(FAVORITES_BASE_URL, json={"artistId": "unknown"})

        # Then
        assert response.status_code == 404


class DeleteTest:
    class Returns204Test:
        def when_user_delete_its_favorite(self, client):
            # Given
            user = users_factories.UserFactory()
            artist = ArtistFactory()
            favorite = favorite_factories.FavoriteArtistFactory(user=user, artist=artist)

            # When
            response = client.with_token(user).delete(f"{FAVORITES_BASE_URL}/{favorite.id}")

            # Then
            assert response.status_code == 204
            assert db.session.query(FavoriteArtist).count() == 0

        def when_user_delete_another_user_favorite(self, client):
            # Given
            user = users_factories.UserFactory()
            user2 = users_factories.UserFactory()
            artist = ArtistFactory()
            favorite = favorite_factories.FavoriteArtistFactory(user=user, artist=artist)

            # When
            response = client.with_token(user2).delete(f"{FAVORITES_BASE_URL}/{favorite.id}")

            # Then
            assert response.status_code == 404
            assert db.session.query(FavoriteArtist).count() == 1

        def when_user_delete_non_existent_favorite(self, client):
            # Given
            user = users_factories.UserFactory()

            # When
            response = client.with_token(user).delete(f"{FAVORITES_BASE_URL}/1203481310")

            # Then
            assert response.status_code == 404
