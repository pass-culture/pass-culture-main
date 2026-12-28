import datetime
import logging
from dataclasses import dataclass

from pcapi.core.factories import BaseFactory
from pcapi.core.history import constants as history_constants
from pcapi.core.history import factories as history_factories
from pcapi.core.offerers import factories as offerers_factories
from pcapi.core.offerers.models import Activity
from pcapi.core.offerers.models import EligibilityDocument
from pcapi.core.offerers.models import EligibilityDocumentRefusalReason
from pcapi.core.offerers.models import EligibilityDocumentStatus
from pcapi.core.offerers.models import Offerer
from pcapi.core.offerers.models import OffererRejectionReason
from pcapi.core.offerers.models import UserOfferer
from pcapi.core.offerers.models import Venue
from pcapi.core.offerers.models import VenueEligibilityDocument
from pcapi.core.offerers.models import VenueEligibilityDocumentFileMetadata
from pcapi.core.offerers.models import VenueTypeCode
from pcapi.core.offerers.models import VenueValidationStatus
from pcapi.core.users.models import GenderEnum
from pcapi.core.users.models import User
from pcapi.models import db
from pcapi.models.validation_status_mixin import ValidationStatus
from pcapi.sandboxes.scripts.utils.helpers import log_func_duration
from pcapi.utils import date as date_utils
from pcapi.utils import siren as siren_utils


logger = logging.getLogger(__name__)

REVIEWED_STATUSES = {
    EligibilityDocumentStatus.ACCEPTED,
    EligibilityDocumentStatus.REFUSED,
    EligibilityDocumentStatus.IGNORED,
}
REVIEW_DELAY = datetime.timedelta(days=2, hours=3, minutes=25)
REQUEST_DELAY = datetime.timedelta(days=2, hours=4, minutes=18)

SINGLE_MEMBER = "1"
SARL = "5"
SAS = "6"

INSTRUCTOR_EMAIL = "pctest.admin93.0@example.com"
FILE_SIZE_IN_BYTES = 1_000_000

ACTION_TYPE_BY_DECIDED_STATUS: dict[VenueValidationStatus, history_constants.ActionType] = {
    VenueValidationStatus.APPROVED: history_constants.ActionType.VENUE_APPROVED,
    VenueValidationStatus.REJECTED: history_constants.ActionType.VENUE_REJECTED,
}

OFFERER_FACTORY_BY_VALIDATION_STATUS: dict[ValidationStatus, type[offerers_factories.OffererFactory]] = {
    ValidationStatus.PENDING: offerers_factories.PendingOffererFactory,
    ValidationStatus.VALIDATED: offerers_factories.OffererFactory,
    ValidationStatus.REJECTED: offerers_factories.RejectedOffererFactory,
}

USER_OFFERER_FACTORY_BY_OFFERER_VALIDATION_STATUS: dict[ValidationStatus, type[BaseFactory[UserOfferer]]] = {
    ValidationStatus.PENDING: offerers_factories.UserNotValidatedOffererFactory,
    ValidationStatus.VALIDATED: offerers_factories.UserOffererFactory,
    ValidationStatus.REJECTED: offerers_factories.RejectedUserOffererFactory,
}

FILES_METADATA_BY_DOCUMENT_TYPE: dict[EligibilityDocument, list[VenueEligibilityDocumentFileMetadata]] = {
    EligibilityDocument.WEBSITE: [],
    EligibilityDocument.DESCRIPTION: [
        VenueEligibilityDocumentFileMetadata(
            name="description_des_offres.pdf", mimetype="application/pdf", size=FILE_SIZE_IN_BYTES
        ),
    ],
    EligibilityDocument.RESUME_OR_PORTFOLIO: [
        VenueEligibilityDocumentFileMetadata(
            name="cv_et_portfolio.pdf", mimetype="application/pdf", size=FILE_SIZE_IN_BYTES
        ),
    ],
    EligibilityDocument.DIPLOMAS: [
        VenueEligibilityDocumentFileMetadata(name="diplome.pdf", mimetype="application/pdf", size=FILE_SIZE_IN_BYTES),
    ],
    EligibilityDocument.SOUND_DESIGN_DIPLOMAS: [
        VenueEligibilityDocumentFileMetadata(
            name="attestation_formation_metiers_du_son.pdf", mimetype="application/pdf", size=FILE_SIZE_IN_BYTES
        ),
    ],
    EligibilityDocument.PRICES: [
        VenueEligibilityDocumentFileMetadata(
            name="grille_tarifaire.pdf", mimetype="application/pdf", size=FILE_SIZE_IN_BYTES
        ),
    ],
    EligibilityDocument.SHOP_PICTURES: [
        VenueEligibilityDocumentFileMetadata(name="devanture.jpg", mimetype="image/jpeg", size=FILE_SIZE_IN_BYTES),
        VenueEligibilityDocumentFileMetadata(name="rayon_jeunesse.jpg", mimetype="image/jpeg", size=FILE_SIZE_IN_BYTES),
        VenueEligibilityDocumentFileMetadata(
            name="rayon_bandes_dessinees.png", mimetype="image/png", size=FILE_SIZE_IN_BYTES
        ),
        VenueEligibilityDocumentFileMetadata(
            name="plan_du_magasin.pdf", mimetype="application/pdf", size=FILE_SIZE_IN_BYTES
        ),
    ],
    EligibilityDocument.SOUND_STUDIO_PICTURES: [
        VenueEligibilityDocumentFileMetadata(
            name="cabine_enregistrement.jpg", mimetype="image/jpeg", size=FILE_SIZE_IN_BYTES
        ),
        VenueEligibilityDocumentFileMetadata(name="regie_console.jpg", mimetype="image/jpeg", size=FILE_SIZE_IN_BYTES),
        VenueEligibilityDocumentFileMetadata(name="facade_enseigne.png", mimetype="image/png", size=FILE_SIZE_IN_BYTES),
        VenueEligibilityDocumentFileMetadata(
            name="liste_du_materiel.pdf", mimetype="application/pdf", size=FILE_SIZE_IN_BYTES
        ),
    ],
    EligibilityDocument.CRIMINAL_RECORDS: [
        VenueEligibilityDocumentFileMetadata(
            name="extrait_casier_judiciaire_b3.pdf", mimetype="application/pdf", size=FILE_SIZE_IN_BYTES
        ),
    ],
    EligibilityDocument.OTHER: [
        VenueEligibilityDocumentFileMetadata(
            name="document_complementaire.pdf", mimetype="application/pdf", size=FILE_SIZE_IN_BYTES
        ),
    ],
}


@dataclass
class EligibilityDocumentData:
    type: EligibilityDocument
    status: EligibilityDocumentStatus
    delay_after_signup: datetime.timedelta
    refusal_reason: EligibilityDocumentRefusalReason | None = None
    name: str | None = None
    comment: str | None = None
    upload_delay_after_request: datetime.timedelta | None = None


@dataclass
class VenueToValidateData:
    name: str
    slug: str
    description: str
    legal_category_digit: str
    activity: Activity
    is_open_to_public: bool
    venue_type_code: VenueTypeCode
    validation_status: VenueValidationStatus
    offerer_validation_status: ValidationStatus
    first_name: str
    last_name: str
    civility: GenderEnum | None
    signup_age: datetime.timedelta
    documents: list[EligibilityDocumentData]
    decision_delay: datetime.timedelta | None = None
    decision_comment: str | None = None
    rejection_reason: OffererRejectionReason | None = None


def _minutes(minutes: int) -> datetime.timedelta:
    return datetime.timedelta(minutes=minutes)


VENUES_TO_VALIDATE = [
    VenueToValidateData(
        name="HOMOLOGATION STUDIO LA CAVE A SONS",
        slug="studio-la-cave-a-sons",
        description=(
            "Studio d'enregistrement unipersonnel (APE 5920Z non simulable en sandbox) : attestation de "
            "formation refusée puis redemandée."
        ),
        legal_category_digit=SINGLE_MEMBER,
        activity=Activity.PRODUCTION_OR_PROMOTION_COMPANY,
        is_open_to_public=False,
        venue_type_code=VenueTypeCode.OTHER,
        validation_status=VenueValidationStatus.PENDING,
        offerer_validation_status=ValidationStatus.PENDING,
        first_name="Nadia",
        last_name="Benali",
        civility=None,
        signup_age=datetime.timedelta(days=9, hours=10, minutes=5),
        documents=[
            EligibilityDocumentData(EligibilityDocument.WEBSITE, EligibilityDocumentStatus.PROVIDED, _minutes(4)),
            EligibilityDocumentData(EligibilityDocument.DESCRIPTION, EligibilityDocumentStatus.PROVIDED, _minutes(5)),
            EligibilityDocumentData(
                EligibilityDocument.RESUME_OR_PORTFOLIO, EligibilityDocumentStatus.PROVIDED, _minutes(7)
            ),
            EligibilityDocumentData(EligibilityDocument.PRICES, EligibilityDocumentStatus.PROVIDED, _minutes(9)),
            EligibilityDocumentData(
                EligibilityDocument.SOUND_DESIGN_DIPLOMAS,
                EligibilityDocumentStatus.REFUSED,
                _minutes(12),
                refusal_reason=EligibilityDocumentRefusalReason.NON_COMPLIANT,
            ),
            EligibilityDocumentData(
                EligibilityDocument.SOUND_STUDIO_PICTURES, EligibilityDocumentStatus.PROVIDED, _minutes(14)
            ),
            EligibilityDocumentData(
                EligibilityDocument.CRIMINAL_RECORDS, EligibilityDocumentStatus.PROVIDED, _minutes(16)
            ),
            EligibilityDocumentData(
                EligibilityDocument.SOUND_DESIGN_DIPLOMAS, EligibilityDocumentStatus.REQUESTED, REQUEST_DELAY
            ),
        ],
    ),
    VenueToValidateData(
        name="HOMOLOGATION LIBRAIRIE LES MOTS PASSANTS",
        slug="librairie-les-mots-passants",
        description="Librairie ouverte au public : photos refusées puis déposées à nouveau.",
        legal_category_digit=SARL,
        activity=Activity.BOOKSTORE,
        is_open_to_public=True,
        venue_type_code=VenueTypeCode.BOOKSTORE,
        validation_status=VenueValidationStatus.PENDING,
        offerer_validation_status=ValidationStatus.PENDING,
        first_name="Sophie",
        last_name="Marchand",
        civility=GenderEnum.F,
        signup_age=datetime.timedelta(days=8, hours=13, minutes=26),
        documents=[
            EligibilityDocumentData(EligibilityDocument.WEBSITE, EligibilityDocumentStatus.PROVIDED, _minutes(3)),
            EligibilityDocumentData(EligibilityDocument.DESCRIPTION, EligibilityDocumentStatus.PROVIDED, _minutes(5)),
            EligibilityDocumentData(
                EligibilityDocument.SHOP_PICTURES,
                EligibilityDocumentStatus.REFUSED,
                _minutes(8),
                refusal_reason=EligibilityDocumentRefusalReason.POOR_QUALITY,
            ),
            EligibilityDocumentData(
                EligibilityDocument.SHOP_PICTURES,
                EligibilityDocumentStatus.PROVIDED,
                REQUEST_DELAY,
                upload_delay_after_request=datetime.timedelta(days=1, hours=1, minutes=23),
            ),
        ],
    ),
    VenueToValidateData(
        name="HOMOLOGATION COMPAGNIE LES FUNAMBULES",
        slug="compagnie-les-funambules",
        description="Société sans document spécifique : document « Autre » demandé par l'homologation.",
        legal_category_digit=SARL,
        activity=Activity.ARTISTIC_COMPANY,
        is_open_to_public=False,
        venue_type_code=VenueTypeCode.PERFORMING_ARTS,
        validation_status=VenueValidationStatus.PENDING,
        offerer_validation_status=ValidationStatus.PENDING,
        first_name="Julien",
        last_name="Morel",
        civility=None,
        signup_age=datetime.timedelta(days=13, hours=11, minutes=58),
        documents=[
            EligibilityDocumentData(EligibilityDocument.WEBSITE, EligibilityDocumentStatus.PROVIDED, _minutes(4)),
            EligibilityDocumentData(EligibilityDocument.DESCRIPTION, EligibilityDocumentStatus.PROVIDED, _minutes(7)),
            EligibilityDocumentData(
                EligibilityDocument.OTHER,
                EligibilityDocumentStatus.REQUESTED,
                datetime.timedelta(days=4, hours=2, minutes=9),
                name="Licence d'entrepreneur de spectacles vivants",
                comment="Merci de nous transmettre votre licence d'entrepreneur de spectacles vivants en cours de validité.",
            ),
        ],
    ),
    VenueToValidateData(
        name="HOMOLOGATION ECOLE DE THEATRE LES TRETEAUX",
        slug="ecole-de-theatre-les-treteaux",
        description=(
            "Revue en cours : documents acceptés, refusés, demandés à nouveau, puis déposés ou toujours en attente."
        ),
        legal_category_digit=SINGLE_MEMBER,
        activity=Activity.ARTISTIC_PRACTICE,
        is_open_to_public=True,
        venue_type_code=VenueTypeCode.ARTISTIC_COURSE,
        validation_status=VenueValidationStatus.PENDING,
        offerer_validation_status=ValidationStatus.PENDING,
        first_name="Élodie",
        last_name="Vasseur",
        civility=GenderEnum.F,
        signup_age=datetime.timedelta(days=19, hours=8, minutes=6),
        documents=[
            EligibilityDocumentData(EligibilityDocument.WEBSITE, EligibilityDocumentStatus.ACCEPTED, _minutes(2)),
            EligibilityDocumentData(EligibilityDocument.DESCRIPTION, EligibilityDocumentStatus.PROVIDED, _minutes(4)),
            EligibilityDocumentData(
                EligibilityDocument.RESUME_OR_PORTFOLIO, EligibilityDocumentStatus.ACCEPTED, _minutes(6)
            ),
            EligibilityDocumentData(
                EligibilityDocument.DIPLOMAS,
                EligibilityDocumentStatus.REFUSED,
                _minutes(8),
                refusal_reason=EligibilityDocumentRefusalReason.NON_COMPLIANT,
                comment="Le diplôme fourni ne concerne pas l'enseignement du théâtre.",
            ),
            EligibilityDocumentData(
                EligibilityDocument.DIPLOMAS,
                EligibilityDocumentStatus.PROVIDED,
                REQUEST_DELAY,
                upload_delay_after_request=datetime.timedelta(days=4, hours=7, minutes=52),
            ),
            EligibilityDocumentData(
                EligibilityDocument.CRIMINAL_RECORDS,
                EligibilityDocumentStatus.REFUSED,
                _minutes(10),
                refusal_reason=EligibilityDocumentRefusalReason.OUTDATED,
            ),
            EligibilityDocumentData(
                EligibilityDocument.CRIMINAL_RECORDS,
                EligibilityDocumentStatus.REQUESTED,
                REQUEST_DELAY,
            ),
        ],
    ),
    VenueToValidateData(
        name="HOMOLOGATION LUCAS BERNARD GUIDE CONFERENCIER",
        slug="lucas-bernard-guide-conferencier",
        description="Validé : documents acceptés ou ignorés, casier judiciaire supprimé à la validation.",
        legal_category_digit=SINGLE_MEMBER,
        activity=Activity.HERITAGE_SITE,
        is_open_to_public=False,
        venue_type_code=VenueTypeCode.PATRIMONY_TOURISM,
        validation_status=VenueValidationStatus.APPROVED,
        offerer_validation_status=ValidationStatus.VALIDATED,
        first_name="Lucas",
        last_name="Bernard",
        civility=GenderEnum.M,
        signup_age=datetime.timedelta(days=62, hours=11, minutes=3),
        decision_delay=datetime.timedelta(days=8, hours=2, minutes=40),
        decision_comment="Carte professionnelle vérifiée, dossier complet",
        documents=[
            EligibilityDocumentData(EligibilityDocument.WEBSITE, EligibilityDocumentStatus.ACCEPTED, _minutes(2)),
            EligibilityDocumentData(EligibilityDocument.DESCRIPTION, EligibilityDocumentStatus.ACCEPTED, _minutes(4)),
            EligibilityDocumentData(
                EligibilityDocument.RESUME_OR_PORTFOLIO, EligibilityDocumentStatus.ACCEPTED, _minutes(5)
            ),
            EligibilityDocumentData(
                EligibilityDocument.DIPLOMAS,
                EligibilityDocumentStatus.IGNORED,
                _minutes(7),
            ),
            EligibilityDocumentData(
                EligibilityDocument.CRIMINAL_RECORDS, EligibilityDocumentStatus.ACCEPTED, _minutes(9)
            ),
            EligibilityDocumentData(
                EligibilityDocument.OTHER,
                EligibilityDocumentStatus.ACCEPTED,
                REQUEST_DELAY,
                name="Carte professionnelle de guide-conférencier",
                comment="Merci de nous transmettre votre carte professionnelle de guide-conférencier.",
                upload_delay_after_request=datetime.timedelta(days=1, hours=5, minutes=12),
            ),
        ],
    ),
    VenueToValidateData(
        name="HOMOLOGATION LIBRAIRIE LE GRIMOIRE",
        slug="librairie-le-grimoire",
        description="Rejeté : offre hors du périmètre du pass Culture, documents refusés.",
        legal_category_digit=SARL,
        activity=Activity.BOOKSTORE,
        is_open_to_public=True,
        venue_type_code=VenueTypeCode.BOOKSTORE,
        validation_status=VenueValidationStatus.REJECTED,
        offerer_validation_status=ValidationStatus.REJECTED,
        first_name="Bruno",
        last_name="Delmas",
        civility=GenderEnum.M,
        signup_age=datetime.timedelta(days=33, hours=15, minutes=21),
        decision_delay=datetime.timedelta(days=4, hours=1, minutes=17),
        decision_comment="Ouvrages hors du périmètre du pass Culture",
        rejection_reason=OffererRejectionReason.ELIGIBILITY,
        documents=[
            EligibilityDocumentData(EligibilityDocument.WEBSITE, EligibilityDocumentStatus.ACCEPTED, _minutes(3)),
            EligibilityDocumentData(
                EligibilityDocument.DESCRIPTION,
                EligibilityDocumentStatus.REFUSED,
                _minutes(5),
                refusal_reason=EligibilityDocumentRefusalReason.NON_COMPLIANT,
            ),
            EligibilityDocumentData(
                EligibilityDocument.SHOP_PICTURES,
                EligibilityDocumentStatus.REFUSED,
                _minutes(8),
                refusal_reason=EligibilityDocumentRefusalReason.INVALID_HOLDER,
            ),
        ],
    ),
    VenueToValidateData(
        name="HOMOLOGATION THEATRE DU VIEUX MOULIN",
        slug="theatre-du-vieux-moulin",
        description="Inscription antérieure au dépôt de documents en ligne : aucun document.",
        legal_category_digit=SAS,
        activity=Activity.PERFORMANCE_HALL,
        is_open_to_public=True,
        venue_type_code=VenueTypeCode.PERFORMING_ARTS,
        validation_status=VenueValidationStatus.PENDING,
        offerer_validation_status=ValidationStatus.PENDING,
        first_name="Gérard",
        last_name="Masson",
        civility=GenderEnum.M,
        signup_age=datetime.timedelta(days=143, hours=9, minutes=48),
        documents=[],
    ),
    VenueToValidateData(
        name="HOMOLOGATION ECOLE DE CIRQUE LES PETITS ACROBATES",
        slug="ecole-de-cirque-les-petits-acrobates",
        description="Casier judiciaire déposé il y a plus de 30 jours et jamais traité (ADR-GLOBAL-0009).",
        legal_category_digit=SINGLE_MEMBER,
        activity=Activity.ARTISTIC_PRACTICE,
        is_open_to_public=True,
        venue_type_code=VenueTypeCode.ARTISTIC_COURSE,
        validation_status=VenueValidationStatus.PENDING,
        offerer_validation_status=ValidationStatus.PENDING,
        first_name="Mathis",
        last_name="Lefebvre",
        civility=GenderEnum.M,
        signup_age=datetime.timedelta(days=47, hours=13, minutes=9),
        documents=[
            EligibilityDocumentData(EligibilityDocument.WEBSITE, EligibilityDocumentStatus.PROVIDED, _minutes(2)),
            EligibilityDocumentData(EligibilityDocument.DESCRIPTION, EligibilityDocumentStatus.PROVIDED, _minutes(5)),
            EligibilityDocumentData(
                EligibilityDocument.RESUME_OR_PORTFOLIO, EligibilityDocumentStatus.PROVIDED, _minutes(7)
            ),
            EligibilityDocumentData(EligibilityDocument.DIPLOMAS, EligibilityDocumentStatus.PROVIDED, _minutes(9)),
            EligibilityDocumentData(
                EligibilityDocument.CRIMINAL_RECORDS, EligibilityDocumentStatus.PROVIDED, _minutes(12)
            ),
        ],
    ),
]


def _get_request_and_upload_dates(
    signup_date: datetime.datetime, document_data: EligibilityDocumentData
) -> tuple[datetime.datetime | None, datetime.datetime | None]:
    """Return the dates on which the homologation team requested the document and the partner uploaded it."""
    document_date = signup_date + document_data.delay_after_signup
    if document_data.status == EligibilityDocumentStatus.REQUESTED:
        return document_date, None
    if document_data.upload_delay_after_request:
        return document_date, document_date + document_data.upload_delay_after_request
    return None, document_date


def _create_offerer_with_pro(
    venue_data: VenueToValidateData, siren: str, signup_date: datetime.datetime, decision_date: datetime.datetime | None
) -> UserOfferer:
    offerer_factory = OFFERER_FACTORY_BY_VALIDATION_STATUS[venue_data.offerer_validation_status]
    offerer = offerer_factory.create(
        name=venue_data.name,
        siren=siren,
        dateCreated=signup_date,
        dateValidated=decision_date if venue_data.offerer_validation_status == ValidationStatus.VALIDATED else None,
    )
    user_offerer_factory = USER_OFFERER_FACTORY_BY_OFFERER_VALIDATION_STATUS[venue_data.offerer_validation_status]
    return user_offerer_factory.create(
        offerer=offerer,
        user__firstName=venue_data.first_name,
        user__lastName=venue_data.last_name,
        user__civility=venue_data.civility.value if venue_data.civility else None,
        user__email=f"homologation.{venue_data.slug}@example.com",
    )


def _create_venue(
    venue_data: VenueToValidateData, offerer: Offerer, siren: str, index: int, signup_date: datetime.datetime
) -> Venue:
    return offerers_factories.VenueFactory.create(
        name=venue_data.name,
        description=venue_data.description,
        managingOfferer=offerer,
        siret=siren_utils.complete_siren_or_siret(f"{siren}0001"),
        validationStatus=venue_data.validation_status,
        activity=venue_data.activity,
        isOpenToPublic=venue_data.is_open_to_public,
        venueTypeCode=venue_data.venue_type_code,
        dateCreated=signup_date,
        contact__website=f"https://www.example.com/homologation/{venue_data.slug}",
        contact__phone_number=f"+33102{index:06}",
    )


def _create_document_files(
    document: VenueEligibilityDocument,
    object_id_prefix: str,
    decision_date: datetime.datetime | None,
) -> None:
    """Create the uploaded files of a document; a criminal records file is deleted once its venue is decided."""
    if document.dateProvided is None:
        return
    is_deleted = decision_date is not None and document.type == EligibilityDocument.CRIMINAL_RECORDS
    for file_metadata in FILES_METADATA_BY_DOCUMENT_TYPE[document.type]:
        offerers_factories.VenueEligibilityDocumentFileFactory.create(
            document=document,
            objectId=f"{object_id_prefix}/{file_metadata['name']}",
            dateCreated=document.dateProvided,
            dateDeleted=decision_date if is_deleted else None,
            metaData=file_metadata,
        )


def _create_documents(
    venue_data: VenueToValidateData,
    venue: Venue,
    signup_date: datetime.datetime,
    decision_date: datetime.datetime | None,
) -> None:
    for document_number, document_data in enumerate(venue_data.documents, start=1):
        date_requested, date_provided = _get_request_and_upload_dates(signup_date, document_data)
        date_created = signup_date + document_data.delay_after_signup
        last_event_date = date_provided or date_created
        document = offerers_factories.VenueEligibilityDocumentFactory.create(
            venue=venue,
            type=document_data.type,
            status=document_data.status,
            refusalReason=document_data.refusal_reason,
            name=document_data.name,
            comment=document_data.comment,
            dateProvided=date_provided,
            dateRequested=date_requested,
            dateCreated=date_created,
            dateUpdated=(
                last_event_date + REVIEW_DELAY if document_data.status in REVIEWED_STATUSES else last_event_date
            ),
        )
        _create_document_files(document, f"{venue_data.slug}/{document_number}", decision_date)


def _create_decision_action(
    venue_data: VenueToValidateData, venue: Venue, pro: User, instructor: User, decision_date: datetime.datetime
) -> None:
    """Create the action that `validate_venue` or `reject_venue` records on the venue, its offerer and its pro."""
    history_factories.ActionHistoryFactory.create(
        actionType=ACTION_TYPE_BY_DECIDED_STATUS[venue_data.validation_status],
        actionDate=decision_date,
        authorUser=instructor,
        offerer=venue.managingOfferer,
        venue=venue,
        user=pro,
        comment=venue_data.decision_comment,
        extraData={"rejection_reason": venue_data.rejection_reason.value} if venue_data.rejection_reason else {},
    )


@log_func_duration
def create_industrial_venues_to_validate() -> None:
    """
    Create venues, each under its own offerer, covering every eligibility document status and refusal reason.
    """
    logger.info("create_industrial_venues_to_validate")

    instructor = db.session.query(User).filter_by(email=INSTRUCTOR_EMAIL).one()
    now = date_utils.get_naive_utc_now()
    for index, venue_data in enumerate(VENUES_TO_VALIDATE, start=1):
        signup_date = now - venue_data.signup_age
        decision_date = signup_date + venue_data.decision_delay if venue_data.decision_delay else None
        siren = siren_utils.complete_siren_or_siret(f"855{venue_data.legal_category_digit}1{index:03}")
        user_offerer = _create_offerer_with_pro(venue_data, siren, signup_date, decision_date)
        venue = _create_venue(venue_data, user_offerer.offerer, siren, index, signup_date)
        _create_documents(venue_data, venue, signup_date, decision_date)
        if decision_date:
            _create_decision_action(venue_data, venue, user_offerer.user, instructor, decision_date)

    logger.info("created %d industrial venues to validate", len(VENUES_TO_VALIDATE))
