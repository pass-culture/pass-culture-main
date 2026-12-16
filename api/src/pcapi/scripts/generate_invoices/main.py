"""
Job console documentation here: https://www.notion.so/passcultureapp/Documentation-Job-Console-769beeacd5a146de9c97b6f8ee544276

You can start the job from the infra repository with github cli :

gh workflow run on_dispatch_pcapi_console_job.yaml \
  -f ENVIRONMENT_SHORT_NAME=tst \
  -f RESOURCES="512Mi/.5" \
  -f BRANCH_NAME=master \
  -f NAMESPACE=generate_invoices \
  -f SCRIPT_ARGUMENTS="";

"""

import logging

from pcapi.core.finance.api import generate_invoices_and_debit_notes
from pcapi.core.finance.models import CashflowBatch
from pcapi.models import db


logger = logging.getLogger(__name__)


def main() -> None:
    batch = db.session.query(CashflowBatch).order_by(CashflowBatch.id.desc()).first()
    assert batch is not None
    generate_invoices_and_debit_notes(batch)


if __name__ == "__main__":
    from pcapi.app import create_app

    create_app().app_context().push()

    main()
