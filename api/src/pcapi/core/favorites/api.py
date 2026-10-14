import typing

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert

from pcapi import settings
from pcapi.core.artist import repository as artist_repository
from pcapi.core.artist.exceptions import ArtistNotFound
from pcapi.core.artist.models import Artist
from pcapi.core.discoveries import discovery_service
from pcapi.core.discoveries.models import Work
from pcapi.core.external.attributes.api import update_external_user
from pcapi.core.external.batch.trigger_events import track_offer_added_to_favorites_event
from pcapi.core.favorites import exceptions
from pcapi.core.favorites import models
from pcapi.core.favorites import repository
from pcapi.core.favorites.models import FavoriteOffer
from pcapi.core.offerers import repository as offerer_repository
from pcapi.core.offerers.exceptions import VenueNotFoundException
from pcapi.core.offers import repository as offers_repository
from pcapi.core.offers.models import Offer
from pcapi.core.users import models as users_models
from pcapi.models import db
from pcapi.models.api_errors import ApiErrors
from pcapi.models.api_errors import ResourceNotFoundError


if typing.TYPE_CHECKING:
    from pcapi.routes.native.v1.serialization.favorites import FavoriteRequest


def _resolve_target(user_id: int, data: "FavoriteRequest") -> tuple[FavoriteOffer, Offer | None]:
    candidate = FavoriteOffer(userId=user_id, work_id=data.work_id, artist_id=data.artist_id)
    if data.offer_id is not None:
        offer, work = discovery_service.get_work_for_offer(data.offer_id, allow_missing_work=True)
        if not (offer.isPublished and offer.venue.managingOfferer.isActive and offer.venue.managingOfferer.isValidated):
            raise ResourceNotFoundError()
        historical = db.session.execute(
            sa.select(FavoriteOffer).where(FavoriteOffer.userId == user_id, FavoriteOffer.offerId == offer.id)
        ).scalar_one_or_none()
        if historical is not None:
            return historical, offer
        if work is not None:
            candidate.work_id = work.id
            candidate.offer_origin_id = offer.id
        else:
            candidate.offerId = offer.id
        return candidate, offer
    if data.work_id is not None and db.session.get(Work, data.work_id) is None:
        raise ResourceNotFoundError()
    if data.artist_id is not None and db.session.get(Artist, data.artist_id) is None:
        raise ResourceNotFoundError()
    return candidate, None


def create_favorite(user: users_models.User, data: "FavoriteRequest") -> int:
    db.session.execute(sa.select(users_models.User.id).where(users_models.User.id == user.id).with_for_update()).scalar_one()
    candidate, offer = _resolve_target(user.id, data)
    if candidate.id is not None:
        return candidate.id
    if candidate.work_id is not None:
        target_column, target_id = FavoriteOffer.work_id, candidate.work_id
    elif candidate.artist_id is not None:
        target_column, target_id = FavoriteOffer.artist_id, candidate.artist_id
    else:
        target_column, target_id = FavoriteOffer.offerId, candidate.offerId
    existing = db.session.execute(
        sa.select(FavoriteOffer).where(FavoriteOffer.userId == user.id, target_column == target_id)
    ).scalar_one_or_none()
    if existing is not None:
        if existing.offer_origin_id is None and candidate.offer_origin_id is not None:
            existing.offer_origin_id = candidate.offer_origin_id
            db.session.flush()
        return existing.id
    if settings.MAX_FAVORITES:
        count = db.session.execute(
            sa.select(sa.func.count()).select_from(FavoriteOffer).where(FavoriteOffer.userId == user.id)
        ).scalar_one()
        if count >= settings.MAX_FAVORITES:
            raise ApiErrors({"code": "MAX_FAVORITES_REACHED"})
    favorite_id = db.session.execute(
        insert(FavoriteOffer)
        .values(
            userId=user.id,
            offerId=candidate.offerId,
            work_id=candidate.work_id,
            artist_id=candidate.artist_id,
            offer_origin_id=candidate.offer_origin_id,
        )
        .on_conflict_do_nothing(
            index_elements=[FavoriteOffer.userId, target_column], index_where=target_column.is_not(None)
        )
        .returning(FavoriteOffer.id)
    ).scalar_one_or_none()
    if favorite_id is None:
        return db.session.execute(
            sa.select(FavoriteOffer.id).where(FavoriteOffer.userId == user.id, target_column == target_id)
        ).scalar_one()
    update_external_user(user)
    if offer is not None:
        track_offer_added_to_favorites_event(user.id, offer)
    return favorite_id


def set_offer_as_favorite(
    user: users_models.User,
    offer_id: int,
) -> models.FavoriteOffer:
    if repository.has_reached_max_favorites_for("offer", user):
        raise exceptions.MaxFavoritesReached

    offer = offers_repository.get_offer_by_id(offer_id, load_options={"venue"})

    if not offer.isReleased or not offer.isPublished:
        raise exceptions.InactiveOffer

    fav, is_inserted = repository.create_favorite_offer(user, offer)
    if not is_inserted:
        raise exceptions.AlreadyAsFavorite

    return fav


def set_artist_as_favorite(
    user: users_models.User,
    artist_id: str,
) -> models.FavoriteArtist:
    if repository.has_reached_max_favorites_for("artist", user):
        raise exceptions.MaxFavoritesReached

    if not (artist := artist_repository.get_artist_by_id(artist_id)):
        raise ArtistNotFound(id=artist_id)

    fav, is_inserted = repository.create_favorite_artist(user, artist)
    if not is_inserted:
        raise exceptions.AlreadyAsFavorite

    return fav


def set_venue_as_favorite(
    user: users_models.User,
    venue_id: int,
) -> models.FavoriteVenue:
    if repository.has_reached_max_favorites_for("venue", user):
        raise exceptions.MaxFavoritesReached

    if not (venue := offerer_repository.find_venue_by_id(venue_id)):
        raise VenueNotFoundException()

    fav, is_inserted = repository.create_favorite_venue(user, venue)
    if not is_inserted:
        raise exceptions.AlreadyAsFavorite

    return fav


def delete_favorite_offer(
    user: users_models.User,
    favorite_id: int,
) -> None:
    favorite = repository.get_favorite_offers_for(user, favorite_id=favorite_id)
    if not favorite:
        raise exceptions.FavoriteNotFound

    repository.delete_favorite("offer", favorite_id)


def delete_favorite_artist(
    user: users_models.User,
    favorite_id: int,
) -> None:
    favorite = repository.get_favorite_artists_for(user, favorite_id=favorite_id)
    if not favorite:
        raise exceptions.FavoriteNotFound

    repository.delete_favorite("artist", favorite_id)


def delete_favorite_venue(
    user: users_models.User,
    favorite_id: int,
) -> None:
    favorite = repository.get_favorite_venues_for(user, favorite_id=favorite_id)
    if not favorite:
        raise exceptions.FavoriteNotFound

    repository.delete_favorite("venue", favorite_id)
