import datetime
import decimal
import typing
from typing import Annotated

import pydantic as pydantic_v2

import pcapi.serialization.utils as serialization_utils
from pcapi.core.offers import models
from pcapi.routes.serialization import HttpBodyModel


Quantity = Annotated[int, pydantic_v2.Field(ge=0, le=models.Stock.MAX_STOCK_QUANTITY)]

# convert to string before building a `decimal.Decimal` object because
# doing so with a float will lead to an unexpected value.
# eg. value = 19.95 ; Decimal(value) -> Decimal('19.9409718987...')
# Decimal(str(value)) -> Decimal('19.95')
Decimal = Annotated[decimal.Decimal, lambda value: decimal.Decimal(str(value))]

# pattern [^,;.]+ is "any number of character that is not one of ,;."
ActivationCode = Annotated[str, pydantic_v2.StringConstraints(pattern=r"^[^,;.]+$")]


def _parse_date_only_string(value: typing.Any) -> typing.Any:
    # Pydantic lax mode parses "YYYY-MM-DD" as a midnight datetime: parse it as a date beforehand
    if isinstance(value, str) and len(value) == len("YYYY-MM-DD"):
        try:
            return datetime.date.fromisoformat(value)
        except ValueError:
            return value
    return value


# A date is converted to the end of that day in the offer's timezone by the route
FutureDatetimeOrDate = Annotated[
    serialization_utils.future_tz_aware_datetime | datetime.date,
    pydantic_v2.BeforeValidator(_parse_date_only_string),
]


class ThingStockUpsertBodyModel(HttpBodyModel):
    id: int | None = None
    activation_codes: list[ActivationCode] | None = None
    activation_codes_expiration_datetime: serialization_utils.future_tz_aware_datetime | None = None
    booking_limit_datetime: FutureDatetimeOrDate | None = None
    offer_id: int
    price: Decimal
    quantity: Quantity | None = None


class ThingStocksBulkUpsertBodyModel(HttpBodyModel):
    stocks: list[ThingStockUpsertBodyModel]


class EventStockCreateBodyModel(HttpBodyModel):
    beginning_datetime: serialization_utils.future_tz_aware_datetime
    price_category_id: int
    quantity: Quantity | None = None
    booking_limit_datetime: serialization_utils.future_tz_aware_datetime | None = None


class EventStockUpdateBodyModel(EventStockCreateBodyModel):
    id: int


class EventStocksBulkCreateBodyModel(HttpBodyModel):
    offer_id: int
    stocks: list[EventStockCreateBodyModel]


class EventStocksBulkUpdateBodyModel(HttpBodyModel):
    offer_id: int
    stocks: list[EventStockUpdateBodyModel]


EventStocksList = typing.TypeVar("EventStocksList", list[EventStockCreateBodyModel], list[EventStockUpdateBodyModel])
