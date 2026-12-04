import enum
import logging
import re
import typing

import sqlalchemy as sa
import sqlalchemy.orm as sa_orm
from flask import flash
from flask import redirect
from flask import render_template
from flask import request
from flask import url_for
from flask_login import current_user
from markupsafe import Markup
from markupsafe import escape
from werkzeug.datastructures import MultiDict
from werkzeug.exceptions import NotFound

from pcapi.core.educational import exceptions as educational_exceptions
from pcapi.core.educational import models as educational_models
from pcapi.core.educational import repository as educational_repository
from pcapi.core.educational.adage import client as adage_client
from pcapi.core.educational.api import offer as educational_offer_api
from pcapi.core.educational.schemas import AdageCollectiveOffer
from pcapi.core.finance import api as finance_api
from pcapi.core.finance import exceptions as finance_exceptions
from pcapi.core.finance import models as finance_models
from pcapi.core.geography import models as geography_models
from pcapi.core.mails import transactional as transactional_mails
from pcapi.core.offerers import constants as offerers_constants
from pcapi.core.offerers import models as offerers_models
from pcapi.core.offers import models as offers_models
from pcapi.core.permissions import models as perm_models
from pcapi.core.providers import models as providers_models
from pcapi.core.users import models as users_models
from pcapi.models import db
from pcapi.models import offer_mixin
from pcapi.routes.backoffice import blueprint as backoffice_blueprint
from pcapi.routes.backoffice import filters as template_filters
from pcapi.routes.backoffice.bookings import forms as booking_forms
from pcapi.routes.backoffice.collective_offers import forms
from pcapi.routes.backoffice.finance import validation as finance_validation
from pcapi.routes.backoffice.forms import empty as empty_forms
from pcapi.routes.backoffice.pro.utils import get_connect_as
from pcapi.routes.backoffice.utils import access_control
from pcapi.routes.backoffice.utils import advanced_search
from pcapi.routes.backoffice.utils import request as request_utils
from pcapi.routes.backoffice.utils import response as response_utils
from pcapi.routes.backoffice.utils import search as search_utils
from pcapi.routes.backoffice.utils.details_actions import DetailsActions
from pcapi.routes.serialization.collective_history_serialize import CollectiveOfferHistory
from pcapi.routes.serialization.collective_history_serialize import get_collective_offer_history
from pcapi.utils import date as date_utils
from pcapi.utils import regions as regions_utils
from pcapi.utils import urls
from pcapi.utils.transaction_manager import atomic
from pcapi.utils.transaction_manager import mark_transaction_as_invalid


logger = logging.getLogger(__name__)

blueprint = backoffice_blueprint.child_backoffice_blueprint(
    "collective_offer",
    __name__,
    url_prefix="/pro/collective-offer",
    permission=perm_models.Permissions.READ_OFFERS,
)


aliased_stock = sa_orm.aliased(educational_models.CollectiveStock)


def _filter_collective_offer_status_query_modifier(query: sa_orm.Query, statuses: typing.Iterable[str]) -> sa_orm.Query:
    # as a collective offer status is a computed property (without a hybrid expression), we cannot simply filter on this field
    # instead we modify the query to apply filters depending on the required status values, as in PC Pro
    return educational_repository.filter_collective_offers_by_statuses(
        query=query,
        statuses=[educational_models.CollectiveOfferDisplayedStatus(s) for s in statuses],
    )


# this should be in sync with the status field in forms
collective_offer_status_choices = [
    status.name
    for status in educational_models.CollectiveOfferDisplayedStatus
    if status != educational_models.CollectiveOfferDisplayedStatus.HIDDEN
]

SEARCH_FIELD_TO_PYTHON: dict[str, dict[str, typing.Any]] = {
    "FORMATS": {
        "field": "formats",
        "column": educational_models.CollectiveOffer.formats,
    },
    "INSTITUTION": {
        "field": "institution",
        "column": educational_models.CollectiveOffer.institutionId,
    },
    "INSTITUTION_DEPT": {
        "field": "department",
        "inner_join": "institution",
        "column": sa.func.postal_code_to_department_code(educational_models.EducationalInstitution.postalCode),
    },
    "CREATION_DATE": {
        "field": "date",
        "column": educational_models.CollectiveOffer.dateCreated,
    },
    "DEPARTMENT": {
        "field": "department",
        "column": geography_models.Address.departmentCode,
        "inner_join": "address",
    },
    "REGION": {
        "field": "region",
        "column": geography_models.Address.departmentCode,
        "inner_join": "address",
        "special": regions_utils.get_department_codes_for_regions,
    },
    "EVENT_DATE": {
        "field": "date",
        "column": aliased_stock.startDatetime,
        "inner_join": "stock",
    },
    "BOOKING_LIMIT_DATE": {
        "field": "date",
        "column": aliased_stock.bookingLimitDatetime,
        "inner_join": "stock",
    },
    "ID": {
        "field": "string",
        "column": educational_models.CollectiveOffer.id,
        "special": lambda q: [int(id_) for id_ in re.findall(r"\d+", q or "")],
    },
    "NAME": {
        "field": "string",
        "column": educational_models.CollectiveOffer.name,
    },
    "INSTRUCTOR": {
        "field": "instructor",
        "column": users_models.User.id,
        "inner_join": "instructor",
        "outer_join": "collective_offer_instructor",
        "outer_join_column": educational_models.CollectiveOfferInstructor.collectiveOfferId,
        "custom_filters": {
            "NOT_IN": lambda values: (
                sa.exists()
                .where(
                    sa.and_(
                        educational_models.CollectiveOfferInstructor.collectiveOfferId
                        == educational_models.CollectiveOffer.id,
                        educational_models.CollectiveOfferInstructor.instructorId.in_(values),
                    )
                )
                .is_(False)
            )
        },
    },
    "OFFERER": {
        "field": "offerer",
        "column": offerers_models.Venue.managingOffererId,
        "inner_join": "venue",
    },
    "STATUS": {
        "field": "status",
        "query_modifier": {
            "function": _filter_collective_offer_status_query_modifier,
            "choices": collective_offer_status_choices,
        },
    },
    "VENUE": {
        "field": "venue",
        "column": educational_models.CollectiveOffer.venueId,
    },
    "VALIDATED_OFFERER": {
        "field": "boolean",
        "special": lambda x: x == "true",
        "column": offerers_models.Offerer.isValidated,
        "inner_join": "offerer",
    },
    "VALIDATION": {"field": "validation", "column": educational_models.CollectiveOffer.validation},
    "PRICE": {
        "field": "price",
        "column": aliased_stock.price,
        "inner_join": "stock",
    },
    "SYNCHRONIZED": {
        "field": "boolean",
        "special": lambda x: x != "true",
        "column": educational_models.CollectiveOffer.providerId,
    },
    "MINISTRY": {
        "field": "ministry",
        "column": educational_models.EducationalDeposit.ministry,
        "inner_join": "deposit",
    },
    "MEG": {
        "field": "boolean",
        "special": lambda x: x == "true",
        "custom_filters_inner_joins": {  # "inner_join" would not be applied with custom filter
            "NULLABLE": ["institution", "stock"]
        },
        "custom_filters": {
            "NULLABLE": lambda value: (
                sa.exists()
                .where(
                    sa.and_(
                        educational_models.EducationalInstitutionProgramAssociation.institutionId
                        == educational_models.EducationalInstitution.id,
                        educational_models.EducationalInstitutionProgram.id
                        == educational_models.EducationalInstitutionProgramAssociation.programId,
                        educational_models.EducationalInstitutionProgramAssociation.timespan.contains(
                            educational_models.CollectiveStock.startDatetime
                        ),
                        educational_models.EducationalInstitutionProgram.name
                        == educational_models.PROGRAM_MARSEILLE_EN_GRAND,
                    )
                )
                .correlate(educational_models.EducationalInstitution)
                .is_(value)
            )
        },
    },
    "TOP_ACTEUR": {
        "field": "boolean",
        "special": lambda x: x == "true",
        "custom_filters_inner_joins": {  # "inner_join" would not be applied with custom filter
            "NULLABLE": ["venue"]
        },
        "custom_filters": {
            "NULLABLE": lambda value: (
                sa.exists()
                .where(
                    sa.and_(
                        offerers_models.OffererTagMapping.offererId == offerers_models.Venue.managingOffererId,
                        offerers_models.OffererTagMapping.tagId == offerers_models.OffererTag.id,
                        offerers_models.OffererTag.name == offerers_constants.TOP_ACTEUR_TAG_NAME,
                    )
                )
                .correlate(offerers_models.Venue)
                .is_(value)
            )
        },
    },
}


COLLECTIVE_OFFER_STATUS_DISPLAY = {
    educational_models.CollectiveOfferDisplayedStatus.PUBLISHED: {
        "icon": "check-circle",
        "status": "success",
        "text": "Offre publiée",
    },
    educational_models.CollectiveOfferDisplayedStatus.UNDER_REVIEW: {
        "icon": "eye",
        "status": "disabled",
        "text": "Offre en revue",
    },
    educational_models.CollectiveOfferDisplayedStatus.REJECTED: {
        "icon": "x-circle",
        "status": "error",
        "text": "Offre rejetée",
    },
    educational_models.CollectiveOfferDisplayedStatus.PREBOOKED: {
        "icon": "check-circle",
        "status": "success",
        "text": "Offre préréservée",
    },
    educational_models.CollectiveOfferDisplayedStatus.BOOKED: {
        "icon": "check-circle",
        "status": "success",
        "text": "Offre réservée",
    },
    educational_models.CollectiveOfferDisplayedStatus.HIDDEN: {
        "icon": "eye-slash",
        "status": "disabled",
        "text": "Offre cachée",
    },
    educational_models.CollectiveOfferDisplayedStatus.EXPIRED: {
        "icon": "clock-history",
        "status": "disabled",
        "text": "Offre expirée",
    },
    educational_models.CollectiveOfferDisplayedStatus.ENDED: {
        "icon": "check-circle",
        "status": "success",
        "text": "Offre terminée",
    },
    educational_models.CollectiveOfferDisplayedStatus.CANCELLED: {
        "icon": "x-circle",
        "status": "error",
        "text": "Offre annulée",
    },
    educational_models.CollectiveOfferDisplayedStatus.REIMBURSED: {
        "icon": "check-circle",
        "status": "success",
        "text": "Offre remboursée",
    },
    educational_models.CollectiveOfferDisplayedStatus.ARCHIVED: {
        "icon": "archive",
        "status": "disabled",
        "text": "Offre archivée",
    },
    educational_models.CollectiveOfferDisplayedStatus.DRAFT: {
        "icon": "pencil-square",
        "status": "disabled",
        "text": "Offre brouillon",
    },
}


class CollectiveOfferDetailsActionType(enum.StrEnum):
    CANCEL_BOOKING = enum.auto()
    VALIDATE_BOOKING = enum.auto()
    VALIDATE_OFFER = enum.auto()
    REJECT_OFFER = enum.auto()
    SET_OFFER_INSTRUCTOR = enum.auto()
    CREATE_COMMERCIAL_GESTURE = enum.auto()
    CREATE_OVERPAYMENT = enum.auto()
    ADJUST_PRICE = enum.auto()
    MOVE_OFFER = enum.auto()


def _get_educational_year_subquery(
    stock_class: type[educational_models.CollectiveStock],
) -> sa.sql.selectable.ScalarSelect:
    return (
        sa.select(educational_models.EducationalYear.adageId)
        .filter(
            stock_class.startDatetime.between(
                educational_models.EducationalYear.beginningDate,
                educational_models.EducationalYear.expirationDate,
            )
        )
        # Final deposit when set, temporary deposit otherwise
        .order_by(sa.desc(educational_models.EducationalDeposit.isFinal))
        .limit(1)
        .correlate(stock_class)
        .scalar_subquery()
    )


JOIN_DICT: dict[str, list[dict[str, typing.Any]]] = {
    "stock": [
        {
            "name": "stock",
            "args": (
                aliased_stock,
                educational_models.CollectiveOffer.collectiveStock,
            ),
        },
    ],
    "address": [
        {
            "name": "offerer_address",
            "args": (offerers_models.OffererAddress, educational_models.CollectiveOffer.offererAddress),
        },
        {
            "name": "address",
            "args": (geography_models.Address, offerers_models.OffererAddress.address),
        },
    ],
    "instructor": [
        {
            "name": "instructor",
            "args": (users_models.User, educational_models.CollectiveOffer.instructor),
        },
    ],
    "venue": [
        {
            "name": "venue",
            "args": (offerers_models.Venue, educational_models.CollectiveOffer.venue),
        },
    ],
    "offerer": [
        {
            "name": "venue",
            "args": (offerers_models.Venue, educational_models.CollectiveOffer.venue),
        },
        {
            "name": "offerer",
            "args": (offerers_models.Offerer, offerers_models.Venue.managingOfferer),
        },
    ],
    "institution": [
        {
            "name": "institution",
            "args": (educational_models.EducationalInstitution, educational_models.CollectiveOffer.institution),
        },
    ],
    "deposit": [
        {
            "name": "stock",
            "args": (
                aliased_stock,
                educational_models.CollectiveOffer.collectiveStock,
            ),
        },
        {
            "name": "institution",
            "args": (educational_models.EducationalInstitution, educational_models.CollectiveOffer.institution),
        },
        {
            "name": "deposit",
            "args": (
                educational_models.EducationalDeposit,
                sa.and_(
                    educational_models.EducationalDeposit.educationalInstitutionId
                    == educational_models.EducationalInstitution.id,
                    educational_models.EducationalDeposit.educationalYearId
                    == _get_educational_year_subquery(aliased_stock),
                ),
            ),
        },
    ],
}


def _render_collective_offers(collective_offers_ids: list[int] | None = None) -> response_utils.BackofficeResponse:
    rows = []
    if collective_offers_ids:
        rows = _get_collective_offers(collective_offers_ids=collective_offers_ids).all()

    connect_as = {}
    for row in rows:
        connect_as[row.CollectiveOffer.id] = get_connect_as(
            object_type="collective_offer",
            object_id=row.CollectiveOffer.id,
            pc_pro_path=urls.build_pc_pro_offer_path(row.CollectiveOffer),
        )

    return render_template(
        "collective_offer/list_rows.html",
        connect_as=connect_as,
        rows=rows,
    )


def _get_collective_offer_ids_query(form: forms.GetCollectiveOfferAdvancedSearchForm) -> sa_orm.Query:
    base_query, _, _, warnings = advanced_search.generate_search_query(
        query=db.session.query(educational_models.CollectiveOffer.id),
        search_parameters=form.search.data,
        fields_definition=SEARCH_FIELD_TO_PYTHON,
        joins_definition=JOIN_DICT,
        subqueries_definition={},
    )
    for warning in warnings:
        flash(escape(warning), "warning")

    if form.sort.data:
        base_query = base_query.order_by(
            getattr(getattr(educational_models.CollectiveOffer, form.sort.data), form.order.data)()
        )

    # +1 to check if there are more results than requested
    return base_query.limit(form.limit.data + 1)


def _get_collective_offers(
    *,
    filter_query: sa_orm.Query | None = None,
    collective_offers_ids: list[int] | None = None,
) -> sa_orm.Query:
    institution_info_subquery = (
        sa.select(
            sa.func.jsonb_build_object(
                "ministry",
                educational_models.EducationalDeposit.ministry,
                "educational_programs",
                sa.func.array_agg(educational_models.EducationalInstitutionProgram.label),
                "educational_year",
                educational_models.EducationalYear.displayed_year,
            )
        )
        .select_from(educational_models.EducationalDeposit)
        .filter(
            educational_models.EducationalDeposit.educationalInstitutionId
            == educational_models.EducationalInstitution.id,
            educational_models.EducationalDeposit.educationalYearId
            == _get_educational_year_subquery(educational_models.CollectiveStock),
        )
        .outerjoin(
            educational_models.EducationalYear,
            educational_models.EducationalYear.adageId == educational_models.EducationalDeposit.educationalYearId,
        )
        .outerjoin(
            educational_models.EducationalInstitutionProgramAssociation,
            sa.and_(
                educational_models.EducationalInstitutionProgramAssociation.institutionId
                == educational_models.EducationalInstitution.id,
                educational_models.EducationalInstitutionProgramAssociation.timespan.contains(
                    educational_models.CollectiveStock.startDatetime
                ),
            ),
        )
        .outerjoin(educational_models.EducationalInstitutionProgramAssociation.program)
        .group_by(educational_models.EducationalDeposit.ministry, educational_models.EducationalYear.displayed_year)
        .correlate(educational_models.EducationalInstitution, educational_models.CollectiveStock)
        .scalar_subquery()
    )

    if access_control.has_current_user_permission(perm_models.Permissions.PRO_FRAUD_ACTIONS):
        # Subqueries avoid too many joins, which would make the query planner decide to seq scan tables.

        # Aggregate validation rules as an array of names returned in a single row
        rules_subquery = (
            sa.select(sa.func.array_agg(offers_models.OfferValidationRule.name))
            .select_from(offers_models.OfferValidationRule)
            .join(educational_models.ValidationRuleCollectiveOfferLink)
            .filter(
                educational_models.ValidationRuleCollectiveOfferLink.collectiveOfferId
                == educational_models.CollectiveOffer.id
            )
            .correlate(educational_models.CollectiveOffer)
            .scalar_subquery()
        )

        # build an object which can be read by jinja macro as if it was the Offerer
        aliased_offerer = sa_orm.aliased(offerers_models.Offerer)
        offerer_badges_subquery = (
            sa.select(
                sa.func.jsonb_build_object(
                    "confidenceLevel",
                    offerers_models.OffererConfidenceRule.confidenceLevel,
                    "isTopActeur",
                    aliased_offerer.is_top_acteur,
                )
            )
            .select_from(aliased_offerer)
            .outerjoin(offerers_models.OffererConfidenceRule)
            .filter(aliased_offerer.id == offerers_models.Offerer.id)
            .correlate(offerers_models.Offerer)
        )

        # build an object which can be read by jinja macro as if it was the Venue
        venue_badges_subquery = (
            sa.select(
                sa.func.jsonb_build_object("confidenceLevel", offerers_models.OffererConfidenceRule.confidenceLevel)
            )
            .select_from(offerers_models.OffererConfidenceRule)
            .filter(offerers_models.OffererConfidenceRule.venueId == offerers_models.Venue.id)
            .correlate(offerers_models.Venue)
        )

        entities: tuple = (
            educational_models.CollectiveOffer,
            rules_subquery.label("rules"),
            institution_info_subquery.label("institution_info"),
            offerer_badges_subquery.label("offerer_badges"),
            venue_badges_subquery.label("venue_badges"),
        )
    else:
        entities = (
            educational_models.CollectiveOffer,
            institution_info_subquery.label("institution_info"),
        )

    query = db.session.query(*entities)

    if filter_query:
        # Too many joins (above from_collapse_limit) make the query planner join everything with Seq Scan without filter
        # and execute the subquery separately. Using a CTE forces filtering first (even if inlined as a subquery), then
        # joining everything using Index Scans.
        cte = filter_query.cte()
        query = query.select_from(cte).join(
            educational_models.CollectiveOffer, educational_models.CollectiveOffer.id == cte.c.id
        )

    if collective_offers_ids:
        query = query.filter(educational_models.CollectiveOffer.id.in_(collective_offers_ids))

    query = (
        query.join(offerers_models.Venue)
        .join(offerers_models.Offerer)
        .outerjoin(educational_models.CollectiveOffer.collectiveStock)
        .outerjoin(educational_models.CollectiveOffer.institution)
        .options(
            sa_orm.load_only(
                educational_models.CollectiveOffer.id,
                educational_models.CollectiveOffer.name,
                educational_models.CollectiveOffer.dateCreated,
                educational_models.CollectiveOffer.validation,
                educational_models.CollectiveOffer.formats,
                educational_models.CollectiveOffer.authorId,
                educational_models.CollectiveOffer.rejectionReason,
                educational_models.CollectiveOffer.providerId,
                educational_models.CollectiveOffer.isActive,
                educational_models.CollectiveOffer.dateArchived,
                educational_models.CollectiveOffer.venueId,
            ),
            sa_orm.contains_eager(educational_models.CollectiveOffer.collectiveStock).options(
                sa_orm.load_only(
                    educational_models.CollectiveStock.startDatetime,
                    educational_models.CollectiveStock.endDatetime,
                    educational_models.CollectiveStock.bookingLimitDatetime,
                    educational_models.CollectiveStock.price,
                ),
                # bookings are needed to compute displayedStatus
                sa_orm.selectinload(educational_models.CollectiveStock.collectiveBookings).load_only(
                    educational_models.CollectiveBooking.dateCreated,
                    educational_models.CollectiveBooking.status,
                    educational_models.CollectiveBooking.cancellationReason,
                ),
            ),
            sa_orm.contains_eager(educational_models.CollectiveOffer.venue).options(
                sa_orm.load_only(
                    offerers_models.Venue.managingOffererId,
                    offerers_models.Venue.isSoftDeleted,
                    offerers_models.Venue.name,
                    offerers_models.Venue.publicName,
                ),
                sa_orm.contains_eager(offerers_models.Venue.managingOfferer).options(
                    sa_orm.load_only(
                        offerers_models.Offerer.name,
                        # needed to check if stock is bookable and compute initial/remaining stock:
                        offerers_models.Offerer.isActive,
                        offerers_models.Offerer.validationStatus,
                    ),
                ),
            ),
            sa_orm.contains_eager(educational_models.CollectiveOffer.institution).load_only(
                educational_models.EducationalInstitution.name,
                educational_models.EducationalInstitution.institutionId,
                educational_models.EducationalInstitution.institutionType,
                educational_models.EducationalInstitution.city,
            ),
            sa_orm.joinedload(educational_models.CollectiveOffer.author).load_only(
                users_models.User.id,
                users_models.User.firstName,
                users_models.User.lastName,
            ),
            sa_orm.joinedload(educational_models.CollectiveOffer.instructor).load_only(
                users_models.User.id,
                users_models.User.firstName,
                users_models.User.lastName,
                users_models.User.email,
            ),
            sa_orm.selectinload(educational_models.CollectiveOffer.provider).load_only(
                providers_models.Provider.name,
            ),
        )
    )

    return query


@blueprint.route("", methods=["GET"])
def list_collective_offers() -> response_utils.BackofficeResponse:
    form = forms.GetCollectiveOfferAdvancedSearchForm(formdata=request_utils.get_query_params())
    if not form.validate():
        return render_template("collective_offer/list.html", rows=[], form=form), 400

    if form.is_empty():
        form_data = MultiDict(request_utils.get_query_params())
        form_data.update({"search-0-search_field": "ID", "search-0-operator": "IN"})
        form = forms.GetCollectiveOfferAdvancedSearchForm(formdata=form_data)
        return render_template("collective_offer/list.html", rows=[], form=form)

    query = _get_collective_offers(filter_query=_get_collective_offer_ids_query(form))
    if form.sort.data:
        order = form.order.data or "desc"
        query = query.order_by(getattr(getattr(educational_models.CollectiveOffer, form.sort.data), order)())
    rows = search_utils.limit_rows(query.all(), form.limit.data)

    connect_as = {}
    for row in rows:
        connect_as[row.CollectiveOffer.id] = get_connect_as(
            object_type="collective_offer",
            object_id=row.CollectiveOffer.id,
            pc_pro_path=urls.build_pc_pro_offer_path(row.CollectiveOffer),
        )

    return render_template(
        "collective_offer/list.html",
        connect_as=connect_as,
        rows=rows,
        form=form,
        date_created_sort_url=(
            form.get_sort_link_with_search_data(".list_collective_offers") if form.sort.data else None
        ),
    )


@blueprint.route("/<int:collective_offer_id>/validate", methods=["GET"])
@access_control.permission_required(perm_models.Permissions.PRO_FRAUD_ACTIONS)
def get_validate_collective_offer_form(collective_offer_id: int) -> response_utils.BackofficeResponse:
    collective_offer = (
        db.session.query(educational_models.CollectiveOffer).filter_by(id=collective_offer_id).one_or_none()
    )
    if not collective_offer:
        raise NotFound()

    form = empty_forms.EmptyForm()

    kwargs = {
        "form": form,
        "dst": url_for(
            "backoffice.collective_offer.validate_collective_offer",
            collective_offer_id=collective_offer.id,
        ),
        "div_id": f"validate-collective-offer-modal-{collective_offer.id}",
        "title": f"Validation de l'offre {collective_offer.name}",
        "button_text": "Valider l'offre",
        "ajax_submit": request_utils.is_request_from_htmx(),
    }

    if kwargs["ajax_submit"]:
        kwargs["target_id"] = f"#collective-offer-row-{collective_offer_id}"

    return render_template(
        "components/dynamic/modal_form.html",
        **kwargs,
    )


@blueprint.route("/<int:collective_offer_id>/validate", methods=["POST"])
@access_control.permission_required(perm_models.Permissions.PRO_FRAUD_ACTIONS)
def validate_collective_offer(collective_offer_id: int) -> response_utils.BackofficeResponse:
    _batch_validate_or_reject_collective_offers(offer_mixin.OfferValidationStatus.APPROVED, [collective_offer_id])
    if request_utils.is_request_from_htmx():
        return _render_collective_offers([collective_offer_id])
    return request_utils.safe_redirect_back(request, url_for("backoffice.collective_offer.list_collective_offers"))


def _batch_validate_or_reject_collective_offers(
    validation: offer_mixin.OfferValidationStatus,
    collective_offer_ids: list[int],
    reason: educational_models.CollectiveOfferRejectionReason | None = None,
) -> bool:
    collective_offers = (
        db.session.query(educational_models.CollectiveOffer)
        .filter(
            educational_models.CollectiveOffer.id.in_(collective_offer_ids),
            educational_models.CollectiveOffer.validation == offer_mixin.OfferValidationStatus.PENDING,
        )
        .all()
    )

    if len(collective_offer_ids) != len(collective_offers):
        flash(
            (
                "Seules les offres collectives en attente peuvent être validées"
                if validation is offer_mixin.OfferValidationStatus.APPROVED
                else "Seules les offres collectives en attente peuvent être rejetées"
            ),
            "warning",
        )
        return False

    collective_offer_update_succeed_ids: list[int] = []
    collective_offer_update_failed_ids: list[int] = []

    for collective_offer in collective_offers:
        with atomic():
            collective_offer_id = collective_offer.id
            old_validation_status = collective_offer.validation
            new_validation_status = validation
            collective_offer.validation = new_validation_status
            collective_offer.lastValidationDate = date_utils.get_naive_utc_now()
            collective_offer.lastValidationType = offer_mixin.OfferValidationType.MANUAL
            collective_offer.lastValidationAuthorUserId = current_user.id
            collective_offer.instructor = None

            if validation is offer_mixin.OfferValidationStatus.APPROVED:
                collective_offer.isActive = True
                collective_offer.rejectionReason = None
            else:
                collective_offer.rejectionReason = reason

            try:
                db.session.flush()
            except Exception:
                mark_transaction_as_invalid()
                collective_offer_update_failed_ids.append(collective_offer_id)
                continue

            collective_offer_update_succeed_ids.append(collective_offer.id)

            recipients = (
                [collective_offer.venue.bookingEmail]
                if collective_offer.venue.bookingEmail
                else [recipient.user.email for recipient in collective_offer.venue.managingOfferer.UserOfferers]
            )

            offer_data = transactional_mails.get_email_data_from_offer(
                collective_offer, old_validation_status, new_validation_status
            )
            transactional_mails.send_offer_validation_status_update_email(offer_data, recipients)

            if validation is offer_mixin.OfferValidationStatus.APPROVED and collective_offer.institutionId is not None:
                try:
                    adage_client.notify_institution_association(AdageCollectiveOffer.build(collective_offer))
                except educational_exceptions.AdageException as exc:
                    # when the call to Adage fails, we log an error and warn the user but we still validate the offer
                    logger.exception(
                        "Error on Adage notify when validating collective offer",
                        extra={
                            "collective_offer_id": collective_offer_id,
                            "status_code": exc.status_code,
                            "exception": exc,
                        },
                    )

                    if isinstance(exc, educational_exceptions.AdageInvalidEmailException):
                        markup = Markup(
                            "Offre validée mais email invalide pour l'offre <b>{offer_id}</b>, ADAGE n'a pas été notifié"
                        ).format(offer_id=collective_offer.id)
                    else:
                        markup = Markup(
                            "Offre validée mais erreur lors de la notification à ADAGE pour l'offre <b>{offer_id}</b> : {message}"
                        ).format(offer_id=collective_offer.id, message=exc.message)

                    flash(markup, "warning")

    if len(collective_offer_update_succeed_ids) == 1:
        flash(
            (
                "L'offre collective a été validée"
                if validation is offer_mixin.OfferValidationStatus.APPROVED
                else "L'offre collective a été rejetée"
            ),
            "success",
        )
    elif collective_offer_update_succeed_ids:
        flash(
            (
                f"Les offres collectives {', '.join(map(str, collective_offer_update_succeed_ids))} ont été validées"
                if validation is offer_mixin.OfferValidationStatus.APPROVED
                else f"Les offres collectives {', '.join(map(str, collective_offer_update_succeed_ids))} ont été rejetées"
            ),
            "success",
        )

    if len(collective_offer_update_failed_ids) > 0:
        flash(
            (
                f"Une erreur est survenue lors de la validation des offres collectives : {', '.join(map(str, collective_offer_update_failed_ids))}"
                if validation is offer_mixin.OfferValidationStatus.APPROVED
                else f"Une erreur est survenue lors du rejet des offres collectives : {', '.join(map(str, collective_offer_update_failed_ids))}"
            ),
            "warning",
        )
    return True


@blueprint.route("/<int:collective_offer_id>/reject", methods=["GET"])
@access_control.permission_required(perm_models.Permissions.PRO_FRAUD_ACTIONS)
def get_reject_collective_offer_form(collective_offer_id: int) -> response_utils.BackofficeResponse:
    collective_offer = (
        db.session.query(educational_models.CollectiveOffer).filter_by(id=collective_offer_id).one_or_none()
    )
    if not collective_offer:
        raise NotFound()

    form = forms.RejectCollectiveOfferForm()

    kwargs = {
        "form": form,
        "dst": url_for("backoffice.collective_offer.reject_collective_offer", collective_offer_id=collective_offer.id),
        "div_id": f"reject-collective-offer-modal-{collective_offer.id}",
        "title": f"Rejet de l'offre {collective_offer.name}",
        "button_text": "Rejeter l'offre",
        "ajax_submit": request_utils.is_request_from_htmx(),
    }

    if kwargs["ajax_submit"]:
        kwargs["target_id"] = f"#collective-offer-row-{collective_offer_id}"

    return render_template(
        "components/dynamic/modal_form.html",
        **kwargs,
    )


@blueprint.route("/<int:collective_offer_id>/reject", methods=["POST"])
@access_control.permission_required(perm_models.Permissions.PRO_FRAUD_ACTIONS)
def reject_collective_offer(collective_offer_id: int) -> response_utils.BackofficeResponse:
    form = forms.RejectCollectiveOfferForm()
    if not form.validate():
        flash(response_utils.build_form_error_msg(form), "warning")
        if request_utils.is_request_from_htmx():
            return _render_collective_offers()
        return request_utils.safe_redirect_back(request, url_for("backoffice.collective_offer.list_collective_offers"))

    _batch_validate_or_reject_collective_offers(
        offer_mixin.OfferValidationStatus.REJECTED,
        [collective_offer_id],
        educational_models.CollectiveOfferRejectionReason(form.reason.data),
    )
    if request_utils.is_request_from_htmx():
        return _render_collective_offers([collective_offer_id])
    return request_utils.safe_redirect_back(request, url_for("backoffice.collective_offer.list_collective_offers"))


@blueprint.route("/batch/validate", methods=["GET"])
@access_control.permission_required(perm_models.Permissions.PRO_FRAUD_ACTIONS)
def get_batch_validate_collective_offers_form() -> response_utils.BackofficeResponse:
    form = empty_forms.BatchForm(request.args)
    return render_template(
        "components/dynamic/modal_form.html",
        target_id="#collective-offer-table",
        form=form,
        dst=url_for("backoffice.collective_offer.batch_validate_collective_offers"),
        div_id="batch-validate-modal",
        title="Voulez-vous valider les offres collectives sélectionnées ?",
        button_text="Valider",
    )


@blueprint.route("/batch/reject", methods=["GET"])
@access_control.permission_required(perm_models.Permissions.PRO_FRAUD_ACTIONS)
def get_batch_reject_collective_offers_form() -> response_utils.BackofficeResponse:
    form = forms.BatchRejectCollectiveOfferForm(request.args)
    return render_template(
        "components/dynamic/modal_form.html",
        target_id="#collective-offer-table",
        form=form,
        dst=url_for("backoffice.collective_offer.batch_reject_collective_offers"),
        div_id="batch-reject-modal",
        title="Voulez-vous rejeter les offres collectives sélectionnées ?",
        button_text="Rejeter",
    )


@blueprint.route("/batch/validate", methods=["POST"])
@access_control.permission_required(perm_models.Permissions.PRO_FRAUD_ACTIONS)
def batch_validate_collective_offers() -> response_utils.BackofficeResponse:
    form = empty_forms.BatchForm()

    if not form.validate():
        flash(response_utils.build_form_error_msg(form), "warning")
        return _render_collective_offers()

    _batch_validate_or_reject_collective_offers(offer_mixin.OfferValidationStatus.APPROVED, form.object_ids_list)

    return _render_collective_offers(form.object_ids_list)


@blueprint.route("/batch/reject", methods=["POST"])
@access_control.permission_required(perm_models.Permissions.PRO_FRAUD_ACTIONS)
def batch_reject_collective_offers() -> response_utils.BackofficeResponse:
    form = forms.BatchRejectCollectiveOfferForm()
    if not form.validate():
        flash(response_utils.build_form_error_msg(form), "warning")
        return _render_collective_offers()

    _batch_validate_or_reject_collective_offers(
        offer_mixin.OfferValidationStatus.REJECTED,
        form.object_ids_list,
        educational_models.CollectiveOfferRejectionReason(form.reason.data),
    )
    return _render_collective_offers(form.object_ids_list)


@blueprint.route("/<int:collective_offer_id>/instructor", methods=["GET"])
@access_control.permission_required(perm_models.Permissions.MANAGE_OFFER_INSTRUCTOR)
def get_set_instructor_form(collective_offer_id: int) -> response_utils.BackofficeResponse:
    collective_offer = (
        db.session.query(educational_models.CollectiveOffer).filter_by(id=collective_offer_id).one_or_none()
    )
    if not collective_offer:
        raise NotFound()

    form = forms.SetInstructorForm()

    kwargs = {
        "form": form,
        "dst": url_for("backoffice.collective_offer.set_instructor", collective_offer_id=collective_offer.id),
        "div_id": f"set-instructor-modal-{collective_offer.id}",
        "title": f"Attribuer un responsable à {collective_offer.name}",
        "button_text": "Attribuer",
        "ajax_submit": request_utils.is_request_from_htmx(),
    }

    if kwargs["ajax_submit"]:
        kwargs["target_id"] = f"#collective-offer-row-{collective_offer_id}"

    return render_template(
        "components/dynamic/modal_form.html",
        **kwargs,
    )


@blueprint.route("/<int:collective_offer_id>/instructor", methods=["POST"])
@access_control.permission_required(perm_models.Permissions.MANAGE_OFFER_INSTRUCTOR)
def set_instructor(collective_offer_id: int) -> response_utils.BackofficeResponse:
    form = forms.SetInstructorForm()
    if not form.validate():
        flash(response_utils.build_form_error_msg(form), "warning")
        if request_utils.is_request_from_htmx():
            return _render_collective_offers([collective_offer_id])
        return request_utils.safe_redirect_back(request, url_for("backoffice.collective_offer.list_collective_offers"))

    _set_instructor([collective_offer_id], form.instructor.data or None)

    if request_utils.is_request_from_htmx():
        return _render_collective_offers([collective_offer_id])
    return request_utils.safe_redirect_back(request, url_for("backoffice.collective_offer.list_collective_offers"))


@blueprint.route("/batch/instructor", methods=["GET"])
@access_control.permission_required(perm_models.Permissions.MANAGE_OFFER_INSTRUCTOR)
def get_batch_set_instructor_form() -> response_utils.BackofficeResponse:
    form = forms.BatchSetInstructorForm(request.args)
    return render_template(
        "components/dynamic/modal_form.html",
        target_id="#collective-offer-table",
        form=form,
        dst=url_for("backoffice.collective_offer.batch_set_instructor"),
        div_id="batch-set-instructor-modal",
        title="Voulez-vous attribuer un responsable aux offres sélectionnées ?",
        button_text="Attribuer",
    )


@blueprint.route("/batch/instructor", methods=["POST"])
@access_control.permission_required(perm_models.Permissions.MANAGE_OFFER_INSTRUCTOR)
def batch_set_instructor() -> response_utils.BackofficeResponse:
    form = forms.BatchSetInstructorForm()
    if not form.validate():
        flash(response_utils.build_form_error_msg(form), "warning")
        return _render_collective_offers()
    _set_instructor(form.object_ids_list, form.instructor.data or None)

    return _render_collective_offers(form.object_ids_list)


def _set_instructor(
    collective_offer_ids: list[int],
    instructor: users_models.User | None,
) -> bool:
    collective_offers = (
        db.session.query(educational_models.CollectiveOffer)
        .filter(
            educational_models.CollectiveOffer.id.in_(collective_offer_ids),
            educational_models.CollectiveOffer.validation == offer_mixin.OfferValidationStatus.PENDING,
        )
        .all()
    )

    if len(collective_offer_ids) != len(collective_offers):
        flash(("Seules les offres collectives en attente peuvent avoir un responsable"), "warning")
        return False

    for collective_offer in collective_offers:
        collective_offer.instructor = instructor

    if instructor:
        flash(
            (
                f"{instructor.full_name} est maintenant responsable de l'offre"
                if len(collective_offer_ids) == 1
                else f"{instructor.full_name} est maintenant responsable de ces offres"
            ),
            "success",
        )
    else:
        flash(
            (
                "Vous avez supprimé le responsable de cette offre"
                if len(collective_offer_ids) == 1
                else "Vous avez supprimé le responsable de ces offres"
            ),
            "success",
        )

    return True


def _is_collective_offer_price_editable(collective_offer: educational_models.CollectiveOffer) -> bool:
    # if the offer has no stock it has no price therefore its price cannot be updated
    if not collective_offer.collectiveStock:
        return False

    # cannot update an offer's price while the cashflow generation script is running
    if finance_api.are_cashflows_being_generated():
        return False

    # cannot update an offer's stock if it already has a pricing
    pricing_query = (
        db.session.query(finance_models.Pricing.id)
        .join(educational_models.CollectiveBooking, finance_models.Pricing.collectiveBooking)
        .join(educational_models.CollectiveStock, educational_models.CollectiveBooking.collectiveStock)
        .filter(
            educational_models.CollectiveStock.collectiveOfferId == collective_offer.id,
            finance_models.Pricing.status.in_(
                (finance_models.PricingStatus.PROCESSED, finance_models.PricingStatus.INVOICED)
            ),
        )
    )

    return not db.session.query(pricing_query.exists()).scalar()


def _get_step_update(status: educational_models.CollectiveOfferDisplayedStatus) -> dict[str, str]:
    return COLLECTIVE_OFFER_STATUS_DISPLAY.get(
        status,
        {"icon": "question-circle", "status": "secondary", "text": str(status)},
    )


def _format_collective_offer_history(
    raw_history: CollectiveOfferHistory, offer: educational_models.CollectiveOffer
) -> dict[str, typing.Any]:
    stock = offer.collectiveStock
    booking = stock.lastBooking if stock else None
    progress = 100.0
    steps: list[dict[str, typing.Any]] = []
    if len(raw_history.past) + len(raw_history.future) > 1:
        progress = (len(raw_history.past) - 1) / (len(raw_history.past) + len(raw_history.future) - 1) * 100
    for past_step in raw_history.past:
        step = {"datetime": past_step.datetime, "tooltip": "", **_get_step_update(past_step.status)}
        if past_step.status == educational_models.CollectiveOfferDisplayedStatus.CANCELLED:
            if booking:
                step["tooltip"] = template_filters.format_booking_cancellation(
                    booking.cancellationReason, booking.cancellationUser
                )
            else:
                step["tooltip"] = "Expirée"
        steps.append(step)
    for future_step in raw_history.future:
        steps.append(
            {
                "datetime": "",
                "tooltip": "",
                "icon": "clock",
                "status": "disabled",
                "text": _get_step_update(future_step)["text"],
            }
        )
    history = {
        "steps": steps,
        "progress": progress,
    }
    return history


def _get_collective_offer_details_actions(collective_offer: educational_models.CollectiveOffer) -> DetailsActions:
    allowed_actions = DetailsActions(actions=CollectiveOfferDetailsActionType)
    collective_stock = collective_offer.collectiveStock
    collective_booking = collective_stock.lastBooking if collective_stock else None

    if (
        access_control.has_current_user_permission(perm_models.Permissions.MANAGE_BOOKINGS)
        and collective_booking
        and not collective_booking.isCancelled
        and collective_booking.status
        not in (
            educational_models.CollectiveBookingStatus.PENDING_REIMBURSEMENT,
            educational_models.CollectiveBookingStatus.REIMBURSED,
        )
    ):
        allowed_actions.add_action(CollectiveOfferDetailsActionType.CANCEL_BOOKING)
    if (
        access_control.has_current_user_permission(perm_models.Permissions.MANAGE_BOOKINGS)
        and collective_booking
        and collective_booking.status == educational_models.CollectiveBookingStatus.CANCELLED
    ):
        allowed_actions.add_action(CollectiveOfferDetailsActionType.VALIDATE_BOOKING)
    if (
        access_control.has_current_user_permission(perm_models.Permissions.PRO_FRAUD_ACTIONS)
        and collective_offer.validation == offer_mixin.OfferValidationStatus.PENDING
    ):
        allowed_actions.add_action(CollectiveOfferDetailsActionType.VALIDATE_OFFER)
        allowed_actions.add_action(CollectiveOfferDetailsActionType.REJECT_OFFER)
    if (
        access_control.has_current_user_permission(perm_models.Permissions.MANAGE_OFFER_INSTRUCTOR)
        and collective_offer.validation == offer_mixin.OfferValidationStatus.PENDING
    ):
        allowed_actions.add_action(CollectiveOfferDetailsActionType.SET_OFFER_INSTRUCTOR)
    if (
        access_control.has_current_user_permission(perm_models.Permissions.CREATE_INCIDENTS)
        and collective_booking
        and (
            collective_booking.status == educational_models.CollectiveBookingStatus.CANCELLED
            and finance_validation.check_commercial_gesture_collective_booking(collective_booking)
        )
    ):
        allowed_actions.add_action(CollectiveOfferDetailsActionType.CREATE_COMMERCIAL_GESTURE)
    if (
        access_control.has_current_user_permission(perm_models.Permissions.CREATE_INCIDENTS)
        and collective_booking
        and (
            collective_booking.status == educational_models.CollectiveBookingStatus.REIMBURSED
            and finance_validation.check_incident_collective_booking(collective_booking)
        )
    ):
        allowed_actions.add_action(CollectiveOfferDetailsActionType.CREATE_OVERPAYMENT)
    if (
        access_control.has_current_user_permission(perm_models.Permissions.ADVANCED_PRO_SUPPORT)
        and collective_stock
        and _is_collective_offer_price_editable(collective_offer)
    ):
        allowed_actions.add_action(CollectiveOfferDetailsActionType.ADJUST_PRICE)
    if access_control.has_current_user_permission(perm_models.Permissions.MOVE_COLLECTIVE_OFFER) and (
        not collective_booking or not collective_booking.is_pending_reimbursement_or_reimbursed
    ):
        allowed_actions.add_action(CollectiveOfferDetailsActionType.MOVE_OFFER)

    return allowed_actions


@blueprint.route("/<int:collective_offer_id>/details", methods=["GET"])
def get_collective_offer_details(collective_offer_id: int) -> response_utils.BackofficeResponse:
    collective_offer_query = (
        db.session.query(educational_models.CollectiveOffer)
        .filter(educational_models.CollectiveOffer.id == collective_offer_id)
        .options(
            sa_orm.joinedload(educational_models.CollectiveOffer.collectiveStock),
            sa_orm.joinedload(educational_models.CollectiveOffer.collectiveStock).joinedload(
                educational_models.CollectiveStock.collectiveBookings
            ),
            sa_orm.joinedload(educational_models.CollectiveOffer.venue).options(
                sa_orm.joinedload(offerers_models.Venue.confidenceRule).load_only(
                    offerers_models.OffererConfidenceRule.confidenceLevel
                ),
                sa_orm.joinedload(offerers_models.Venue.managingOfferer).options(
                    sa_orm.joinedload(offerers_models.Offerer.confidenceRule).load_only(
                        offerers_models.OffererConfidenceRule.confidenceLevel
                    ),
                    sa_orm.with_expression(
                        offerers_models.Offerer.isTopActeur,
                        offerers_models.Offerer.is_top_acteur.expression,
                    ),
                ),
            ),
            sa_orm.joinedload(educational_models.CollectiveOffer.lastValidationAuthor).load_only(
                users_models.User.firstName, users_models.User.lastName
            ),
            sa_orm.joinedload(educational_models.CollectiveOffer.teacher).load_only(
                educational_models.EducationalRedactor.firstName,
                educational_models.EducationalRedactor.lastName,
            ),
            sa_orm.joinedload(educational_models.CollectiveOffer.institution).load_only(
                educational_models.EducationalInstitution.name,
                educational_models.EducationalInstitution.institutionType,
                educational_models.EducationalInstitution.institutionId,
                educational_models.EducationalInstitution.postalCode,
            ),
            sa_orm.joinedload(educational_models.CollectiveOffer.template).load_only(
                educational_models.CollectiveOfferTemplate.name,
            ),
            sa_orm.joinedload(educational_models.CollectiveOffer.provider).load_only(
                providers_models.Provider.name,
            ),
            sa_orm.joinedload(
                educational_models.CollectiveOffer.offererAddress,
            )
            .joinedload(
                offerers_models.OffererAddress.address,
            )
            .load_only(
                geography_models.Address.city,
                geography_models.Address.postalCode,
                geography_models.Address.street,
            ),
            sa_orm.joinedload(educational_models.CollectiveOffer.domains).load_only(
                educational_models.EducationalDomain.name,
            ),
            sa_orm.joinedload(educational_models.CollectiveOffer.nationalProgram).load_only(
                educational_models.NationalProgram.name,
            ),
            sa_orm.joinedload(educational_models.CollectiveOffer.instructor),
        )
    )
    collective_offer = collective_offer_query.one_or_none()

    if not collective_offer:
        flash("Cette offre collective n'existe pas", "warning")
        return redirect(url_for("backoffice.collective_offer.list_collective_offers"), code=303)

    connect_as = get_connect_as(
        object_id=collective_offer.id,
        object_type="collective_offer",
        pc_pro_path=urls.build_pc_pro_offer_path(collective_offer),
    )
    allowed_actions = _get_collective_offer_details_actions(collective_offer)
    history_tunnel = _format_collective_offer_history(
        raw_history=get_collective_offer_history(collective_offer),
        offer=collective_offer,
    )

    additional_fees: list[educational_models.CollectiveAdditionalFee] = []
    if collective_offer.collectiveStock:
        additional_fees = (
            db.session.query(educational_models.CollectiveAdditionalFee)
            .filter(educational_models.CollectiveAdditionalFee.collectiveStockId == collective_offer.collectiveStock.id)
            .order_by(educational_models.CollectiveAdditionalFee.type, educational_models.CollectiveAdditionalFee.label)
            .all()
        )

    kwargs = {
        "history_tunnel": history_tunnel,
        "collective_offer": collective_offer,
        "allowed_actions": allowed_actions,
        "additional_fees": additional_fees,
        "connect_as": connect_as,
    }

    if collective_offer.institutionId:
        ministry = (
            db.session.query(
                educational_models.EducationalDeposit.ministry,
            )
            .filter(
                educational_models.EducationalDeposit.educationalInstitutionId == collective_offer.institutionId,
                educational_models.EducationalDeposit.educationalYearId
                == _get_educational_year_subquery(educational_models.CollectiveStock),
            )
            .order_by(educational_models.EducationalDeposit.id)
            .limit(1)
            .scalar()
        )
        kwargs.update({"ministry": ministry})

    if collective_offer.collectiveStock and collective_offer.collectiveStock.lastBooking:
        last_pricing = (
            db.session.query(finance_models.Pricing)
            .filter(
                finance_models.Pricing.collectiveBookingId == collective_offer.collectiveStock.lastBooking.id,
                finance_models.Pricing.status.in_(
                    [
                        finance_models.PricingStatus.PROCESSED,
                        finance_models.PricingStatus.INVOICED,
                    ],
                ),
            )
            .options(
                sa_orm.joinedload(
                    finance_models.Pricing.cashflows,  # there can be only one
                )
                .joinedload(
                    finance_models.Cashflow.batch,
                )
                .load_only(finance_models.CashflowBatch.label)
            )
            .order_by(finance_models.Pricing.id.desc())
            .first()
        )
        kwargs.update({"last_pricing": last_pricing})

    if (
        access_control.has_current_user_permission(perm_models.Permissions.READ_INCIDENTS)
        and collective_offer.collectiveStock
        and collective_offer.collectiveStock.lastBooking
    ):
        last_incident = (
            db.session.query(
                finance_models.FinanceIncident,
            )
            .join(
                finance_models.FinanceIncident.booking_finance_incidents,
            )
            .filter(
                finance_models.BookingFinanceIncident.collectiveBookingId
                == collective_offer.collectiveStock.lastBooking.id,
            )
            .order_by(finance_models.FinanceIncident.id.desc())
            .first()
        )
        kwargs.update({"last_incident": last_incident})

    if CollectiveOfferDetailsActionType.VALIDATE_BOOKING in allowed_actions:
        kwargs.update(
            {
                "mark_as_used_booking_form": empty_forms.EmptyForm(),
            }
        )

    if CollectiveOfferDetailsActionType.CANCEL_BOOKING in allowed_actions:
        kwargs.update(
            {
                "cancel_booking_form": booking_forms.CancelCollectiveBookingForm(),
            }
        )

    return render_template("collective_offer/details.html", **kwargs)


@blueprint.route("/<int:collective_offer_id>/update-price", methods=["POST"])
@access_control.permission_required(perm_models.Permissions.ADVANCED_PRO_SUPPORT)
def edit_collective_offer_price(collective_offer_id: int) -> response_utils.BackofficeResponse:
    redirect_url = url_for(
        "backoffice.collective_offer.get_collective_offer_details", collective_offer_id=collective_offer_id
    )
    collective_offer = (
        db.session.query(educational_models.CollectiveOffer)
        .filter(educational_models.CollectiveOffer.id == collective_offer_id)
        .options(
            sa_orm.joinedload(educational_models.CollectiveOffer.collectiveStock),
            sa_orm.joinedload(educational_models.CollectiveOffer.collectiveStock).joinedload(
                educational_models.CollectiveStock.collectiveBookings
            ),
            sa_orm.joinedload(educational_models.CollectiveOffer.venue),
            sa_orm.joinedload(educational_models.CollectiveOffer.venue).joinedload(
                offerers_models.Venue.managingOfferer
            ),
        )
        .one_or_none()
    )

    if not collective_offer:
        flash("Cette offre collective n'existe pas", "warning")
        return request_utils.safe_redirect_back(request, redirect_url)

    is_collective_offer_price_editable = _is_collective_offer_price_editable(collective_offer)

    if not is_collective_offer_price_editable:
        flash("Cette offre n'est pas modifiable", "warning")
        return request_utils.safe_redirect_back(request, redirect_url)

    form = forms.EditCollectiveOfferPrice()
    if not form.validate():
        flash(response_utils.build_form_error_msg(form), "warning")
        return request_utils.safe_redirect_back(request, redirect_url)

    service_price = form.servicePrice.data
    number_of_tickets = form.numberOfTickets.data
    number_of_teachers = form.numberOfTeachers.data

    collective_booking = (
        db.session.query(educational_models.CollectiveBooking)
        .join(educational_models.CollectiveStock, educational_models.CollectiveBooking.collectiveStock)
        .filter(
            educational_models.CollectiveStock.collectiveOfferId == collective_offer.id,
            educational_models.CollectiveBooking.status != educational_models.CollectiveBookingStatus.CANCELLED,
        )
        .one_or_none()
    )

    if collective_booking:
        is_confirmed_or_used = collective_booking.status in [
            educational_models.CollectiveBookingStatus.CONFIRMED,
            educational_models.CollectiveBookingStatus.USED,
        ]
        if is_confirmed_or_used and service_price > collective_offer.collectiveStock.servicePrice:
            flash("Impossible d'augmenter le prix d'une offre confirmée", "warning")
            return request_utils.safe_redirect_back(request, redirect_url)

        if is_confirmed_or_used and number_of_tickets > collective_offer.collectiveStock.numberOfTickets:
            flash("Impossible d'augmenter le nombre de participants d'une offre confirmée", "warning")
            return request_utils.safe_redirect_back(request, redirect_url)

        try:
            cancelled_event = finance_api.cancel_latest_event(collective_booking)
            if cancelled_event:
                finance_api.add_event(
                    motive=finance_models.FinanceEventMotive.BOOKING_USED,
                    booking=collective_booking,
                )
            db.session.flush()
        except finance_exceptions.NonCancellablePricingError:
            flash("Impossible, réservation est déjà remboursée (ou en cours de remboursement)", "warning")
            mark_transaction_as_invalid()
            return request_utils.safe_redirect_back(request, redirect_url)

    collective_offer.collectiveStock.servicePrice = service_price
    collective_offer.collectiveStock.numberOfTickets = number_of_tickets
    collective_offer.collectiveStock.numberOfTeachers = number_of_teachers

    # get the current sum of additional fees and compute the total price
    additional_fees_total = sum(fee.amount for fee in collective_offer.collectiveStock.collectiveAdditionalFees)
    collective_offer.collectiveStock.price = service_price + additional_fees_total

    flash("L'offre collective a été mise à jour", "success")
    return request_utils.safe_redirect_back(request, redirect_url)


@blueprint.route("/<int:collective_offer_id>/update-price", methods=["GET"])
@access_control.permission_required(perm_models.Permissions.ADVANCED_PRO_SUPPORT)
def get_collective_offer_price_form(collective_offer_id: int) -> response_utils.BackofficeResponse:
    collective_offer = (
        db.session.query(educational_models.CollectiveOffer)
        .options(sa_orm.joinedload(educational_models.CollectiveOffer.collectiveStock))
        .filter_by(id=collective_offer_id)
        .one_or_none()
    )
    if not collective_offer:
        raise NotFound()

    service_price = collective_offer.collectiveStock.servicePrice
    form = forms.EditCollectiveOfferPrice(
        servicePrice=service_price,
        numberOfTickets=collective_offer.collectiveStock.numberOfTickets,
        numberOfTeachers=collective_offer.collectiveStock.numberOfTeachers,
    )

    additional_fees_total = sum(fee.amount for fee in collective_offer.collectiveStock.collectiveAdditionalFees)
    information = Markup(
        "<ul>"
        "<li>Prix de la prestation actuel : <b>{service_price}</b></li>"
        "<li>Total des frais annexes actuel : <b>{additional_fees_total}</b></li>"
        "<li>Prix total actuel : <b>{total_price}</b></li>"
        "</ul>"
    ).format(
        service_price=template_filters.format_amount(service_price),
        additional_fees_total=template_filters.format_amount(additional_fees_total),
        total_price=template_filters.format_amount(service_price + additional_fees_total),
    )

    return render_template(
        "components/dynamic/modal_form.html",
        form=form,
        dst=url_for("backoffice.collective_offer.edit_collective_offer_price", collective_offer_id=collective_offer_id),
        div_id="update-collective-offer-price",  # must be consistent with parameter passed to build_lazy_modal
        title=f"Ajuster le prix de l'offre collective {collective_offer_id}",
        button_text="Ajuster le prix",
        ajax_submit=False,
        information=information,
    )


@blueprint.route("/<int:collective_offer_id>/move", methods=["GET"])
@access_control.permission_required(perm_models.Permissions.MOVE_COLLECTIVE_OFFER)
def get_move_collective_offer_form(collective_offer_id: int) -> response_utils.BackofficeResponse:
    information = Markup(
        "Cette <strong>action expérimentale</strong> permet de déplacer l'offre collective et sa réservation vers n'importe quel autre "
        "partenaire culturel pouvant proposer des offres collectives."
        "<br/>À n'utiliser que si vous savez ce que vous faites !"
    )

    return render_template(
        "components/dynamic/modal_form.html",
        form=forms.MoveCollectiveOfferForm(),
        dst=url_for("backoffice.collective_offer.move_collective_offer", collective_offer_id=collective_offer_id),
        div_id="move-collective-offer",  # must be consistent with parameter passed to build_lazy_modal
        title=f"Déplacer l'offre collective {collective_offer_id}",
        button_text="Déplacer",
        ajax_submit=False,
        information=information,
    )


@blueprint.route("/<int:collective_offer_id>/move", methods=["POST"])
@access_control.permission_required(perm_models.Permissions.MOVE_COLLECTIVE_OFFER)
def move_collective_offer(collective_offer_id: int) -> response_utils.BackofficeResponse:
    redirect_url = url_for(
        "backoffice.collective_offer.get_collective_offer_details", collective_offer_id=collective_offer_id
    )

    form = forms.MoveCollectiveOfferForm()
    if not form.validate():
        flash(response_utils.build_form_error_msg(form), "warning")
        return request_utils.safe_redirect_back(request, redirect_url)

    try:
        educational_offer_api.move_collective_offer(collective_offer_id, int(form.venue.data[0]))
    except educational_exceptions.CollectiveOfferNotFound:
        raise NotFound()
    except educational_exceptions.OffererNotAllowedOnAdage:
        flash("L'entité juridique cible ne peut pas créer d'offre EAC", "warning")
    except educational_exceptions.BookingIsAlreadyRefunded:
        flash("La réservation de l'offre collective est déjà remboursée", "warning")
    else:
        flash("L'offre collective a été transférée vers le nouveau partenaire culturel", "success")

    return request_utils.safe_redirect_back(request, redirect_url)
