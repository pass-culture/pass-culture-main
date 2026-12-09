import base64
import copy
import dataclasses
import datetime
import json
import re
import typing
from typing import Any
from typing import Self

import pydantic as pydantic_v2
import pydantic.v1 as pydantic_v1
from pydantic.v1 import Field
from pydantic.v1 import HttpUrl
from pydantic.v1 import conlist
from pydantic.v1 import validator
from pydantic.v1.utils import GetterDict

from pcapi.core.categories.subcategories import SubcategoryIdEnum
from pcapi.core.nature_format_domain import nature_format_domain as nfd
from pcapi.core.offerers import models as offerers_models
from pcapi.core.offerers.utils import is_venue_address
from pcapi.core.offers import constants as offers_constants
from pcapi.core.offers import models as offers_models
from pcapi.core.offers import repository as offers_repository
from pcapi.core.offers import validation as offers_validation
from pcapi.core.providers import models as providers_models
from pcapi.models.offer_mixin import OfferStatus
from pcapi.models.offer_mixin import OfferStatusGroup
from pcapi.routes.serialization import BaseModel
from pcapi.routes.serialization import ConfiguredBaseModel
from pcapi.routes.serialization import HttpBodyModel
from pcapi.routes.serialization import HttpQueryParamsModel
from pcapi.routes.serialization import address_serialize
from pcapi.routes.serialization import artist_serialize
from pcapi.routes.serialization import highlight_serialize
from pcapi.routes.serialization.address_serialize import LocationResponseModel
from pcapi.routes.serialization.address_serialize import LocationResponseModelV2
from pcapi.routes.serialization.address_serialize import retrieve_address_info_from_oa
from pcapi.serialization.exceptions import PydanticError
from pcapi.serialization.utils import DecimalField
from pcapi.serialization.utils import HttpUrlStr
from pcapi.serialization.utils import ValidHttpUrlStr
from pcapi.serialization.utils import future_tz_aware_datetime_keep_tz
from pcapi.serialization.utils import future_tz_aware_datetime_or_now_keep_tz
from pcapi.serialization.utils import to_camel
from pcapi.serialization.utils import validate_timezoned_datetime
from pcapi.utils import date as date_utils
from pcapi.utils.date import format_into_utc_date


MAX_EXTRA_DATA_SIZE_BYTES = 64 * 1024

# '<[^>]*>' to match <...> , 'on\w+\s*=' to match classic JS actions (onerror=, onload=...)
HTML_INJECTION_REGEX = re.compile(r"<[^>]*>|on\w+\s*=", re.IGNORECASE)


def validate_extra_data_size(extra_data: offers_models.OfferExtraData | None) -> None:
    if len(json.dumps(extra_data).encode("utf-8")) > MAX_EXTRA_DATA_SIZE_BYTES:
        raise PydanticError("extraData field is too big (maximum 64 Ko).")


def validate_extra_data_content(extra_data: offers_models.OfferExtraData | None) -> None:
    if HTML_INJECTION_REGEX.search(json.dumps(extra_data)):
        raise PydanticError("extraData field includes forbidden caracters or scripts")


# /!\ this class should not be migrated to pydantic v2
# instead list the fields explicitely in the inheriting model
class AccessibilityComplianceMixin(pydantic_v1.BaseModel):
    audioDisabilityCompliant: bool | None
    mentalDisabilityCompliant: bool | None
    motorDisabilityCompliant: bool | None
    visualDisabilityCompliant: bool | None


class SubcategoryGetterDict(GetterDict):
    def get(self, key: str, default: Any | None = None) -> Any:
        if key == "conditional_fields":
            return list(self._obj.conditional_fields.keys())
        return super().get(key, default)


class SubcategoryResponseModel(BaseModel):
    id: str
    category_id: str
    pro_label: str
    app_label: str
    is_event: bool
    conditional_fields: list[str]
    can_expire: bool
    can_be_duo: bool
    online_offline_platform: str
    is_digital_deposit: bool
    is_physical_deposit: bool
    reimbursement_rule: str
    is_selectable: bool
    can_be_withdrawable: bool
    can_have_opening_hours: bool

    class Config:
        alias_generator = to_camel
        allow_population_by_field_name = True
        getter_dict = SubcategoryGetterDict
        orm_mode = True


class CategoryResponseModel(BaseModel):
    id: str
    pro_label: str
    is_selectable: bool

    class Config:
        alias_generator = to_camel
        allow_population_by_field_name = True
        orm_mode = True


# escape the inherited alias_generator=to_camel sets by HttpBodyModel
@pydantic_v2.with_config(pydantic_v2.ConfigDict(extra="forbid"))
class OfferExtraDataV2(offers_models.OfferExtraData):
    pass


@pydantic_v2.with_config(pydantic_v2.ConfigDict(extra="forbid"))
class OfferExtraDataInputV2(OfferExtraDataV2, total=False):
    # The offer validation checks this constraint when the offer is saved.
    ean: typing.Annotated[str, pydantic_v2.WithJsonSchema({"type": "string", "pattern": r"^(?:[0-9]{13})?$"})] | None


EXTRA_DATA_FIELDS: typing.Final = OfferExtraDataV2.__annotations__


class PatchOfferBodyModel(HttpBodyModel):
    nature: nfd.NatureEnum | None = None
    format: nfd.FormatEnum | None = None
    domain: nfd.DomainEnum | None = None
    artist_offer_links: list[artist_serialize.ArtistOfferLinkBodyModelV2] | None = None
    location: address_serialize.LocationBodyModelV2 | address_serialize.LocationOnlyOnVenueBodyModelV2 | None = (
        pydantic_v2.Field(default=None, discriminator="isVenueLocation")
    )
    bookingContact: pydantic_v2.EmailStr | None = None
    bookingEmail: pydantic_v2.EmailStr | None = None
    hasCulturalOutreachClaim: bool | None = None
    description: str | None = None
    isNational: bool | None = None
    name: str | None = pydantic_v2.Field(default=None, max_length=offers_constants.MAX_OFFER_NAME_LENGTH)
    extraData: OfferExtraDataInputV2 | None = None
    externalTicketOfficeUrl: ValidHttpUrlStr | None = None
    url: ValidHttpUrlStr | None = None
    withdrawalDetails: str | None = None
    withdrawalType: offers_models.WithdrawalTypeEnum | None = None
    withdrawalDelay: int | None = None
    isDuo: bool | None = None
    durationMinutes: int | None = None
    shouldSendMail: bool | None = None
    publicationDatetime: future_tz_aware_datetime_or_now_keep_tz | None = None
    bookingAllowedDatetime: future_tz_aware_datetime_keep_tz | None = None
    subcategory_id: str | None = None
    audio_disability_compliant: bool | None = None
    mental_disability_compliant: bool | None = None
    motor_disability_compliant: bool | None = None
    visual_disability_compliant: bool | None = None

    @pydantic_v2.field_validator("subcategory_id")
    @classmethod
    def validate_subcategory_id(cls, subcategory_id: str | None) -> str | None:
        offers_validation.check_offer_subcategory_is_valid(subcategory_id)
        return subcategory_id

    @pydantic_v2.field_validator("extraData")
    @classmethod
    def validate_extra_data(cls, extra_data: OfferExtraDataInputV2 | None) -> OfferExtraDataInputV2 | None:
        if extra_data is None:
            return None

        validate_extra_data_size(extra_data)
        validate_extra_data_content(extra_data)
        return extra_data


class UpdateOfferVideoBodyModel(HttpBodyModel):
    video_url: HttpUrlStr | None
    video_description: str | None = pydantic_v2.Field(
        default=None, max_length=offers_constants.MAX_OFFER_VIDEO_DESCRIPTION_LENGTH
    )

    @pydantic_v2.field_validator("video_url", mode="before")
    @classmethod
    def clean_video_url(cls, value: typing.Any) -> HttpUrl | None:
        if value == "":
            return None
        return value

    @pydantic_v2.field_validator("video_url")
    @classmethod
    def validate_video_url(cls, video_url: HttpUrl | None) -> HttpUrl | None:
        offers_validation.check_video_url(video_url)
        return video_url


class PatchOfferPublishBodyModel(BaseModel):
    id: int
    publicationDatetime: datetime.datetime | None
    bookingAllowedDatetime: datetime.datetime | None

    _validation_publication_datetime = validate_timezoned_datetime("publicationDatetime")
    _validation_bookings_allowed_datetime = validate_timezoned_datetime("bookingAllowedDatetime")


class PatchOfferActiveStatusBodyModel(BaseModel):
    is_active: bool
    ids: list[int]

    class Config:
        alias_generator = to_camel


class PatchAllOffersActiveStatusBodyModel(BaseModel):
    is_active: bool
    offerer_id: int | None
    venue_id: int | None
    # We should not use an alias nameOrIsbn, but ListOffersQueryModel is used
    # by the pro front for individual and collective search and most of the logic
    # is shared on the offer search page
    name_or_ean: str | None = Field(alias="nameOrIsbn")
    category_id: str | None
    creation_mode: str | None
    status: OfferStatus | None
    period_beginning_date: datetime.date | None
    period_ending_date: datetime.date | None
    offerer_address_id: int | None

    class Config:
        alias_generator = to_camel


class PatchAllOffersActiveStatusResponseModel(BaseModel):
    pass


class ListOffersStockResponseModel(BaseModel):
    id: int
    remainingQuantity: int | str
    beginningDatetime: datetime.datetime | None

    @validator("remainingQuantity", pre=True)
    def validate_remaining_quantity(cls, remainingQuantity: int | str) -> int | str:
        if remainingQuantity and remainingQuantity != "0" and not isinstance(remainingQuantity, int):
            return remainingQuantity.lstrip("0")
        return remainingQuantity


def offer_location_getter_dict_helper(offer: offers_models.Offer) -> LocationResponseModel | None:
    if not offer.offererAddress:
        return None
    label = offer.offererAddress.label
    is_venue_location = False
    if is_venue_address(offer.offererAddress, offer.venue):
        is_venue_location = True
        label = None
    return LocationResponseModel(
        **retrieve_address_info_from_oa(offer.offererAddress),
        label=label,
        isVenueLocation=is_venue_location,
    )


class ListOffersOfferResponseModelsGetterDict(GetterDict):
    def get(self, key: str, default: Any | None = None) -> Any:
        if key == "stocks":
            # TODO: front pro doesn't need the soft deleted stocks but maybe this could be handled in the request directly
            return [_serialize_stock(stock) for stock in self._obj.stocks if not stock.isSoftDeleted]
        if key == "productIsbn":
            return self._obj.ean
        if key == "location":
            return offer_location_getter_dict_helper(self._obj)
        if key == "bookingsCount":
            return sum([stock.dnBookedQuantity for stock in self._obj.stocks])
        if key == "highlightRequests":
            return [
                highlight_request.highlight
                for highlight_request in self._obj.highlight_requests
                if highlight_request.highlight.highlight_datespan.upper > date_utils.get_naive_utc_now().date()
            ]
        return super().get(key, default)


class ListOffersOfferResponseModel(BaseModel):
    id: int
    isEvent: bool
    name: str
    stocks: list[ListOffersStockResponseModel]
    thumbUrl: str | None
    productIsbn: str | None
    subcategoryId: SubcategoryIdEnum
    nature: nfd.NatureEnum | None
    format: nfd.FormatEnum | None
    status: OfferStatus
    location: LocationResponseModel | None
    publicationDatetime: datetime.datetime | None
    bookingAllowedDatetime: datetime.datetime | None
    bookingsCount: int | None
    productId: int | None
    highlightRequests: list[highlight_serialize.ShortHighlightResponseModel]

    class Config:
        json_encoders = {datetime.datetime: format_into_utc_date}
        orm_mode = True
        getter_dict = ListOffersOfferResponseModelsGetterDict


class ListOffersResponseModel(BaseModel):
    __root__: list[ListOffersOfferResponseModel]

    class Config:
        json_encoders = {datetime.datetime: format_into_utc_date}


def _serialize_offer_paginated(offer: offers_models.Offer) -> ListOffersOfferResponseModel:
    return ListOffersOfferResponseModel.from_orm(offer)


def _serialize_stock(stock: offers_models.Stock) -> ListOffersStockResponseModel:
    return ListOffersStockResponseModel(
        id=stock.id,
        remainingQuantity=stock.remainingQuantity,
        beginningDatetime=stock.beginningDatetime,
    )


def serialize_capped_offers(paginated_offers: list[offers_models.Offer]) -> list[ListOffersOfferResponseModel]:
    return [_serialize_offer_paginated(offer) for offer in paginated_offers]


class ListOffersQueryModel(BaseModel):
    # We should not use an alias nameOrIsbn, but ListOffersQueryModel is used
    # by the pro front for individual and collective search and most of the logic
    # is shared on the offer search page
    name_or_ean: str | None = Field(alias="nameOrIsbn")
    status: OfferStatus | None
    venue_id: int | None
    categoryId: str | None
    creation_mode: str | None
    period_beginning_date: datetime.date | None
    period_ending_date: datetime.date | None
    offerer_address_id: int | None

    class Config:
        alias_generator = to_camel
        extra = "forbid"
        arbitrary_types_allowed = True


_THING_OFFERS_CURSOR_ADAPTER = pydantic_v2.TypeAdapter(tuple[pydantic_v2.StrictStr, pydantic_v2.StrictInt])
_EVENT_OFFERS_CURSOR_ADAPTER = pydantic_v2.TypeAdapter(
    tuple[typing.Annotated[datetime.datetime, pydantic_v2.Strict()] | None, pydantic_v2.StrictInt]
)


def encode_offers_cursor(cursor: offers_repository.ThingOffersCursor | offers_repository.EventOffersCursor) -> str:
    values = json.dumps(dataclasses.astuple(cursor), default=datetime.datetime.isoformat)
    return base64.urlsafe_b64encode(values.encode()).decode()


def decode_thing_offers_cursor(encoded_cursor: str) -> offers_repository.ThingOffersCursor:
    try:
        name, offer_id = _THING_OFFERS_CURSOR_ADAPTER.validate_json(base64.urlsafe_b64decode(encoded_cursor))
    except ValueError:
        raise ValueError("Curseur invalide")
    return offers_repository.ThingOffersCursor(name=name, id=offer_id)


def decode_event_offers_cursor(encoded_cursor: str) -> offers_repository.EventOffersCursor:
    try:
        first_beginning_datetime, offer_id = _EVENT_OFFERS_CURSOR_ADAPTER.validate_json(
            base64.urlsafe_b64decode(encoded_cursor)
        )
    except ValueError:
        raise ValueError("Curseur invalide")
    return offers_repository.EventOffersCursor(first_beginning_datetime=first_beginning_datetime, id=offer_id)


# the cursor is decoded when the query is validated, but stays a string in the API schema
ThingOffersCursorParam = typing.Annotated[
    offers_repository.ThingOffersCursor,
    pydantic_v2.BeforeValidator(decode_thing_offers_cursor),
    pydantic_v2.WithJsonSchema({"type": "string"}),
]

EventOffersCursorParam = typing.Annotated[
    offers_repository.EventOffersCursor,
    pydantic_v2.BeforeValidator(decode_event_offers_cursor),
    pydantic_v2.WithJsonSchema({"type": "string"}),
]


class ListThingOffersQueryModel(HttpQueryParamsModel):
    venue_id: int
    status: OfferStatus
    cursor: ThingOffersCursorParam | None = None
    # a page does not read more offers than the capped total
    limit: int = pydantic_v2.Field(
        default=offers_constants.OFFERS_PER_PAGE, ge=1, le=offers_constants.OFFERS_LIST_TOTAL_MAX
    )
    name_or_ean: str | None = None
    creation_mode: offers_constants.CreationMode | None = None
    is_digital: bool | None = None
    order_by_desc: bool = False


class ListEventOffersQueryModel(HttpQueryParamsModel):
    venue_id: int
    status: OfferStatus
    cursor: EventOffersCursorParam | None = None
    # a page does not read more offers than the capped total
    limit: int = pydantic_v2.Field(
        default=offers_constants.OFFERS_PER_PAGE, ge=1, le=offers_constants.OFFERS_LIST_TOTAL_MAX
    )
    name_or_ean: str | None = None

    creation_mode: offers_constants.CreationMode | None = None
    is_digital: bool | None = None
    order_by_desc: bool = True
    period_beginning_date: datetime.date | None = None
    period_ending_date: datetime.date | None = None


class OffersBulkActionBodyModel(HttpBodyModel):
    venue_id: int
    is_event: bool
    all_offers: bool = False
    offer_ids: list[int] = []
    excluded_offer_ids: list[int] = []
    name_or_ean: str | None = None
    creation_mode: offers_constants.CreationMode | None = None
    is_digital: bool | None = None
    period_beginning_date: datetime.date | None = None
    period_ending_date: datetime.date | None = None

    @pydantic_v2.model_validator(mode="after")
    def check_selection(self) -> typing.Self:
        if self.all_offers and self.offer_ids:
            raise ValueError("offerIds ne peut pas être utilisé avec allOffers")
        if not self.all_offers and not self.offer_ids:
            raise ValueError("offerIds est obligatoire sans allOffers")
        if not self.all_offers and self.excluded_offer_ids:
            raise ValueError("excludedOfferIds ne peut être utilisé qu'avec allOffers")
        if not self.is_event and (self.period_beginning_date or self.period_ending_date):
            raise ValueError("La période ne s'applique qu'aux événements")
        return self


class DeactivateOffersBodyModel(OffersBulkActionBodyModel):
    status: typing.Literal[OfferStatus.ACTIVE, OfferStatus.SOLD_OUT, OfferStatus.SCHEDULED]


class OffersBulkActionResponseModel(HttpBodyModel):
    isAsync: bool
    # None when the action is processed asynchronously
    count: int | None


class ThingOfferResponseModel(HttpBodyModel):
    id: int
    name: str
    thumbUrl: str | None
    productId: int | None
    remainingQuantity: int | typing.Literal["unlimited"]
    bookingsCount: int
    isHeadlineOffer: bool
    nature: nfd.NatureEnum | None
    format: nfd.FormatEnum | None

    @classmethod
    def build(cls, offer: offers_models.Offer, headline_offer_id: int | None) -> typing.Self:
        return cls(
            id=offer.id,
            name=offer.name,
            thumbUrl=offer.thumbUrl,
            productId=offer.productId,
            nature=offer.nature,
            format=offer.format,
            remainingQuantity=_get_offer_remaining_quantity(offer),
            bookingsCount=sum(stock.dnBookedQuantity for stock in offer.stocks),
            isHeadlineOffer=offer.id == headline_offer_id,
        )


class EventOfferResponseModel(HttpBodyModel):
    id: int
    name: str
    thumbUrl: str | None
    productId: int | None
    location: address_serialize.LocationResponseModelV2 | None
    firstBeginningDate: datetime.date | None
    lastBeginningDate: datetime.date | None
    remainingQuantity: int | typing.Literal["unlimited"]
    bookingsCount: int
    isHeadlineOffer: bool
    nature: nfd.NatureEnum | None
    format: nfd.FormatEnum | None

    @classmethod
    def build(cls, offer: offers_models.Offer, headline_offer_id: int | None) -> typing.Self:
        location = None
        if offer.offererAddress:
            is_venue_location = is_venue_address(offer.offererAddress, offer.venue)
            location = address_serialize.LocationResponseModelV2.build(
                offerer_address=offer.offererAddress,
                label=None if is_venue_location else offer.offererAddress.label,
                is_venue_location=is_venue_location,
            )

        first_beginning_date, last_beginning_date = _get_beginning_dates(offer)

        return cls(
            id=offer.id,
            name=offer.name,
            thumbUrl=offer.thumbUrl,
            productId=offer.productId,
            nature=offer.nature,
            format=offer.format,
            location=location,
            firstBeginningDate=first_beginning_date,
            lastBeginningDate=last_beginning_date,
            remainingQuantity=_get_offer_remaining_quantity(offer),
            bookingsCount=sum(stock.dnBookedQuantity for stock in offer.stocks),
            isHeadlineOffer=offer.id == headline_offer_id,
        )


def _get_beginning_dates(offer: offers_models.Offer) -> tuple[datetime.date | None, datetime.date | None]:
    beginning_datetimes = [
        stock.beginningDatetime
        for stock in offer.stocks
        if not stock.isSoftDeleted and stock.beginningDatetime is not None
    ]
    if not beginning_datetimes:
        return None, None

    timezone = offers_repository.get_offer_timezone(offer)
    first_date = date_utils.default_timezone_to_local_datetime(min(beginning_datetimes), timezone).date()
    last_date = date_utils.default_timezone_to_local_datetime(max(beginning_datetimes), timezone).date()
    return first_date, (last_date if last_date != first_date else None)


def _get_offer_remaining_quantity(offer: offers_models.Offer) -> int | typing.Literal["unlimited"]:
    remaining_quantity = 0
    for stock in offer.stocks:
        if stock.isSoftDeleted:
            continue
        if stock.remainingQuantity == "unlimited":
            return "unlimited"
        remaining_quantity += stock.remainingQuantity
    return remaining_quantity


class ListThingOffersResponseModel(HttpBodyModel):
    offers: list[ThingOfferResponseModel]
    nextCursor: str | None
    total: int
    totalIsCapped: bool

    @classmethod
    def build(
        cls,
        offers: list[offers_models.Offer],
        paginated_offer_ids: offers_repository.PaginatedOfferIds[offers_repository.ThingOffersCursor],
    ) -> typing.Self:
        next_cursor = paginated_offer_ids.next_cursor
        headline_offer_id = paginated_offer_ids.headline_offer_id
        return cls(
            offers=[ThingOfferResponseModel.build(offer, headline_offer_id) for offer in offers],
            nextCursor=encode_offers_cursor(next_cursor) if next_cursor else None,
            total=min(paginated_offer_ids.total, offers_constants.OFFERS_LIST_TOTAL_MAX),
            totalIsCapped=paginated_offer_ids.total > offers_constants.OFFERS_LIST_TOTAL_MAX,
        )


class ListEventOffersResponseModel(HttpBodyModel):
    offers: list[EventOfferResponseModel]
    nextCursor: str | None
    total: int
    totalIsCapped: bool

    @classmethod
    def build(
        cls,
        offers: list[offers_models.Offer],
        paginated_offer_ids: offers_repository.PaginatedOfferIds[offers_repository.EventOffersCursor],
    ) -> typing.Self:
        next_cursor = paginated_offer_ids.next_cursor
        headline_offer_id = paginated_offer_ids.headline_offer_id
        return cls(
            offers=[EventOfferResponseModel.build(offer, headline_offer_id) for offer in offers],
            nextCursor=encode_offers_cursor(next_cursor) if next_cursor else None,
            total=min(paginated_offer_ids.total, offers_constants.OFFERS_LIST_TOTAL_MAX),
            totalIsCapped=paginated_offer_ids.total > offers_constants.OFFERS_LIST_TOTAL_MAX,
        )


class OffersCountsQueryModel(HttpQueryParamsModel):
    venue_id: int
    name_or_ean: str | None = None
    creation_mode: offers_constants.CreationMode | None = None
    is_digital: bool | None = None
    period_beginning_date: datetime.date | None = None
    period_ending_date: datetime.date | None = None


class OffersCountResponseModel(HttpBodyModel):
    total: int
    totalIsCapped: bool
    countByStatusGroup: dict[OfferStatusGroup, int] | None

    @classmethod
    def build(cls, count: offers_repository.OffersCount) -> typing.Self:
        return cls(
            total=min(count.total, offers_constants.OFFERS_LIST_TOTAL_MAX),
            totalIsCapped=count.total > offers_constants.OFFERS_LIST_TOTAL_MAX,
            countByStatusGroup=count.count_by_status_group,
        )


class OffersCountsResponseModel(HttpBodyModel):
    things: OffersCountResponseModel
    events: OffersCountResponseModel

    @classmethod
    def build(cls, counts: offers_repository.OffersCounts) -> typing.Self:
        return cls(
            things=OffersCountResponseModel.build(counts.things),
            events=OffersCountResponseModel.build(counts.events),
        )


class ListOffersHomeQueryModel(HttpQueryParamsModel):
    venue_id: int


class StockHomeResponseModel(HttpBodyModel):
    beginningDatetime: datetime.datetime | None


class OfferHomeResponseModel(HttpBodyModel):
    id: int
    name: str
    status: OfferStatus
    isEvent: bool
    thumbUrl: str | None
    bookingsCount: int
    publicationDatetime: datetime.datetime | None
    departmentCode: str | None
    stocks: list[StockHomeResponseModel]

    @classmethod
    def build(cls, offer: offers_models.Offer) -> typing.Self:
        bookings_count = sum(stock.dnBookedQuantity for stock in offer.stocks)

        if offer.offererAddress:
            department_code = offer.offererAddress.address.departmentCode
        else:
            department_code = None

        return cls(
            id=offer.id,
            name=offer.name,
            status=offer.status,
            isEvent=offer.isEvent,
            thumbUrl=offer.thumbUrl,
            bookingsCount=bookings_count,
            publicationDatetime=offer.publicationDatetime,
            departmentCode=department_code,
            stocks=[StockHomeResponseModel.model_validate(stock) for stock in offer.activeStocks],
        )


class ListOffersHomeResponseModel(pydantic_v2.RootModel):
    root: list[OfferHomeResponseModel]


class GetOfferStockResponseModel(BaseModel):
    activationCodesExpirationDatetime: datetime.datetime | None
    beginningDatetime: datetime.datetime | None
    bookingLimitDatetime: datetime.datetime | None
    dnBookedQuantity: int = Field(alias="bookingsQuantity")
    hasActivationCode: bool
    isEventDeletable: bool
    id: int
    price: float
    priceCategoryId: int | None
    quantity: int | None
    remainingQuantity: int | str | None

    @classmethod
    def from_orm(cls, stock: offers_models.Stock) -> "GetOfferStockResponseModel":
        # here we have N+1 requests (for each stock we query an activation code)
        # but it should be more efficient than loading all activationCodes of all stocks
        if stock.canHaveActivationCodes:
            available_activation_code = offers_repository.get_available_activation_code(stock)
            stock.hasActivationCode = available_activation_code is not None  # type: ignore [attr-defined]
            stock.activationCodesExpirationDatetime = (  # type: ignore [attr-defined]
                available_activation_code.expirationDate if available_activation_code else None
            )
        else:
            stock.hasActivationCode = False  # type: ignore [attr-defined]
            stock.activationCodesExpirationDatetime = None  # type: ignore [attr-defined]
        return super().from_orm(stock)

    class Config:
        allow_population_by_field_name = True
        orm_mode = True
        json_encoders = {datetime.datetime: format_into_utc_date}


class GetOfferManagingOffererResponseModelV2(HttpBodyModel):
    id: int
    name: str


class GetOfferVenueResponseModelV2(HttpBodyModel):
    street: str | None
    bookingEmail: str | None
    city: str | None
    departementCode: str | None
    id: int
    managingOfferer: GetOfferManagingOffererResponseModelV2
    name: str
    postalCode: str | None
    publicName: str
    audioDisabilityCompliant: bool | None
    mentalDisabilityCompliant: bool | None
    motorDisabilityCompliant: bool | None
    visualDisabilityCompliant: bool | None

    @classmethod
    def build(cls, venue: offerers_models.Venue) -> Self:
        return cls(
            bookingEmail=venue.bookingEmail,
            city=venue.offererAddress.address.city,
            departementCode=venue.offererAddress.address.departmentCode,
            id=venue.id,
            managingOfferer=GetOfferManagingOffererResponseModelV2.model_validate(venue.managingOfferer),
            name=venue.name,
            postalCode=venue.offererAddress.address.postalCode,
            publicName=venue.publicName,
            street=venue.offererAddress.address.street,
            audioDisabilityCompliant=venue.audioDisabilityCompliant,
            mentalDisabilityCompliant=venue.mentalDisabilityCompliant,
            motorDisabilityCompliant=venue.motorDisabilityCompliant,
            visualDisabilityCompliant=venue.visualDisabilityCompliant,
        )


class GetOfferLastProviderResponseModelV2(HttpBodyModel):
    name: str

    @classmethod
    def build(cls, provider: providers_models.Provider | None) -> Self | None:
        if not provider:
            return None
        return cls.model_validate(provider)


class GetOfferMediationResponseModelV2(HttpBodyModel):
    authorId: str | None
    credit: str | None
    thumbUrl: str | None
    alternativeText: str | None

    @classmethod
    def build(cls, mediation: offers_models.Mediation | None) -> Self | None:
        if not mediation:
            return None
        return cls(
            authorId=str(mediation.authorId) if mediation.authorId else None,
            credit=mediation.credit,
            thumbUrl=mediation.thumbUrl,
            alternativeText=mediation.alternativeText,
        )


class PriceCategoryResponseModelV2(HttpBodyModel):
    id: int
    hasStocks: bool
    label: str
    price: float

    @classmethod
    def build(cls, price_category: offers_models.PriceCategory, has_stocks: bool) -> typing.Self:
        return cls(
            id=price_category.id,
            hasStocks=has_stocks,
            label=price_category.label,
            price=float(price_category.price),
        )


class VideoData(ConfiguredBaseModel):
    videoDuration: int | None
    videoExternalId: str | None
    videoTitle: str | None
    videoThumbnailUrl: str | None
    videoUrl: str | None
    videoDescription: str | None


class VideoDataV2(HttpBodyModel):
    videoDuration: int | None = None
    videoExternalId: str | None = None
    videoTitle: str | None = None
    videoThumbnailUrl: str | None = None
    videoUrl: HttpUrlStr | None = None
    videoDescription: str | None = None


class GetIndividualOfferResponseModelV2(HttpBodyModel):
    activeMediation: GetOfferMediationResponseModelV2 | None
    artistOfferLinks: list[artist_serialize.ArtistOfferLinkResponseModelV2]
    bookingContact: str | None
    bookingsCount: int | None
    bookingEmail: str | None
    dateCreated: datetime.datetime
    publicationDate: datetime.datetime | None  # TODO: (tcoudray-pass, 16/06/25) Remove in favor of publicationDatetime
    publicationDatetime: datetime.datetime | None
    bookingAllowedDatetime: datetime.datetime | None
    description: str | None
    durationMinutes: int | None
    extraData: OfferExtraDataV2 | None
    hasBookingLimitDatetimesPassed: bool
    hasStocks: bool
    isActive: bool
    isDigital: bool
    isDuo: bool
    isEditable: bool
    isEvent: bool
    canBeEvent: bool
    isNational: bool
    isThing: bool
    id: int
    lastProvider: GetOfferLastProviderResponseModelV2 | None
    name: str
    priceCategories: list[PriceCategoryResponseModelV2] | None
    subcategoryId: SubcategoryIdEnum
    nature: nfd.NatureEnum | None
    format: nfd.FormatEnum | None
    domain: nfd.DomainEnum | None
    productId: int | None
    thumbUrl: str | None
    externalTicketOfficeUrl: str | None
    url: str | None
    venue: GetOfferVenueResponseModelV2
    withdrawalDelay: int | None
    withdrawalDetails: str | None
    withdrawalType: offers_models.WithdrawalTypeEnum | None
    status: OfferStatus
    isNonFreeOffer: bool | None
    videoData: VideoDataV2
    highlightRequests: list[highlight_serialize.ShortHighlightResponseModelV2]
    hasCulturalOutreachClaim: bool
    location: LocationResponseModelV2 | None
    hasPendingBookings: bool
    isHeadlineOffer: bool
    audioDisabilityCompliant: bool | None
    mentalDisabilityCompliant: bool | None
    motorDisabilityCompliant: bool | None
    visualDisabilityCompliant: bool | None
    capabilities: list[nfd.FieldEnum]
    mandatoryFields: list[nfd.FieldEnum]

    @classmethod
    def build(cls, offer: offers_models.Offer) -> Self:
        extra_data: OfferExtraDataV2 = {}
        if offer.extraData:
            extra_data = OfferExtraDataV2(  # type: ignore[misc]
                {k: copy.deepcopy(v) for k, v in offer.extraData.items() if k in EXTRA_DATA_FIELDS}
            )
        ean = offer.product.ean if offer.product else offer.ean
        if ean:
            extra_data["ean"] = ean

        highlight_requests = [
            highlight_request.highlight
            for highlight_request in offer.highlight_requests
            if highlight_request.highlight.highlight_datespan.upper > datetime.date.today()
        ]

        # TODO(xordoquy): remove the stock loop in favor of another DB query
        price_category_ids_with_stocks = {stock.priceCategoryId for stock in offer.stocks if stock.priceCategoryId}
        price_categories = [
            PriceCategoryResponseModelV2.build(
                price_category=price_category,
                has_stocks=price_category.id in price_category_ids_with_stocks,
            )
            for price_category in offer.priceCategories
        ]

        serialized_location = None
        if offer.offererAddress:
            is_venue_location = is_venue_address(offer.offererAddress, offer.venue)
            location_label = None if is_venue_location else offer.offererAddress.label
            serialized_location = LocationResponseModelV2.build(
                offer.offererAddress, label=location_label, is_venue_location=is_venue_location
            )

        capabilities: list[nfd.FieldEnum] = []
        mandatory_fields: list[nfd.FieldEnum] = []
        if offer.nature and offer.format:
            domain = offer.domain.value if offer.domain else None
            capabilities = nfd.get_capabilities(offer.nature, offer.format, domain)
            mandatory_fields = nfd.get_mandatory_fields(offer.nature, offer.format, domain)

        return cls(
            activeMediation=GetOfferMediationResponseModelV2.build(offer.activeMediation),
            artistOfferLinks=[
                artist_serialize.ArtistOfferLinkResponseModelV2.model_validate(link) for link in offer.artistOfferLinks
            ],
            audioDisabilityCompliant=offer.audioDisabilityCompliant,
            bookingAllowedDatetime=offer.bookingAllowedDatetime,
            bookingContact=offer.bookingContact,
            bookingsCount=offer.bookingsCount,
            bookingEmail=offer.bookingEmail,
            canBeEvent=offer.canBeEvent,
            capabilities=capabilities,
            dateCreated=offer.dateCreated,
            description=offer.description,
            durationMinutes=offer.durationMinutes,
            externalTicketOfficeUrl=offer.externalTicketOfficeUrl,
            extraData=extra_data,
            hasBookingLimitDatetimesPassed=offer.hasBookingLimitDatetimesPassed,
            hasCulturalOutreachClaim=offer.hasCulturalOutreachClaim,
            hasPendingBookings=offer.hasPendingBookings or False,
            hasStocks=offer.hasStocks,
            highlightRequests=[
                highlight_serialize.ShortHighlightResponseModelV2.model_validate(hl) for hl in highlight_requests
            ],
            id=offer.id,
            isActive=offer.isActive,
            isDigital=offer.isDigital,
            isDuo=offer.isDuo,
            isEditable=offer.isEditable,
            isEvent=offer.isEvent,
            isHeadlineOffer=offer.is_headline_offer,
            isNational=offer.isNational,
            isNonFreeOffer=offer.isNonFreeOffer,
            isThing=offer.isThing,
            lastProvider=GetOfferLastProviderResponseModelV2.build(offer.lastProvider),
            location=serialized_location,
            mandatoryFields=mandatory_fields,
            mentalDisabilityCompliant=offer.mentalDisabilityCompliant,
            motorDisabilityCompliant=offer.motorDisabilityCompliant,
            name=offer.name,
            priceCategories=price_categories,
            productId=offer.productId,
            publicationDate=offer.publicationDate,
            publicationDatetime=offer.publicationDatetime,
            subcategoryId=SubcategoryIdEnum[offer.subcategoryId],
            nature=offer.nature,
            format=offer.format,
            domain=offer.domain,
            status=offer.status,
            thumbUrl=offer.thumbUrl,
            url=offer.url,
            venue=GetOfferVenueResponseModelV2.build(offer.venue),
            videoData=VideoDataV2.model_validate(offer.metaData or {}),
            visualDisabilityCompliant=offer.visualDisabilityCompliant,
            withdrawalDelay=offer.withdrawalDelay,
            withdrawalDetails=offer.withdrawalDetails,
            withdrawalType=offer.withdrawalType,
        )


class GetActiveEANOfferResponseModel(BaseModel, AccessibilityComplianceMixin):
    dateCreated: datetime.datetime
    isActive: bool
    id: int
    name: str
    subcategoryId: SubcategoryIdEnum
    productId: int | None
    status: OfferStatus

    class Config:
        orm_mode = True
        json_encoders = {datetime.datetime: format_into_utc_date}
        use_enum_values = True


class GetStocksResponseModel(ConfiguredBaseModel):
    stocks: list[GetOfferStockResponseModel]
    total_stock_count: int
    edited_stock_count: int

    class Config:
        json_encoders = {datetime.datetime: format_into_utc_date}


class StockStatsResponseModel(ConfiguredBaseModel):
    oldest_stock: datetime.datetime | None
    newest_stock: datetime.datetime | None
    stock_count: int | None
    remaining_quantity: int | None

    class Config:
        json_encoders = {datetime.datetime: format_into_utc_date}


class StocksQueryModel(BaseModel):
    date: datetime.date | None
    time: datetime.time | None
    price_category_id: int | None
    order_by: offers_repository.StocksOrderedBy = offers_repository.StocksOrderedBy.BEGINNING_DATETIME
    order_by_desc: bool = False
    page: int = Field(1, ge=1)
    stocks_limit_per_page: int = offers_repository.LIMIT_STOCKS_PER_PAGE
    # based on booking_limit_datetime, if True, will only return stocks whose booking limit datetime are after today
    only_future_stocks: bool = False


class DeleteStockListBody(BaseModel):
    if typing.TYPE_CHECKING:
        ids_to_delete: list[int]
    else:
        ids_to_delete: conlist(int, max_items=offers_repository.STOCK_LIMIT_TO_DELETE)


class CategoriesResponseModel(BaseModel):
    categories: list[CategoryResponseModel]
    subcategories: list[SubcategoryResponseModel]


class DeleteOfferRequestBody(BaseModel):
    ids: list[int | None]


class UpsertPriceCategoryModel(HttpBodyModel):
    # None -> creation of price category, not None -> updating price category
    id: int | None
    label: str = pydantic_v2.Field(min_length=1, max_length=50)
    price: DecimalField = pydantic_v2.Field(
        max_digits=12,
        decimal_places=2,
        ge=0.00,
    )


class PriceCategoryBody(HttpBodyModel):
    price_categories: list[UpsertPriceCategoryModel] = pydantic_v2.Field(
        max_length=offers_models.Offer.MAX_PRICE_CATEGORIES_PER_OFFER
    )

    @pydantic_v2.field_validator("price_categories")
    def get_unique_price_categories(
        cls,
        price_categories: list[UpsertPriceCategoryModel],
    ) -> list[UpsertPriceCategoryModel]:
        unique_price_categories = set()
        for price_category in price_categories:
            if (price_category.label, price_category.price) in unique_price_categories:
                raise PydanticError("Les tarifs doivent être uniques")
            unique_price_categories.add((price_category.label, price_category.price))
        return price_categories


class MusicTypeResponse(BaseModel):
    gtl_id: str
    label: str
    canBeEvent: bool


class GetMusicTypesResponse(BaseModel):
    __root__: list[MusicTypeResponse]


class GetProductInformations(HttpBodyModel):
    id: int
    name: str
    description: str | None = None
    subcategoryId: str
    gtl_id: str
    author: str
    performer: str
    images: dict
    ean: str | None = None

    @classmethod
    def build(cls, product: offers_models.Product) -> typing.Self:
        extra_data = product.extraData or {}

        return cls(
            id=product.id,
            name=product.name,
            description=product.description,
            subcategoryId=product.subcategoryId,
            gtl_id=extra_data.get("gtl_id") or "",
            author=extra_data.get("author") or "",
            performer=extra_data.get("performer") or "",
            images=product.images,
            ean=product.ean,
        )


class VideoMetatdataQueryModel(HttpQueryParamsModel):
    video_url: HttpUrlStr


class PostBaseOfferBodyModel(HttpBodyModel):
    name: str = pydantic_v2.Field(max_length=offers_constants.MAX_OFFER_NAME_LENGTH)
    venue_id: int
    has_cultural_outreach_claim: bool | None
    description: str | None
    duration_minutes: int | None
    extra_data: OfferExtraDataInputV2 | None
    artist_offer_links: list[artist_serialize.ArtistOfferLinkBodyModelV2] | None
    audio_disability_compliant: bool
    mental_disability_compliant: bool
    motor_disability_compliant: bool
    visual_disability_compliant: bool
    product_id: int | None

    @pydantic_v2.field_validator("extra_data")
    @classmethod
    def validate_extra_data(cls, extra_data: OfferExtraDataInputV2 | None) -> OfferExtraDataInputV2 | None:
        if extra_data is None:
            return None

        validate_extra_data_size(extra_data)
        validate_extra_data_content(extra_data)
        return extra_data


class PostOfferBodyModel(PostBaseOfferBodyModel):
    subcategory_id: str


class PostNFDOfferBodyModel(PostBaseOfferBodyModel):
    nature: nfd.NatureEnum
    format: nfd.FormatEnum
    domain: nfd.DomainEnum | None = None


def nfd_subcategory_discriminator(
    v: typing.Any,
) -> typing.Literal["PostOfferBodyModel", "PostNFDOfferBodyModel"]:
    if {"nature", "format", "domain"} & v.keys():
        return "PostNFDOfferBodyModel"
    return "PostOfferBodyModel"


class PostCombinedOfferBodyModel(pydantic_v2.RootModel):
    root: typing.Annotated[
        typing.Annotated[PostOfferBodyModel, pydantic_v2.Tag("PostOfferBodyModel")]
        | typing.Annotated[PostNFDOfferBodyModel, pydantic_v2.Tag("PostNFDOfferBodyModel")],
        pydantic_v2.Discriminator(nfd_subcategory_discriminator),
    ]
