"""
Job console documentation here: https://www.notion.so/passcultureapp/Documentation-Job-Console-769beeacd5a146de9c97b6f8ee544276

You can start the job from the infra repository with github cli :

gh workflow run on_dispatch_pcapi_console_job.yaml \
  -f ENVIRONMENT_SHORT_NAME=tst \
  -f RESOURCES="512Mi/.5" \
  -f BRANCH_NAME=master \
  -f NAMESPACE=export_missing_reimbursement_csv \
  -f SCRIPT_ARGUMENTS="";

"""

import argparse
import logging

from pcapi import settings
from pcapi.core.finance import models
from pcapi.core.finance.api import export_provider_reimbursement_csv_and_send_notification_emails
from pcapi.models import db


logger = logging.getLogger(__name__)


def main(labels: list[str]) -> None:
    batches = db.session.query(models.CashflowBatch).filter(models.CashflowBatch.label.in_(labels)).all()

    logger.info(f"Found {len(batches)} cashflow batch")

    if settings.GENERATE_CGR_KINEPOLIS_INVOICES:
        for batch in batches:
            export_provider_reimbursement_csv_and_send_notification_emails(batch)


if __name__ == "__main__":
    from pcapi.app import create_app

    create_app().app_context().push()

    parser = argparse.ArgumentParser()
    parser.add_argument("--labels", action="append", type=str)
    args = parser.parse_args()

    main(labels=args.labels)
