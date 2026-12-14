"""
Job console documentation here: https://www.notion.so/passcultureapp/Documentation-Job-Console-769beeacd5a146de9c97b6f8ee544276

You can start the job from the infra repository with github cli :

gh workflow run on_dispatch_pcapi_console_job.yaml \
  -f ENVIRONMENT_SHORT_NAME=tst \
  -f RESOURCES="512Mi/.5" \
  -f BRANCH_NAME=master \
  -f NAMESPACE=send_debt_recreation \
  -f SCRIPT_ARGUMENTS="";

"""

import argparse
import logging
import time

from pcapi.core.finance import backend as finance_backend


logger = logging.getLogger(__name__)


def main(invoice_id: int, old_ba_id: int, new_ba_id: int, with_debt_cancellation: bool) -> None:
    backend_name = finance_backend.get_backend_name()
    time_to_sleep = finance_backend.get_minimum_delay_between_two_sync_requests()

    extra = {
        "invoice_id": invoice_id,
        "old_bank_account_id": old_ba_id,
        "new_bank_account_id": new_ba_id,
        "backend": backend_name,
    }
    try:
        if with_debt_cancellation:
            logger.info("Push invoice debt cancellation", extra=extra)
            finance_backend.push_invoice_debt_cancellation(invoice_id, old_ba_id, new_ba_id)
            time.sleep(time_to_sleep)
        logger.info("Push invoice debt recreation", extra=extra)
        finance_backend.push_invoice_debt_recreation(invoice_id, old_ba_id, new_ba_id)
        time.sleep(time_to_sleep)
    except Exception as exc:
        logger.exception("Unable to push invoice", extra=extra | {"exc": str(exc)})


if __name__ == "__main__":
    from pcapi.flask_app import create_app

    create_app().app_context().push()

    parser = argparse.ArgumentParser()
    parser.add_argument("--invoice-id", type=int, required=True)
    parser.add_argument("--old-ba-id", type=int, required=True)
    parser.add_argument("--new-ba-id", type=int, required=True)
    parser.add_argument("--with-debt-cancellation", action="store_true")
    args = parser.parse_args()

    main(args.invoice_id, args.old_ba_id, args.new_ba_id, args.with_debt_cancellation)
