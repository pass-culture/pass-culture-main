import logging
import time

from flask import Response
from flask import g
from flask import request

from pcapi.routes.middlewares.base import BaseMiddleware
from pcapi.utils.sentry import SCRUBBED_INFO_PLACEHOLDER


logger = logging.getLogger(__name__)


class Logs(BaseMiddleware):
    def after_request(self, response: Response) -> Response:
        is_sensitive_url_rule = request.url_rule and "/subscription/bonus" in str(request.url_rule)
        extra = {
            "statusCode": response.status_code,
            "method": request.method,
            "route": str(request.url_rule),  # e.g "/offers/<offer_id>"
            "path": request.path,
            "queryParams": request.query_string,
            "size": response.headers.get("Content-Length", type=int),
            "deviceId": SCRUBBED_INFO_PLACEHOLDER if is_sensitive_url_rule else request.headers.get("device-id"),
            "sourceIp": SCRUBBED_INFO_PLACEHOLDER if is_sensitive_url_rule else request.remote_addr,
            "requestId": request.headers.get("request-id"),
            "appVersion": request.headers.get("app-version"),
            "commitHash": request.headers.get("commit-hash"),
            "codePushId": request.headers.get("code-push-id"),
            "platform": request.headers.get("platform"),
        }
        try:
            duration = round((time.perf_counter() - g.request_start) * 1000)  # milliseconds
        except AttributeError:
            # If an error occurs in any "before request" function before
            # our `before_request()` above is called, `g.request_start`
            # will not be set. It is unlikely since our callback should be
            # the first, but it warrants an analysis.
            logger.warning("g.request_start was not available in log_request_details", exc_info=True)
        else:
            extra["duration"] = duration

        try:
            extra.update(g.public_api_log_request_details_extra)
        except AttributeError:
            logger.warning(
                "g.public_api_log_request_details_extra was not available in log_request_details", exc_info=True
            )
        except Exception:
            logger.warning(
                "g.public_api_log_request_details_extra does not seem to contain a valid dict", exc_info=True
            )

        logger.info("HTTP request at %s", request.path, extra=extra)

        return response
