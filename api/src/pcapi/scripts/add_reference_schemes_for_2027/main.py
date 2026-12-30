"""
Job console documentation here: https://www.notion.so/passcultureapp/Documentation-Job-Console-769beeacd5a146de9c97b6f8ee544276

You can start the job from the infra repository with github cli :

gh workflow run on_dispatch_pcapi_console_job.yaml \
  -f ENVIRONMENT_SHORT_NAME=stg \
  -f RESOURCES="512Mi/.5" \
  -f BRANCH_NAME=igabriele/PC-45227-script \
  -f NAMESPACE=add_reference_schemes_for_2027 \
  -f SCRIPT_ARGUMENTS="";

Insert the 2027 invoice and debit note reference schemes. Fail on any conflict.
"""

import argparse
import logging

import sqlalchemy as sa

from pcapi.core.reference import models as reference_models
from pcapi.flask_app import create_app
from pcapi.models import db


logger = logging.getLogger(__name__)

YEAR = 2027


def log_reference_schemes(title: str) -> None:
    schemes = (
        db.session.query(reference_models.ReferenceScheme)
        .filter_by(year=YEAR)
        .order_by(reference_models.ReferenceScheme.name)
        .all()
    )
    logger.info("%s: %d reference scheme(s) for %d", title, len(schemes), YEAR)
    for scheme in schemes:
        logger.info(
            "- id=%d name=%s prefix=%s nextNumber=%s next reference=%s",
            scheme.id,
            scheme.name,
            scheme.prefix,
            scheme.nextNumber,
            scheme.formatted_reference,
        )


def insert_reference_schemes() -> None:
    db.session.execute(
        sa.text(
            """
            INSERT INTO reference_scheme (name, prefix, year, "nextNumber", "numberPadding")
            VALUES
                ('invoice.reference', 'F', 2027, 1, 7),
                ('debit_note.reference', 'A', 2027, 1, 7)
            """
        )
    )


def main() -> None:
    log_reference_schemes("Before insert")
    insert_reference_schemes()
    log_reference_schemes("After insert")


if __name__ == "__main__":
    create_app().app_context().push()

    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    main()

    if args.apply:
        db.session.commit()
        logger.info("Finished, changes committed")
    else:
        db.session.rollback()
        logger.info("Finished dry run, rollback")
