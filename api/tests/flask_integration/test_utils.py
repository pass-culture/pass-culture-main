from unittest.mock import patch

from pcapi.flask_integration import utils
from pcapi.routes.middlewares.base import BaseMiddleware


class Application:
    def __init__(self):
        self.url_value_preprocessors = []
        self.before_requests = []
        self.context_processors = []
        self.after_requests = []
        self.teardown_requests = []
        self.teardown_appcontexts = []

    def url_value_preprocessor(self, func):
        self.url_value_preprocessors.append(func)

    def before_request(self, func):
        self.before_requests.append(func)

    def context_processor(self, func):
        self.context_processors.append(func)

    def after_request(self, func):
        self.after_requests.append(func)

    def teardown_request(self, func):
        self.teardown_requests.append(func)

    def teardown_appcontext(self, func):
        self.teardown_appcontexts.append(func)


class InstallMiddlewaresTest:
    def test_install_no_middlewares(self):
        app = Application()
        result = utils.install_middlewares(app, "")

        assert result is False
        assert len(app.url_value_preprocessors) == 0
        assert len(app.before_requests) == 0
        assert len(app.context_processors) == 0
        assert len(app.after_requests) == 0
        assert len(app.teardown_requests) == 0
        assert len(app.teardown_appcontexts) == 0

    def test_install_all_callbacks(self):
        app = Application()

        class Middleware(BaseMiddleware):
            def url_value_preprocessor(self):
                pass

            def before_request(self):
                pass

            def context_processor(self):
                pass

            def after_request(self):
                pass

            def teardown_request(self):
                pass

            def teardown_appcontext(self):
                pass

        with patch("pcapi.flask_integration.utils._get_middleware", return_value=Middleware) as _get_mock:
            result = utils.install_middlewares(app, "Middleware")
            _get_mock.assert_called_once_with("Middleware")

        assert result is True
        assert len(app.url_value_preprocessors) == 1
        assert len(app.before_requests) == 1
        assert len(app.context_processors) == 1
        assert len(app.after_requests) == 1
        assert len(app.teardown_requests) == 1
        assert len(app.teardown_appcontexts) == 1

    def test_install_no_callbacks(self):
        app = Application()

        class Middleware(BaseMiddleware):
            pass

        with patch("pcapi.flask_integration.utils._get_middleware", return_value=Middleware) as _get_mock:
            result = utils.install_middlewares(app, "Middleware")
            _get_mock.assert_called_once_with("Middleware")

        assert result is True
        assert len(app.url_value_preprocessors) == 0
        assert len(app.before_requests) == 0
        assert len(app.context_processors) == 0
        assert len(app.after_requests) == 0
        assert len(app.teardown_requests) == 0
        assert len(app.teardown_appcontexts) == 0
