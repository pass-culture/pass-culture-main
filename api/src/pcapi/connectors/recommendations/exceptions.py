from pcapi.core.core_exception import CoreException


class RecommendationException(CoreException):
    def __init__(self, errors: dict | None = None):
        super().__init__(errors)
        # `CoreException` defaults to `{<class name>: [""]}`, which the routes would forward to the client
        self.errors = errors or {}


class ApiValidationException(RecommendationException):
    code = "RECOMMENDATION_API_VALIDATION"


class ApiException(RecommendationException):
    code = "RECOMMENDATION_API_ERROR"


class ApiTimeoutException(RecommendationException):
    code = "RECOMMENDATION_API_TIMEOUT"
