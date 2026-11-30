from pydantic import BaseModel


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
    artist_id: str
    call_id: str


class SimilarArtist(BaseModel):
    artist_id_match: str


class SimilarArtistsResponse(BaseModel):
    similar_artists: list[SimilarArtist]
    params: SimilarArtistsResponseParams


class SimilarOffersResponseParams(BaseModel):
    reco_origin: str
    model_origin: str
    call_id: str


class SimilarOffersResponse(BaseModel):
    results: list[str]
    params: SimilarOffersResponseParams


class TopArtistsPlaylistResponseParams(BaseModel):
    search_group_name: str
    score_name: str
    call_id: str


class TopArtistsPlaylistResponse(BaseModel):
    playlist_artists: list[str]
    params: TopArtistsPlaylistResponseParams


class PlaylistResponseParams(BaseModel):
    reco_origin: str
    model_origin: str
    call_id: str


class PlaylistResponse(BaseModel):
    playlist_recommended_offers: list[str]
    params: PlaylistResponseParams
