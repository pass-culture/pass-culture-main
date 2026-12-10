from typing import Literal

from pydantic import Field
from pydantic import field_validator

from pcapi.routes.serialization import HttpBodyModel


class SimilarOffersRequestQuery(HttpBodyModel):
    longitude: float | None = None
    latitude: float | None = None
    categories: list[str] | None = None
    subcategories: list[str] | None = None
    search_group_names: list[str] | None = None
    retrieval_model: Literal["coreservation", "graph"] = "coreservation"

    @field_validator("categories", "subcategories", "search_group_names", mode="before")
    def validate_categories(cls, v: list[str] | str | None) -> list[str] | None:
        if isinstance(v, list):
            return v
        return v.split(",") if v else None


class RecommendationApiParams(HttpBodyModel):
    ab_test: str | None = None
    call_id: str | None = None
    unique_call_id: str | None = None
    filtered: bool | None = None
    geo_located: bool | None = None
    model_endpoint: str | None = None
    model_name: str | None = None
    model_origin: str | None = None
    model_version: str | None = None
    reco_origin: str | None = None


class SimilarOffersResponse(HttpBodyModel):
    results: list[str] = Field(default_factory=list)
    params: RecommendationApiParams
    from_cache: bool | None = None


class PlaylistRequestQuery(HttpBodyModel):
    model_endpoint: str | None = None
    longitude: float | None = None
    latitude: float | None = None


class PlaylistRequestBody(HttpBodyModel):
    start_date: str | None = None
    end_date: str | None = None
    is_event: bool | None = None
    categories: list[str] | None = None
    price_min: float | None = None
    price_max: float | None = None
    subcategories: list[str] | None = None
    is_duo: bool | None = None
    is_reco_shuffled: bool | None = None
    offer_type_list: list[dict[str, str]] | None = None
    is_qpi: bool | None = Field(default=None, exclude_if=lambda v: v is None)


class RecommendationPlaylistRequestBody(PlaylistRequestBody):
    """Body sent to the recommendation API: the app body plus fields computed by the backend."""

    qpi_answers: dict[str, list[str]] | None = Field(default=None, exclude_if=lambda v: v is None)


class PlaylistResponse(HttpBodyModel):
    playlist_recommended_offers: list[str]
    params: RecommendationApiParams
    from_cache: bool | None = None


class ArtistItem(HttpBodyModel):
    id: str
    name: str
    image: str | None = None


class TopArtistsPlaylistResponse(HttpBodyModel):
    artists: list[ArtistItem]


class OfferPagePlaylistQuery(HttpBodyModel):
    user_id: str | None = None
    longitude: float | None = None
    latitude: float | None = None


class OfferPagePlaylistParams(HttpBodyModel):
    reco_origin: str
    model_origin: str
    call_id: str
    unique_call_id: str
    ab_test: str


class OfferPagePlaylist(HttpBodyModel):
    title: str
    analytics_playlist_type: str
    results: list[str]
    params: OfferPagePlaylistParams


class OfferPagePlaylistResponse(HttpBodyModel):
    offer_id: str
    playlists: list[OfferPagePlaylist]
    from_cache: bool
