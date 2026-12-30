import logging

from flask import Response
from flask import current_app

from pcapi.models import db
from pcapi.routes.middlewares.base import BaseMiddleware
from pcapi.utils import transaction_manager


logger = logging.getLogger(__name__)


class Atomic(BaseMiddleware):
    def before_request(self) -> None:
        """
        Must be before `setup_sentry_before_request` as it use the user and therefore call the db
        """
        if current_app.config.get("USE_GLOBAL_ATOMIC", False):
            transaction_manager._mark_session_as_managed()
            db.session.autoflush = False

    def after_request(self, response: Response) -> Response:
        if current_app.config.get("USE_GLOBAL_ATOMIC", False) and response.status_code >= 400:
            transaction_manager.mark_transaction_as_invalid()
        return response

    def teardown_request(self, exc: BaseException) -> None:
        if current_app.config.get("USE_GLOBAL_ATOMIC", False):
            try:
                if exc:
                    transaction_manager.mark_transaction_as_invalid()
                transaction_manager._finalize_managed_session()
                db.session.autoflush = True
            except Exception as exception:
                logger.exception(
                    "An error happened while managing the transaction",
                    extra={
                        "exc": str(exception),
                    },
                )
