from pydantic import BaseModel
from pydantic import Field


class OfferPagePlaylistParams(BaseModel):
    reco_origin: str
    model_origin: str
    call_id: str
    unique_call_id: str
    ab_test: str


class OfferPagePlaylist(BaseModel):
    title: str
    analytics_playlist_type: str
    results: list[str]
    params: OfferPagePlaylistParams


class OfferPagePlaylistResponse(BaseModel):
    offer_id: str
    from_cache: bool
    playlists: list[OfferPagePlaylist]


class SimilarArtistsResponseParams(BaseModel):
    artist_id: str | None = None
    call_id: str | None = None


class SimilarArtist(BaseModel):
    artist_id_match: str


class SimilarArtistsResponse(BaseModel):
    similar_artists: list[SimilarArtist] = Field(default_factory=list)
    params: SimilarArtistsResponseParams | None = None


class RecommendationApiParams(BaseModel):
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


class SimilarOffersResponse(BaseModel):
    results: list[str] = Field(default_factory=list)
    params: RecommendationApiParams
    from_cache: bool | None = None


class TopArtistsPlaylistResponseParams(BaseModel):
    search_group_name: str | None = None
    score_name: str | None = None
    call_id: str | None = None


class TopArtistsPlaylistResponse(BaseModel):
    playlist_artists: list[str] = Field(default_factory=list)
    params: TopArtistsPlaylistResponseParams | None = None


class PlaylistResponse(BaseModel):
    playlist_recommended_offers: list[str]
    params: RecommendationApiParams
    from_cache: bool | None = None
