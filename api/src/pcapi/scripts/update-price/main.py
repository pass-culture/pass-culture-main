"""
Job console documentation here: https://www.notion.so/passcultureapp/Documentation-Job-Console-769beeacd5a146de9c97b6f8ee544276

You can start the job from the infra repository with github cli :

gh workflow run on_dispatch_pcapi_console_job.yaml \
  -f ENVIRONMENT_SHORT_NAME=tst \
  -f RESOURCES="512Mi/.5" \
  -f BRANCH_NAME=ogeber/pc-45154-update-collective-offer-template-price \
  -f NAMESPACE=update-price \
  -f SCRIPT_ARGUMENTS="";

"""

import argparse
import logging

import sqlalchemy as sa

from pcapi.core.educational import models as educational_models
from pcapi.models import db


logger = logging.getLogger(__name__)


def main() -> None:
    logger.info("Finding collective offer templates at venueId 31305 with price '310,47'")
    templates_to_update = (
        db.session.query(educational_models.CollectiveOfferTemplate)
        .filter(
            educational_models.CollectiveOfferTemplate.venueId == 31305,
            sa.or_(
                educational_models.CollectiveOfferTemplate.priceDetail.contains("310,47"),
                educational_models.CollectiveOfferTemplate.priceDetail.contains("310.47"),
            ),
        )
        .all()
    )

    logger.info(
        "Found %d collective offer templates to update: %s",
        len(templates_to_update),
        [c.id for c in templates_to_update],
    )

    for template in templates_to_update:
        template.priceDetail = template.priceDetail.replace("310,47", "315,74")
        template.priceDetail = template.priceDetail.replace("310.47", "315,74")

    db.session.flush()


if __name__ == "__main__":
    from pcapi.app import create_app

    create_app().app_context().push()

    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    main()

    if args.apply:
        logger.info("Finished")
        db.session.commit()
    else:
        logger.info("Finished dry run, rollback")
        db.session.rollback()
