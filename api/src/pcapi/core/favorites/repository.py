from typing import Literal

import sqlalchemy as sa
import sqlalchemy.orm as sa_orm
from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Query
from sqlalchemy.sql.dml import ReturningInsert

from pcapi import settings
from pcapi.core.artist.models import Artist
from pcapi.core.discoveries.models import Work
from pcapi.core.discoveries.models import WorkArtist
from pcapi.core.favorites import exceptions
from pcapi.core.favorites import models
from pcapi.core.offerers import models as offerers_models
from pcapi.core.offerers.models import Venue
from pcapi.core.offers import models as offers_models
from pcapi.core.offers.models import Offer
from pcapi.core.users import models as users_models
from pcapi.models import db


FAVORITE_TYPES = Literal["offer", "artist", "venue"]
FAVORITE_MODELS = type[models.FavoriteOffer] | type[models.FavoriteArtist] | type[models.FavoriteVenue]


# GET Functions
def _get_favorites_for(
    user: users_models.User,
    favorite_id: int | None = None,
    offer_id: int | None = None,
    offers_only: bool = False,
) -> list[models.FavoriteOfferData]:
    active_stock_filters = sa.and_(
        offers_models.Offer.isActive,
        offers_models.Stock.isSoftDeleted.is_(False),
    )

    stock_filters = sa.and_(
        sa.not_(offers_models.Stock.isEventExpired),
        sa.not_(offers_models.Stock.hasBookingLimitDatetimePassed),
        active_stock_filters,
    )

    query = (
        sa.select(
            models.FavoriteOffer,
            # minimum price
            sa.func.min(offers_models.Stock.price)
            .filter(stock_filters)
            .over(partition_by=offers_models.Stock.offerId)
            .label("min_price"),
            # maximum price
            sa.func.max(offers_models.Stock.price)
            .filter(stock_filters)
            .over(partition_by=offers_models.Stock.offerId)
            .label("max_price"),
            # earliest datetime in stocks
            sa.func.min(offers_models.Stock.beginningDatetime)
            .filter(stock_filters)
            .over(partition_by=offers_models.Stock.offerId)
            .label("min_begin"),
            # latest datetime in stocks
            sa.func.max(offers_models.Stock.beginningDatetime)
            .filter(stock_filters)
            .over(partition_by=offers_models.Stock.offerId)
            .label("max_begin"),
            # count active stocks of active offers
            sa.func.count(offers_models.Stock.id)
            .filter(stock_filters)
            .over(partition_by=offers_models.Stock.offerId)
            .label("active_stocks"),
            # count favorites of active offers
            sa.func.count(offers_models.Stock.id)
            .filter(active_stock_filters)
            .over(partition_by=offers_models.Stock.offerId)
            .label("active_offers"),
        )
        .outerjoin(
            offers_models.Offer,
            offers_models.Offer.id
            == sa.func.coalesce(models.FavoriteOffer.offerId, models.FavoriteOffer.offer_origin_id),
        )
        .outerjoin(offers_models.Offer.stocks)
        .options(
            sa_orm.load_only(
                models.FavoriteOffer.id,
                models.FavoriteOffer.dateCreated,
                models.FavoriteOffer.offerId,
                models.FavoriteOffer.work_id,
                models.FavoriteOffer.artist_id,
                models.FavoriteOffer.offer_origin_id,
            )
        )
        .options(
            sa_orm.joinedload(models.FavoriteOffer.work).selectinload(Work.artist_links).joinedload(WorkArtist.artist),
            sa_orm.joinedload(models.FavoriteOffer.artist),
        )
        .options(
            *[
                sa_orm.joinedload(relationship)
                .load_only(
                    offers_models.Offer.name,
                    offers_models.Offer.externalTicketOfficeUrl,
                    offers_models.Offer.url,
                    offers_models.Offer.subcategoryId,
                    offers_models.Offer.validation,
                    offers_models.Offer.publicationDatetime,
                    offers_models.Offer.bookingAllowedDatetime,
                )
                .options(
                    sa_orm.joinedload(offers_models.Offer.venue)
                    .load_only(
                        offerers_models.Venue.publicName, offerers_models.Venue.name, offerers_models.Venue.state
                    )
                    .options(
                        sa_orm.joinedload(offerers_models.Venue.offererAddress)
                        .load_only()
                        .joinedload(offerers_models.OffererAddress.address)
                    )
                    .options(
                        sa_orm.joinedload(offerers_models.Venue.managingOfferer).load_only(
                            offerers_models.Offerer.validationStatus,
                            offerers_models.Offerer.isActive,
                            offerers_models.Offerer.name,
                        )
                    )
                )
                .options(
                    sa_orm.joinedload(offers_models.Offer.mediations).load_only(
                        offers_models.Mediation.dateCreated,
                        offers_models.Mediation.isActive,
                        offers_models.Mediation.thumbCount,
                        offers_models.Mediation.credit,
                    )
                )
                .options(
                    sa_orm.joinedload(offers_models.Offer.product)
                    .load_only(offers_models.Product.id, offers_models.Product.thumbCount)
                    .joinedload(offers_models.Product.productMediations)
                )
                .options(
                    sa_orm.contains_eager(offers_models.Offer.stocks).load_only(
                        offers_models.Stock.beginningDatetime,
                        offers_models.Stock.bookingLimitDatetime,
                        offers_models.Stock.isSoftDeleted,
                        offers_models.Stock.quantity,
                        offers_models.Stock.dnBookedQuantity,
                    )
                )
                .options(
                    sa_orm.joinedload(offers_models.Offer.offererAddress).joinedload(
                        offerers_models.OffererAddress.address
                    )
                )
                for relationship in (models.FavoriteOffer.offer, models.FavoriteOffer.offer_origin)
            ]
        )
        .filter(
            models.FavoriteOffer.userId == user.id,
            sa.or_(
                models.FavoriteOffer.work_id.is_not(None),
                models.FavoriteOffer.artist_id.is_not(None),
                offers_models.Offer.isPublished,
            ),
        )
        .order_by(models.FavoriteOffer.dateCreated.desc(), models.FavoriteOffer.id.desc())
    )

    if favorite_id:
        query = query.filter(models.FavoriteOffer.id == favorite_id)

    if offer_id:
        query = query.filter(models.FavoriteOffer.offerId == offer_id)

    if offers_only:
        query = query.filter(
            models.FavoriteOffer.offerId.is_not(None),
            offers_models.Offer.isPublished,
        )

    results = db.session.execute(query).unique().all()

    return [
        models.FavoriteOfferData(
            date=start_date if start_date == end_date else None,
            favorite=favorite,
            is_expired=bool(active_offers and not active_stocks),
            price=min_price if min_price == max_price else None,
            start_price=min_price if min_price != max_price else None,
            start_date=start_date if start_date != end_date else None,
        )
        for (favorite, min_price, max_price, start_date, end_date, active_stocks, active_offers) in results
    ]


def get_favorites_for(
    user: users_models.User,
    favorite_id: int | None = None,
) -> list[models.FavoriteOfferData]:
    return _get_favorites_for(user, favorite_id=favorite_id)


def get_favorite_offers_for(
    user: users_models.User,
    favorite_id: int | None = None,
    offer_id: int | None = None,
) -> list[models.FavoriteOfferData]:
    return _get_favorites_for(user, favorite_id=favorite_id, offer_id=offer_id, offers_only=True)


def get_favorite_artists_for(
    user: users_models.User,
    favorite_id: int | None = None,
    artist_id: str | None = None,
) -> list[models.FavoriteArtist]:
    query = sa.select(models.FavoriteArtist).where(models.FavoriteArtist.userId == user.id)

    if favorite_id:
        query = query.filter(models.FavoriteArtist.id == favorite_id)

    if artist_id:
        query = query.filter(models.FavoriteArtist.artistId == artist_id)

    results = db.session.scalars(query).all()

    return list(results)


def get_favorite_venues_for(
    user: users_models.User,
    favorite_id: int | None = None,
    venue_id: int | None = None,
) -> list[models.FavoriteVenue]:
    query = (
        sa.select(models.FavoriteVenue)
        .where(models.FavoriteVenue.userId == user.id)
        .options(
            sa_orm.joinedload(models.FavoriteVenue.venue).options(
                sa_orm.joinedload(Venue.googlePlacesInfo),
                sa_orm.joinedload(Venue.offererAddress).joinedload(offerers_models.OffererAddress.address),
            )
        )
    )

    if favorite_id:
        query = query.filter(models.FavoriteVenue.id == favorite_id)

    if venue_id:
        query = query.filter(models.FavoriteVenue.venueId == venue_id)

    results = db.session.scalars(query)

    return list(results)


## CREATE function
def create_favorite_offer(
    user: users_models.User,
    offer: Offer,
) -> tuple[models.FavoriteOffer, bool]:
    stmt: ReturningInsert = (
        insert(models.FavoriteOffer)
        .values({"offerId": offer.id, "userId": user.id})
        .on_conflict_do_update(
            index_elements=[models.FavoriteOffer.userId, models.FavoriteOffer.offerId],
            index_where=models.FavoriteOffer.offerId.is_not(None),
            set_={"offerId": offer.id},
        )
        .returning(
            models.FavoriteOffer,
            # xmax is a "system" column that returns the transaction id that modified the row.
            # In case of insertion, no row has been modified → xmax = 0
            sa.literal_column("xmax = 0").label("is_inserted"),
        )
    )

    res = db.session.execute(stmt).all()
    favorite, is_inserted = res[0]

    return favorite, is_inserted == 1


def create_favorite_artist(
    user: users_models.User,
    artist: Artist,
) -> tuple[models.FavoriteArtist, bool]:
    stmt: ReturningInsert = (
        insert(models.FavoriteArtist)
        .values({"artistId": artist.id, "userId": user.id})
        .on_conflict_do_update(
            index_elements=[models.FavoriteArtist.artistId, models.FavoriteArtist.userId],
            set_={"artistId": artist.id},
        )
        .returning(
            models.FavoriteArtist,
            # xmax is a "system" column that returns the transaction id that modified the row.
            # In case of insertion, no row has been modified → xmax = 0
            sa.literal_column("xmax = 0").label("is_inserted"),
        )
    )

    res = db.session.execute(stmt).all()
    favorite, is_inserted = res[0]

    return favorite, is_inserted == 1


def create_favorite_venue(
    user: users_models.User,
    venue: Venue,
) -> tuple[models.FavoriteVenue, bool]:
    stmt: ReturningInsert = (
        insert(models.FavoriteVenue)
        .values({"venueId": venue.id, "userId": user.id})
        .on_conflict_do_update(
            index_elements=[models.FavoriteVenue.venueId, models.FavoriteVenue.userId],
            set_={"venueId": venue.id},
        )
        .returning(
            models.FavoriteVenue,
            sa.literal_column("xmax = 0").label("is_inserted"),
        )
    )

    res = db.session.execute(stmt).all()
    favorite, is_inserted = res[0]

    return favorite, is_inserted == 1


## DELETE Functions
def delete_favorite(
    type: FAVORITE_TYPES,
    favorite_id: int,
) -> None:
    _model: FAVORITE_MODELS | None = None
    match type:
        case "offer":
            _model = models.FavoriteOffer
        case "artist":
            _model = models.FavoriteArtist
        case "venue":
            _model = models.FavoriteVenue
        case _:
            raise exceptions.UnhandledFavoriteType

    db.session.execute(delete(_model).where(_model.id == favorite_id))
    db.session.flush()


## Utils
def has_reached_max_favorites_for(
    type: FAVORITE_TYPES,
    user: users_models.User,
) -> bool:
    if not settings.MAX_FAVORITES:
        return False

    query: Query[models.FavoriteArtist] | Query[models.FavoriteOffer] | Query[models.FavoriteVenue]

    match type:
        case "offer":
            query = (
                db.session.query(models.FavoriteOffer)
                .join(models.FavoriteOffer.offer)
                .filter(
                    models.FavoriteOffer.userId == user.id,
                    offers_models.Offer.isPublished,
                )
            )
        case "artist":
            query = db.session.query(models.FavoriteArtist).filter(models.FavoriteArtist.userId == user.id)
        case "venue":
            query = db.session.query(models.FavoriteVenue).filter(models.FavoriteVenue.userId == user.id)
        case _:
            raise exceptions.UnhandledFavoriteType

    return query.count() >= settings.MAX_FAVORITES
