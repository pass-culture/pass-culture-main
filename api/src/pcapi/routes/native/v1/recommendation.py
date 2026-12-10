import logging

from flask_login import current_user

from pcapi.connectors.recommendations import api as recommendation_api
from pcapi.connectors.recommendations import exceptions as recommendations_exc
from pcapi.core.artist.repository import get_artists_by_ids
from pcapi.core.cultural_survey.api import get_user_cultural_survey
from pcapi.core.cultural_survey.gtl_mapping import get_gtl_labels_by_answer
from pcapi.models.api_errors import ApiErrors
from pcapi.routes.native import blueprint
from pcapi.routes.native.security import authenticated_and_active_user_required
from pcapi.serialization.decorator import spectree_serialize

from .serialization import recommendation as serializers


logger = logging.getLogger(__name__)


@blueprint.native_route("/recommendation/similar_offers/<int:offer_id>", methods=["GET"])
@spectree_serialize(api=blueprint.api, response_model=serializers.SimilarOffersResponse)
def similar_offers(
    offer_id: int,
    query: serializers.SimilarOffersRequestQuery,
) -> serializers.SimilarOffersResponse:
    user = current_user if not current_user.is_anonymous else None
    try:
        response = recommendation_api.get_similar_offers(
            offer_id,
            user,
            params=query.model_dump(mode="json"),
        )
    except recommendations_exc.ApiTimeoutException as e:
        raise ApiErrors({"code": e.code}, status_code=504) from e
    except recommendations_exc.ApiException as e:
        # the API error details are logged, not sent to the client
        logger.warning("Recommendation API error for similar_offers", extra={"errors": e.errors})
        raise ApiErrors({"code": e.code}, status_code=502) from e
    if not response:
        return serializers.SimilarOffersResponse(
            results=[],
            params=serializers.RecommendationApiParams(),
        )

    return serializers.SimilarOffersResponse.model_validate(response)


@blueprint.native_route("/recommendation/offer_page_playlists/<int:offer_id>", methods=["GET"])
@spectree_serialize(api=blueprint.api, response_model=serializers.OfferPagePlaylistResponse)
def offer_page_playlists(
    offer_id: int,
    query: serializers.OfferPagePlaylistQuery,
) -> serializers.OfferPagePlaylistResponse:
    user = current_user if not current_user.is_anonymous else None
    try:
        response = recommendation_api.get_offer_page_playlists(
            offer_id,
            user,
            params=query.model_dump(mode="json"),
        )
    except recommendations_exc.ApiTimeoutException as e:
        raise ApiErrors({"code": e.code}, status_code=504) from e
    except recommendations_exc.ApiException as e:
        logger.warning("Recommendation API error for offer_page_playlists", extra={"errors": e.errors})
        raise ApiErrors({"code": e.code}, status_code=502) from e
    if not response:
        return serializers.OfferPagePlaylistResponse(offer_id=str(offer_id), playlists=[], from_cache=False)

    return serializers.OfferPagePlaylistResponse.model_validate(response)


@blueprint.native_route("/recommendation/playlist", methods=["POST"])
@spectree_serialize(api=blueprint.api, response_model=serializers.PlaylistResponse)
@authenticated_and_active_user_required
def playlist(
    query: serializers.PlaylistRequestQuery,
    body: serializers.PlaylistRequestBody,
) -> serializers.PlaylistResponse:
    qpi_answers = None
    if body.is_qpi:
        user_cultural_survey = get_user_cultural_survey(current_user.id)
        qpi_answers = get_gtl_labels_by_answer(user_cultural_survey.answers) if user_cultural_survey else {}
    recommendation_body = serializers.RecommendationPlaylistRequestBody(**body.model_dump(), qpi_answers=qpi_answers)
    try:
        response = recommendation_api.get_playlist(
            current_user,
            params=query.model_dump(),
            body=recommendation_body.model_dump(),
        )
    except recommendations_exc.ApiTimeoutException as e:
        raise ApiErrors({"code": e.code}, status_code=504) from e
    except recommendations_exc.ApiException as e:
        logger.warning("Recommendation API error for playlist", extra={"errors": e.errors})
        raise ApiErrors({"code": e.code}, status_code=502) from e

    if not response:
        return serializers.PlaylistResponse(
            playlist_recommended_offers=[], params=serializers.RecommendationApiParams()
        )

    return serializers.PlaylistResponse.model_validate(response)


@blueprint.native_route("/recommendation/top_artists_playlist/<search_group_name>", methods=["GET"])
@spectree_serialize(api=blueprint.api, response_model=serializers.TopArtistsPlaylistResponse)
def top_artists_playlist(search_group_name: str) -> serializers.TopArtistsPlaylistResponse:
    try:
        response = recommendation_api.get_top_artists_playlist(search_group_name)
    except recommendations_exc.ApiValidationException as e:
        raise ApiErrors({"code": e.code}, status_code=400) from e
    except recommendations_exc.ApiTimeoutException as e:
        raise ApiErrors({"code": e.code}, status_code=504) from e
    except recommendations_exc.ApiException as e:
        logger.warning("Recommendation API error for top_artists_playlist", extra={"errors": e.errors})
        raise ApiErrors({"code": e.code}, status_code=502) from e

    if not response:
        return serializers.TopArtistsPlaylistResponse(artists=[])

    artists = {artist.id: artist for artist in get_artists_by_ids(response.playlist_artists)}

    return serializers.TopArtistsPlaylistResponse(
        artists=[
            serializers.ArtistItem(id=artist.id, name=artist.name, image=artist.thumbUrl)
            for artist_id in response.playlist_artists
            if (artist := artists.get(artist_id))  # ensures the artist order returned by recommendation API
        ]
    )
