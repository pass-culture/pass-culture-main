import datetime
import logging
from dataclasses import dataclass

from pcapi.core.offerers import factories as offerers_factories
from pcapi.core.offerers.models import Activity
from pcapi.core.offerers.models import EligibilityDocument
from pcapi.core.offerers.models import EligibilityDocumentRefusalReason
from pcapi.core.offerers.models import EligibilityDocumentStatus
from pcapi.core.offerers.models import VenueTypeCode
from pcapi.core.offerers.models import VenueValidationStatus
from pcapi.core.users.models import GenderEnum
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

SINGLE_MEMBER = "1"
SARL = "5"
SAS = "6"
NATIONAL_PUBLIC_INSTITUTION = "8"


@dataclass
class EligibilityDocumentData:
    type: EligibilityDocument
    status: EligibilityDocumentStatus
    delay_after_signup: datetime.timedelta
    refusal_reason: EligibilityDocumentRefusalReason | None = None
    name: str | None = None
    comment: str | None = None


@dataclass
class VenueToValidateData:
    name: str
    slug: str
    legal_category_digit: str
    activity: Activity
    is_open_to_public: bool
    venue_type_code: VenueTypeCode
    is_offerer_pending: bool
    first_name: str
    last_name: str
    civility: GenderEnum | None
    signup_age: datetime.timedelta
    documents: list[EligibilityDocumentData]


def _minutes(minutes: int) -> datetime.timedelta:
    return datetime.timedelta(minutes=minutes)


VENUES_TO_VALIDATE = [
    VenueToValidateData(
        name="HOMOLOGATION ATELIER TERRE ET FEU",
        slug="atelier-terre-et-feu",
        legal_category_digit=SINGLE_MEMBER,
        activity=Activity.ARTISTIC_PRACTICE,
        is_open_to_public=True,
        venue_type_code=VenueTypeCode.ARTISTIC_COURSE,
        is_offerer_pending=True,
        first_name="Claire",
        last_name="Fontaine",
        civility=GenderEnum.F,
        signup_age=datetime.timedelta(days=14, hours=9, minutes=12),
        documents=[
            EligibilityDocumentData(EligibilityDocument.WEBSITE, EligibilityDocumentStatus.PROVIDED, _minutes(3)),
            EligibilityDocumentData(EligibilityDocument.DESCRIPTION, EligibilityDocumentStatus.PROVIDED, _minutes(4)),
            EligibilityDocumentData(
                EligibilityDocument.RESUME_OR_PORTFOLIO, EligibilityDocumentStatus.PROVIDED, _minutes(6)
            ),
            EligibilityDocumentData(EligibilityDocument.DIPLOMAS, EligibilityDocumentStatus.PROVIDED, _minutes(7)),
            EligibilityDocumentData(
                EligibilityDocument.CRIMINAL_RECORDS, EligibilityDocumentStatus.PROVIDED, _minutes(9)
            ),
        ],
    ),
    VenueToValidateData(
        name="HOMOLOGATION STUDIO BEMOL",
        slug="studio-bemol",
        legal_category_digit=SAS,
        activity=Activity.PRODUCTION_OR_PROMOTION_COMPANY,
        is_open_to_public=False,
        venue_type_code=VenueTypeCode.OTHER,
        is_offerer_pending=False,
        first_name="Hugo",
        last_name="Lambert",
        civility=GenderEnum.M,
        signup_age=datetime.timedelta(days=11, hours=15, minutes=47),
        documents=[
            EligibilityDocumentData(EligibilityDocument.WEBSITE, EligibilityDocumentStatus.PROVIDED, _minutes(2)),
            EligibilityDocumentData(EligibilityDocument.DESCRIPTION, EligibilityDocumentStatus.PROVIDED, _minutes(3)),
            EligibilityDocumentData(
                EligibilityDocument.RESUME_OR_PORTFOLIO, EligibilityDocumentStatus.PROVIDED, _minutes(5)
            ),
            EligibilityDocumentData(EligibilityDocument.PRICES, EligibilityDocumentStatus.ACCEPTED, _minutes(6)),
            EligibilityDocumentData(
                EligibilityDocument.SOUND_DESIGN_DIPLOMAS, EligibilityDocumentStatus.PROVIDED, _minutes(8)
            ),
            EligibilityDocumentData(
                EligibilityDocument.SOUND_STUDIO_PICTURES, EligibilityDocumentStatus.ACCEPTED, _minutes(11)
            ),
        ],
    ),
    VenueToValidateData(
        name="HOMOLOGATION STUDIO LA CAVE A SONS",
        slug="studio-la-cave-a-sons",
        legal_category_digit=SINGLE_MEMBER,
        activity=Activity.PRODUCTION_OR_PROMOTION_COMPANY,
        is_open_to_public=False,
        venue_type_code=VenueTypeCode.OTHER,
        is_offerer_pending=True,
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
                comment="Le document fourni n'est pas une attestation de formation aux métiers du son.",
            ),
            EligibilityDocumentData(
                EligibilityDocument.SOUND_STUDIO_PICTURES, EligibilityDocumentStatus.PROVIDED, _minutes(14)
            ),
            EligibilityDocumentData(
                EligibilityDocument.CRIMINAL_RECORDS,
                EligibilityDocumentStatus.REQUESTED,
                datetime.timedelta(days=2, hours=4, minutes=18),
                comment="Merci de nous transmettre un extrait de casier judiciaire (bulletin n°3) de moins de 3 mois.",
            ),
        ],
    ),
    VenueToValidateData(
        name="HOMOLOGATION LIBRAIRIE LES MOTS PASSANTS",
        slug="librairie-les-mots-passants",
        legal_category_digit=SARL,
        activity=Activity.BOOKSTORE,
        is_open_to_public=True,
        venue_type_code=VenueTypeCode.BOOKSTORE,
        is_offerer_pending=True,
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
                comment="Les photos sont floues, merci d'en envoyer de nouvelles.",
            ),
            EligibilityDocumentData(
                EligibilityDocument.SHOP_PICTURES,
                EligibilityDocumentStatus.PROVIDED,
                datetime.timedelta(days=3, hours=5, minutes=41),
            ),
        ],
    ),
    VenueToValidateData(
        name="HOMOLOGATION LIBRAIRIE DU PORT",
        slug="librairie-du-port",
        legal_category_digit=SAS,
        activity=Activity.BOOKSTORE,
        is_open_to_public=True,
        venue_type_code=VenueTypeCode.BOOKSTORE,
        is_offerer_pending=False,
        first_name="Yann",
        last_name="Le Goff",
        civility=GenderEnum.M,
        signup_age=datetime.timedelta(days=2, hours=7, minutes=33),
        documents=[
            EligibilityDocumentData(EligibilityDocument.WEBSITE, EligibilityDocumentStatus.PROVIDED, _minutes(2)),
            EligibilityDocumentData(EligibilityDocument.DESCRIPTION, EligibilityDocumentStatus.PROVIDED, _minutes(6)),
        ],
    ),
    VenueToValidateData(
        name="HOMOLOGATION MUSEE NATIONAL DE LA MARIONNETTE",
        slug="musee-national-de-la-marionnette",
        legal_category_digit=NATIONAL_PUBLIC_INSTITUTION,
        activity=Activity.MUSEUM,
        is_open_to_public=True,
        venue_type_code=VenueTypeCode.MUSEUM,
        is_offerer_pending=True,
        first_name="Isabelle",
        last_name="Roche",
        civility=GenderEnum.F,
        signup_age=datetime.timedelta(days=6, hours=16, minutes=2),
        documents=[
            EligibilityDocumentData(EligibilityDocument.WEBSITE, EligibilityDocumentStatus.ACCEPTED, _minutes(3)),
        ],
    ),
    VenueToValidateData(
        name="HOMOLOGATION COMPAGNIE LES FUNAMBULES",
        slug="compagnie-les-funambules",
        legal_category_digit=SARL,
        activity=Activity.ARTISTIC_COMPANY,
        is_open_to_public=False,
        venue_type_code=VenueTypeCode.PERFORMING_ARTS,
        is_offerer_pending=True,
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
        name="HOMOLOGATION MARIE DUVAL MEDIATION",
        slug="marie-duval-mediation",
        legal_category_digit=SINGLE_MEMBER,
        activity=Activity.CULTURAL_MEDIATION,
        is_open_to_public=False,
        venue_type_code=VenueTypeCode.OTHER,
        is_offerer_pending=False,
        first_name="Marie",
        last_name="Duval",
        civility=GenderEnum.F,
        signup_age=datetime.timedelta(days=10, hours=8, minutes=44),
        documents=[
            EligibilityDocumentData(EligibilityDocument.WEBSITE, EligibilityDocumentStatus.PROVIDED, _minutes(3)),
            EligibilityDocumentData(EligibilityDocument.DESCRIPTION, EligibilityDocumentStatus.PROVIDED, _minutes(4)),
            EligibilityDocumentData(
                EligibilityDocument.RESUME_OR_PORTFOLIO, EligibilityDocumentStatus.ACCEPTED, _minutes(6)
            ),
            EligibilityDocumentData(
                EligibilityDocument.DIPLOMAS,
                EligibilityDocumentStatus.IGNORED,
                _minutes(8),
                comment="Expérience professionnelle suffisante, diplômes non nécessaires.",
            ),
            EligibilityDocumentData(
                EligibilityDocument.CRIMINAL_RECORDS,
                EligibilityDocumentStatus.REFUSED,
                _minutes(10),
                refusal_reason=EligibilityDocumentRefusalReason.NON_COMPLIANT,
                comment="Le document fourni n'est pas un extrait de casier judiciaire (bulletin n°3).",
            ),
        ],
    ),
    VenueToValidateData(
        name="HOMOLOGATION PLANETARIUM DES PETITS CURIEUX",
        slug="planetarium-des-petits-curieux",
        legal_category_digit=SINGLE_MEMBER,
        activity=Activity.SCIENTIFIC_CULTURE,
        is_open_to_public=True,
        venue_type_code=VenueTypeCode.SCIENTIFIC_CULTURE,
        is_offerer_pending=True,
        first_name="Thomas",
        last_name="Girard",
        civility=GenderEnum.M,
        signup_age=datetime.timedelta(days=4, hours=12, minutes=19),
        documents=[
            EligibilityDocumentData(EligibilityDocument.WEBSITE, EligibilityDocumentStatus.PROVIDED, _minutes(2)),
            EligibilityDocumentData(EligibilityDocument.DESCRIPTION, EligibilityDocumentStatus.PROVIDED, _minutes(3)),
            EligibilityDocumentData(
                EligibilityDocument.RESUME_OR_PORTFOLIO, EligibilityDocumentStatus.PROVIDED, _minutes(5)
            ),
            EligibilityDocumentData(
                EligibilityDocument.CRIMINAL_RECORDS, EligibilityDocumentStatus.PROVIDED, _minutes(8)
            ),
        ],
    ),
    VenueToValidateData(
        name="HOMOLOGATION CINEMA L'ECRAN VERT",
        slug="cinema-l-ecran-vert",
        legal_category_digit=SAS,
        activity=Activity.CINEMA,
        is_open_to_public=True,
        venue_type_code=VenueTypeCode.MOVIE,
        is_offerer_pending=False,
        first_name="Léa",
        last_name="Perrin",
        civility=GenderEnum.F,
        signup_age=datetime.timedelta(days=1, hours=9, minutes=51),
        documents=[
            EligibilityDocumentData(EligibilityDocument.WEBSITE, EligibilityDocumentStatus.PROVIDED, _minutes(3)),
            EligibilityDocumentData(EligibilityDocument.DESCRIPTION, EligibilityDocumentStatus.PROVIDED, _minutes(5)),
        ],
    ),
    VenueToValidateData(
        name="HOMOLOGATION GALERIE ARTS ET LUMIERES",
        slug="galerie-arts-et-lumieres",
        legal_category_digit=SARL,
        activity=Activity.ART_GALLERY,
        is_open_to_public=True,
        venue_type_code=VenueTypeCode.VISUAL_ARTS,
        is_offerer_pending=True,
        first_name="Antoine",
        last_name="Faure",
        civility=None,
        signup_age=datetime.timedelta(days=7, hours=14, minutes=37),
        documents=[
            EligibilityDocumentData(
                EligibilityDocument.WEBSITE,
                EligibilityDocumentStatus.REFUSED,
                _minutes(2),
                refusal_reason=EligibilityDocumentRefusalReason.NON_COMPLIANT,
                comment="Le site internet renvoie vers une page en construction.",
            ),
            EligibilityDocumentData(EligibilityDocument.DESCRIPTION, EligibilityDocumentStatus.PROVIDED, _minutes(4)),
        ],
    ),
    VenueToValidateData(
        name="HOMOLOGATION RADIO ONDES VIVES",
        slug="radio-ondes-vives",
        legal_category_digit=SINGLE_MEMBER,
        activity=Activity.RADIO_OR_MUSIC_STREAMING,
        is_open_to_public=False,
        venue_type_code=VenueTypeCode.OTHER,
        is_offerer_pending=False,
        first_name="Karim",
        last_name="Haddad",
        civility=GenderEnum.M,
        signup_age=datetime.timedelta(days=5, hours=18, minutes=8),
        documents=[
            EligibilityDocumentData(EligibilityDocument.WEBSITE, EligibilityDocumentStatus.PROVIDED, _minutes(3)),
            EligibilityDocumentData(EligibilityDocument.DESCRIPTION, EligibilityDocumentStatus.PROVIDED, _minutes(4)),
            EligibilityDocumentData(
                EligibilityDocument.RESUME_OR_PORTFOLIO, EligibilityDocumentStatus.ACCEPTED, _minutes(6)
            ),
            EligibilityDocumentData(EligibilityDocument.DIPLOMAS, EligibilityDocumentStatus.ACCEPTED, _minutes(9)),
            EligibilityDocumentData(
                EligibilityDocument.CRIMINAL_RECORDS, EligibilityDocumentStatus.PROVIDED, _minutes(13)
            ),
        ],
    ),
]


@log_func_duration
def create_industrial_venues_to_validate() -> None:
    """
    Create pending venues, each under its own non-validated offerer, with eligibility documents (without files)
    matching `structure_signup_api.get_signup_documents`.
    The 4th SIREN digit sets the legal category returned by the entreprise `TestingBackend`.
    """
    logger.info("create_industrial_venues_to_validate")

    now = date_utils.get_naive_utc_now()
    for index, venue_data in enumerate(VENUES_TO_VALIDATE, start=1):
        signup_date = now - venue_data.signup_age
        siren = siren_utils.complete_siren_or_siret(f"855{venue_data.legal_category_digit}1{index:03}")
        offerer_factory = (
            offerers_factories.PendingOffererFactory
            if venue_data.is_offerer_pending
            else offerers_factories.NewOffererFactory
        )
        offerer = offerer_factory.create(name=venue_data.name, siren=siren, dateCreated=signup_date)
        venue = offerers_factories.VenueFactory.create(
            name=venue_data.name,
            managingOfferer=offerer,
            siret=siren_utils.complete_siren_or_siret(f"{siren}0001"),
            validationStatus=VenueValidationStatus.PENDING,
            activity=venue_data.activity,
            isOpenToPublic=venue_data.is_open_to_public,
            venueTypeCode=venue_data.venue_type_code,
            dateCreated=signup_date,
            contact__website=f"https://www.example.com/homologation/{venue_data.slug}",
        )
        offerers_factories.UserOffererFactory.create(
            offerer=offerer,
            user__firstName=venue_data.first_name,
            user__lastName=venue_data.last_name,
            user__civility=venue_data.civility.value if venue_data.civility else None,
            user__email=f"homologation.{venue_data.slug}@example.com",
        )

        for document_data in venue_data.documents:
            document_date = signup_date + document_data.delay_after_signup
            is_requested = document_data.status == EligibilityDocumentStatus.REQUESTED
            offerers_factories.VenueEligibilityDocumentFactory.create(
                venue=venue,
                type=document_data.type,
                status=document_data.status,
                refusalReason=document_data.refusal_reason,
                name=document_data.name,
                comment=document_data.comment,
                dateProvided=None if is_requested else document_date,
                dateRequested=document_date if is_requested else None,
                dateCreated=document_date,
                dateUpdated=(
                    document_date + REVIEW_DELAY if document_data.status in REVIEWED_STATUSES else document_date
                ),
            )

    logger.info("created %d industrial venues to validate", len(VENUES_TO_VALIDATE))
