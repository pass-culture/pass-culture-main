from pcapi.routes.serialization import HttpBodyModel


class NationalProgramResponseModel(HttpBodyModel):
    id: int
    name: str
