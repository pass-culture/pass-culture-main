import sqlalchemy as sa
from flask import render_template
from werkzeug.exceptions import NotFound

from pcapi.connectors.entreprise import api as entreprise_api
from pcapi.connectors.entreprise import exceptions as entreprise_exceptions
from pcapi.core.offerers import models as offerers_models
from pcapi.core.permissions import models as perm_models
from pcapi.models import db
from pcapi.routes.backoffice import blueprint as backoffice_blueprint
from pcapi.routes.backoffice.utils import response as response_utils
from pcapi.utils import siren as siren_utils


MAIN_DOCUMENT_TYPES = [
    offerers_models.EligibilityDocument.CRIMINAL_RECORDS,
    offerers_models.EligibilityDocument.RESUME_OR_PORTFOLIO,
    offerers_models.EligibilityDocument.DIPLOMAS,
    offerers_models.EligibilityDocument.SOUND_DESIGN_DIPLOMAS,
    offerers_models.EligibilityDocument.PRICES,
    offerers_models.EligibilityDocument.SHOP_PICTURES,
    offerers_models.EligibilityDocument.SOUND_STUDIO_PICTURES,
]


venues_validation_blueprint = backoffice_blueprint.child_backoffice_blueprint(
    "venues_validation",
    __name__,
    url_prefix="/pro/venues/validation",
    permission=perm_models.Permissions.READ_PRO_ENTITY,
)


@venues_validation_blueprint.route("/<int:venue_id>")
def get_venue_validation(venue_id: int) -> response_utils.BackofficeResponse:
    venue = db.session.query(offerers_models.Venue).filter(offerers_models.Venue.id == venue_id).one_or_none()
    if not venue:
        raise NotFound()

    is_invalid_siret = False
    siret_info = None
    siret_error = None
    # if venue.siret:
    #     if not siren_utils.is_valid_siret(venue.siret):
    #         is_invalid_siret = True
    #     else:
    #         try:
    #             siret_info = entreprise_api.get_siret(venue.siret, raise_if_non_public=False)
    #         except entreprise_exceptions.UnknownEntityException:
    #             is_invalid_siret = True
    #         except entreprise_exceptions.EntrepriseException:
    #             siret_error = "Une erreur s'est produite lors de l'appel à API Entreprise"
    point_of_contact = next(iter(venue.managingOfferer.UserOfferers)).user
    main_documents = {
        t.value: next((d for d in venue.eligibilityDocuments if d.type == t), None) for t in MAIN_DOCUMENT_TYPES
    }

    return render_template(
        "venue/validation_get.html",
        venue=venue,
        siret_info=siret_info,
        is_invalid_siret=is_invalid_siret,
        siret_error=siret_error,
        point_of_contact=point_of_contact,
        main_documents=main_documents,
    )
