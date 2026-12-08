from pcapi.core.educational import models
from pcapi.routes.provider.collective.serialization.national_programs import NationalProgramModel
from pcapi.routes.provider.documentation_constants.fields import fields
from pcapi.routes.serialization import BaseModel


class CollectiveOffersDomainResponseModel(BaseModel):
    id: int = fields.EDUCATIONAL_DOMAIN_ID
    name: str = fields.EDUCATIONAL_DOMAIN_NAME
    nationalPrograms: list[NationalProgramModel]

    class Config:
        orm_mode = True

    @classmethod
    def build(cls, domain: models.EducationalDomain) -> "CollectiveOffersDomainResponseModel":
        programs = [
            NationalProgramModel(id=program.id, name=program.name)
            for program in domain.nationalPrograms
            if program.isActive
        ]
        return cls(id=domain.id, name=domain.name, nationalPrograms=programs)


class CollectiveOffersListDomainsResponseModel(BaseModel):
    __root__: list[CollectiveOffersDomainResponseModel]
