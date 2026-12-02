from uuid import uuid4

import pcapi.core.users.models as users_models
from pcapi.connectors.recommendations import models
from pcapi.connectors.recommendations.backends.base import RecommendationBaseBackend
from pcapi.connectors.recommendations.constants import TOP_ARTISTS_CATEGORIES
from pcapi.connectors.recommendations.exceptions import ApiValidationException


def _offer_ids(offer_id: int, user: users_models.User | None, limit: int) -> list[str]:
    """Return ids derived from the offer and the user, so that the tests can check them."""
    return [str(i + 10 * offer_id + 100 * (user.id if user else 0)) for i in range(limit)]


class TestingBackend(RecommendationBaseBackend):
    def get_similar_offers(
        self,
        offer_id: int,
        user: users_models.User | None = None,
        params: dict | None = None,
    ) -> models.SimilarOffersResponse:
        response = {
            "results": _offer_ids(offer_id, user, 3),
            "params": {
                "reco_origin": "unknown",
                "model_origin": "default",
                "call_id": "956bd070-cbb1-42d3-bea4-89855bf3b11c",
            },
        }
        return models.SimilarOffersResponse.model_validate(response)

    def get_offer_page_playlists(
        self,
        offer_id: int,
        user: users_models.User | None = None,
        params: dict | None = None,
    ) -> models.OfferPagePlaylistResponse:
        response = {
            "offer_id": str(offer_id),
            "playlists": [
                {
                    "title": "Les fans aiment aussi",
                    "analytics_playlist_type": "sameCategorySimilarOffersTwoTower",
                    "results": _offer_ids(offer_id, user, 10),
                    "params": {
                        "reco_origin": "similar_offer",
                        "model_origin": "default",
                        "call_id": str(uuid4()),
                        "unique_call_id": str(uuid4()),
                        "ab_test": "main",
                    },
                },
                {
                    "title": "Ça peut aussi te plaire",
                    "analytics_playlist_type": "otherCategoriesSimilarOffersTwoTower",
                    "results": _offer_ids(offer_id, user, 10),
                    "params": {
                        "reco_origin": "similar_offer",
                        "model_origin": "default",
                        "call_id": str(uuid4()),
                        "unique_call_id": str(uuid4()),
                        "ab_test": "main",
                    },
                },
            ],
            "from_cache": False,
        }

        return models.OfferPagePlaylistResponse.model_validate(response)

    def get_similar_artists(
        self,
        artist_id: str,
        params: dict | None = None,
    ) -> models.SimilarArtistsResponse:
        response = {
            "similar_artists": [],
            "params": {
                "artist_id": artist_id,
                "call_id": "00000000-0000-0000-0000-000000000000",
            },
        }
        return models.SimilarArtistsResponse.model_validate(response)

    def get_playlist(
        self,
        user: users_models.User,
        params: dict | None = None,
        body: dict | None = None,
    ) -> models.PlaylistResponse:
        response = {
            "playlist_recommended_offers": [str(i + 100 * user.id) for i in range(3)],
            "params": {
                "reco_origin": "unknown",
                "model_origin": "default",
                "call_id": "1dc4c5f2-303c-4d8a-94c3-77c0085c0c70",
            },
        }

        return models.PlaylistResponse.model_validate(response)

    def get_top_artists_playlist(
        self,
        search_group_name: str,
    ) -> models.TopArtistsPlaylistResponse:
        name = search_group_name.upper()

        if name not in TOP_ARTISTS_CATEGORIES:
            raise ApiValidationException

        response = {
            "playlist_artists": [str(uuid4()) for _ in range(10)],
            "params": {
                "search_group_name": search_group_name,
                "score_name": "score",
                "call_id": str(uuid4()),
            },
        }

        return models.TopArtistsPlaylistResponse.model_validate(response)
