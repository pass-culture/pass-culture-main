from uuid import uuid4

import sqlalchemy as sa
import sqlalchemy.orm as sa_orm

import pcapi.core.users.models as users_models
from pcapi.connectors.recommendations import models
from pcapi.connectors.recommendations.backends.base import RecommendationBaseBackend
from pcapi.connectors.recommendations.constants import TOP_ARTISTS_CATEGORIES
from pcapi.connectors.recommendations.exceptions import ApiValidationException
from pcapi.core.artist.models import Artist
from pcapi.core.offers.models import Offer
from pcapi.models import db


def _random_ids(
    column: sa_orm.InstrumentedAttribute[int] | sa_orm.InstrumentedAttribute[str],
    limit: int,
) -> list[str]:
    """Return `limit` random values of `column`, as strings (the format of the reco API)."""
    ids = db.session.scalars(sa.select(column).order_by(sa.func.random()).limit(limit))
    return [str(id_) for id_ in ids]


class LocalBackend(RecommendationBaseBackend):
    def get_similar_offers(
        self,
        offer_id: int,
        user: users_models.User | None = None,
        params: dict | None = None,
    ) -> models.SimilarOffersResponse:
        response = {
            "results": _random_ids(Offer.id, 3),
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
                    "results": _random_ids(Offer.id, 10),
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
                    "results": _random_ids(Offer.id, 10),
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
            "similar_artists": [{"artist_id_match": id_} for id_ in _random_ids(Artist.id, 3)],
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
            "playlist_recommended_offers": _random_ids(Offer.id, 3),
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
            "playlist_artists": _random_ids(Artist.id, 3),
            "params": {
                "search_group_name": search_group_name,
                "score_name": "score",
                "call_id": str(uuid4()),
            },
        }

        return models.TopArtistsPlaylistResponse.model_validate(response)
