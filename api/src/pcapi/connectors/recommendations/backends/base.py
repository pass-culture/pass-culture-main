from abc import ABC
from abc import abstractmethod

from pcapi.connectors.recommendations import models
from pcapi.core.users import models as users_models


class RecommendationBaseBackend(ABC):
    @abstractmethod
    def get_similar_offers(
        self,
        offer_id: int,
        user: users_models.User | None = None,
        params: dict | None = None,
    ) -> models.SimilarOffersResponse | None:
        raise NotImplementedError()

    @abstractmethod
    def get_similar_artists(
        self,
        artist_id: str,
        params: dict | None = None,
    ) -> models.SimilarArtistsResponse | None:
        raise NotImplementedError()

    @abstractmethod
    def get_playlist(
        self,
        user: users_models.User,
        params: dict | None = None,
        body: dict | None = None,
    ) -> models.PlaylistResponse | None:
        raise NotImplementedError()

    @abstractmethod
    def get_top_artists_playlist(
        self,
        search_group_name: str,
    ) -> models.TopArtistsPlaylistResponse | None:
        raise NotImplementedError()

    @abstractmethod
    def get_offer_page_playlists(
        self,
        offer_id: int,
        user: users_models.User | None = None,
        params: dict | None = None,
    ) -> models.OfferPagePlaylistResponse | None:
        raise NotImplementedError()
