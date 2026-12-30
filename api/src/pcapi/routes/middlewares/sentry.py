import logging
import time

import sentry_sdk
from flask import g
from flask import request
from flask_login import current_user

from pcapi import settings
from pcapi.routes.middlewares.base import BaseMiddleware
from pcapi.utils.logging import get_or_set_correlation_id


logger = logging.getLogger(__name__)


class Sentry(BaseMiddleware):
    # These `setup_sentry_before_request()` and `after_request()` callbacks must be
    # registered first, so that:
    # - our "before request" is called first to record the start time of
    #   the request processing. If it was not the first callback, an
    #   exception in another callback (such as RateLimitExceeded) would
    #   prevent ours to be called;
    # - our "log_request_details" is called last (sic) to, well, log.
    def before_request(self) -> None:
        if current_user and current_user.is_authenticated:
            sentry_sdk.set_user(
                {
                    "id": current_user.id,
                }
            )
        if device_id := request.headers.get("device-id", None):
            sentry_sdk.set_tag("device.id", device_id)
        sentry_sdk.set_tag("correlation-id", get_or_set_correlation_id())
        try:
            if (
                settings.BUG_BOUNTY_USER_AGENT
                and settings.BUG_BOUNTY_USER_AGENT.lower() in request.user_agent.string.lower()
            ):
                sentry_sdk.set_tag("is_bug_bounty", True)
        except RuntimeError:
            # not in a request, therefore it cannot be from a bug bounty user
            pass
        g.request_start = time.perf_counter()
        g.public_api_log_request_details_extra = {}
