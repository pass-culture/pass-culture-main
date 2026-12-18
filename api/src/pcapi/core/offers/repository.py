import collections
import dataclasses
import datetime
import enum
import logging
import operator
import typing

import psycopg2
import pytz
import sqlalchemy as sa
import sqlalchemy.exc as sa_exc
import sqlalchemy.orm as sa_orm
from geoalchemy2 import Geography
from geoalchemy2.functions import ST_DWithin
from geoalchemy2.functions import ST_Distance
from geoalchemy2.functions import ST_MakePoint

from pcapi.core.artist import models as artist_models
from pcapi.core.bookings import models as bookings_models
from pcapi.core.categories import subcategories
from pcapi.core.chronicles import models as chronicles_models
from pcapi.core.criteria import models as criteria_models
from pcapi.core.educational import models as educational_models
from pcapi.core.geography import models as geography_models
from pcapi.core.highlights import models as highlights_models
from pcapi.core.offerers import models as offerers_models
from pcapi.core.offerers import repository as offerers_repository
from pcapi.core.providers import constants as providers_constants
from pcapi.core.providers import models as providers_models
from pcapi.core.reactions import models as reactions_models
from pcapi.core.users import models as users_models
from pcapi.models import db
from pcapi.models import offer_mixin
from pcapi.utils import custom_keys
from pcapi.utils import date as date_utils
from pcapi.utils import string as string_utils
from pcapi.utils.decorators import retry

from . import constants as offers_constants
from . import exceptions
from . import models
from . import utils


logger = logging.getLogger(__name__)


IMPORTED_CREATION_MODE = "imported"
MANUAL_CREATION_MODE = "manual"

LIMIT_STOCKS_PER_PAGE = 20
STOCK_LIMIT_TO_DELETE = 50

OFFER_LOAD_OPTIONS = typing.Iterable[
    typing.Literal[
        "bookings_count",
        "future_offer",
        "headline_offer",
        "is_non_free_offer",
        "mediations",
        "offerer_address",
        "pending_bookings",
        "price_category",
        "product",
        "stock",
        "venue",
        "meta_data",
        "highlight_requests",
        "artists",
        "cultural_outreach",
        "highlight_criteria",
    ]
]


class StocksOrderedBy(str, enum.Enum):
    DATE = "DATE"
    TIME = "TIME"
    BEGINNING_DATETIME = "BEGINNING_DATETIME"
    PRICE_CATEGORY_ID = "PRICE_CATEGORY_ID"
    BOOKING_LIMIT_DATETIME = "BOOKING_LIMIT_DATETIME"
    REMAINING_QUANTITY = "REMAINING_QUANTITY"  # quantity - dnBookedQuantity
    DN_BOOKED_QUANTITY = "DN_BOOKED_QUANTITY"


def get_capped_offers_for_filters(
    *,
    user_id: int,
    offers_limit: int,
    status: offer_mixin.OfferStatus | None = None,
    venue_id: int | None = None,
    category_id: str | None = None,
    name_keywords_or_ean: str | None = None,
    creation_mode: str | None = None,
    period_beginning_date: datetime.date | None = None,
    period_ending_date: datetime.date | None = None,
    offerer_address_id: int | None = None,
) -> list[models.Offer]:
    query = get_offers_by_filters(
        user_id=user_id,
        status=status,
        venue_id=venue_id,
        category_id=category_id,
        offerer_address_id=offerer_address_id,
        name_keywords_or_ean=name_keywords_or_ean,
        creation_mode=creation_mode,
        period_beginning_date=period_beginning_date,
        period_ending_date=period_ending_date,
    )
    offers = (
        query.options(
            sa_orm.load_only(
                models.Offer.id,
                models.Offer.name,
                models.Offer.subcategoryId,
                models.Offer.nature,
                models.Offer.format,
                models.Offer.validation,
                models.Offer.ean,
                models.Offer.offererAddressId,
                models.Offer.productId,
                models.Offer.publicationDatetime,
                models.Offer.bookingAllowedDatetime,
            ).joinedload(models.Offer.headlineOffers)
        )
        .options(
            sa_orm.selectinload(models.Offer.highlight_requests).joinedload(
                highlights_models.HighlightRequest.highlight
            )
        )
        .options(
            sa_orm.joinedload(models.Offer.venue).options(
                sa_orm.load_only(
                    offerers_models.Venue.id,
                    offerers_models.Venue.name,
                    offerers_models.Venue.publicName,
                    offerers_models.Venue.state,
                ),
                sa_orm.joinedload(offerers_models.Venue.offererAddress).joinedload(
                    offerers_models.OffererAddress.address
                ),
            )
        )
        .options(
            sa_orm.joinedload(models.Offer.stocks).load_only(
                models.Stock.id,
                models.Stock.beginningDatetime,
                models.Stock.bookingLimitDatetime,
                models.Stock.quantity,
                models.Stock.dnBookedQuantity,
                models.Stock.isSoftDeleted,
            )
        )
        .options(
            sa_orm.joinedload(models.Offer.mediations).load_only(
                models.Mediation.id,
                models.Mediation.credit,
                models.Mediation.dateCreated,
                models.Mediation.thumbCount,
                models.Mediation.isActive,
            )
        )
        .options(
            sa_orm.joinedload(models.Offer.product)
            .load_only(
                models.Product.id,
                models.Product.thumbCount,
            )
            .joinedload(models.Product.productMediations)
        )
        .options(sa_orm.joinedload(models.Offer.lastProvider).load_only(providers_models.Provider.localClass))
        .options(sa_orm.joinedload(models.Offer.offererAddress).joinedload(offerers_models.OffererAddress.address))
        .limit(offers_limit)
        .all()
    )

    # Do not use `ORDER BY` in SQL, which sometimes applies on a very large result set
    # _before_ the `LIMIT` clause (and kills performance).
    if len(offers) < offers_limit:
        offers = sorted(offers, key=operator.attrgetter("id"), reverse=True)

    return offers


def get_offer_timezone(offer: models.Offer) -> str:
    offerer_address = offer.offererAddress or offer.venue.offererAddress
    address = offerer_address.address
    return address.timezone


def _get_offer_home_score(offer: models.Offer, date_limit: datetime.datetime) -> tuple[int, datetime.datetime | None]:
    # Event under review > Thing under review > Event sold out > Thing sold out > Event (by date) > Thing

    if offer.isEvent:
        if offer.validation == offer_mixin.OfferValidationStatus.PENDING:
            return (1, None)
        if offer.status == offer_mixin.OfferStatus.SOLD_OUT:
            return (3, None)

        # for a non pending, non sold out event, also sort by first event date
        active_future_stocks = (
            stock for stock in offer.activeStocks if (stock.beginningDatetime and stock.beginningDatetime > date_limit)
        )
        stocks = sorted(active_future_stocks, key=operator.attrgetter("beginningDatetime"))
        # set max datetime when no stocks to sort nulls last
        first_date = stocks[0].beginningDatetime if stocks else datetime.datetime.max
        return (5, first_date)
    else:
        if offer.validation == offer_mixin.OfferValidationStatus.PENDING:
            return (2, None)
        if offer.status == offer_mixin.OfferStatus.SOLD_OUT:
            return (4, None)
        return (6, None)


def get_offers_for_homepage(*, venue_id: int, offers_limit: int) -> list[models.Offer]:
    # filter on venueId and publicationDatetime + order by publicationDatetime
    # this is possible with the multi index ix_offer_venueId_publicationDatetime
    now = date_utils.get_naive_utc_now()
    date_filter = now - datetime.timedelta(days=90)
    status_values = (
        offer_mixin.OfferStatus.PENDING,
        offer_mixin.OfferStatus.SCHEDULED,
        offer_mixin.OfferStatus.PUBLISHED,
        offer_mixin.OfferStatus.ACTIVE,
        offer_mixin.OfferStatus.SOLD_OUT,
    )
    query = (
        db.session.query(models.Offer)
        .filter(
            models.Offer.venueId == venue_id,
            # set a publication date lower bound to limit the number of rows
            models.Offer.publicationDatetime > date_filter,
            # this status filter is applied on a limited number of rows, after the index scan on ix_offer_venueId_publicationDatetime
            # if this becomes too slow, first get the query result and then apply the filter
            models.Offer.status.in_(status_values),
        )
        .order_by(models.Offer.publicationDatetime)
        .limit(100)
    )

    # add loading options
    query = query.options(
        sa_orm.load_only(
            models.Offer.id,
            models.Offer.name,
            models.Offer.subcategoryId,
            models.Offer.validation,
            models.Offer.publicationDatetime,
            models.Offer.bookingAllowedDatetime,
        ),
        sa_orm.selectinload(models.Offer.stocks).load_only(
            models.Stock.id,
            models.Stock.beginningDatetime,
            models.Stock.bookingLimitDatetime,
            models.Stock.quantity,
            models.Stock.dnBookedQuantity,
            models.Stock.isSoftDeleted,
        ),
        sa_orm.joinedload(models.Offer.offererAddress)
        .load_only()
        .joinedload(offerers_models.OffererAddress.address)
        .load_only(geography_models.Address.departmentCode),
        # mediations and productMediations are needed for thumbUrl
        sa_orm.joinedload(models.Offer.mediations).load_only(
            models.Mediation.id,
            models.Mediation.credit,
            models.Mediation.dateCreated,
            models.Mediation.thumbCount,
            models.Mediation.isActive,
        ),
        sa_orm.joinedload(models.Offer.product)
        .load_only(models.Product.id, models.Product.thumbCount)
        .joinedload(models.Product.productMediations),
        sa_orm.joinedload(models.Offer.venue).load_only(offerers_models.Venue.state),
    )

    # sort more precisely the offers and apply the limit
    sorted_offers = sorted(query, key=lambda offer: _get_offer_home_score(offer, date_limit=now))
    offers = sorted_offers[:offers_limit]

    return offers


def get_offers_by_date_field_range(
    date_field: str, lower_bound: datetime.datetime, upper_bound: datetime.datetime
) -> sa_orm.Query:
    column = getattr(models.Offer, date_field)
    return db.session.query(models.Offer).filter(
        column.is_not(None),
        column >= lower_bound,
        column <= upper_bound,
    )


def get_offers_by_publication_datetime(start: datetime.datetime, end: datetime.datetime) -> sa_orm.Query:
    return get_offers_by_date_field_range("publicationDatetime", start, end)


def get_offers_by_booking_allowed_datetime(booking_allowed_datetime: datetime.datetime | None = None) -> sa_orm.Query:
    if booking_allowed_datetime is None:
        booking_allowed_datetime = datetime.datetime.now(datetime.UTC)

    # The lower bound is intentionally very far in the past.
    # This function should be called every quarter hour, but filtering the last days allows auto-correction
    # when the function fails (timeout, or lock denied, most of the time)
    upper_bound = booking_allowed_datetime
    lower_bound = upper_bound - datetime.timedelta(hours=24)

    return get_offers_by_date_field_range("bookingAllowedDatetime", lower_bound, upper_bound)


def get_offers_by_ids(user: users_models.User, offer_ids: list[int]) -> sa_orm.Query:
    query = db.session.query(models.Offer)
    if not user.has_admin_role:
        query = (
            query.join(offerers_models.Venue)
            .join(offerers_models.Offerer)
            .join(offerers_models.UserOfferer)
            .filter(
                offerers_models.UserOfferer.userId == user.id,
                offerers_models.UserOfferer.isValidated,
            )
        )
    query = query.filter(models.Offer.id.in_(offer_ids))
    return query


def get_offers_with_headlines_and_mediations(
    ids: typing.Iterable[int],
    venue_id: int | None,
) -> list[models.Offer]:
    query = db.session.query(models.Offer).filter(models.Offer.id.in_(ids))
    if venue_id is not None:
        query = query.filter(models.Offer.venueId == venue_id)

    return (
        query.options(
            sa_orm.selectinload(models.Offer.mediations),
            sa_orm.joinedload(models.Offer.product).selectinload(models.Product.productMediations),
            sa_orm.selectinload(models.Offer.headlineOffers),
        )
        .distinct()
        .all()
    )


def get_offers_details(offer_ids: list[int]) -> sa_orm.Query[models.Offer]:
    return (
        db.session.query(models.Offer)
        .options(
            sa_orm.load_only(
                models.Offer.id,
                models.Offer.name,
                models.Offer.bookingAllowedDatetime,
                models.Offer._description,
                models.Offer._durationMinutes,
                models.Offer.ean,
                models.Offer._extraData,
                models.Offer.lastProviderId,
                models.Offer.publicationDatetime,
                models.Offer.isDuo,
                models.Offer.subcategoryId,
                models.Offer.url,
                models.Offer.validation,
                models.Offer.venueId,
                models.Offer.withdrawalDetails,
                models.Offer.audioDisabilityCompliant,
                models.Offer.mentalDisabilityCompliant,
                models.Offer.motorDisabilityCompliant,
                models.Offer.visualDisabilityCompliant,
                models.Offer.externalTicketOfficeUrl,
                models.Offer.productId,
            )
        )
        .options(
            sa_orm.selectinload(models.Offer.stocks)
            .load_only(
                models.Stock.idAtProviders,
                models.Stock.beginningDatetime,
                models.Stock.bookingLimitDatetime,
                models.Stock.features,
                models.Stock.price,
                models.Stock.offerId,
                models.Stock.isSoftDeleted,
                models.Stock.quantity,
                models.Stock.dnBookedQuantity,
            )
            .joinedload(models.Stock.priceCategory)
        )
        .options(
            sa_orm.joinedload(models.Offer.venue)
            .load_only(
                offerers_models.Venue.id,
                offerers_models.Venue.isSoftDeleted,
                offerers_models.Venue.name,
                offerers_models.Venue.publicName,
                offerers_models.Venue.isPermanent,
                offerers_models.Venue.isOpenToPublic,
                offerers_models.Venue._bannerUrl,
                offerers_models.Venue.venueTypeCode,
                offerers_models.Venue.state,
            )
            .joinedload(offerers_models.Venue.managingOfferer)
            .load_only(
                offerers_models.Offerer.name,
                offerers_models.Offerer.validationStatus,
                offerers_models.Offerer.isActive,
            )
        )
        .options(sa_orm.joinedload(models.Offer.venue).joinedload(offerers_models.Venue.googlePlacesInfo))
        .options(
            sa_orm.joinedload(models.Offer.venue)
            .joinedload(offerers_models.Venue.offererAddress)
            .joinedload(offerers_models.OffererAddress.address)
        )
        .options(sa_orm.joinedload(models.Offer.offererAddress).joinedload(offerers_models.OffererAddress.address))
        .options(sa_orm.selectinload(models.Offer.mediations))
        .options(sa_orm.with_expression(models.Offer.chroniclesCount, get_offer_chronicles_count_subquery()))
        .options(sa_orm.with_expression(models.Offer.likesCount, get_offer_reaction_count_subquery()))
        # TODO: Will be deleted in PR #24783 after native code deletion
        .options(sa_orm.with_expression(models.Offer.hasProAdvice, get_offer_has_pro_advice_subquery()))
        .options(
            sa_orm.joinedload(models.Offer.product)
            .load_only(
                models.Product.id,
                models.Product.description,
                models.Product.extraData,
                models.Product.last_30_days_booking,
                models.Product.thumbCount,
                models.Product.durationMinutes,
                models.Product.chroniclesCount,
                models.Product.likesCount,
                models.Product.proAdvicesCount,
            )
            .joinedload(models.Product.productMediations)
        )
        .options(sa_orm.joinedload(models.Offer.metaData))
        .options(
            sa_orm.joinedload(models.Offer.product)
            .selectinload(models.Product.artistLinks)
            .joinedload(artist_models.ArtistProductLink.artist)
        )
        .options(sa_orm.joinedload(models.Offer.artistOfferLinks).joinedload(artist_models.ArtistOfferLink.artist))
        .options(sa_orm.joinedload(models.Offer.headlineOffers))
        .outerjoin(models.Offer.lastProvider)
        .options(sa_orm.contains_eager(models.Offer.lastProvider).load_only(providers_models.Provider.localClass))
        .filter(
            models.Offer.id.in_(offer_ids),
            models.Offer.isPublished,
        )
    )


def get_nearby_bookable_screenings_from_product_using_algolia(
    product: models.Product,
    latitude: float,
    longitude: float,
    around_radius: int,
    from_datetime: datetime.datetime,
    to_datetime: datetime.datetime,
) -> list[dict[str, typing.Any]]:
    from pcapi.core.search import search_offer_ids

    extra_data = product.extraData or {}
    facet_filters: list[str] = []
    if allocine_id := extra_data.get("allocineId"):
        facet_filters.append(f"offer.allocineId:{allocine_id}")
    elif visa := extra_data.get("visa"):
        facet_filters.append(f"offer.visa:{visa}")

    offer_ids = search_offer_ids(
        count=50,
        facetFilters=facet_filters,
        aroundLatLng=f"{latitude},{longitude}",
        aroundRadius=around_radius,
    )

    if not offer_ids:
        return []

    stock_ids = db.session.scalars(
        sa.select(models.Stock.id)
        .select_from(models.Stock)
        .join(models.Offer)
        .where(
            models.Offer.id.in_(offer_ids),
            models.Offer.isPublished.is_(True),
            models.Stock.beginningDatetime >= from_datetime,
            models.Stock.beginningDatetime < to_datetime,
        )
    ).all()

    return _get_screenings_from_stock_ids(
        longitude=longitude,
        latitude=latitude,
        stock_ids=stock_ids,
    )


def _get_screenings_from_stock_ids(
    longitude: float, latitude: float, stock_ids: typing.Sequence[int]
) -> list[dict[str, typing.Any]]:
    OfferOA = sa_orm.aliased(offerers_models.OffererAddress, name="stock_oa")
    OfferAddress = sa_orm.aliased(geography_models.Address, name="stock_address")
    VenueOA = sa_orm.aliased(offerers_models.OffererAddress, name="venue_oa")
    VenueAddress = sa_orm.aliased(geography_models.Address, name="venue_address")

    request_location = sa.cast(
        ST_MakePoint(longitude, latitude), Geography(None)
    )  # `None` is used not to have to specify SRID
    offer_location = sa.cast(
        ST_MakePoint(
            sa.cast(OfferAddress.longitude, sa.DOUBLE_PRECISION),
            sa.cast(OfferAddress.latitude, sa.DOUBLE_PRECISION),
        ),
        Geography(None),
    )

    result_objects_query = (
        sa.select(
            ST_Distance(offer_location, request_location).label("distance"),
            models.Offer.id.label("offer_id"),
            providers_models.Provider.localClass.label("provider_class"),
            models.Stock.id.label("stock_id"),
            models.Stock.beginningDatetime.label("beginning_datetime"),
            models.Stock.features,
            models.Stock.isSoldOut.label("is_sold_out"),
            models.Stock.price,
            sa.func.coalesce(OfferAddress.city, VenueAddress.city).label("city"),
            sa.func.coalesce(OfferAddress.postalCode, VenueAddress.postalCode).label("postal_code"),
            sa.func.coalesce(OfferAddress.street, VenueAddress.street).label("street"),
            sa.func.coalesce(OfferAddress.timezone, VenueAddress.timezone).label("timezone"),
            sa.func.coalesce(OfferOA.label, offerers_models.Venue.publicName).label("label"),
            offerers_models.Venue.id.label("venue_id"),
            offerers_models.Venue.bannerUrl.label("thumb_url"),
        )
        .select_from(models.Stock)
        .join(models.Offer, models.Stock.offerId == models.Offer.id)
        .join(OfferOA, models.Offer.offererAddressId == OfferOA.id)
        .join(OfferAddress, OfferOA.addressId == OfferAddress.id)
        .outerjoin(providers_models.Provider, models.Offer.lastProviderId == providers_models.Provider.id)
        .join(offerers_models.Venue, models.Offer.venueId == offerers_models.Venue.id)
        .outerjoin(
            VenueOA,
            sa.and_(
                offerers_models.Venue.id == VenueOA.venueId,
                VenueOA.type == offerers_models.LocationType.VENUE_LOCATION,
            ),
        )
        .outerjoin(VenueAddress, VenueOA.addressId == VenueAddress.id)
        .where(models.Stock.id.in_(stock_ids))
        .order_by("distance")
    )

    result = db.session.execute(result_objects_query).mappings()
    return [dict(**row) for row in result]


def get_nearby_bookable_screenings_from_product_using_db(
    product: models.Product,
    latitude: float,
    longitude: float,
    around_radius: int,
    from_datetime: datetime.datetime,
    to_datetime: datetime.datetime,
) -> list[dict[str, typing.Any]]:
    OfferOA = sa_orm.aliased(offerers_models.OffererAddress, name="stock_oa")
    OfferAddress = sa_orm.aliased(geography_models.Address, name="stock_address")

    request_location = sa.cast(
        ST_MakePoint(longitude, latitude), Geography(None)
    )  # `None` is used not to have to specify SRID
    offer_location = sa.cast(
        ST_MakePoint(
            sa.cast(OfferAddress.longitude, sa.DOUBLE_PRECISION),
            sa.cast(OfferAddress.latitude, sa.DOUBLE_PRECISION),
        ),
        Geography(None),
    )

    # In the _where_ clause, in `ST_DWithin` filter, `False` is the value for parameter `use_spheroid`,
    # see the doc here: https://postgis.net/docs/ST_DWithin.html.
    # It cannot be a keyword argument since kwargs, except special ones, are not taken into account by `ST_DWithin`.
    stock_ids = db.session.scalars(
        sa.select(models.Stock.id)
        .select_from(OfferAddress)
        .join(OfferOA)
        .join(models.Offer)
        .join(models.Stock)
        .where(
            ST_DWithin(offer_location, request_location, around_radius, False),
            models.Offer.productId == product.id,
            models.Offer.isPublished.is_(True),
            models.Stock.beginningDatetime >= from_datetime,
            models.Stock.beginningDatetime < to_datetime,
        )
    ).all()

    return _get_screenings_from_stock_ids(longitude=longitude, latitude=latitude, stock_ids=stock_ids)


def get_bookable_screenings_from_venue(
    venue_id: int,
    from_datetime: datetime.datetime,
    to_datetime: datetime.datetime,
) -> list[models.Offer]:
    offers = (
        db.session.scalars(
            sa.select(models.Offer)
            .join(models.Stock)
            .options(sa_orm.load_only(models.Offer.id, models.Offer.name))
            .options(
                sa_orm.contains_eager(models.Offer.stocks).load_only(
                    models.Stock.beginningDatetime,
                    models.Stock.dnBookedQuantity,
                    models.Stock.features,
                    models.Stock.isSoftDeleted,
                    models.Stock.offerId,
                    models.Stock.price,
                    models.Stock.quantity,
                )
            )
            .options(
                sa_orm.joinedload(models.Offer.mediations).load_only(
                    models.Mediation.isActive,
                    models.Mediation.dateCreated,
                    models.Mediation.thumbCount,
                )
            )
            .options(
                sa_orm.joinedload(models.Offer.product)
                .load_only(
                    models.Product.durationMinutes,
                    models.Product.extraData,
                    models.Product.last_30_days_booking,
                    models.Product.name,
                    models.Product.thumbCount,
                )
                .joinedload(models.Product.productMediations)
                .load_only(models.ProductMediation.imageType, models.ProductMediation.uuid)
            )
            .options(sa_orm.joinedload(models.Offer.lastProvider).load_only(providers_models.Provider.localClass))
            .options(
                sa_orm.joinedload(models.Offer.venue)
                .joinedload(offerers_models.Venue.offererAddress)
                .joinedload(offerers_models.OffererAddress.address)
            )
            .options(sa_orm.joinedload(models.Offer.offererAddress).joinedload(offerers_models.OffererAddress.address))
            .where(
                models.Offer.venueId == venue_id,
                models.Offer.subcategoryId == subcategories.SEANCE_CINE.id,
                models.Offer.isPublished.is_(True),
                models.Stock.beginningDatetime >= from_datetime,
                models.Stock.beginningDatetime < to_datetime,
            )
        )
        .unique()
        .all()
    )
    return list(offers)


# TODO: Will be deleted in PR #24783 after native code deletion
def get_product_pro_advices_count(product_id: int) -> int:
    query = (
        sa.select(sa.func.count())
        .select_from(models.ProAdvice)
        .join(models.ProAdvice.offer)
        .join(models.Offer.venue)
        .join(offerers_models.Venue.managingOfferer)
        .where(models.Offer.productId == product_id)
        .where(models.Offer.isPublished)
        .where(offerers_models.Offerer.isValidated)
    )
    return db.session.scalar(query) or 0


def _get_distance_column(latitude: float, longitude: float) -> sa.ColumnElement:
    request_location = sa.cast(sa.func.ST_MakePoint(longitude, latitude), Geography(None))
    address_location = sa.cast(
        sa.func.ST_MakePoint(
            sa.cast(geography_models.Address.longitude, sa.DOUBLE_PRECISION),
            sa.cast(geography_models.Address.latitude, sa.DOUBLE_PRECISION),
        ),
        Geography(None),
    )
    return sa.func.round(ST_Distance(address_location, request_location).cast(sa.Integer))


# TODO: Will be deleted in PR #24783 after native code deletion
def get_pro_advices(
    offer_id: int,
    product_id: int | None,
    latitude: float | None,
    longitude: float | None,
    offset: int,
    limit: int | None,
) -> list[tuple[models.ProAdvice, int | None]]:
    query = (
        sa.select(models.ProAdvice)
        .join(models.ProAdvice.venue)
        .join(offerers_models.Venue.managingOfferer)
        .options(
            sa_orm.contains_eager(models.ProAdvice.venue).options(
                sa_orm.load_only(
                    offerers_models.Venue.id,
                    offerers_models.Venue.isOpenToPublic,
                    offerers_models.Venue.publicName,
                    offerers_models.Venue._bannerUrl,
                    offerers_models.Venue.venueTypeCode,
                ),
                sa_orm.joinedload(offerers_models.Venue.googlePlacesInfo).load_only(
                    offerers_models.GooglePlacesInfo.bannerId,
                ),
            )
        )
        .where(offerers_models.Offerer.isActive, offerers_models.Offerer.isValidated)
    )
    if latitude is None or longitude is None:
        query = query.add_columns(sa.null().label("distance"))
    else:
        distance = _get_distance_column(latitude, longitude).label("distance")
        query = (
            query.add_columns(distance)
            .join(offerers_models.Venue.offererAddress)
            .join(offerers_models.OffererAddress.address)
        )

    if not product_id:
        query = (
            query.join(models.ProAdvice.offer)
            .where(models.ProAdvice.offerId == offer_id)
            .where(models.Offer.isPublished)
        )
    else:
        query = (
            query.join(models.ProAdvice.offer)
            .where(models.Offer.productId == product_id)
            .where(models.Offer.isPublished)
            .order_by(models.ProAdvice.updatedAt.desc())
            .offset(offset)
        )
        if limit:
            query = query.limit(limit)

    rows = db.session.execute(query).unique().all()
    return [(row[0], row[1]) for row in rows]


def get_offers_by_filters(
    *,
    user_id: int,
    status: offer_mixin.OfferStatus | None = None,
    venue_id: int | None = None,
    category_id: str | None = None,
    offerer_address_id: int | None = None,
    name_keywords_or_ean: str | None = None,
    creation_mode: str | None = None,
    period_beginning_date: datetime.date | None = None,
    period_ending_date: datetime.date | None = None,
) -> sa_orm.Query[models.Offer]:
    query = (
        db.session.query(models.Offer)
        .join(models.Offer.venue)
        .join(offerers_models.Venue.managingOfferer)
        .join(offerers_models.Offerer.UserOfferers)
        .filter(
            offerers_models.UserOfferer.userId == user_id,
            offerers_models.UserOfferer.isValidated,
        )
    )
    if venue_id is not None:
        query = query.filter(models.Offer.venueId == venue_id)

    if offerer_address_id is not None:
        query = query.filter(models.Offer.offererAddressId == offerer_address_id)

    if creation_mode is not None:
        query = _filter_by_creation_mode(query, creation_mode)

    if category_id is not None:
        requested_subcategories = [
            subcategory.id for subcategory in subcategories.ALL_SUBCATEGORIES if subcategory.category.id == category_id
        ]
        query = query.filter(models.Offer.subcategoryId.in_(requested_subcategories))

    if name_keywords_or_ean is not None:
        query = query.filter(_get_name_keywords_or_ean_filter(name_keywords_or_ean))

    if status is not None:
        status_filters = models.Offer.get_status_filters(status=status)
        query = query.filter(*status_filters)

    if period_beginning_date is not None or period_ending_date is not None:
        offer_alias = sa_orm.aliased(models.Offer)
        venue_alias = sa_orm.aliased(offerers_models.Venue)
        venue_oa_alias = sa_orm.aliased(offerers_models.OffererAddress)
        venue_address_alias = sa_orm.aliased(geography_models.Address)
        stock_query = (
            db.session.query(models.Stock)
            .join(offer_alias, offer_alias.id == models.Stock.offerId)
            .outerjoin(
                offerers_models.OffererAddress,
                offer_alias.offererAddressId == offerers_models.OffererAddress.id,
            )
            .join(
                geography_models.Address,
                offerers_models.OffererAddress.addressId == geography_models.Address.id,
            )
            .join(venue_alias, offer_alias.venueId == venue_alias.id)
            .join(venue_oa_alias, venue_alias.id == venue_oa_alias.venueId)
            .filter(venue_oa_alias.type == offerers_models.LocationType.VENUE_LOCATION)
            .join(venue_address_alias, venue_address_alias.id == venue_oa_alias.addressId)
            .filter(models.Stock.isSoftDeleted.is_(False))
            .filter(models.Stock.offerId == models.Offer.id)
        )
        target_timezone = sa.func.coalesce(geography_models.Address.timezone, venue_address_alias.timezone)

        event_date_range: (
            tuple[datetime.date, datetime.date] | tuple[datetime.date, None] | tuple[None, datetime.date]
        ) = (period_beginning_date, period_ending_date)  # type: ignore[assignment]
        datetime_period_by_timezones = offerers_repository.convert_date_period_to_datetime_period_for_timezones(
            event_date_range,
            user_id,
            offerer_address_id=offerer_address_id,
        )
        if period_beginning_date is not None:
            if len(datetime_period_by_timezones) == 1:  # ie. all bookings are on a single timezone
                [(period_start, _)] = datetime_period_by_timezones.values()
                stock_query = stock_query.filter(models.Stock.beginningDatetime >= period_start)
            elif len(datetime_period_by_timezones) > 1:  # ie. bookings are dispatched on several timezones
                stock_query = stock_query.filter(
                    sa.or_(
                        *[
                            sa.and_(
                                target_timezone == timezone,
                                models.Stock.beginningDatetime >= period_start,
                            )
                            for timezone, (period_start, _) in datetime_period_by_timezones.items()
                        ]
                    )
                )
        if period_ending_date is not None:
            if len(datetime_period_by_timezones) == 1:  # ie. all bookings are on a single timezone
                [(_, period_end)] = datetime_period_by_timezones.values()
                stock_query = stock_query.filter(models.Stock.beginningDatetime <= period_end)
            elif len(datetime_period_by_timezones) > 1:  # ie. bookings are dispatched on several timezones
                stock_query = stock_query.filter(
                    sa.or_(
                        *[
                            sa.and_(
                                target_timezone == timezone,
                                models.Stock.beginningDatetime <= period_end,
                            )
                            for timezone, (_, period_end) in datetime_period_by_timezones.items()
                        ]
                    )
                )
        query = query.filter(stock_query.exists())

    return query


def _get_name_keywords_or_ean_filter(name_keywords_or_ean: str) -> sa.ColumnElement[bool]:
    if string_utils.is_ean_valid(name_keywords_or_ean):
        return models.Offer.ean == name_keywords_or_ean

    search = name_keywords_or_ean
    if len(name_keywords_or_ean) > 3:
        search = f"%{name_keywords_or_ean}%"
    return models.Offer.name.ilike(search)


def _get_creation_mode_filters(creation_mode: str) -> list[sa.ColumnElement[bool]]:
    if creation_mode == MANUAL_CREATION_MODE:
        return [models.Offer.lastProviderId.is_(None)]
    if creation_mode == IMPORTED_CREATION_MODE:
        return [models.Offer.lastProviderId.is_not(None)]
    return []


def _filter_by_creation_mode(query: sa_orm.Query, creation_mode: str) -> sa_orm.Query:
    return query.filter(*_get_creation_mode_filters(creation_mode))


@dataclasses.dataclass(frozen=True)
class ThingOffersCursor:
    name: str
    id: int


@dataclasses.dataclass(frozen=True)
class EventOffersCursor:
    first_beginning_datetime: datetime.datetime | None
    id: int


@dataclasses.dataclass(frozen=True)
class PaginatedOfferIds[CursorT: (ThingOffersCursor, EventOffersCursor)]:
    offer_ids: list[int]
    next_cursor: CursorT | None
    total: int
    headline_offer_id: int | None = None


STOCK_BASED_STATUSES = frozenset(
    {
        offer_mixin.OfferStatus.ACTIVE,
        offer_mixin.OfferStatus.SOLD_OUT,
        offer_mixin.OfferStatus.EXPIRED,
    }
)


def get_paginated_thing_offer_ids(
    *,
    venue_id: int,
    per_page: int,
    cursor: ThingOffersCursor | None = None,
    status: offer_mixin.OfferStatus | None = None,
    name_keywords_or_ean: str | None = None,
    creation_mode: str | None = None,
    is_digital: bool | None = None,
    order_by_desc: bool = False,
) -> PaginatedOfferIds[ThingOffersCursor]:
    filters = _get_offers_filters(
        venue_id=venue_id,
        subcategory_ids=subcategories.THING_SUBCATEGORIES,
        is_digital=is_digital,
        status=status,
        name_keywords_or_ean=name_keywords_or_ean,
        creation_mode=creation_mode,
    )

    if status in STOCK_BASED_STATUSES:
        candidate_ids = _get_status_candidate_ids(venue_id, status)
        if not candidate_ids:
            return PaginatedOfferIds(offer_ids=[], next_cursor=None, total=0)
        # above the max, the status is frequent enough in the venue to fill a page quickly without candidates
        if len(candidate_ids) <= offers_constants.OFFERS_CANDIDATES_MAX:
            filters.append(models.Offer.id.in_(candidate_ids))

    total = get_capped_total(filters)

    headline_offer = get_current_headline_offer(venue_id)
    headline_offer_id = headline_offer.offerId if headline_offer else None

    headline_row: sa.Row[typing.Any] | None = None

    if headline_offer_id is not None:
        # the headline offer is at the top of the first page if it matches the filter
        if cursor is None:
            headline_row = db.session.execute(
                sa.select(models.Offer.id, models.Offer.name).where(*filters, models.Offer.id == headline_offer_id)
            ).one_or_none()

        filters.append(models.Offer.id != headline_offer_id)

    sort_name = sa.func.lower(sa.func.immutable_unaccent(models.Offer.name))

    if cursor is not None:
        cursor_sort_name = sa.func.lower(sa.func.immutable_unaccent(sa.literal(cursor.name)))
        if order_by_desc:
            filters += [
                # redundant but lets the index scan start at the cursor
                sort_name <= cursor_sort_name,
                sa.or_(sort_name < cursor_sort_name, models.Offer.id > cursor.id),
            ]
        else:
            filters += [
                # redundant but lets the index scan start at the cursor
                sort_name >= cursor_sort_name,
                sa.or_(sort_name > cursor_sort_name, models.Offer.id < cursor.id),
            ]

    if order_by_desc:
        order_by = (sort_name.desc(), models.Offer.id.asc())
    else:
        order_by = (sort_name.asc(), models.Offer.id.desc())

    page_rows = db.session.execute(
        sa.select(models.Offer.id, models.Offer.name).where(*filters).order_by(*order_by).limit(per_page + 1)
    ).all()

    next_cursor = None
    if len(page_rows) > per_page:
        page_rows = page_rows[:per_page]
        next_cursor = ThingOffersCursor(name=page_rows[-1].name, id=page_rows[-1].id)

    rows = [headline_row, *page_rows] if headline_row else page_rows

    return PaginatedOfferIds(
        offer_ids=[row.id for row in rows],
        next_cursor=next_cursor,
        total=total,
        headline_offer_id=headline_offer_id,
    )


def get_thing_offers_by_ids(offer_ids: list[int]) -> list[models.Offer]:
    offers = (
        db.session.scalars(
            sa.select(models.Offer)
            .where(models.Offer.id.in_(offer_ids))
            .options(
                sa_orm.load_only(models.Offer.id, models.Offer.name, models.Offer.productId),
                sa_orm.selectinload(models.Offer.stocks).load_only(
                    models.Stock.quantity,
                    models.Stock.dnBookedQuantity,
                    models.Stock.isSoftDeleted,
                ),
                sa_orm.selectinload(models.Offer.mediations),
                sa_orm.joinedload(models.Offer.product)
                .load_only(models.Product.thumbCount, models.Product.id)
                .selectinload(models.Product.productMediations),
            )
        )
        .unique()
        .all()
    )

    offers_by_id = {offer.id: offer for offer in offers}
    return [offers_by_id[offer_id] for offer_id in offer_ids]


def get_event_offers_by_ids(offer_ids: list[int]) -> list[models.Offer]:
    offers = (
        db.session.scalars(
            sa.select(models.Offer)
            .where(models.Offer.id.in_(offer_ids))
            .options(
                sa_orm.load_only(
                    models.Offer.id,
                    models.Offer.name,
                    models.Offer.productId,
                    models.Offer.venueId,
                    models.Offer.offererAddressId,
                ),
                sa_orm.joinedload(models.Offer.venue)
                .load_only(offerers_models.Venue.publicName)
                .joinedload(offerers_models.Venue.offererAddress)
                .load_only(offerers_models.OffererAddress.addressId)
                # the venue timezone is used when the offer has no address
                .joinedload(offerers_models.OffererAddress.address)
                .load_only(geography_models.Address.timezone),
                sa_orm.joinedload(models.Offer.offererAddress).joinedload(offerers_models.OffererAddress.address),
                sa_orm.selectinload(models.Offer.stocks).load_only(
                    models.Stock.beginningDatetime,
                    models.Stock.quantity,
                    models.Stock.dnBookedQuantity,
                    models.Stock.isSoftDeleted,
                ),
                sa_orm.selectinload(models.Offer.mediations),
                sa_orm.joinedload(models.Offer.product)
                .load_only(models.Product.thumbCount, models.Product.id)
                .selectinload(models.Product.productMediations),
            )
        )
        .unique()
        .all()
    )

    offers_by_id = {offer.id: offer for offer in offers}
    return [offers_by_id[offer_id] for offer_id in offer_ids]


def get_paginated_event_offer_ids(
    *,
    venue_id: int,
    per_page: int,
    cursor: EventOffersCursor | None = None,
    status: offer_mixin.OfferStatus | None = None,
    name_keywords_or_ean: str | None = None,
    creation_mode: str | None = None,
    is_digital: bool | None = None,
    order_by_desc: bool = True,
    period_beginning_date: datetime.date | None = None,
    period_ending_date: datetime.date | None = None,
) -> PaginatedOfferIds[EventOffersCursor]:
    filters = _get_offers_filters(
        venue_id=venue_id,
        subcategory_ids=subcategories.EVENT_SUBCATEGORIES,
        is_digital=is_digital,
        status=status,
        name_keywords_or_ean=name_keywords_or_ean,
        creation_mode=creation_mode,
    )

    if period_beginning_date is not None or period_ending_date is not None:
        filters.append(
            _get_event_offers_period_filter(
                venue_id=venue_id,
                period_beginning_date=period_beginning_date,
                period_ending_date=period_ending_date,
            )
        )

    total = get_capped_total(filters)

    first_beginning_datetime_query = (
        sa.select(sa.func.min(models.Stock.beginningDatetime).label("first_beginning_datetime"))
        .where(
            models.Stock.offerId == models.Offer.id,
            # IS NOT TRUE rather than IS FALSE
            # otherwise PostgreSQL 18 vastly overestimates the cost of ix_stock_bookability
            models.Stock.isSoftDeleted.is_not(True),
        )
        # lateral computes this date once per offer
        .lateral()
    )
    first_beginning_datetime = first_beginning_datetime_query.c.first_beginning_datetime

    headline_offer = get_current_headline_offer(venue_id)
    headline_offer_id = headline_offer.offerId if headline_offer else None

    headline_row: sa.Row[typing.Any] | None = None

    if headline_offer_id is not None:
        # the headline offer is at the top of the first page if it matches the filter
        if cursor is None:
            headline_row = db.session.execute(
                sa.select(models.Offer.id, first_beginning_datetime)
                .join(first_beginning_datetime_query, sa.true())
                .where(*filters, models.Offer.id == headline_offer_id)
            ).one_or_none()

        filters.append(models.Offer.id != headline_offer_id)

    if cursor is not None:
        if cursor.first_beginning_datetime is None:
            # offers without a dated stock come last ordered by id
            if order_by_desc:
                filters += [first_beginning_datetime.is_(None), models.Offer.id > cursor.id]
            else:
                filters += [first_beginning_datetime.is_(None), models.Offer.id < cursor.id]
        elif order_by_desc:
            filters.append(
                sa.or_(
                    first_beginning_datetime < cursor.first_beginning_datetime,
                    sa.and_(first_beginning_datetime == cursor.first_beginning_datetime, models.Offer.id > cursor.id),
                    first_beginning_datetime.is_(None),
                )
            )
        else:
            filters.append(
                sa.or_(
                    first_beginning_datetime > cursor.first_beginning_datetime,
                    sa.and_(first_beginning_datetime == cursor.first_beginning_datetime, models.Offer.id < cursor.id),
                    first_beginning_datetime.is_(None),
                )
            )

    if order_by_desc:
        order_by = (first_beginning_datetime.desc().nulls_last(), models.Offer.id.asc())
    else:
        order_by = (first_beginning_datetime.asc().nulls_last(), models.Offer.id.desc())

    page_rows = db.session.execute(
        sa.select(models.Offer.id, first_beginning_datetime)
        .join(first_beginning_datetime_query, sa.true())
        .where(*filters)
        .order_by(*order_by)
        .limit(per_page + 1)
    ).all()

    next_cursor = None
    if len(page_rows) > per_page:
        page_rows = page_rows[:per_page]
        next_cursor = EventOffersCursor(
            first_beginning_datetime=page_rows[-1].first_beginning_datetime, id=page_rows[-1].id
        )

    rows = [headline_row, *page_rows] if headline_row else page_rows

    return PaginatedOfferIds(
        offer_ids=[row.id for row in rows],
        next_cursor=next_cursor,
        total=total,
        headline_offer_id=headline_offer_id,
    )


def get_offers_selection_filters(
    *,
    venue_id: int,
    status: offer_mixin.OfferStatus,
    is_event: bool,
    offer_ids: list[int] | None,
    excluded_offer_ids: list[int] | None = None,
    name_keywords_or_ean: str | None = None,
    creation_mode: str | None = None,
    is_digital: bool | None = None,
    period_beginning_date: datetime.date | None = None,
    period_ending_date: datetime.date | None = None,
) -> list[sa.ColumnElement[bool]]:
    filters = _get_offers_filters(
        venue_id=venue_id,
        subcategory_ids=subcategories.EVENT_SUBCATEGORIES if is_event else subcategories.THING_SUBCATEGORIES,
        is_digital=is_digital,
        status=status,
        name_keywords_or_ean=name_keywords_or_ean,
        creation_mode=creation_mode,
    )

    if period_beginning_date is not None or period_ending_date is not None:
        filters.append(
            _get_event_offers_period_filter(
                venue_id=venue_id,
                period_beginning_date=period_beginning_date,
                period_ending_date=period_ending_date,
            )
        )

    # None selects every offer of the list
    if offer_ids is not None:
        filters.append(models.Offer.id.in_(offer_ids))
    if excluded_offer_ids:
        filters.append(models.Offer.id.not_in(excluded_offer_ids))

    return filters


def _get_offers_filters(
    *,
    venue_id: int,
    subcategory_ids: typing.Iterable[str],
    is_digital: bool | None,
    status: offer_mixin.OfferStatus | None,
    name_keywords_or_ean: str | None,
    creation_mode: str | None,
) -> list[sa.ColumnElement[bool]]:
    filtered_subcategory_ids = set(subcategory_ids)

    if is_digital is True:
        filtered_subcategory_ids &= set(subcategories.ONLINE_SUBCATEGORIES)
    elif is_digital is False:
        filtered_subcategory_ids -= set(subcategories.ONLINE_SUBCATEGORIES)

    filters: list[sa.ColumnElement[bool]] = [
        models.Offer.venueId == venue_id,
        models.Offer.subcategoryId.in_(filtered_subcategory_ids),
    ]
    if creation_mode is not None:
        filters += _get_creation_mode_filters(creation_mode)

    if name_keywords_or_ean is not None:
        filters.append(_get_name_keywords_or_ean_filter(name_keywords_or_ean))

    if status == offer_mixin.OfferStatus.INACTIVE:
        # Offer.get_status_filters reads Venue.state for each offer: read it once so that the index can be used
        filters.append(models.Offer.validation == models.OfferValidationStatus.APPROVED)
        venue_is_closed = db.session.scalar(
            sa.select(offerers_models.Venue.is_closed).where(offerers_models.Venue.id == venue_id)
        )
        if not venue_is_closed:
            filters.append(models.Offer.publicationDatetime.is_(None))

    elif status is not None:
        filters += [offerers_models.Venue.id == models.Offer.venueId, *models.Offer.get_status_filters(status=status)]

    return filters


def _get_status_candidate_ids(venue_id: int, status: offer_mixin.OfferStatus) -> list[int]:
    available_stock_exists = sa.exists().where(
        models.Stock.offerId == models.Offer.id,
        models.Stock.isSoftDeleted.is_not(True),
        sa.or_(models.Stock.quantity.is_(None), models.Stock.quantity > models.Stock.dnBookedQuantity),
        sa.or_(models.Stock.beginningDatetime.is_(None), models.Stock.beginningDatetime > sa.func.now()),
    )

    stock_filter: sa.ColumnElement[bool]
    match status:
        case offer_mixin.OfferStatus.ACTIVE:
            stock_filter = available_stock_exists
        case offer_mixin.OfferStatus.SOLD_OUT:
            stock_filter = ~available_stock_exists
        case offer_mixin.OfferStatus.EXPIRED:
            # an expired offer has at least one stock past its booking limit
            stock_filter = sa.exists().where(
                models.Stock.offerId == models.Offer.id,
                models.Stock.isSoftDeleted.is_not(True),
                models.Stock.bookingLimitDatetime.is_not(None),
                models.Stock.bookingLimitDatetime <= sa.func.now(),
            )
        case _:
            raise ValueError(f"{status} is not a status computed from stocks")

    candidate_ids = db.session.scalars(
        sa.select(models.Offer.id)
        .where(
            models.Offer.venueId == venue_id,
            models.Offer.validation == offer_mixin.OfferValidationStatus.APPROVED,
            models.Offer.publicationDatetime <= sa.func.now(),
            stock_filter,
        )
        .limit(offers_constants.OFFERS_CANDIDATES_MAX + 1)
    ).all()

    return list(candidate_ids)


def get_capped_total(filters: list[sa.ColumnElement[bool]]) -> int:
    offer_ids = sa.select(models.Offer.id).where(*filters).limit(offers_constants.OFFERS_LIST_TOTAL_MAX + 1).subquery()
    return db.session.execute(sa.select(sa.func.count()).select_from(offer_ids)).scalar_one()


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class OffersCount:
    # up to OFFERS_LIST_TOTAL_MAX + 1
    total: int
    count_by_status_group: dict[offer_mixin.OfferStatusGroup, int] | None


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class OffersCounts:
    things: OffersCount
    events: OffersCount


def get_offers_counts(
    *,
    venue_id: int,
    name_keywords_or_ean: str | None = None,
    creation_mode: str | None = None,
    is_digital: bool | None = None,
    period_beginning_date: datetime.date | None = None,
    period_ending_date: datetime.date | None = None,
) -> OffersCounts:
    thing_filters = _get_offers_filters(
        venue_id=venue_id,
        subcategory_ids=subcategories.THING_SUBCATEGORIES,
        is_digital=is_digital,
        status=None,
        name_keywords_or_ean=name_keywords_or_ean,
        creation_mode=creation_mode,
    )
    event_filters = _get_offers_filters(
        venue_id=venue_id,
        subcategory_ids=subcategories.EVENT_SUBCATEGORIES,
        is_digital=is_digital,
        status=None,
        name_keywords_or_ean=name_keywords_or_ean,
        creation_mode=creation_mode,
    )

    if period_beginning_date is not None or period_ending_date is not None:
        event_filters.append(
            _get_event_offers_period_filter(
                venue_id=venue_id,
                period_beginning_date=period_beginning_date,
                period_ending_date=period_ending_date,
            )
        )

    # status groups are counted when there is a search to improve user experience by providing more detailed information
    should_count_status = name_keywords_or_ean is not None

    return OffersCounts(
        things=_get_offers_count(thing_filters, should_count_status),
        events=_get_offers_count(event_filters, should_count_status),
    )


def _get_offers_count(filters: list[sa.ColumnElement[bool]], should_count_status: bool) -> OffersCount:
    offer_ids = db.session.scalars(
        sa.select(models.Offer.id).where(*filters).limit(offers_constants.OFFERS_LIST_TOTAL_MAX + 1)
    ).all()

    total = len(offer_ids)

    if not should_count_status or total > offers_constants.OFFERS_LIST_TOTAL_MAX:
        return OffersCount(total=total, count_by_status_group=None)

    count_by_status: collections.Counter[offer_mixin.OfferStatus] = collections.Counter()

    if offer_ids:
        count_by_status = collections.Counter(
            offer_mixin.OfferStatus[status]
            for status in db.session.scalars(sa.select(models.Offer.status).where(models.Offer.id.in_(offer_ids)))
        )

    return OffersCount(
        total=total,
        count_by_status_group={
            group: sum(count_by_status[status] for status in statuses)
            for group, statuses in offer_mixin.STATUSES_BY_GROUP.items()
        },
    )


def _get_venue_timezones(venue_id: int) -> set[str]:
    return set(
        db.session.scalars(
            sa.select(geography_models.Address.timezone)
            .join(
                offerers_models.OffererAddress,
                offerers_models.OffererAddress.addressId == geography_models.Address.id,
            )
            .where(offerers_models.OffererAddress.venueId == venue_id)
            .distinct()
        )
    )


def _get_beginning_datetime_range_filter(
    start: datetime.datetime | None, end: datetime.datetime | None
) -> sa.ColumnElement[bool]:
    filters = []
    if start is not None:
        filters.append(models.Stock.beginningDatetime >= start)
    if end is not None:
        filters.append(models.Stock.beginningDatetime <= end)
    return sa.and_(*filters)


def _get_event_offers_period_filter(
    *,
    venue_id: int,
    period_beginning_date: datetime.date | None,
    period_ending_date: datetime.date | None,
) -> sa.ColumnElement[bool]:
    utc_periods_by_timezone: dict[str, tuple[datetime.datetime | None, datetime.datetime | None]] = {}
    for timezone in _get_venue_timezones(venue_id):
        utc_start, utc_end = date_utils.convert_date_period_to_utc_datetime_period(
            (period_beginning_date, period_ending_date),  # type: ignore[arg-type]
            timezone,
        )
        # stock.beginningDatetime is stored as a naive UTC datetime
        utc_periods_by_timezone[timezone] = (
            utc_start.replace(tzinfo=None) if utc_start else None,
            utc_end.replace(tzinfo=None) if utc_end else None,
        )

    if not utc_periods_by_timezone:
        return sa.false()

    stock_filters: list[sa.ColumnElement[bool]] = [
        models.Stock.offerId == models.Offer.id,
        models.Stock.isSoftDeleted.is_not(True),
    ]

    if len(utc_periods_by_timezone) == 1:
        [(start, end)] = utc_periods_by_timezone.values()
        stock_filters.append(_get_beginning_datetime_range_filter(start, end))

    else:
        starts = [start for start, _ in utc_periods_by_timezone.values() if start is not None]
        ends = [end for _, end in utc_periods_by_timezone.values() if end is not None]
        # add a wide condition that lets the index skip stocks outside every timezone's period
        stock_filters.append(
            _get_beginning_datetime_range_filter(min(starts) if starts else None, max(ends) if ends else None)
        )

        offer_timezone = (
            sa.select(geography_models.Address.timezone)
            .join(
                offerers_models.OffererAddress,
                offerers_models.OffererAddress.addressId == geography_models.Address.id,
            )
            .where(offerers_models.OffererAddress.id == models.Offer.offererAddressId)
            .correlate(models.Offer)
            .scalar_subquery()
        )

        venue_timezone = (
            sa.select(geography_models.Address.timezone)
            .join(
                offerers_models.OffererAddress,
                offerers_models.OffererAddress.addressId == geography_models.Address.id,
            )
            .where(
                offerers_models.OffererAddress.venueId == venue_id,
                offerers_models.OffererAddress.type == offerers_models.LocationType.VENUE_LOCATION,
            )
            .scalar_subquery()
        )

        target_timezone = sa.func.coalesce(offer_timezone, venue_timezone)

        # each offer must match the period converted to its own timezone
        period_filter_by_timezone = [
            sa.and_(target_timezone == timezone, _get_beginning_datetime_range_filter(start, end))
            for timezone, (start, end) in utc_periods_by_timezone.items()
        ]

        stock_filters.append(sa.or_(*period_filter_by_timezone))

    return sa.select(1).select_from(models.Stock).where(*stock_filters).correlate(models.Offer).exists()


def venue_already_has_validated_offer(venue_id: int) -> bool:
    return (
        db.session.query(models.Offer.id)
        .filter(
            models.Offer.venueId == venue_id,
            models.Offer.validation == offer_mixin.OfferValidationStatus.APPROVED,
        )
        .first()
        is not None
    )


def get_offers_map_by_id_at_provider(id_at_provider_list: list[str], venue: offerers_models.Venue) -> dict[str, int]:
    offers_map = {}
    for offer_id, offer_id_at_provider in (
        db.session.query(models.Offer.id, models.Offer.idAtProvider)
        .filter(
            models.Offer.idAtProvider.in_(id_at_provider_list),
            models.Offer.venueId == venue.id,
        )
        .all()
    ):
        offers_map[offer_id_at_provider] = offer_id

    return offers_map


def get_offers_map_by_venue_reference(id_at_provider_list: list[str], venue_id: int) -> dict[str, int]:
    offers_map = {}
    offer_id: int
    for offer_id, offer_id_at_provider in (
        db.session.query(models.Offer.id, models.Offer.idAtProvider)
        .filter(
            models.Offer.venueId == venue_id,
            models.Offer.idAtProvider.in_(id_at_provider_list),
        )
        .all()
    ):
        offers_map[custom_keys.compute_venue_reference(offer_id_at_provider, venue_id)] = offer_id

    return offers_map


def get_stocks_by_id_at_providers(id_at_providers: list[str]) -> dict:
    stocks = (
        db.session.query(models.Stock)
        .filter(models.Stock.idAtProviders.in_(id_at_providers))
        .with_entities(
            models.Stock.id,
            models.Stock.idAtProviders,
            models.Stock.dnBookedQuantity,
            models.Stock.quantity,
            models.Stock.price,
        )
    )
    return {
        stock.idAtProviders: {
            "id": stock.id,
            "booking_quantity": stock.dnBookedQuantity,
            "quantity": stock.quantity,
            "price": stock.price,
        }
        for stock in stocks
    }


def is_id_at_provider_taken_by_another_venue_offer(venue_id: int, id_at_provider: str, offer_id: int | None) -> bool:
    """
    Return `True` if `id_at_provider` is already used to identify another venue offer.
    """
    base_query = db.session.query(models.Offer).filter(
        models.Offer.venueId == venue_id,
        models.Offer.idAtProvider == id_at_provider,
    )

    if offer_id:
        base_query = base_query.filter(models.Offer.id != offer_id)

    return db.session.query(base_query.exists()).scalar()


def is_id_at_provider_taken_by_another_offer_price_category(
    offer_id: int,
    id_at_provider: str,
    price_category_id: int | None,
) -> bool:
    """
    Return `True` if `id_at_provider` is already used to identify another offer price category
    """
    base_query = db.session.query(models.PriceCategory).filter(
        models.PriceCategory.offerId == offer_id,
        models.PriceCategory.idAtProvider == id_at_provider,
    )

    if price_category_id:
        base_query = base_query.filter(models.PriceCategory.id != price_category_id)

    return db.session.query(base_query.exists()).scalar()


def is_id_at_provider_taken_by_another_offer_stock(
    offer_id: int,
    id_at_provider: str,
    stock_id: int | None,
) -> bool:
    """
    Return `True` if `id_at_provider` is already used to identify another offer stock
    """
    base_query = db.session.query(models.Stock).filter(
        models.Stock.offerId == offer_id,
        models.Stock.idAtProviders == id_at_provider,
    )

    if stock_id:
        base_query = base_query.filter(models.Stock.id != stock_id)

    return db.session.query(base_query.exists()).scalar()


def lock_stocks_for_venue(venue_id: int) -> None:
    """Lock all stocks for the given venue. This is used to prevent concurrent
    modifications of stocks for the given venue.
    """
    (
        db.session.query(models.Stock)
        .join(models.Stock.offer)
        .filter(models.Offer.venueId == venue_id)
        .with_for_update()
        .options(sa_orm.load_only(models.Stock.id))
        .all()
    )


def get_and_lock_stock(stock_id: int) -> models.Stock:
    """Returns `stock_id` stock with a FOR UPDATE lock
    Raises StockDoesNotExist if no stock is found.
    WARNING: MAKE SURE YOU FREE THE LOCK (with COMMIT or ROLLBACK) and don't hold it longer than
    strictly necessary.
    """
    # Use `with_for_update()` to make sure we lock the stock while performing
    # the booking checks and update the `dnBookedQuantity`
    # This is required to prevent bugs due to concurrent access
    # Also call `populate_existing()` to make sure we don't use something
    # older from the SQLAlchemy's session.
    stock = (
        db.session.query(models.Stock)
        .filter_by(id=stock_id)
        .populate_existing()
        .with_for_update(key_share=True, of=models.Stock)
        .options(sa_orm.joinedload(models.Stock.offer, innerjoin=True))
        .one_or_none()
    )
    if not stock:
        raise exceptions.StockDoesNotExist()
    return stock


def check_stock_consistency() -> list[int]:
    return [
        item[0]
        for item in db.session.query(models.Stock.id)
        .outerjoin(models.Stock.bookings)
        .group_by(models.Stock.id)
        .having(
            models.Stock.dnBookedQuantity
            != sa.func.coalesce(
                sa.func.sum(bookings_models.Booking.quantity).filter(
                    bookings_models.Booking.status != bookings_models.BookingStatus.CANCELLED
                ),
                0,
            )
        )
        .all()
    ]


def find_event_stocks_happening_in_x_days(number_of_days: int) -> sa_orm.Query:
    target_day = date_utils.get_naive_utc_now() + datetime.timedelta(days=number_of_days)
    start = datetime.datetime.combine(target_day, datetime.time.min)
    end = datetime.datetime.combine(target_day, datetime.time.max)

    return find_event_stocks_day(start, end)


def find_event_stocks_day(start: datetime.datetime, end: datetime.datetime) -> sa_orm.Query:
    return (
        db.session.query(models.Stock)
        .filter(models.Stock.beginningDatetime.between(start, end))
        .join(bookings_models.Booking)
        .filter(bookings_models.Booking.status != bookings_models.BookingStatus.CANCELLED)
        .distinct()
    )


def get_expired_offer_ids(
    start_time: datetime.datetime, end_time: datetime.datetime, offset: int | None = None, limit: int | None = None
) -> typing.Sequence[int]:
    """Return ids of offers whose latest booking limit occurs within
    the interval [`start_time`, `end_time`].

    Inactive offers are ignored.
    """
    exists_future_stock = (
        sa.select(models.Stock.id)
        .where(
            models.Stock.offerId == models.Offer.id,
            models.Stock.bookingLimitDatetime > end_time,
            models.Stock.isSoftDeleted.is_(False),
        )
        .exists()
        .correlate(models.Offer)
    )
    query = (
        sa.select(models.Offer.id.distinct())
        .select_from(models.Offer)
        .join(models.Offer.stocks)
        .where(
            models.Offer.isActive.is_(True),
            models.Stock.isSoftDeleted.is_(False),
            models.Stock.bookingLimitDatetime.is_not(None),
            models.Stock.bookingLimitDatetime.between(start_time, end_time),
            sa.not_(exists_future_stock),
        )
        .order_by(models.Offer.id)
    )
    if offset:
        query = query.offset(offset)
    if limit:
        query = query.limit(limit)
    return db.session.execute(query).scalars().all()


def find_today_event_stock_ids_metropolitan_france(
    today_min: datetime.datetime, today_max: datetime.datetime
) -> set[int]:
    not_overseas_france = sa.and_(
        sa.not_(geography_models.Address.departmentCode.startswith("97")),
        sa.not_(geography_models.Address.departmentCode.startswith("98")),
    )

    return _find_today_event_stock_ids_filter_by_departments(today_min, today_max, not_overseas_france)


def find_today_event_stock_ids_from_departments(
    today_min: datetime.datetime,
    today_max: datetime.datetime,
    postal_codes_prefixes: typing.Any,
) -> set[int]:
    departments_query = sa.or_(
        *[geography_models.Address.departmentCode.startswith(code) for code in postal_codes_prefixes]
    )
    return _find_today_event_stock_ids_filter_by_departments(today_min, today_max, departments_query)


def _find_today_event_stock_ids_filter_by_departments(
    today_min: datetime.datetime,
    today_max: datetime.datetime,
    departments_filter: typing.Any,
) -> set[int]:
    """
    Find stocks linked to offers that:
        * happen today;
        * are not cancelled;
        * matches the `departments_filter`.
    """
    base_query = find_event_stocks_day(today_min, today_max)

    query = (
        base_query.join(models.Offer)
        .join(offerers_models.OffererAddress)
        .join(geography_models.Address)
        .filter(departments_filter)
        .with_entities(models.Stock.id)
    )
    return {stock.id for stock in query}


def get_available_activation_code(stock: models.Stock) -> models.ActivationCode | None:
    activable_code = next(
        (
            code
            for code in stock.activationCodes
            if code.bookingId is None
            and (code.expirationDate is None or code.expirationDate > date_utils.get_naive_utc_now())
        ),
        None,
    )
    return activable_code


def get_bookings_count_subquery() -> sa.sql.selectable.ScalarSelect:
    return (
        sa.select(sa.func.coalesce(sa.func.sum(models.Stock.dnBookedQuantity), 0))
        .select_from(models.Stock)
        .where(models.Stock.offerId == models.Offer.id)
        .correlate(models.Offer)
        .scalar_subquery()
    )


def is_non_free_offer_subquery() -> sa.sql.selectable.Exists:
    return (
        sa.select(1)
        .select_from(models.Stock)
        .where(sa.and_(models.Stock.offerId == models.Offer.id, models.Stock.price > 0))
        .correlate(models.Offer)
        .exists()
    )


def get_pending_bookings_subquery() -> sa.sql.selectable.Exists:
    return (
        sa.select(bookings_models.Booking.id)
        .join(models.Stock, models.Stock.id == bookings_models.Booking.stockId)
        .filter(
            models.Stock.offerId == models.Offer.id,
            bookings_models.Booking.status == bookings_models.BookingStatus.CONFIRMED,
        )
        .correlate(models.Offer)
        .exists()
    )


def get_offer_chronicles_count_subquery() -> sa.sql.elements.ColumnElement[int]:
    """Count published chronicles the same way the offer page does:
    linked to the product if the offer has one, otherwise linked to the offer.
    """
    product_chronicles_count = (
        sa.select(sa.func.count())
        .select_from(chronicles_models.ProductChronicle)
        .join(
            chronicles_models.Chronicle,
            chronicles_models.Chronicle.id == chronicles_models.ProductChronicle.chronicleId,
        )
        .where(
            chronicles_models.ProductChronicle.productId == models.Offer.productId,
            chronicles_models.Chronicle.isPublished.is_(True),
        )
        .correlate(models.Offer)
        .scalar_subquery()
    )
    offer_chronicles_count = (
        sa.select(sa.func.count())
        .select_from(chronicles_models.OfferChronicle)
        .join(
            chronicles_models.Chronicle, chronicles_models.Chronicle.id == chronicles_models.OfferChronicle.chronicleId
        )
        .where(
            chronicles_models.OfferChronicle.offerId == models.Offer.id,
            chronicles_models.Chronicle.isPublished.is_(True),
        )
        .correlate(models.Offer)
        .scalar_subquery()
    )
    return sa.case(
        (models.Offer.productId.is_not(None), product_chronicles_count),
        else_=offer_chronicles_count,
    )


def get_offer_reaction_count_subquery() -> sa.sql.selectable.ScalarSelect:
    return (
        sa.select(sa.func.count())
        .select_from(reactions_models.Reaction)
        .where(reactions_models.Reaction.offerId == models.Offer.id)
        .where(reactions_models.Reaction.reactionType == reactions_models.ReactionTypeEnum.LIKE)
        .correlate(models.Offer)
        .scalar_subquery()
    )


# TODO: Will be deleted in PR #24783 after native code deletion
def get_offer_has_pro_advice_subquery() -> sa.sql.selectable.ScalarSelect:
    return sa.select(
        sa.select(models.ProAdvice.id)
        .where(models.ProAdvice.offerId == models.Offer.id)
        .correlate(models.Offer)
        .exists()
    ).scalar_subquery()


def get_current_headline_offer(venue_id: int) -> models.HeadlineOffer | None:
    return (
        db.session.query(models.HeadlineOffer)
        .filter(
            models.HeadlineOffer.venueId == venue_id,
            models.HeadlineOffer.timespan.contains(date_utils.get_naive_utc_now()),
        )
        .one_or_none()
    )


def get_inactive_headline_offers() -> list[models.HeadlineOffer]:
    return (
        db.session.query(models.HeadlineOffer)
        .join(models.Offer, models.HeadlineOffer.offerId == models.Offer.id)
        .filter(
            sa.or_(
                models.Offer.status != offer_mixin.OfferStatus.ACTIVE.name,
                sa.not_(models.Offer.hasActiveImage),
            ),
            sa.or_(
                # We don't want to fetch HeadlineOffers that have already been marked as finished
                sa.func.upper(models.HeadlineOffer.timespan) > date_utils.get_naive_utc_now(),
                sa.func.upper(models.HeadlineOffer.timespan).is_(None),
            ),
        )
        .all()
    )


def get_product_reaction_count_subquery() -> sa.sql.selectable.ScalarSelect:
    return (
        sa.select(sa.func.count(reactions_models.Reaction.id))
        .select_from(reactions_models.Reaction)
        .where(reactions_models.Reaction.productId == models.Product.id)
        .where(reactions_models.Reaction.reactionType == reactions_models.ReactionTypeEnum.LIKE)
        .correlate(models.Product)
        .scalar_subquery()
    )


def get_active_offer_by_venue_id_and_ean(venue_id: int, ean: str) -> models.Offer:
    """Search (active) offer by venue and EAN.

    Notes:
        a venue might have more than one offer sharing the same EAN.
        It should not happen but it can. If so, the error should be
        logged and the most recent one should be returned.
    """
    offers = (
        db.session.query(models.Offer)
        .filter(
            models.Offer.venueId == venue_id,
            models.Offer.isActive,
            models.Offer.ean == ean,
        )
        .order_by(models.Offer.dateCreated.desc())
        .all()
    )

    if not offers:
        raise exceptions.OfferNotFound()

    if len(offers) > 1:
        logger.warning(
            "EAN shared by more than one offer across a venue",
            extra={
                "ean": ean,
                "venue_id": venue_id,
                "offers_ids": [offer.id for offer in offers],
            },
        )

    return offers[0]


def get_offer_by_id(offer_id: int, load_options: OFFER_LOAD_OPTIONS = ()) -> models.Offer:
    try:
        query = db.session.query(models.Offer).filter(models.Offer.id == offer_id)
        if "stock" in load_options:
            query = query.outerjoin(
                models.Stock,
                sa.and_(
                    models.Stock.offerId == offer_id,
                    sa.not_(models.Stock.isSoftDeleted),
                ),
            ).options(sa_orm.contains_eager(models.Offer.stocks))
        if "mediations" in load_options:
            query = query.options(sa_orm.selectinload(models.Offer.mediations))
        if "meta_data" in load_options:
            query = query.options(sa_orm.joinedload(models.Offer.metaData))
        if "product" in load_options:
            query = query.options(
                sa_orm.joinedload(models.Offer.product).selectinload(models.Product.productMediations)
            )
        if "headline_offer" in load_options:
            query = query.options(sa_orm.selectinload(models.Offer.headlineOffers))
        if "price_category" in load_options:
            query = query.options(sa_orm.selectinload(models.Offer.priceCategories))
        if "venue" in load_options:
            query = query.options(
                sa_orm.joinedload(models.Offer.venue, innerjoin=True).joinedload(
                    offerers_models.Venue.managingOfferer,
                    innerjoin=True,
                )
            )
        if "bookings_count" in load_options:
            query = query.options(sa_orm.with_expression(models.Offer.bookingsCount, get_bookings_count_subquery()))
        if "is_non_free_offer" in load_options:
            query = query.options(sa_orm.with_expression(models.Offer.isNonFreeOffer, is_non_free_offer_subquery()))

        if "offerer_address" in load_options:
            query = query.options(
                sa_orm.joinedload(models.Offer.offererAddress).joinedload(offerers_models.OffererAddress.address),
                sa_orm.defaultload(models.Offer.venue)
                .joinedload(offerers_models.Venue.offererAddress)
                .joinedload(offerers_models.OffererAddress.address),
            )
        if "pending_bookings" in load_options:
            query = query.options(
                sa_orm.with_expression(
                    models.Offer.hasPendingBookings,
                    get_pending_bookings_subquery(),
                )
            )
        if "highlight_requests" in load_options:
            query = query.options(
                sa_orm.selectinload(models.Offer.highlight_requests).joinedload(
                    highlights_models.HighlightRequest.highlight
                ),
            )
        if "artists" in load_options:
            query = query.options(
                sa_orm.selectinload(models.Offer.artistOfferLinks)
                .joinedload(artist_models.ArtistOfferLink.artist)
                .load_only(
                    artist_models.Artist.id,
                    artist_models.Artist.name,
                )
            )
        if "highlight_criteria" in load_options:
            query = query.options(
                sa_orm.selectinload(models.Offer.criteria).joinedload(criteria_models.Criterion.highlight)
            )
        if "cultural_outreach" in load_options:
            query = query.options(sa_orm.joinedload(models.Offer.culturalOutreach))
        return query.one()
    except sa_orm.exc.NoResultFound:
        raise exceptions.OfferNotFound(offer_id=offer_id)


def offer_has_bookable_stocks(offer_id: int) -> bool:
    return db.session.query(
        db.session.query(models.Stock).filter(models.Stock.offerId == offer_id, models.Stock._bookable).exists()
    ).scalar()


def _order_stocks_by(query: sa_orm.Query, order_by: StocksOrderedBy, order_by_desc: bool) -> sa_orm.Query:
    column: (
        sa_orm.Mapped[int | None]
        | sa.Cast[datetime.date]
        | sa.Cast[datetime.time]
        | sa_orm.Mapped[datetime.datetime | None]
    )
    match order_by:
        case StocksOrderedBy.DATE:
            column = sa.cast(models.Stock.beginningDatetime, sa.Date)
        case StocksOrderedBy.TIME:
            column = sa.cast(models.Stock.beginningDatetime, sa.Time)
        case StocksOrderedBy.BEGINNING_DATETIME:
            column = models.Stock.beginningDatetime
        case StocksOrderedBy.PRICE_CATEGORY_ID:
            column = models.Stock.priceCategoryId
        case StocksOrderedBy.BOOKING_LIMIT_DATETIME:
            column = models.Stock.bookingLimitDatetime
        case StocksOrderedBy.REMAINING_QUANTITY:
            column = models.Stock.remainingQuantity  # type: ignore[assignment]
        case StocksOrderedBy.DN_BOOKED_QUANTITY:
            column = models.Stock.dnBookedQuantity
    if order_by_desc:
        return query.order_by(column.desc(), models.Stock.id.desc())
    return query.order_by(column, models.Stock.id)


def get_filtered_stocks(
    *,
    offer: models.Offer,
    venue: offerers_models.Venue,
    date: datetime.date | None = None,
    time: datetime.time | None = None,
    price_category_id: int | None = None,
    only_future_stocks: bool = False,
    order_by: StocksOrderedBy = StocksOrderedBy.BEGINNING_DATETIME,
    order_by_desc: bool = False,
) -> sa_orm.Query:
    query = (
        db.session.query(models.Stock)
        .join(models.Offer)
        .join(offerers_models.Venue)
        .outerjoin(offerers_models.Venue.offererAddress)
        .outerjoin(offerers_models.OffererAddress.address)
        .filter(
            models.Stock.offerId == offer.id,
            models.Stock.isSoftDeleted.is_(False),
        )
        .options(sa_orm.joinedload(models.Stock.bookings))
    )
    if only_future_stocks:
        now = datetime.datetime.now(datetime.UTC)
        query = query.filter(models.Stock.bookingLimitDatetime > now)
    if price_category_id is not None:
        query = query.filter(models.Stock.priceCategoryId == price_category_id)
    if date is not None:
        query = query.filter(sa.cast(models.Stock.beginningDatetime, sa.Date) == date)
    if time is not None:
        dt = datetime.datetime.combine(datetime.datetime.today(), time)

        if offer.offererAddress:
            timezone = pytz.timezone(offer.offererAddress.address.timezone)
        else:
            timezone = pytz.timezone(venue.offererAddress.address.timezone)

        address_time = dt.replace(tzinfo=pytz.utc).astimezone(timezone).time()

        query = query.filter(
            sa.cast(
                sa.func.timezone(
                    geography_models.Address.timezone,
                    sa.func.timezone("UTC", models.Stock.beginningDatetime),
                ),
                sa.Time,
            )
            >= address_time.replace(second=0),
            sa.cast(
                sa.func.timezone(
                    geography_models.Address.timezone,
                    sa.func.timezone("UTC", models.Stock.beginningDatetime),
                ),
                sa.Time,
            )
            <= address_time.replace(second=59),
        )
    return _order_stocks_by(query, order_by, order_by_desc)


def hard_delete_filtered_stocks(
    offer: models.Offer,
    venue: offerers_models.Venue,
    date: datetime.date | None = None,
    time: datetime.time | None = None,
    price_category_id: int | None = None,
) -> None:
    subquery = get_filtered_stocks(
        offer=offer,
        venue=venue,
        date=date,
        time=time,
        price_category_id=price_category_id,
    )
    subquery = subquery.with_entities(models.Stock.id)
    db.session.query(models.Stock).filter(models.Stock.id.in_(subquery)).delete(synchronize_session=False)
    db.session.flush()


def get_paginated_stocks(
    stocks_query: sa_orm.Query,
    stocks_limit_per_page: int = LIMIT_STOCKS_PER_PAGE,
    page: int = 1,
) -> sa_orm.Query:
    return stocks_query.offset((page - 1) * stocks_limit_per_page).limit(stocks_limit_per_page)


def get_synchronized_offers_with_provider_for_venue(venue_id: int, provider_id: int) -> sa_orm.Query:
    return (
        db.session.query(models.Offer)
        .filter(models.Offer.venueId == venue_id)
        .filter(models.Offer.lastProviderId == provider_id)
    )


def update_stock_quantity_to_dn_booked_quantity(stock_id: int | None) -> None:
    if not stock_id:
        return
    db.session.query(models.Stock).filter(models.Stock.id == stock_id).update(
        {"quantity": models.Stock.dnBookedQuantity}
    )
    db.session.flush()


def get_paginated_active_offer_ids(batch_size: int, page: int = 1) -> list[int]:
    query = (
        db.session.query(models.Offer)
        .with_entities(models.Offer.id)
        .filter(models.Offer.isActive)
        .order_by(models.Offer.id)
        .offset((page - 1) * batch_size)  # first page is 1, not 0
        .limit(batch_size)
    )
    return [offer_id for (offer_id,) in query]


def get_paginated_offer_ids_by_artist_id(artist_id: str, chunk_size: int) -> typing.Iterator[list[int]]:
    query = (
        db.session.query(models.Offer.id)
        .join(artist_models.ArtistProductLink, models.Offer.productId == artist_models.ArtistProductLink.product_id)
        .filter(artist_models.ArtistProductLink.artist_id == artist_id)
    )
    yield from utils.yield_field_batch_from_query(query, chunk_size)


def get_paginated_offer_ids_by_venue_id(venue_id: int, chunk_size: int) -> typing.Iterator[list[int]]:
    query = db.session.query(models.Offer.id).filter(models.Offer.venueId == venue_id)
    yield from utils.yield_field_batch_from_query(query, chunk_size)


def get_offer_price_categories(offer_id: int, id_at_provider_list: list[str] | None = None) -> sa_orm.Query:
    """Return price categories for given offer, with the possibility to filter on `idAtProvider`"""
    query = db.session.query(models.PriceCategory).filter(
        models.PriceCategory.offerId == offer_id,
    )

    if id_at_provider_list is not None:
        query = query.filter(models.PriceCategory.idAtProvider.in_(id_at_provider_list))

    return query


def get_offer_by_venue_and_movie_uuid(venue_id: int, movie_uuid: str) -> models.Offer | None:
    return (
        db.session.query(models.Offer)
        .filter(models.Offer.idAtProvider == movie_uuid, models.Offer.venueId == venue_id)
        .one_or_none()
    )


def get_stock_by_movie_stock_uuid(stock_uuid: str) -> models.Stock | None:
    return db.session.query(models.Stock).filter(models.Stock.idAtProviders == stock_uuid).one_or_none()


def exclude_offers_from_inactive_venue_provider(query: sa_orm.Query[models.Offer]) -> sa_orm.Query[models.Offer]:
    return (
        query.outerjoin(models.Offer.lastProvider)
        .outerjoin(
            providers_models.VenueProvider,
            sa.and_(
                providers_models.Provider.id == providers_models.VenueProvider.providerId,
                providers_models.VenueProvider.venueId == models.Offer.venueId,
            ),
        )
        .filter(
            sa.or_(
                models.Offer.lastProviderId.is_(None),
                providers_models.VenueProvider.isActive.is_(True),
                providers_models.Provider.localClass == providers_constants.PASS_CULTURE_STOCKS_FAKE_CLASS_NAME,
            )
        )
    )


def exclude_offers_from_closed_venues(query: sa_orm.Query[models.Offer]) -> sa_orm.Query[models.Offer]:
    return query.filter(offerers_models.Venue.state.is_(None))  # VenueState == ACTIVE


def get_next_offer_id_from_database() -> int:
    sequence: sa.Sequence = sa.Sequence("offer_id_seq")
    return db.session.scalar(sequence)


def has_active_offer_with_ean(ean: str | None, venue: offerers_models.Venue, offer_id: int | None) -> bool:
    if not ean:
        # We should never be there (an ean or an ean must be given), in case we are alert sentry.
        logger.error("Could not search for an offer without ean")
    base_query = db.session.query(models.Offer).filter(
        models.Offer.venueId == venue.id,
        models.Offer.isActive,
        models.Offer.ean == ean,
    )

    if offer_id is not None:
        base_query = base_query.filter(models.Offer.id != offer_id)

    return db.session.query(base_query.exists()).scalar()


def get_movie_products_matching_allocine_id_or_film_visa(
    allocine_id: str | None,
    visa: str | None,
) -> list[models.Product]:
    """
    One of the two parameters must be defined.

    As there are unique indexes on `extraData["allocineId"]` and `extraData["visa"]`,
    this function can return at most 2 products.
    """
    filters = []

    if not allocine_id and not visa:
        raise ValueError("`allocine_id` or `visa` must be defined")

    if allocine_id:
        filters.append(models.Product.extraData.op("->")("allocineId") == str(allocine_id))

    if visa:
        filters.append(models.Product.extraData["visa"].astext == visa)

    return db.session.query(models.Product).filter(sa.or_(*filters)).all()


def _log_deletion_error(_to_keep: models.Product, to_delete: models.Product) -> None:
    logger.info("Failed to delete product %d", to_delete.id)


@retry(
    exception=sa_exc.IntegrityError,
    exception_handler=_log_deletion_error,
    logger=logger,
    max_attempts=3,
)
def merge_products(to_keep: models.Product, to_delete: models.Product) -> models.Product:
    # It has already happened that an offer is created by another SQL session
    # in between the transfer of the offers and the product deletion.
    # This causes the product deletion to fail with an IntegrityError
    # `update or delete on table "product" violates foreign key constraint "offer_productId_fkey" on table "offer"`
    # To fix this race condition requires to force taking an Access Exclusive lock on the product to delete.
    # Because this situation is rare, we use a `retry` instead. That should be sufficient.

    db.session.query(models.Offer).filter(models.Offer.productId == to_delete.id).update({"productId": to_keep.id})
    db.session.query(reactions_models.Reaction).filter(reactions_models.Reaction.productId == to_delete.id).update(
        {"productId": to_keep.id}
    )
    db.session.delete(to_delete)
    db.session.flush()

    return to_keep


def venues_have_individual_and_collective_offers(
    venue_ids: list[int],
) -> tuple[bool, bool]:
    return (
        db.session.query(db.session.query(models.Offer).filter(models.Offer.venueId.in_(venue_ids)).exists()).scalar(),
        db.session.query(
            db.session.query(educational_models.CollectiveOffer)
            .filter(educational_models.CollectiveOffer.venueId.in_(venue_ids))
            .exists()
        ).scalar(),
    )


def get_offer_existing_stocks_count(offer_id: int) -> int:
    return (
        db.session.query(models.Stock).filter_by(offerId=offer_id).filter(models.Stock.isSoftDeleted.is_(False)).count()
    )


def get_unbookable_unbooked_old_offer_ids(min_id: int, max_id: int, batch_size: int = 5_000) -> typing.Generator[int]:
    """Find unbookable unbooked old offer ids.

    * An unbookable offer is an offer without any stock OR with only soft
    deleted stocks OR whose stocks have all passed their booking limit date.
    * An unbooked offer is an offer without any known booking (not event
    cancelled).
    * An old offer is an offer that has been created more than a year ago.

    Notes:
        Offer ids are yielded using multiple queries over small intervals. If
        an error occurs, the query is retried a couple times at most. If this
        is not enough or a really unexpected error happens, the batch is
        ignored.
        -> This means rows might be ignored. But it is better than
        stopping everything.
    """
    query = """
        SELECT
            offer.id
        FROM
            offer
        WHERE
            offer.id >= :min_id
            AND offer.id < :max_id
            AND offer."dateUpdated" < now() - interval '1 year'
            -- offers without any bookable stock (either no stocks
            -- at all, or no one with a quantity > 0) and whose
            -- validation status is not REJECTED (rejected offers
            -- cannot be booked).
            AND offer.id NOT IN (
                SELECT
                    distinct(stock."offerId")
                FROM
                    stock
                WHERE
                    stock."offerId" >= :min_id
                    AND stock."offerId" < :max_id
                    AND stock."isSoftDeleted" IS NOT TRUE
                    AND stock.quantity > 0
                    AND (
                        stock."bookingLimitDatetime" IS NULL
                        OR stock."bookingLimitDatetime" > now()
                    ) AND offer.validation != 'REJECTED'
            )
            -- offers without any linked booking
            -- (event cancelled ones)
            AND offer.id NOT IN (
                SELECT
                    distinct(stock."offerId")
                FROM
                    stock
                LEFT JOIN
                    booking on booking."stockId" = stock.id
                WHERE
                    stock."offerId" >= :min_id
                    AND stock."offerId" < :max_id
                    AND booking.id IS NOT NULL
            )
    """

    def run_with_retry(query: str, start_id: int, batch_size: int) -> set[int]:  # type: ignore[return]
        for idx in reversed(range(5)):
            try:
                rows = db.session.execute(sa.text(query), {"min_id": start_id, "max_id": start_id + batch_size})
                return {row[0] for row in rows}
            except psycopg2.errors.OperationalError as e:
                error_msg = "Error: %s between rows %s and %s"
                logger.info(error_msg, type(e).__name__, start_id, start_id + batch_size)

                db.session.rollback()

                if idx == 0:
                    raise

    while min_id < max_id:
        try:
            yield from run_with_retry(query, min_id, batch_size)
        except psycopg2.errors.OperationalError as e:
            # duplicate information to simplify some search
            extra = {"min_id": min_id, "max_id": min_id + batch_size, "error": str(e)}
            error_msg = "Too many retries: could not fetch rows between %d and %d: %s"
            logger.error(error_msg, min_id, min_id + batch_size, str(e), extra=extra)
        except Exception as err:
            # duplicate information to simplify some search
            extra = {"min_id": min_id, "max_id": min_id + batch_size, "error": str(err)}
            error_msg = "Failed to fetch rows"
            logger.error(error_msg, min_id, min_id + batch_size, extra=extra)

        min_id += batch_size


def offers_by_venue_query(venue_id: int, with_publication_datetime: bool = False) -> sa_orm.Query[models.Offer]:
    query = db.session.query(models.Offer).filter(models.Offer.venueId == venue_id)
    if with_publication_datetime:
        query = query.filter(models.Offer.publicationDatetime.is_not(None))
    return query
