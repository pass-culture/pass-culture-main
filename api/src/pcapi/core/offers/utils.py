import dataclasses
import itertools
import typing
from decimal import Decimal

from sqlalchemy import orm as sa_orm

from pcapi import settings
from pcapi.core.educational.models import CollectiveOffer
from pcapi.core.offers.models import Offer
from pcapi.models.feature import FeatureToggle


def offer_app_link(offer: CollectiveOffer | Offer) -> str:
    # This link opens the mobile app if installed, the browser app otherwise
    return f"{settings.WEBAPP_V2_URL}/offre/{offer.id}"


def offer_app_redirect_link(offer: Offer) -> str:
    if FeatureToggle.ENABLE_IOS_OFFERS_LINK_WITH_REDIRECTION.is_active():
        return f"{settings.WEBAPP_V2_REDIRECT_URL}/offre/{offer.id}"
    return offer_app_link(offer)


@dataclasses.dataclass
class CalculatedOfferAddress:
    city: str
    departmentCode: str
    label: str
    latitude: Decimal
    longitude: Decimal
    postalCode: str
    street: str


def get_offer_address(offer: Offer) -> CalculatedOfferAddress:
    location = offer.location or offer.venue.location
    return CalculatedOfferAddress(
        city=location.address.city,
        departmentCode=location.address.departmentCode,
        label=location.label or offer.venue.name,
        latitude=location.address.latitude,
        longitude=location.address.longitude,
        postalCode=location.address.postalCode,
        street=location.address.street,
    )


def yield_field_batch_from_query[T](
    query: sa_orm.query.RowReturningQuery[tuple[T]], chunk_size: int
) -> typing.Iterator[list[T]]:
    """
    Emulates pagination for indexation while not using order by and reducing memory consumption
    """
    ret: list[T] = []
    for (result,), i in zip(query.yield_per(chunk_size), itertools.count(1)):
        ret.append(result)
        if i % chunk_size == 0:
            yield ret
            ret = []
    if ret:
        yield ret
