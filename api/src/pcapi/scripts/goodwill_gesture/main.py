"""
Job console documentation here: https://www.notion.so/passcultureapp/Documentation-Job-Console-769beeacd5a146de9c97b6f8ee544276

You can start the job from the infra repository with github cli :

gh workflow run on_dispatch_pcapi_console_job.yaml \
  -f ENVIRONMENT_SHORT_NAME=tst \
  -f RESOURCES="512Mi/.5" \
  -f BRANCH_NAME=PC-44720-goodwill-gesture \
  -f NAMESPACE=goodwill_gesture \
  -f SCRIPT_ARGUMENTS="";

"""

import argparse
import logging
from decimal import Decimal

from pcapi.core.external.attributes.api import update_external_user
from pcapi.core.finance.models import Recredit
from pcapi.core.finance.models import RecreditType
from pcapi.core.users.exceptions import UserDoesNotExist
from pcapi.core.users.models import User
from pcapi.core.users.repository import find_user_by_id
from pcapi.models import db
from pcapi.utils.transaction_manager import atomic
from pcapi.utils.transaction_manager import mark_transaction_as_invalid


logger = logging.getLogger(__name__)


def grant_goodwill_recredit(user: User, amount: Decimal) -> None:
    deposit = user.deposit
    if not deposit:
        raise ValueError("no deposit was found")

    recredit = Recredit(
        deposit=deposit,
        amount=amount,
        recreditType=RecreditType.MANUAL_MODIFICATION,
        comment="(PC-44720) Geste commercial",
    )
    deposit.amount += recredit.amount

    db.session.add(recredit)
    db.session.flush()

    logger.info("recredited user", extra={"user_id": user.id, "amount": amount})


if __name__ == "__main__":
    from pcapi.app import app

    app.app_context().push()

    parser = argparse.ArgumentParser()
    parser.add_argument("--user-id", type=int)
    parser.add_argument("--amount", type=str)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    with atomic():
        user = find_user_by_id(args.user_id)
        if not user:
            raise UserDoesNotExist()

        grant_goodwill_recredit(user, Decimal(args.amount))

        if args.apply:
            logger.info("Finished")
            update_external_user(user)
        else:
            logger.info("Finished dry run, rollback")
            mark_transaction_as_invalid()
