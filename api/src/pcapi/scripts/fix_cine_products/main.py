"""
Job console documentation here: https://www.notion.so/passcultureapp/Documentation-Job-Console-769beeacd5a146de9c97b6f8ee544276

You can start the job from the infra repository with github cli :

gh workflow run on_dispatch_pcapi_console_job.yaml \
  -f ENVIRONMENT_SHORT_NAME=tst \
  -f RESOURCES="512Mi/.5" \
  -f BRANCH_NAME=master \
  -f NAMESPACE=fix_cine_products \
  -f SCRIPT_ARGUMENTS="";

"""

import argparse
import logging

import sqlalchemy as sa

from pcapi.core.offers import models as offers_models
from pcapi.models import db


logger = logging.getLogger(__name__)


def main() -> None:
    visa = offers_models.Product.extraData["visa"]

    products = (
        db.session.query(offers_models.Product)
        .filter(
            offers_models.Product.subcategoryId == "SEANCE_CINE",
            visa.astext.op("~")(r"[^0-9]"),
        )
        .all()
    )
    logger.info("Found %s product to update", len(products))
    for product in products:
        if not product.extraData:  # helps mypy
            continue
        logger.info("Updating Product #%s", product.id)
        product.extraData["visa"] = None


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
