import typing

from pcapi import settings
from pcapi.connectors.recommendations import models
from pcapi.connectors.recommendations.backends.http import HttpBackend
from pcapi.connectors.recommendations.backends.local import LocalBackend
from pcapi.connectors.recommendations.backends.testing import TestingBackend
from pcapi.core.users.models import User


type Backend = HttpBackend | LocalBackend | TestingBackend

BACKEND_BY_KEY: typing.Final[dict[str, type[Backend]]] = {
    "HttpBackend": HttpBackend,
    "LocalBackend": LocalBackend,
    "TestingBackend": TestingBackend,
}


def _get_backend() -> Backend:
    # `RECOMMENDATION_BACKEND` may still hold the full path of the removed legacy backend (e.g.
    # "pcapi.connectors.recommendation.HttpBackend") in the infrastructure: only the class name is used.
    # TODO: remove the `rsplit` once the infrastructure only holds the class name.
    return BACKEND_BY_KEY[settings.RECOMMENDATION_BACKEND.rsplit(".", 1)[-1]]()


def get_similar_offers(
    offer_id: int,
    user: User | None = None,
    params: dict | None = None,
) -> models.SimilarOffersResponse | None:
    return _get_backend().get_similar_offers(offer_id, user, params)


def get_similar_artists(
    artist_id: str,
    params: dict | None = None,
) -> models.SimilarArtistsResponse | None:
    return _get_backend().get_similar_artists(artist_id, params)


def get_playlist(
    user: User,
    params: dict | None = None,
    body: dict | None = None,
) -> models.PlaylistResponse | None:
    return _get_backend().get_playlist(user, params, body)


def get_top_artists_playlist(
    search_group_name: str,
) -> models.TopArtistsPlaylistResponse | None:
    return _get_backend().get_top_artists_playlist(search_group_name)


def get_offer_page_playlists(
    offer_id: int,
    user: User | None = None,
    params: dict | None = None,
) -> models.OfferPagePlaylistResponse | None:
    return _get_backend().get_offer_page_playlists(offer_id, user, params)
