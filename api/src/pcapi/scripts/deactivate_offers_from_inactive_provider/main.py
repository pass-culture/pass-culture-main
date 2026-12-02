"""
Job console documentation here: https://www.notion.so/passcultureapp/Documentation-Job-Console-769beeacd5a146de9c97b6f8ee544276

You can start the job from the infra repository with github cli :

gh workflow run on_dispatch_pcapi_console_job.yaml \
  -f ENVIRONMENT_SHORT_NAME=tst \
  -f RESOURCES="512Mi/.5" \
  -f BRANCH_NAME=script-deactivate-offers-from-provider-69 \
  -f NAMESPACE=deactivate_offers_from_inactive_provider \
  -f SCRIPT_ARGUMENTS="";

"""

import argparse
import logging
from functools import partial

from pcapi.core.offers.api import batch_update_offers
from pcapi.core.offers.models import Offer
from pcapi.models import db
from pcapi.utils.transaction_manager import on_commit


logger = logging.getLogger(__name__)


def main(apply: bool) -> None:
    PROVIDER_ID = 69  # Pass Culture API Stocks ; which is inactive

    # Should be 1_200_000ish offers
    offer_query = db.session.query(Offer).filter(
        Offer.lastProviderId == PROVIDER_ID, Offer.publicationDatetime.is_not(None)
    )

    def log_processed_chunk(offer_ids: tuple, venue_ids: tuple) -> None:
        on_commit(
            partial(
                logger.info,
                "Offers has been deactivated",
                technical_message_id="offers.deactivated",
                extra={
                    "offer_ids": offer_ids,
                    "venue_ids": venue_ids,
                    "feature": "offers",
                    "action": "deactivated",
                },
            )
        )

    batch_update_offers(
        query=offer_query,
        update_fields={"publicationDatetime": None},
        chunk_processed_callback=log_processed_chunk,
        apply=apply,
    )


if __name__ == "__main__":
    from pcapi.app import app

    app.app_context().push()

    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    main(apply=args.apply)

    if args.apply:
        logger.info("Finished")
        db.session.commit()
    else:
        logger.info("Finished dry run, rollback")
        db.session.rollback()
