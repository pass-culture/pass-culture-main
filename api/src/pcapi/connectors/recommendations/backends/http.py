import logging
import warnings

from urllib3.exceptions import InsecureRequestWarning

from pcapi import settings
from pcapi.connectors.recommendations import models
from pcapi.connectors.recommendations.backends.base import RecommendationBaseBackend
from pcapi.connectors.recommendations.constants import TOP_ARTISTS_CATEGORIES
from pcapi.connectors.recommendations.exceptions import ApiException
from pcapi.connectors.recommendations.exceptions import ApiTimeoutException
from pcapi.connectors.recommendations.exceptions import ApiValidationException
from pcapi.core.users import models as users_models
from pcapi.utils import requests


logger = logging.getLogger(__name__)


class HttpBackend(RecommendationBaseBackend):
    def _request(self, method: str, path: str, params: dict, body: dict | None = None) -> dict | None:
        headers = {"X-API-Key": settings.RECOMMENDATION_API_AUTHENTICATION_TOKEN}
        url = "/".join((settings.RECOMMENDATION_API_URL.rstrip("/"), path.lstrip("/")))

        # Calls to recommendation api are made with `verify=False` because:
        # The certificates are google-managed and seen as self-signed.
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", InsecureRequestWarning)
                if method == "get":
                    # nosemgrep: python.requests.security.disabled-cert-validation.disabled-cert-validation
                    response = requests.get(
                        url,
                        params=params,
                        headers=headers,
                        disable_synchronous_retry=True,
                        verify=False,
                        log_info=False,
                    )
                elif method == "post":
                    # nosemgrep: python.requests.security.disabled-cert-validation.disabled-cert-validation
                    response = requests.post(
                        url,
                        params=params,
                        json=body,
                        headers=headers,
                        disable_synchronous_retry=True,
                        verify=False,
                        log_info=False,
                    )
                else:
                    raise ValueError(f"Unexpected method: {method}")

            response.raise_for_status()

        except requests.exceptions.Timeout:
            raise ApiTimeoutException()

        except requests.exceptions.RequestException as exc:
            logger.info("Got error from Recommendation API", extra={"exc": str(exc)}, exc_info=True)
            errors = {}
            if exc.response is not None:  # only set on HTTP errors, not on connection errors
                errors = {
                    "api_error": exc.response.text,
                    "api_status_code": exc.response.status_code,
                }
            raise ApiException(errors) from exc

        if not response.content:
            return None

        return response.json()

    def get_similar_offers(
        self,
        offer_id: int,
        user: users_models.User | None = None,
        params: dict | None = None,
    ) -> models.SimilarOffersResponse | None:
        path = f"/similar_offers/{offer_id}"
        params = {**(params or {}), "user_id": str(user.id) if user else None}
        data = self._request(
            "get",
            path,
            params=params,
        )

        if data is None:
            return None

        return models.SimilarOffersResponse.model_validate(data)

    def get_similar_artists(
        self,
        artist_id: str,
        params: dict | None = None,
    ) -> models.SimilarArtistsResponse | None:
        path = f"/similar_artists/{artist_id}"
        data = self._request(
            "get",
            path,
            params=params or {},
        )

        if data is None:
            return None

        return models.SimilarArtistsResponse.model_validate(data)

    def get_playlist(
        self,
        user: users_models.User,
        params: dict | None = None,
        body: dict | None = None,
    ) -> models.PlaylistResponse | None:
        path = f"/playlist_recommendation/{user.id}"
        data = self._request(
            "post",
            path,
            params=params or {},
            body=body or {},
        )

        if data is None:
            return None

        return models.PlaylistResponse.model_validate(data)

    def get_top_artists_playlist(
        self,
        search_group_name: str,
    ) -> models.TopArtistsPlaylistResponse | None:
        name = search_group_name.upper()

        if name not in TOP_ARTISTS_CATEGORIES:
            raise ApiValidationException

        path = f"/playlist_top_artists/{name}"
        data = self._request(
            "get",
            path,
            params={},
        )

        if data is None:
            return None

        return models.TopArtistsPlaylistResponse.model_validate(data)

    def get_offer_page_playlists(
        self,
        offer_id: int,
        user: users_models.User | None = None,
        params: dict | None = None,
    ) -> models.OfferPagePlaylistResponse | None:
        path = f"/offer_page_playlists/{offer_id}"
        params = {**(params or {}), "user_id": str(user.id) if user else None}
        data = self._request(
            "get",
            path,
            params=params,
        )

        if data is None:
            return None

        return models.OfferPagePlaylistResponse.model_validate(data)
