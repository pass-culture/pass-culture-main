from pcapi import settings
from pcapi.connectors.recommendations.backends.base import RecommendationBaseBackend
from pcapi.utils import module_loading


# `RECOMMENDATION_BACKEND` is shared with the legacy `pcapi.connectors.recommendation` module (still used by the
# Brevo routes), and its value is set by the infrastructure: only its class name is used here, to load the backend
# of this package.
# TODO: point the setting to this package once the legacy module is removed.
BACKENDS = {
    "HttpBackend": "pcapi.connectors.recommendations.backends.http.HttpBackend",
    "LocalBackend": "pcapi.connectors.recommendations.backends.local.LocalBackend",
    "TestingBackend": "pcapi.connectors.recommendations.backends.testing.TestingBackend",
}


def get_recommandation_backend() -> "RecommendationBaseBackend":
    backend_name = settings.RECOMMENDATION_BACKEND.rsplit(".", 1)[-1]
    backend_class = module_loading.import_string(BACKENDS[backend_name])
    return backend_class()
