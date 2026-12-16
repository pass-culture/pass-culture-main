import typing

import pydantic

from pcapi.routes.adage.v1.serialization.collective_booking import EducationalBookingResponseModel
from pcapi.routes.adage.v1.serialization.educational_deposit import EducationalDepositPeriodResponse
from pcapi.routes.serialization import HttpBodyModel


if typing.TYPE_CHECKING:
    from pcapi.core.educational.models import CollectiveBooking
    from pcapi.core.educational.models import EducationalDeposit


class EducationalInstitutionDepositResponse(HttpBodyModel):
    credit: float = pydantic.Field(description="Total credit granted to the educational institution")
    isFinal: bool = pydantic.Field(description="Flag to know if the credit has been approved and is now final")
    period: EducationalDepositPeriodResponse = pydantic.Field(description="Period of this deposit")

    @classmethod
    def build(cls, deposit: "EducationalDeposit") -> typing.Self:
        return cls(
            credit=float(deposit.amount),
            isFinal=deposit.isFinal,
            period=EducationalDepositPeriodResponse(start=deposit.period.lower, end=deposit.period.upper),
        )


class EducationalInstitutionResponse(HttpBodyModel):
    prebookings: list[EducationalBookingResponseModel]
    deposits: list[EducationalInstitutionDepositResponse]

    model_config = pydantic.ConfigDict(title="School response model")

    @classmethod
    def build(cls, prebookings: list["CollectiveBooking"], deposits: list["EducationalDeposit"]) -> typing.Self:
        return cls(
            prebookings=[EducationalBookingResponseModel.build(booking) for booking in prebookings],
            deposits=[EducationalInstitutionDepositResponse.build(deposit) for deposit in deposits],
        )
