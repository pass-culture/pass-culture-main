from pcapi.core.educational import repository
from pcapi.routes.provider import blueprints
from pcapi.routes.provider import spectree_schemas
from pcapi.routes.provider.collective.serialization import national_programs
from pcapi.routes.provider.documentation_constants import http_responses
from pcapi.routes.provider.documentation_constants import tags
from pcapi.routes.provider.services.authentication import api_key_required
from pcapi.serialization.decorator import spectree_serialize
from pcapi.serialization.spec_tree import ExtendResponse as SpectreeResponse
from pcapi.utils.transaction_manager import atomic


@blueprints.provider_blueprint.route("/v2/collective/national-programs/", methods=["GET"])
@atomic()
@api_key_required
@spectree_serialize(
    api=spectree_schemas.public_api_schema,
    tags=[tags.COLLECTIVE_OFFER_ATTRIBUTES],
    resp=SpectreeResponse(
        **(
            {"HTTP_200": (national_programs.ListNationalProgramsResponseModel, http_responses.HTTP_200_MESSAGE)}
            | http_responses.HTTP_40X_SHARED_BY_API_ENDPOINTS
        ),
    ),
)
def get_national_programs() -> national_programs.ListNationalProgramsResponseModel:
    """
    Get National Programs

    List national programs (for instance: `Collège au cinéma`, `Jeunes en librairie`...)
    """
    programs = repository.get_active_national_programs()

    return national_programs.ListNationalProgramsResponseModel(
        __root__=[national_programs.NationalProgramModel(id=program.id, name=program.name) for program in programs]
    )
