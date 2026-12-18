from flask_login import current_user

from pcapi.core.artist.exceptions import ArtistNotFound
from pcapi.core.external.attributes.api import update_external_user
from pcapi.core.external.batch.trigger_events import track_artist_added_to_favorites_event
from pcapi.core.external.batch.trigger_events import track_offer_added_to_favorites_event
from pcapi.core.external.batch.trigger_events import track_venue_added_to_favorites_event
from pcapi.core.favorites import api
from pcapi.core.favorites import exceptions as favorites_exceptions
from pcapi.core.favorites import models as favorites_models
from pcapi.core.favorites.api import set_artist_as_favorite
from pcapi.core.favorites.api import set_offer_as_favorite
from pcapi.core.favorites.repository import get_favorite_artists_for
from pcapi.core.favorites.repository import get_favorite_offers_for
from pcapi.core.favorites.repository import get_favorite_venues_for
from pcapi.core.offerers.exceptions import VenueNotFoundException
from pcapi.core.offers import repository as offers_repository
from pcapi.core.offers.exceptions import OfferNotFound
from pcapi.models.api_errors import ApiErrors
from pcapi.models.api_errors import resource_not_found_error
from pcapi.routes.native.security import authenticated_and_active_user_required
from pcapi.routes.native.v2.serialization import favorites as serializers
from pcapi.serialization.decorator import spectree_serialize
from pcapi.utils.transaction_manager import atomic

from .. import blueprint


@blueprint.native_route("/me/favorites/offers", version="v2", methods=["GET"])
@atomic()
@authenticated_and_active_user_required
@spectree_serialize(
    response_model=serializers.PaginatedResponse[serializers.FavoriteOfferResponseV2],
    api=blueprint.api,
)
def get_favorite_offers() -> serializers.PaginatedResponse[serializers.FavoriteOfferResponseV2]:
    favorites = get_favorite_offers_for(current_user)

    return serializers.PaginatedResponse[serializers.FavoriteOfferResponseV2](
        page=1,
        nb_favorites=len(favorites),
        favorites=[
            serializers.FavoriteOfferResponseV2(
                id=favorite_data.favorite.id,
                offer=serializers.FavoriteOfferDataResponse.build(favorite_data),
            )
            for favorite_data in favorites
        ],
    )


@blueprint.native_route("/me/favorites/offers", version="v2", methods=["POST"])
@atomic()
@authenticated_and_active_user_required
@spectree_serialize(response_model=serializers.FavoriteOfferResponseV2, on_error_statuses=[400], api=blueprint.api)
def create_favorite_offer(body: serializers.FavoriteRequest) -> serializers.FavoriteOfferResponseV2:
    should_track = True

    try:
        set_offer_as_favorite(current_user, body.offer_id)
    except favorites_exceptions.AlreadyAsFavorite:
        should_track = False
    except favorites_exceptions.MaxFavoritesReached as e:
        raise ApiErrors({"code": "MAX_FAVORITES_REACHED"}) from e
    except OfferNotFound as e:
        raise resource_not_found_error() from e
    except favorites_exceptions.InactiveOffer as e:
        raise resource_not_found_error() from e

    favorite_data = get_favorite_offers_for(current_user, offer_id=body.offer_id)

    if not favorite_data:
        raise resource_not_found_error()

    favorite = favorite_data[0]

    if should_track:
        update_external_user(current_user)
        offer = offers_repository.get_offer_by_id(body.offer_id)
        track_offer_added_to_favorites_event(current_user.id, offer)

    return serializers.FavoriteOfferResponseV2(
        id=favorite.favorite.id,
        offer=serializers.FavoriteOfferDataResponse.build(favorite),
    )


@blueprint.native_route("/me/favorites/offers/<int:favorite_id>", version="v2", methods=["DELETE"])
@atomic()
@authenticated_and_active_user_required
@spectree_serialize(on_success_status=204, api=blueprint.api)
def delete_favorite_offer(favorite_id: int) -> None:
    try:
        api.delete_favorite_offer(current_user, favorite_id)
    except favorites_exceptions.FavoriteNotFound as e:
        raise resource_not_found_error() from e


@blueprint.native_route("/me/favorites/artists", version="v2", methods=["GET"])
@atomic()
@authenticated_and_active_user_required
@spectree_serialize(response_model=serializers.PaginatedResponse[serializers.FavoriteArtistResponse], api=blueprint.api)
def get_favorite_artists() -> serializers.PaginatedResponse[serializers.FavoriteArtistResponse]:
    favorites = get_favorite_artists_for(current_user)

    return serializers.PaginatedResponse[serializers.FavoriteArtistResponse](
        page=1,
        nb_favorites=len(favorites),
        favorites=[serializers.FavoriteArtistResponse.model_validate(favorite_data) for favorite_data in favorites],
    )


@blueprint.native_route("/me/favorites/artists", version="v2", methods=["POST"])
@atomic()
@authenticated_and_active_user_required
@spectree_serialize(response_model=serializers.FavoriteArtistResponse, on_error_statuses=[400], api=blueprint.api)
def create_favorite_artist(body: serializers.FavoriteArtistRequest) -> serializers.FavoriteArtistResponse:
    new_favorite: favorites_models.FavoriteArtist | None = None

    try:
        new_favorite = set_artist_as_favorite(current_user, body.artist_id)
    except favorites_exceptions.AlreadyAsFavorite:
        pass
    except favorites_exceptions.MaxFavoritesReached as e:
        raise ApiErrors({"code": "MAX_FAVORITES_REACHED"}) from e
    except ArtistNotFound as e:
        raise resource_not_found_error() from e

    if new_favorite:
        update_external_user(current_user)
        track_artist_added_to_favorites_event(current_user.id, new_favorite.artist)

    favorite_data = get_favorite_artists_for(current_user, artist_id=body.artist_id)[0]

    return serializers.FavoriteArtistResponse(
        id=favorite_data.id,
        artist=serializers.FavoriteArtistDataResponse.model_validate(favorite_data.artist),
    )


@blueprint.native_route("/me/favorites/artists/<int:favorite_id>", version="v2", methods=["DELETE"])
@atomic()
@authenticated_and_active_user_required
@spectree_serialize(on_success_status=204, api=blueprint.api)
def delete_favorite_artist(favorite_id: int) -> None:
    try:
        api.delete_favorite_artist(current_user, favorite_id)
    except favorites_exceptions.FavoriteNotFound as e:
        raise resource_not_found_error() from e


@blueprint.native_route("/me/favorites/venues", version="v2", methods=["GET"])
@atomic()
@authenticated_and_active_user_required
@spectree_serialize(response_model=serializers.PaginatedResponse[serializers.FavoriteVenueResponse], api=blueprint.api)
def get_favorite_venues() -> serializers.PaginatedResponse[serializers.FavoriteVenueResponse]:
    favorites = get_favorite_venues_for(current_user)

    return serializers.PaginatedResponse[serializers.FavoriteVenueResponse](
        page=1,
        nb_favorites=len(favorites),
        favorites=[
            serializers.FavoriteVenueResponse(
                id=favorite_data.id,
                venue=serializers.FavoriteVenueDataResponse.build(favorite_data.venue),
            )
            for favorite_data in favorites
        ],
    )


@blueprint.native_route("/me/favorites/venues", version="v2", methods=["POST"])
@atomic()
@authenticated_and_active_user_required
@spectree_serialize(response_model=serializers.FavoriteVenueResponse, on_error_statuses=[400], api=blueprint.api)
def create_favorite_venue(body: serializers.FavoriteVenueRequest) -> serializers.FavoriteVenueResponse:
    new_favorite: favorites_models.FavoriteVenue | None = None

    try:
        new_favorite = api.set_venue_as_favorite(current_user, body.venue_id)
    except favorites_exceptions.AlreadyAsFavorite:
        pass
    except favorites_exceptions.MaxFavoritesReached as e:
        raise ApiErrors({"code": "MAX_FAVORITES_REACHED"}) from e
    except VenueNotFoundException as e:
        raise resource_not_found_error() from e

    if new_favorite:
        update_external_user(current_user)
        track_venue_added_to_favorites_event(current_user.id, new_favorite.venue)

    favorite_data = get_favorite_venues_for(current_user, venue_id=body.venue_id)

    if not favorite_data:
        raise resource_not_found_error()

    favorite = favorite_data[0]

    return serializers.FavoriteVenueResponse(
        id=favorite.id,
        venue=serializers.FavoriteVenueDataResponse.build(favorite.venue),
    )


@blueprint.native_route("/me/favorites/venues/<int:favorite_id>", version="v2", methods=["DELETE"])
@atomic()
@authenticated_and_active_user_required
@spectree_serialize(on_success_status=204, api=blueprint.api)
def delete_favorite_venue(favorite_id: int) -> None:
    try:
        api.delete_favorite_venue(current_user, favorite_id)
    except favorites_exceptions.FavoriteNotFound as e:
        raise resource_not_found_error() from e
