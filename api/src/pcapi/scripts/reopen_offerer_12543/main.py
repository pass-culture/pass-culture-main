"""
Job console documentation here: https://www.notion.so/passcultureapp/Documentation-Job-Console-769beeacd5a146de9c97b6f8ee544276

You can start the job from the infra repository with github cli :

gh workflow run on_dispatch_pcapi_console_job.yaml \
  -f ENVIRONMENT_SHORT_NAME=stg \
  -f RESOURCES="512Mi/.5" \
  -f BRANCH_NAME=<branch_name> \
  -f NAMESPACE=reopen_offerer_12543 \
  -f SCRIPT_ARGUMENTS="";

Reopen offerer 12543 (SIREN 805361417), which was closed by mistake on 2026-12-28: check_active_offerers received the
record of another SIREN (514354398, closed on 2011-02-02).

The answers of Insee and API Entreprise about both SIREN are logged, in a dry run too, to investigate this mix-up.

Arguments:
  --apply   write the changes (dry run by default)
"""

import argparse
import logging

from pcapi.connectors import api_sirene
from pcapi.connectors.entreprise.backends.api_entreprise import EntrepriseBackend
from pcapi.core.educational import models as educational_models
from pcapi.core.offerers import api as offerers_api
from pcapi.core.offerers import constants as offerers_constants
from pcapi.core.offerers import models as offerers_models
from pcapi.models import db
from pcapi.utils import requests
from pcapi.utils.transaction_manager import atomic


logger = logging.getLogger(__name__)

OFFERER_ID = 12543
OFFERER_SIREN = "805361417"
OTHER_SIREN = "514354398"


def log_insee_answer(siren: str) -> None:
    """Log the raw answer of Insee: a 301 status means that the SIREN is a duplicate of the one in Location."""
    try:
        backend = api_sirene.InseeBackend()
        response = requests.get(f"{backend.base_url}/siren/{siren}", headers=backend.headers, timeout=backend.timeout)
        logger.info(
            "Insee answer for %s: status %s, location %s, body %s",
            siren,
            response.status_code,
            response.headers.get("Location"),
            response.text,
        )
    except Exception as exc:
        logger.warning("Insee answer for %s: failed with %r", siren, exc)


def log_api_entreprise_answer(siren: str) -> None:
    """Log the raw answer of API Entreprise, from the same endpoint as check_active_offerers."""
    try:
        answer = EntrepriseBackend()._get(f"/v3/insee/sirene/unites_legales/diffusibles/{siren}")
        logger.info("API Entreprise answer for %s: %s", siren, answer)
    except Exception as exc:
        logger.warning("API Entreprise answer for %s: failed with %r", siren, exc)


def main(*, apply: bool = False) -> None:
    # ----------------------------------------------------------------------
    # Only logs: INSEE and API Entreprise

    for siren in (OFFERER_SIREN, OTHER_SIREN):
        log_insee_answer(siren)
        log_api_entreprise_answer(siren)

    with atomic(apply=apply):
        offerer = db.session.query(offerers_models.Offerer).filter_by(id=OFFERER_ID).with_for_update().one_or_none()
        if offerer is None:
            raise Exception(f"Offerer {OFFERER_ID} not found")
        if offerer.siren != OFFERER_SIREN:
            raise Exception(f"Offerer {OFFERER_ID} has SIREN {offerer.siren}, expected {OFFERER_SIREN}")
        if not offerer.isClosed:
            raise Exception(f"Offerer {OFFERER_ID} is {offerer.validationStatus.value}, expected CLOSED")

        # ----------------------------------------------------------------------
        # Only logs: venue statuses before the update

        for venue in offerer.managedVenues:
            logger.info("Venue %s: %s", venue.id, venue.validationStatus.value)

        # ----------------------------------------------------------------------
        # Only logs: collective bookings cancelled by the wrong closure

        cancelled_bookings = (
            db.session.query(educational_models.CollectiveBooking)
            .filter_by(
                offererId=OFFERER_ID,
                status=educational_models.CollectiveBookingStatus.CANCELLED,
                cancellationReason=educational_models.CollectiveBookingCancellationReasons.OFFERER_CLOSED,
            )
            .all()
        )
        for booking in cancelled_bookings:
            logger.info(
                "Cancelled collective booking %s: confirmed on %s, confirmation limit %s, event end %s",
                booking.id,
                booking.confirmationDate,
                booking.confirmationLimitDate,
                booking.collectiveStock.endDatetime,
            )

        # ----------------------------------------------------------------------
        # Update

        offerer.tags = [tag for tag in offerer.tags if tag.name != offerers_constants.CLOSED_OFFERER_TAG_NAME]
        offerers_api.validate_offerer(
            offerer,
            author_user=None,  # type: ignore[arg-type]
            comment="Réouverture par script : entité fermée à tort, sur la base de la fiche d'un autre SIREN (514354398).",
        )

    logger.info("Finished" if apply else "Finished dry run, rollback")


if __name__ == "__main__":
    from pcapi.app import create_app

    create_app().app_context().push()

    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    main(apply=args.apply)
