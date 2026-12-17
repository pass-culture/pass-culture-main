"""
Job console documentation here: https://www.notion.so/passcultureapp/Documentation-Job-Console-769beeacd5a146de9c97b6f8ee544276

You can start the job from the infra repository with github cli :

gh workflow run on_dispatch_pcapi_console_job.yaml \
  -f ENVIRONMENT_SHORT_NAME=tst \
  -f RESOURCES="512Mi/.5" \
  -f BRANCH_NAME=master \
  -f NAMESPACE=set_settlement_transferred \
  -f SCRIPT_ARGUMENTS="";

"""

import argparse
import logging

from pcapi.core.finance import models as finance_models
from pcapi.models import db


logger = logging.getLogger(__name__)


def main(settlement_ids: list[int]) -> None:
    db.session.query(finance_models.Settlement).filter(finance_models.Settlement.id.in_(settlement_ids)).update(
        {"status": finance_models.SettlementStatus.TRANSFERRED}
    )


if __name__ == "__main__":
    from pcapi.app import create_app

    create_app().app_context().push()

    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--settlement-ids", nargs="+", type=int, required=True)
    args = parser.parse_args()

    main(args.settlement_ids)

    if args.apply:
        logger.info("Finished")
        db.session.commit()
    else:
        logger.info("Finished dry run, rollback")
        db.session.rollback()
