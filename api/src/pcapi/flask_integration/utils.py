import typing

from flask import current_app

from pcapi.utils.module_loading import import_string


if typing.TYPE_CHECKING:
    from flask import Flask

    from pcapi.flask_integration.app_builder.common import AppBuilder
    from pcapi.routes.middlewares.base import BaseMiddleware

MIDDLEWARE_DICT = {
    "atomic": "pcapi.routes.middlewares.atomic.Atomic",
    "backoffice_headers": "pcapi.routes.middlewares.backoffice_headers.BackofficeHeaders",
    "db_session": "pcapi.routes.middlewares.db_session.DbSession",
    "headers": "pcapi.routes.middlewares.headers.Headers",
    "logs": "pcapi.routes.middlewares.logs.Logs",
    "sentry": "pcapi.routes.middlewares.sentry.Sentry",
}
_FLASK_HOOKS = (
    "url_value_preprocessor",
    "before_request",
    "context_processor",
    "after_request",
    "teardown_request",
    "teardown_appcontext",
)
_current_app: "Flask | None" = None


class AppAlreadyExistsError(Exception):
    pass


def build_app(builder: "AppBuilder") -> "Flask":
    builder.before_app_creation()
    app = builder.create_app()
    _register_app(app)
    builder.after_app_creation(app)
    builder.install_extensions(app)
    builder.install_middlewares(app)
    with app.app_context():
        builder.install_routes(app)
        builder.install_handlers(app)
        builder.finalize_startup(app)
    return app


def _register_app(app: "Flask") -> None:
    """
    register app to make it available for gunicorn.conf.py::pre_fork function
    """
    global _current_app  # noqa: PLW0603

    if _current_app:
        raise AppAlreadyExistsError("There is already an app for this worker")
    _current_app = app


def get_current_app() -> "Flask | None":
    """
    get current_app regardless of context. This function should be only called in gunicorn.conf.py::pre_fork
    """
    try:
        _ = current_app.extensions  # check if the app is initialized
        return current_app
    except RuntimeError:
        return _current_app


def _get_middleware(name: str) -> "BaseMiddleware":

    path = MIDDLEWARE_DICT.get(name, "")
    if not path:
        raise ValueError(f"Middleware {name} not found. Is it in pcapi.flask_integration.utils.MIDDLEWARE_DICT ?")

    middleware_class = import_string(path)
    return middleware_class()


def install_middlewares(app: "Flask", middleware_str: str) -> bool:
    if not middleware_str:
        return False

    middleware_list = [m.strip() for m in middleware_str.split(",") if m.strip()]

    for middleware_name in middleware_list:
        middleware = _get_middleware(middleware_name)
        for hook_name in _FLASK_HOOKS:
            callback = getattr(middleware, hook_name)

            if getattr(callback, "__isabstractmethod__", False):
                # do not install empty callbacks
                continue

            hook = getattr(app, hook_name)
            hook(callback)
    return True
