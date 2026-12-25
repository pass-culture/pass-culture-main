import logging
import typing
from functools import wraps

import flask
import spectree
from pydantic import RootModel
from spectree import Response as SpectreeResponse
from spectree.plugins.base import Context
from spectree.utils import get_multidict_items
from werkzeug.exceptions import BadRequest
from werkzeug.exceptions import UnsupportedMediaType

from pcapi.models.api_errors import ApiErrors
from pcapi.models.api_errors import resource_not_found_error
from pcapi.models.feature import FeatureToggle
from pcapi.routes.apis import api as default_api
from pcapi.routes.serialization import BaseModel
from pcapi.routes.serialization import HttpBodyModel

from .spec_tree import add_feature_flag


logger = logging.getLogger(__name__)


def make_json_response(
    content: BaseModel | HttpBodyModel | None,
    status_code: int,
    by_alias: bool,
    exclude_none: bool = False,
    headers: dict | None = None,
) -> flask.Response:
    """serializes model, creates JSON response with given status code"""
    if status_code == 204:
        return flask.make_response("", 204)

    if not content:
        raise ApiErrors({"configuration": "You need to provide a response body model if the status code is not 204"})

    json_content = content.json(exclude_none=exclude_none, by_alias=by_alias)

    response = flask.make_response(json_content, status_code, headers or {})
    response.mimetype = "application/json"
    return response


def _make_string_response(
    content: BaseModel | HttpBodyModel | None, status_code: int, headers: dict | None = None
) -> flask.Response:
    """serializes model, creates JSON response with given status code"""
    if status_code == 204:
        return flask.make_response("", 204)

    if not content:
        raise ApiErrors({"configuration": "You need to provide a response body model if the status code is not 204"})

    response = flask.make_response(content, status_code, headers or {})
    return response


def _fill_form() -> dict:
    """
    Inspired by spectree.plugins.werkzeug_utils -> fill_form
    This allow to merge the content of request.form and request.files in a single dict
    """
    req_data = get_multidict_items(flask.request.form)

    if flask.request.files:
        files_data = get_multidict_items(flask.request.files)  # type: ignore [arg-type]
        req_data.update(files_data)

    return req_data


FORM_MIMETYPES: typing.Final = frozenset(("application/x-www-form-urlencoded", "multipart/form-data"))


# When using this decorator, you should pass the following arguments when necessary:
# - query: the query parameters
# - body : the body of the request
# - form : the form data
# You should type these arguments as pydantic models.
def spectree_serialize(
    *,
    headers: type[BaseModel] | None = None,
    cookies: type[BaseModel] | None = None,
    response_model: type[BaseModel] | type[HttpBodyModel] | type[RootModel] | None = None,
    tags: typing.Sequence = (),
    before: typing.Callable | None = None,
    after: typing.Callable | None = None,
    response_by_alias: bool = True,
    exclude_none: bool = False,
    on_success_status: int = 200,
    on_empty_status: int | None = None,
    on_error_statuses: list[int] | None = None,
    api: spectree.SpecTree = default_api,
    json_format: bool = True,
    raw_response: bool = False,
    response_headers: dict[str, str] | None = None,
    resp: SpectreeResponse | None = None,
    deprecated: bool = False,
) -> typing.Callable[[typing.Any], typing.Any]:
    """A decorator that serialize/deserialize and validate input/output

    Args:
        cookies: Describes the cookies. Defaults to None.
        response_model: Describes the http response Model. Defaults to None.
        tags: list of tags’ string. Defaults to ().
        before: hook executed before the spectree validation. Defaults to None.
        after: hook executed after the spectree validation. Defaults to None.
        response_by_alias: whether or not the alias generator will be used. Defaults to True.
        exclude_none: whether or not to remove the none values. Defaults to False.
        on_success_status: status returned when the validation is a success. Defaults to 200.
        on_error_statuses: list of possible error statuses. Defaults to [].
        api: [description]. Defaults to default_api.
        json_format: JSON format response if true, else text format response. Defaults to True.
        raw_response: transmit the route response without touching it. Defaults to False.
        response_headers: a dict of headers to be added to the response. defaults to {}.
        resp: a Spectree.Response explicitly listing the possible responses.

    Returns:
        typing.Callable[[Any], typing.Any]: [description]
    """

    on_error_statuses = on_error_statuses or []
    response_headers = response_headers or {}
    on_empty_status = on_empty_status or on_success_status

    def decorate_validation(route: typing.Callable[..., typing.Any]) -> typing.Callable[[typing.Any], typing.Any]:
        route_body_model = route.__annotations__.get("body")
        route_query_model = route.__annotations__.get("query")
        route_form_model = route.__annotations__.get("form")

        if 403 not in on_error_statuses:
            on_error_statuses.append(403)

        response_codes = {f"HTTP_{on_success_status}": response_model} | {
            f"HTTP_{on_error_status}": None for on_error_status in on_error_statuses
        }

        if resp:
            spectree_response = resp
        else:
            spectree_response = SpectreeResponse(**response_codes)

        @wraps(route)
        @api.validate(
            after=after,
            before=before,
            cookies=cookies,
            deprecated=deprecated,
            form=route_form_model,
            headers=headers,
            json=route_body_model,
            query=route_query_model,
            resp=spectree_response,
            tags=tags,
        )
        def sync_validate(*args: typing.Any, **kwargs: typing.Any) -> flask.Response:
            # TODO (jcicurel-pass, 2026-12-07): check in which case the error logs happen in prod

            # the context is built by spectree, according to the request and the api.validate arguments: query, json, form, headers and cookies
            # each context attribute will be a Pydantic instance, which we pass as a kwarg to the route after some additional validation
            # the only way that the context is not set is when skip_validation is True in api.validate, which we do not use
            context: Context | None = getattr(flask.request, "context", None)

            # fill the "body" kwarg
            if route_body_model:
                try:
                    # spectree calls get_json(silent=True), we call the non-silent version to catch additional errors
                    flask.request.get_json()
                except UnsupportedMediaType:  # content type is not application/json
                    logger.exception("Unexpected error in spectree_serialize")
                    return flask.make_response('Please send a "Content-Type: application/json" HTTP header', 400)
                except BadRequest:  # json parsing error
                    logger.exception("Unexpected error in spectree_serialize")
                    raise

                if context is None or context.json is None:
                    logger.exception("Unexpected error in spectree_serialize")
                    raise BadRequest

                kwargs["body"] = context.json

            # fill the "query" kwarg
            if route_query_model:
                if context is None or context.query is None:
                    logger.exception("Unexpected error in spectree_serialize")
                    raise BadRequest

                # warning: in spectree, the model argument in get_multidict_items allows to check, for each multidict key, if the key corresponds to a list field
                # it does not work well in some cases so we still need to use ArgsAsListBeforeValidator in the pydantic models
                # when all pydantic models are migrated to v2 and spectree is bumped to v3, check whether we can remove ArgsAsListBeforeValidator
                kwargs["query"] = context.query

            # fill the "form" kwarg
            if route_form_model:
                if flask.request.mimetype not in FORM_MIMETYPES:
                    logger.exception("Unexpected error in spectree_serialize")
                    return flask.make_response(
                        'Please send a "Content-Type: application/x-www-form-urlencoded" HTTP header', 400
                    )

                if context is None or context.form is None:
                    logger.exception("Unexpected error in spectree_serialize")
                    raise BadRequest

                kwargs["form"] = context.form

            result = route(*args, **kwargs)

            if raw_response:
                return result

            if json_format:
                return make_json_response(
                    content=result,
                    status_code=on_success_status if result else on_empty_status,
                    by_alias=response_by_alias,
                    exclude_none=exclude_none,
                    headers=response_headers,
                )

            return _make_string_response(content=result, status_code=on_success_status, headers=response_headers)

        return sync_validate

    return decorate_validation


def feature_flag_required(feature_flag: FeatureToggle, show_in_openapi: bool = False) -> typing.Callable:
    """
    Decorator to link a route to a feature flag

    If the feature flag is not active :
        - calls to the route return a HTTP 404 response
        - the route does not appear in the openapi.json generated by spectree if show_in_openapi is False
    """

    def route_decorator(route_function: typing.Callable) -> typing.Callable:
        if not show_in_openapi:
            add_feature_flag(route_function, feature_flag=feature_flag)

        @wraps(route_function)
        def wrapper(*args: typing.Any, **kwds: typing.Any) -> flask.Response:
            if not feature_flag.is_active():
                raise resource_not_found_error()

            return route_function(*args, **kwds)

        return wrapper

    return route_decorator
