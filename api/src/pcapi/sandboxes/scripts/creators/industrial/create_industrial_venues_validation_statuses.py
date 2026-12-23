import datetime
import logging

from pcapi.connectors.dms import models as dms_models
from pcapi.core.educational import factories as educational_factories
from pcapi.core.finance import factories as finance_factories
from pcapi.core.finance import models as finance_models
from pcapi.core.history import constants as history_constants
from pcapi.core.history import factories as history_factories
from pcapi.core.offerers import factories as offerers_factories
from pcapi.core.offerers import models as offerers_models
from pcapi.core.offers import factories as offers_factories
from pcapi.core.offers import models as offers_models
from pcapi.core.users import models as users_models
from pcapi.models import db
from pcapi.sandboxes.scripts.utils.helpers import log_func_duration
from pcapi.utils import date as date_utils
from pcapi.utils import siren as siren_utils


logger = logging.getLogger(__name__)

FIRST_INSTRUCTOR_EMAIL = "pctest.admin93.0@example.com"
SECOND_INSTRUCTOR_EMAIL = "pctest.admin97.0@example.com"

PENDING = offerers_models.VenueValidationStatus.PENDING
APPROVED = offerers_models.VenueValidationStatus.APPROVED
REJECTED = offerers_models.VenueValidationStatus.REJECTED


@log_func_duration
def create_industrial_venues_validation_statuses() -> None:
    logger.info("create_industrial_venues_validation_statuses")

    first_instructor = _get_user_by_email(FIRST_INSTRUCTOR_EMAIL)
    second_instructor = _get_user_by_email(SECOND_INSTRUCTOR_EMAIL)

    _create_new_offerer_with_offers_before_validation()
    _create_pending_offerer_with_external_applications(first_instructor)
    _create_validated_offerer_with_three_venue_statuses(first_instructor, second_instructor)

    logger.info("created venues validation statuses")


def _get_user_by_email(email: str) -> users_models.User:
    return db.session.query(users_models.User).filter_by(email=email).one()


def _build_siren(index: int) -> str:
    return siren_utils.complete_siren_or_siret(f"856{index:05}")


def _days_ago(days: int) -> datetime.datetime:
    return date_utils.get_naive_utc_now() - datetime.timedelta(days=days)


def _create_venue(
    offerer: offerers_models.Offerer,
    name: str,
    venue_number: int,
    validation_status: offerers_models.VenueValidationStatus,
    days_since_creation: int,
) -> offerers_models.Venue:
    return offerers_factories.VenueFactory.create(
        managingOfferer=offerer,
        name=name,
        siret=siren_utils.complete_siren_or_siret(f"{offerer.siren}{venue_number:04}"),
        validationStatus=validation_status,
        dateCreated=_days_ago(days_since_creation),
    )


def _create_new_offerer_with_offers_before_validation() -> None:
    """
    NEW offerer and PENDING venue, with offers created before validation: validation can send the automatically approved
    one back to review, but not the draft.
    """
    offerer = offerers_factories.NewOffererFactory.create(
        name="Entité nouvelle avec un partenaire en attente", siren=_build_siren(1)
    )
    venue = _create_venue(offerer, "Librairie en attente d'une entité nouvelle", 1, PENDING, 1)
    offerers_factories.UserNotValidatedOffererFactory.create(
        offerer=offerer,
        user__email="validation.entite-nouvelle@example.com",
        user__firstName="Nathalie",
        user__lastName="Nouvelle",
    )
    offers_factories.ThingStockFactory.create(
        offer__venue=venue, offer__name="Offre approuvée automatiquement avant validation"
    )
    offers_factories.ThingOfferFactory.create(
        venue=venue,
        name="Offre brouillon avant validation",
        validation=offers_models.OfferValidationStatus.DRAFT,
        lastValidationType=None,
    )


def _create_pending_offerer_with_external_applications(instructor: users_models.User) -> None:
    """
    PENDING offerer and PENDING venue, with bank accounts and collective applications in progress.
    """
    offerer = offerers_factories.PendingOffererFactory.create(
        name="Entité mise en attente par l'homologation", siren=_build_siren(2)
    )
    venue = _create_venue(offerer, "Théâtre de l'Écluse en attente", 1, PENDING, 20)
    offerers_factories.UserNotValidatedOffererFactory.create(
        offerer=offerer,
        user__email="validation.entite-en-attente@example.com",
        user__firstName="Hélène",
        user__lastName="Prévost",
    )
    history_factories.ActionHistoryFactory.create(
        actionType=history_constants.ActionType.OFFERER_PENDING,
        actionDate=_days_ago(6),
        authorUser=instructor,
        offerer=offerer,
        comment="Demande du justificatif d'activité",
    )

    for status in (
        finance_models.BankAccountApplicationStatus.DRAFT,
        finance_models.BankAccountApplicationStatus.ON_GOING,
        finance_models.BankAccountApplicationStatus.WITH_PENDING_CORRECTIONS,
    ):
        finance_factories.BankAccountFactory.create(
            offerer=offerer, label=f"Coordonnées bancaires {status.value}", status=status
        )

    for state in (dms_models.GraphQLApplicationStates.draft, dms_models.GraphQLApplicationStates.on_going):
        educational_factories.CollectiveDmsApplicationFactory.create(venue=venue, state=state.value)


def _create_validated_offerer_with_three_venue_statuses(
    first_instructor: users_models.User, second_instructor: users_models.User
) -> None:
    """
    VALIDATED offerer with an APPROVED, a PENDING and a REJECTED venue, the last two handled by different instructors.
    """
    offerer = offerers_factories.OffererFactory.create(
        name="Entité validée avec trois partenaires", siren=_build_siren(3)
    )
    _create_venue(offerer, "Partenaire approuvé d'une entité à trois partenaires", 1, APPROVED, 600)
    pending_venue = _create_venue(offerer, "Partenaire en attente d'une entité à trois partenaires", 2, PENDING, 12)
    rejected_venue = _create_venue(offerer, "Partenaire rejeté d'une entité à trois partenaires", 3, REJECTED, 45)
    user_offerer = offerers_factories.UserOffererFactory.create(
        offerer=offerer,
        user__email="validation.entite-validee@example.com",
        user__firstName="Thomas",
        user__lastName="Trois",
    )
    history_factories.ActionHistoryFactory.create(
        actionType=history_constants.ActionType.VENUE_REJECTED,
        actionDate=_days_ago(40),
        authorUser=first_instructor,
        offerer=offerer,
        venue=rejected_venue,
        user=user_offerer.user,
        comment="Justificatifs jamais reçus malgré deux relances",
        extraData={"rejection_reason": offerers_models.OffererRejectionReason.NON_RECEIVED_DOCS.value},
    )
    history_factories.ActionHistoryFactory.create(
        actionType=history_constants.ActionType.VENUE_PENDING,
        actionDate=_days_ago(5),
        authorUser=second_instructor,
        offerer=offerer,
        venue=pending_venue,
        comment="Demande du justificatif d'occupation des locaux",
    )
