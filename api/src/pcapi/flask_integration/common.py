import sqlalchemy as sa
from flask import Flask
from flask.logging import default_handler
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import orm as sa_orm
from sqlalchemy.event import listens_for
from werkzeug.middleware.profiler import ProfilerMiddleware
from werkzeug.middleware.proxy_fix import ProxyFix

from pcapi import settings
from pcapi.celery_tasks.celery import celery_init_app
from pcapi.celery_tasks.config import CELERY_BASE_SETTINGS
from pcapi.core.finance import utils as finance_utils
from pcapi.flask_integration import utils
from pcapi.models import db
from pcapi.models import install_models
from pcapi.models import utils as models_utils
from pcapi.utils import jwt
from pcapi.utils.json_encoder import EnumJSONEncoder
from pcapi.utils.logging import install_logging
from pcapi.utils.redis import connect_redis
from pcapi.utils.sentry import init_sentry_sdk


class AppBuilder:
    def before_app_creation(self) -> None:
        """
        install dependancies befire creating the application
        """
        install_logging()
        init_sentry_sdk()
        install_models()

    def create_app(self) -> Flask:
        return Flask("pcapi.flask_app", static_url_path="/static")

    def after_app_creation(self, app: Flask) -> None:
        """Configure flask application"""
        app.config["SQLALCHEMY_DATABASE_URI"] = settings.DATABASE_URL
        app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
        app.config["SQLALCHEMY_ECHO"] = settings.SQLALCHEMY_ECHO
        app.config["GOOGLE_CLIENT_ID"] = settings.GOOGLE_CLIENT_ID  # for authlib
        app.config["GOOGLE_CLIENT_SECRET"] = settings.GOOGLE_CLIENT_SECRET  # for authlib
        app.config["PROFILE"] = settings.PROFILE_REQUESTS
        app.config.from_mapping(
            CELERY=CELERY_BASE_SETTINGS,
        )
        app.url_map.strict_slashes = False

        # FIXME: move to install_logging ?
        if settings.REMOVE_LOGGER_HANDLER:
            # Remove default logger/handler, since we use our own (see pcapi.core.logging)
            app.logger.removeHandler(default_handler)

        if app.config["PROFILE"]:
            profiling_restrictions = [settings.PROFILE_REQUESTS_LINES_LIMIT]
            # assigning to a method is a type error, but from the docstring of wsgi_app:
            # It's a better idea to do this instead::
            #     app.wsgi_app = MyMiddleware(app.wsgi_app)
            app.wsgi_app = ProfilerMiddleware(  # type: ignore [method-assign]
                app.wsgi_app,
                restrictions=profiling_restrictions,
            )

        # Our GCP L7 load balancer appends 2 IPs to the `X-Forwarded-For` HTTP
        # header: the client IP and the Google Front End IP. Hence `x_for=2`.
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=2)  # type: ignore [method-assign]

        app.json_provider_class = EnumJSONEncoder
        app.json = EnumJSONEncoder(app)

    def install_extensions(self, app: Flask) -> None:
        """install flask extentions"""
        # used in backoffice and discod signin form
        CSRFProtect().init_app(app)
        db.init_app(app)
        sa_orm.configure_mappers()  #  FIXME: move to before_app_creation ?
        celery_init_app(app)

    def install_routes(self, app: Flask) -> None:
        finance_utils.install_template_filters(app)

    def install_handlers(self, app: Flask) -> None:
        """install error handlers"""
        # FIXME manage error handlers like the middlewares
        from pcapi.routes import error_handlers  # noqa F401

    def install_middlewares(self, app: Flask) -> None:
        """install all before_request, teardown request and other callbacks for the request/app lifecycle"""
        if not utils.install_middlewares(app, settings.FLASK_MIDDLEWARES):
            from pcapi.routes import middlewares

            atomic = middlewares.atomic.Atomic()  # type: ignore [abstract]
            app.before_request(atomic.before_request)
            app.before_request(middlewares.sentry.Sentry().before_request)  # type: ignore [abstract]
            app.after_request(middlewares.logs.Logs().after_request)  # type: ignore [abstract]
            app.after_request(middlewares.headers.Headers().after_request)  # type: ignore [abstract]
            app.after_request(atomic.after_request)
            app.teardown_request(middlewares.db_session.DbSession().teardown_request)  # type: ignore[abstract, type-var]
            app.teardown_request(atomic.teardown_request)  # type: ignore[type-var]

    def finalize_startup(self, app: Flask) -> None:
        """Once the application is ready do misc operations"""
        connect_redis()
        jwt.setup_backend(app)

        sa.event.listens_for(db.engine, "connect")(models_utils.connect_hook)
        sa.event.listens_for(db.engine, "checkout")(models_utils.checkout_hook)

        # Install soft deletion hook if enabled
        if settings.SOFTDELETE_ENABLED:
            listens_for(sa_orm.Session, identifier="do_orm_execute")(models_utils.soft_delete_execute_hook)
