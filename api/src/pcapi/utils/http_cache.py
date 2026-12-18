import typing
from functools import wraps

import flask
import werkzeug.wrappers


def revalidate_with_etag(route: typing.Callable) -> typing.Callable:
    """
    Let the browser keep a copy of the response but force it to revalidate it
    on every request: the response gets a strong `ETag` computed from its
    body and, when the client sends a matching `If-None-Match`, an empty
    `304 Not Modified` is returned instead.

    To be used on GET routes whose response only depends on the code (not on
    the user nor on the database), and *under* `login_required` so that an
    unauthenticated client never gets a `304`.

    It must wrap `spectree_serialize` (i.e. be written above it) since it
    needs the final response.
    """

    @wraps(route)
    def wrapper(*args: typing.Any, **kwargs: typing.Any) -> werkzeug.wrappers.Response:
        response = flask.make_response(route(*args, **kwargs))
        if response.status_code != 200:
            return response

        response.add_etag()
        # `private`: the response is behind a session cookie
        response.headers["Cache-Control"] = "private, no-cache"
        return response.make_conditional(flask.request)

    return wrapper
