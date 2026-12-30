from flask import Response
from flask import request

from pcapi.routes.middlewares.base import BaseMiddleware


class BackofficeHeaders(BaseMiddleware):
    def after_request(self, response: Response) -> Response:
        # Cache static files in the browser to avoid many requests when every page is loaded, which would cause many
        # database queries for users in before_request() and many logs printed (on 2024-10-09, 36 files, 72 db queries).
        if request.path.startswith("/static/") or request.path.startswith("/favicon"):
            response.headers["Cache-Control"] = "public,max-age=3600"

        return response
