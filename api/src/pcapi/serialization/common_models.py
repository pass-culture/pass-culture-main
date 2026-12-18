from decimal import Decimal
from decimal import InvalidOperation
from typing import Annotated
from typing import Any

from pydantic import AfterValidator
from pydantic import BeforeValidator
from pydantic import Field
from pydantic import StringConstraints

from pcapi.core.subscription import utils as subscription_utils
from pcapi.serialization.exceptions import PydanticError


MAX_LONGITUDE = 180
MAX_LATITUDE = 90


def format_coordinate(value: Any) -> Decimal:
    if not isinstance(value, (int, str, float, Decimal)):
        raise PydanticError("Format incorrect")

    try:
        decimal_value = Decimal(value).quantize(Decimal("1.00000"))
    except InvalidOperation:
        raise PydanticError("Format incorrect")

    return decimal_value


LatitudeDecimal = Annotated[Decimal, BeforeValidator(format_coordinate), Field(gt=-MAX_LATITUDE, lt=MAX_LATITUDE)]
LongitudeDecimal = Annotated[Decimal, BeforeValidator(format_coordinate), Field(gt=-MAX_LONGITUDE, lt=MAX_LONGITUDE)]

# prefer Decimal when possible
LatitudeFloat = Annotated[
    float, AfterValidator(format_coordinate), AfterValidator(float), Field(gt=-MAX_LATITUDE, lt=MAX_LATITUDE)
]
LongitudeFloat = Annotated[
    float, AfterValidator(format_coordinate), AfterValidator(float), Field(gt=-MAX_LONGITUDE, lt=MAX_LONGITUDE)
]


def _validate_city(city: str) -> str:
    if not subscription_utils.is_latin(city, accepted_chars=subscription_utils.ACCEPTED_CHARS_FOR_CITY):
        raise ValueError("Le champ city doit contenir des caractères latins")
    return city


City = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1), AfterValidator(_validate_city)]
PostalCode = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\d{5}$")]
