from flask import Response

from pcapi.routes.middlewares.base import BaseMiddleware


class Headers(BaseMiddleware):
    def after_request(self, response: Response) -> Response:
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains; preload"

        return response
