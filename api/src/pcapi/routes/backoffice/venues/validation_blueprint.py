import datetime
from functools import partial

import sqlalchemy.orm as sa_orm
from flask import render_template
from flask import request
from flask import url_for
from werkzeug.exceptions import NotFound

from pcapi.core.offerers import constants as offerers_constants
from pcapi.core.offerers import models as offerers_models
from pcapi.core.permissions import models as perm_models
from pcapi.models.feature import FeatureToggle
from pcapi.routes.backoffice import autocomplete
from pcapi.routes.backoffice import blueprint as backoffice_blueprint
from pcapi.routes.backoffice.utils import request as request_utils
from pcapi.routes.backoffice.utils import response as response_utils
from pcapi.routes.backoffice.utils import search as search_utils
from pcapi.utils import date as date_utils
from pcapi.utils.transaction_manager import mark_transaction_as_invalid

from . import forms as venue_forms
from . import validation_repository


venue_validation_blueprint = backoffice_blueprint.child_backoffice_blueprint(
    "venues_validation",
    __name__,
    url_prefix="/pro/venue/validation",
    permission=perm_models.Permissions.READ_PRO_ENTITY,
)


def _filter_homologation_tags(tags: list[offerers_models.OffererTag]) -> list[offerers_models.OffererTag]:
    return [
        tag for tag in tags if offerers_constants.HOMOLOGATION_TAG_CATEGORY_NAME in [cat.name for cat in tag.categories]
    ]


def _redirect_after_venue_validation_action() -> response_utils.BackofficeResponse:
    return request_utils.safe_redirect_back(request, url_for("backoffice.venues_validation.list_venues_to_validate"))


def _render_venues_to_validate(venues_id: list[int]) -> response_utils.BackofficeResponse:
    items = validation_repository.list_venues_to_validate(venues_id=venues_id)
    return render_template(
        "venue/validation_rows.html",
        items=items,
    )


@venue_validation_blueprint.route("", methods=["GET"])
def list_venues_to_validate() -> response_utils.BackofficeResponse:
    if not FeatureToggle.WIP_VALIDATE_VENUES.is_active():
        raise NotFound()

    form = venue_forms.VenueValidationListForm(formdata=request_utils.get_query_params())
    if not form.validate():
        mark_transaction_as_invalid()
        return render_template("venue/validation.html", rows=[], form=form), 400

    if not form.status.data:
        form.status.data = [offerers_models.VenueValidationStatus.PENDING.value]

    venues = validation_repository.list_venues_to_validate(
        q=form.q.data,
        regions=form.regions.data,
        tags=form.tags.data,
        status=form.status.data,
        ae_documents_received=form.ae_documents_received.data,
        last_instructor_ids=form.instructors.data,
        dms_adage_status=form.dms_adage_status.data,
        from_datetime=date_utils.date_to_localized_datetime(form.from_date.data, datetime.datetime.min.time()),
        to_datetime=date_utils.date_to_localized_datetime(form.to_date.data, datetime.datetime.max.time()),
    )

    sorted_venues: sa_orm.Query = venues.order_by(
        getattr(getattr(offerers_models.Venue, form.sort.data), form.order.data)()
    )

    paginated_venues = search_utils.paginate(
        query=sorted_venues,
        page=int(form.data["page"]),
        per_page=int(form.data["limit"]),
    )

    form_url = partial(url_for, ".list_venues_to_validate", **form.raw_data)
    next_pages_urls = search_utils.pagination_links(form_url, int(form.data["page"]), paginated_venues.pages)

    date_created_sort_url = form_url(
        sort="dateCreated", order="desc" if form.sort.data == "dateCreated" and form.order.data == "asc" else "asc"
    )

    form.page.data = 1  # Reset to first page when form is submitted ("Appliquer" clicked)

    autocomplete.prefill_bo_users_choices(form.instructors)
    return render_template(
        "venue/validation.html",
        rows=paginated_venues,
        form=form,
        next_pages_urls=next_pages_urls,
        date_created_sort_url=date_created_sort_url,
    )
