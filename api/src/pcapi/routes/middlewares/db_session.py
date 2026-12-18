import logging

from pcapi.models import db
from pcapi.routes.middlewares.base import BaseMiddleware


logger = logging.getLogger(__name__)


class DbSession(BaseMiddleware):
    def teardown_request(self, exc: BaseException) -> None:
        try:
            db.session.remove()
        except Exception as exception:
            logger.exception(
                "An error happened while removing the transaction",
                extra={
                    "exc": str(exception),
                },
            )
