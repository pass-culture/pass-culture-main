import typing
from abc import abstractmethod

from flask import Response


class BaseMiddleware:
    """
    The full documentation about the application lifecycle and these callbacks is available here:
    https://flask.palletsprojects.com/en/stable/lifecycle/
    """

    @abstractmethod
    def url_value_preprocessor(self, endpoint: str, values: dict[str, int | str]) -> None:
        """
        This function manipulates the values parsed from the url by directly manipulating the `values` dict in the
        arguments.

        more documentation: https://flask.palletsprojects.com/en/stable/api/#flask.Blueprint.url_value_preprocessor
        """
        raise NotImplementedError()

    @abstractmethod
    def before_request(self) -> Response | None:
        """
        Called after `url_value_preprocessor` and before the route, any non None value returned by thif function is
        treated as the response to the request and the route is not called.

        more documentation: https://flask.palletsprojects.com/en/stable/api/#flask.Flask.before_request
        """
        raise NotImplementedError()

    @abstractmethod
    def context_processor(self) -> dict[str, typing.Any]:
        """
        Called just before rendering a Jinja2 template (and only if a template is being rendered), this function adds
        values to the template's context.

        more documentation: https://flask.palletsprojects.com/en/stable/api/#flask.Blueprint.context_processor
        """
        raise NotImplementedError()

    @abstractmethod
    def after_request(self, response: Response) -> Response:
        """
        Called before returning the response, it can manipulate or replace the returned response object.
        These functions are called in the reverse order of their declaration.

        WARNING: if this function raises an exception, subsequent àfter_request` will be ignored

        more documentation: https://flask.palletsprojects.com/en/stable/api/#flask.Flask.after_request
        """
        raise NotImplementedError()

    @abstractmethod
    def teardown_request(self, exc: BaseException) -> None:
        """
        Called after the request as been returned to the wsgi middleware, this function are always called.
        These functions are called in the reverse order of their declaration.

        more documentation: https://flask.palletsprojects.com/en/stable/api/#flask.Flask.teardown_request
        """
        raise NotImplementedError()

    @abstractmethod
    def teardown_appcontext(self, exc: BaseException) -> None:
        """
        Called after `request` and `session` are no longer available.

        These functions are called in the reverse order of their declaration.

        more documentation: https://flask.palletsprojects.com/en/stable/api/#flask.Flask.teardown_appcontext
        """
        raise NotImplementedError()
