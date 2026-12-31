import typing

import pydantic.v1 as pydantic_v1
from pydantic.v1 import validator

from pcapi.core.offerers import schemas as offerers_schema
from pcapi.core.offerers.models import Location
from pcapi.routes.serialization import BaseModel
from pcapi.routes.serialization import HttpBodyModel


class LocationOnlyOnVenueBodyModelV2(HttpBodyModel, offerers_schema.CoreLocationOnlyOnVenueModelV2):
    pass


class LocationBodyModelV2(HttpBodyModel, offerers_schema.CoreLocationModelV2):
    isVenueLocation: typing.Literal[False] = False


class LocationResponseModelV2(HttpBodyModel):
    id: int
    label: str | None
    isManualEdition: bool
    isVenueLocation: bool
    banId: str | None
    inseeCode: str | None
    postalCode: str
    street: str | None
    city: str
    latitude: float
    longitude: float
    departmentCode: str | None

    @classmethod
    def build(cls, location: Location, label: str | None, is_venue_location: bool) -> typing.Self:
        return cls(
            id=location.addressId,
            label=label,
            isManualEdition=location.address.isManualEdition,
            isVenueLocation=is_venue_location,
            banId=location.address.banId,
            inseeCode=location.address.inseeCode,
            postalCode=location.address.postalCode,
            street=location.address.street,
            city=location.address.city,
            latitude=float(location.address.latitude),
            longitude=float(location.address.longitude),
            departmentCode=location.address.departmentCode,
        )


class LocationBodyModel(offerers_schema.LocationModel):
    isVenueLocation: bool = False

    @validator("isVenueLocation")
    def validate_is_venue_location(cls, is_venue_location: bool) -> bool:
        if is_venue_location is False:
            return is_venue_location
        raise ValueError("isVenueLocation must be false when providing a full address")


class LocationResponseModel(BaseModel):
    id: int
    label: str | None = None
    isManualEdition: bool
    isVenueLocation: bool
    banId: str | None
    inseeCode: str | None
    postalCode: str
    street: str | None
    city: str
    latitude: float
    longitude: float
    departmentCode: str | None

    class Config:
        orm_mode = True

    @pydantic_v1.validator("latitude", "longitude")
    def round(cls, value: float) -> float:
        """Rounding to five digits to keep consistency
        with the model definition.
        """
        return round(value, 5)


def retrieve_address_info_from_location(location: Location) -> dict:
    """Utility function that retrieves the location information from the location"""
    return {
        "id": location.addressId,
        "id_location": location.id,
        "banId": location.address.banId,
        "inseeCode": location.address.inseeCode,
        "postalCode": location.address.postalCode,
        "street": location.address.street,
        "departmentCode": location.address.departmentCode,
        "city": location.address.city,
        "longitude": location.address.longitude,
        "latitude": location.address.latitude,
        "isManualEdition": location.address.isManualEdition,
    }
