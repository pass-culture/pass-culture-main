import datetime
import typing
from functools import partial
from urllib.parse import urlparse

import sqlalchemy.orm as sa_orm
from flask import flash
from flask import redirect
from flask import render_template
from flask import request
from flask import url_for
from flask_login import current_user
from markupsafe import Markup
from werkzeug.exceptions import NotFound

from pcapi import settings
from pcapi.connectors.dms.models import GraphQLApplicationStates
from pcapi.core.educational import models as educational_models
from pcapi.core.finance import models as finance_models
from pcapi.core.history import constants as history_constants
from pcapi.core.offerers import api as offerers_api
from pcapi.core.offerers import constants as offerers_constants
from pcapi.core.offerers import exceptions as offerers_exceptions
from pcapi.core.offerers import models as offerers_models
from pcapi.core.permissions import models as perm_models
from pcapi.core.users import models as users_models
from pcapi.models import db
from pcapi.models.utils import get_or_404
from pcapi.models.validation_status_mixin import ValidationStatus
from pcapi.routes.backoffice import autocomplete
from pcapi.routes.backoffice import blueprint as backoffice_blueprint
from pcapi.routes.backoffice import filters
from pcapi.routes.backoffice.utils import access_control
from pcapi.routes.backoffice.utils import request as request_utils
from pcapi.routes.backoffice.utils import response as response_utils
from pcapi.routes.backoffice.utils import search as search_utils
from pcapi.utils import date as date_utils
from pcapi.utils.transaction_manager import mark_transaction_as_invalid

from . import forms as offerer_forms
from . import validation_repository


validation_blueprint = backoffice_blueprint.child_backoffice_blueprint(
    "validation",
    __name__,
    url_prefix="/pro/validation",
    permission=perm_models.Permissions.READ_PRO_ENTITY,
)


def _filter_homologation_tags(tags: list[offerers_models.OffererTag]) -> list[offerers_models.OffererTag]:
    return [
        tag for tag in tags if offerers_constants.HOMOLOGATION_TAG_CATEGORY_NAME in [cat.name for cat in tag.categories]
    ]


def _redirect_after_offerer_validation_action() -> response_utils.BackofficeResponse:
    return request_utils.safe_redirect_back(request, url_for("backoffice.validation.list_offerers_to_validate"))


def _render_offerers_to_validate(offerers_id: list[int]) -> response_utils.BackofficeResponse:
    items = validation_repository.list_offerers_to_be_validated(offerers_id=offerers_id)
    return render_template(
        "offerer/validation_rows.html",
        items=items,
    )


@validation_blueprint.route("/offerer", methods=["GET"])
def list_offerers_to_validate() -> response_utils.BackofficeResponse:
    stats = offerers_api.count_offerers_by_validation_status()

    form = offerer_forms.OffererValidationListForm(formdata=request_utils.get_query_params())
    if not form.validate():
        mark_transaction_as_invalid()
        return render_template("offerer/validation.html", rows=[], form=form, stats=stats), 400
    # new and pending attachments by default
    if not form.status.data:
        form.status.data = [ValidationStatus.NEW.value]

    offerers = validation_repository.list_offerers_to_be_validated(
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

    sorted_offerers: sa_orm.Query = offerers.order_by(
        getattr(getattr(offerers_models.Offerer, form.sort.data), form.order.data)()
    )

    paginated_offerers = search_utils.paginate(
        query=sorted_offerers,
        page=int(form.data["page"]),
        per_page=int(form.data["limit"]),
    )

    form_url = partial(url_for, ".list_offerers_to_validate", **form.raw_data)
    next_pages_urls = search_utils.pagination_links(form_url, int(form.data["page"]), paginated_offerers.pages)

    date_created_sort_url = form_url(
        sort="dateCreated", order="desc" if form.sort.data == "dateCreated" and form.order.data == "asc" else "asc"
    )

    form.page.data = 1  # Reset to first page when form is submitted ("Appliquer" clicked)

    autocomplete.prefill_bo_users_choices(form.instructors)
    return render_template(
        "offerer/validation.html",
        rows=paginated_offerers,
        form=form,
        next_pages_urls=next_pages_urls,
        date_created_sort_url=date_created_sort_url,
        stats=stats,
    )


def _get_validation_action_information(offerer_ids: typing.Collection[int]) -> str | None:
    information = ""
    offerers_text = filters.pluralize(len(offerer_ids), "cette entité juridique", "ces entités juridiques")

    bank_accounts = (
        db.session.query(finance_models.BankAccount)
        .filter(
            finance_models.BankAccount.offererId.in_(offerer_ids),
            finance_models.BankAccount.status.in_(
                [
                    finance_models.BankAccountApplicationStatus.DRAFT,
                    finance_models.BankAccountApplicationStatus.ON_GOING,
                    finance_models.BankAccountApplicationStatus.WITH_PENDING_CORRECTIONS,
                ]
            ),
        )
        .order_by(finance_models.BankAccount.offererId)
        .all()
    )

    if bank_accounts:
        if len(bank_accounts) == 1:
            information = Markup(
                "Un dossier de <strong>coordonnées bancaires</strong> est en cours sur Démarche Numérique pour {offerers_text}, "
                "son traitement n'est pas automatique, ne l'oublions pas : <ul>"
            ).format(offerers_text=offerers_text)
        else:
            information = Markup(
                "{count} dossiers de <strong>coordonnées bancaires</strong> sont en cours sur Démarche Numérique pour {offerers_text}, "
                "leur traitement n'est pas automatique, ne les oublions pas : <ul>"
            ).format(count=len(bank_accounts), offerers_text=offerers_text)

        for pending_bank_account in bank_accounts:
            information += Markup(
                '<li class="my-1"><a href="https://demarche.numerique.gouv.fr/procedures/{procedure_number}/dossiers/{application_number}" target="_blank" class="link-primary">Dossier n°{application_number}</a> : {status}</li>'
            ).format(
                procedure_number=settings.DS_BANK_ACCOUNT_PROCEDURE_ID,
                application_number=pending_bank_account.dsApplicationId,
                status=filters.format_dms_application_status_badge(pending_bank_account.status),
            )
        information += Markup("</ul>")

    collective_applications = (
        db.session.query(educational_models.CollectiveDmsApplication)
        .join(
            offerers_models.Offerer, offerers_models.Offerer.siren == educational_models.CollectiveDmsApplication.siren
        )
        .filter(
            offerers_models.Offerer.id.in_(offerer_ids),
            educational_models.CollectiveDmsApplication.state.in_(
                [GraphQLApplicationStates.draft.value, GraphQLApplicationStates.on_going.value]
            ),
        )
        .order_by(educational_models.CollectiveDmsApplication.lastChangeDate)
        .all()
    )

    if collective_applications:
        if len(collective_applications) == 1:
            information += Markup(
                "Un dossier <strong>ADAGE</strong> est en cours sur Démarche Numérique pour {offerers_text}, "
                "son traitement n'est pas automatique, ne l'oublions pas : <ul>"
            ).format(offerers_text=offerers_text)
        else:
            information += Markup(
                "{count} dossiers <strong>ADAGE</strong> sont en cours sur Démarche Numérique pour {offerers_text}, "
                "leur traitement n'est pas automatique, ne les oublions pas : <ul>"
            ).format(count=len(collective_applications), offerers_text=offerers_text)

        for collective_application in collective_applications:
            information += Markup(
                '<li class="my-1"><a href="https://demarche.numerique.gouv.fr/procedures/{procedure_number}/dossiers/{application_number}" target="_blank" class="link-primary">Dossier n°{application_number}</a> : {status}</li>'
            ).format(
                procedure_number=collective_application.procedure,
                application_number=collective_application.application,
                status=filters.format_dms_status(collective_application.state),
            )
        information += Markup("</ul>")

    return information or None


@validation_blueprint.route("/offerer/<int:offerer_id>/validate", methods=["GET"])
@access_control.permission_required(perm_models.Permissions.VALIDATE_OFFERER)
def get_validate_offerer_form(offerer_id: int) -> response_utils.BackofficeResponse:
    offerer = get_or_404(offerers_models.Offerer, offerer_id)
    information = _get_validation_action_information([offerer_id])

    kwargs = {
        "information": information,
        "form": offerer_forms.OffererValidationForm(),
        "dst": url_for("backoffice.validation.validate_offerer", offerer_id=offerer.id),
        "div_id": f"validate-modal-{offerer.id}",  # must be consistent with parameter passed to build_lazy_modal
        "title": f"Valider l'entité juridique {offerer.name.upper()}",
        "button_text": "Valider l'entité juridique",
        "ajax_submit": request_utils.is_request_from_htmx(),
    }

    if kwargs["ajax_submit"]:
        kwargs["target_id"] = f"#offerer-row-{offerer.id}"

    return render_template("components/dynamic/modal_form.html", **kwargs)


@validation_blueprint.route("/offerer/<int:offerer_id>/validate", methods=["POST"])
@access_control.permission_required(perm_models.Permissions.VALIDATE_OFFERER)
def validate_offerer(offerer_id: int) -> response_utils.BackofficeResponse:
    offerer = (
        db.session.query(offerers_models.Offerer)
        .filter_by(id=offerer_id)
        .populate_existing()
        .with_for_update(key_share=True)
        .one_or_none()
    )
    if not offerer:
        raise NotFound()

    form = offerer_forms.OffererValidationForm()
    if not form.validate():
        mark_transaction_as_invalid()
        flash(response_utils.build_form_error_msg(form), "warning")
        if request_utils.is_request_from_htmx():
            return _render_offerers_to_validate([offerer_id])
        return _redirect_after_offerer_validation_action()

    try:
        offerers_api.validate_offerer(
            offerer, current_user, review_all_offers=bool(form.review_all_offers.data), comment=form.comment.data
        )
    except offerers_exceptions.OffererAlreadyValidatedException:
        mark_transaction_as_invalid()
        flash(Markup("L'entité juridique <b>{name}</b> est déjà validée").format(name=offerer.name), "warning")
        if request_utils.is_request_from_htmx():
            return _render_offerers_to_validate([offerer_id])
        return _redirect_after_offerer_validation_action()

    flash(Markup("L'entité juridique <b>{name}</b> a été validée").format(name=offerer.name), "success")
    if request_utils.is_request_from_htmx():
        return _render_offerers_to_validate([offerer_id])
    return _redirect_after_offerer_validation_action()


@validation_blueprint.route("/offerer/<int:offerer_id>/reject", methods=["GET"])
@access_control.permission_required(perm_models.Permissions.VALIDATE_OFFERER)
def get_reject_offerer_form(offerer_id: int) -> response_utils.BackofficeResponse:
    offerer = get_or_404(offerers_models.Offerer, offerer_id)
    information = _get_validation_action_information([offerer_id])

    kwargs = {
        "information": information,
        "form": offerer_forms.OffererRejectionForm(),
        "dst": url_for("backoffice.validation.reject_offerer", offerer_id=offerer.id),
        "div_id": f"reject-modal-{offerer.id}",  # must be consistent with parameter passed to build_lazy_modal
        "title": f"Rejeter l'entité juridique {offerer.name.upper()}",
        "button_text": "Rejeter l'entité juridique",
        "ajax_submit": request_utils.is_request_from_htmx(),
    }

    if kwargs["ajax_submit"]:
        kwargs["target_id"] = f"#offerer-row-{offerer.id}"

    return render_template("components/dynamic/modal_form.html", **kwargs)


@validation_blueprint.route("/offerer/<int:offerer_id>/reject", methods=["POST"])
@access_control.permission_required(perm_models.Permissions.VALIDATE_OFFERER)
def reject_offerer(offerer_id: int) -> response_utils.BackofficeResponse:
    offerer = (
        db.session.query(offerers_models.Offerer)
        .filter_by(id=offerer_id)
        .populate_existing()
        .with_for_update(key_share=True)
        .one_or_none()
    )
    if not offerer:
        raise NotFound()

    form = offerer_forms.OffererRejectionForm()
    if not form.validate():
        mark_transaction_as_invalid()
        flash(response_utils.build_form_error_msg(form), "warning")
        if request_utils.is_request_from_htmx():
            return _render_offerers_to_validate([offerer_id])
        return _redirect_after_offerer_validation_action()

    try:
        offerers_api.reject_offerer(
            offerer,
            current_user,
            comment=form.comment.data,
            rejection_reason=offerers_models.OffererRejectionReason(form.rejection_reason.data),
        )
    except offerers_exceptions.OffererAlreadyRejectedException:
        mark_transaction_as_invalid()
        flash(Markup("L'entité juridique <b>{name}</b> est déjà rejetée").format(name=offerer.name), "warning")
        if request_utils.is_request_from_htmx():
            return _render_offerers_to_validate([offerer_id])
        return _redirect_after_offerer_validation_action()

    flash(Markup("L'entité juridique <b>{name}</b> a été rejetée").format(name=offerer.name), "success")
    if request_utils.is_request_from_htmx():
        return _render_offerers_to_validate([offerer_id])
    return _redirect_after_offerer_validation_action()


@validation_blueprint.route("/offerer/<int:offerer_id>/pending", methods=["GET"])
@access_control.permission_required(perm_models.Permissions.VALIDATE_OFFERER)
def get_offerer_pending_form(offerer_id: int) -> response_utils.BackofficeResponse:
    offerer = (
        db.session.query(offerers_models.Offerer)
        .filter_by(id=offerer_id)
        .options(
            sa_orm.joinedload(offerers_models.Offerer.tags)
            .joinedload(offerers_models.OffererTag.categories)
            .load_only(offerers_models.OffererTagCategory.name)
        )
        .one_or_none()
    )
    if not offerer:
        raise NotFound()

    form = offerer_forms.CommentAndTagOffererForm(tags=_filter_homologation_tags(offerer.tags))

    kwargs = {
        "form": form,
        "dst": url_for("backoffice.validation.set_offerer_pending", offerer_id=offerer.id),
        "div_id": f"pending-modal-{offerer.id}",  # must be consistent with parameter passed to build_lazy_modal
        "title": f"Mettre en attente l'entité juridique {offerer.name.upper()}",
        "button_text": "Mettre en attente",
        "ajax_submit": request_utils.is_request_from_htmx(),
    }

    if kwargs["ajax_submit"]:
        kwargs["target_id"] = f"#offerer-row-{offerer.id}"

    return render_template("components/dynamic/modal_form.html", **kwargs)


@validation_blueprint.route("/offerer/<int:offerer_id>/pending", methods=["POST"])
@access_control.permission_required(perm_models.Permissions.VALIDATE_OFFERER)
def set_offerer_pending(offerer_id: int) -> response_utils.BackofficeResponse:
    offerer = (
        db.session.query(offerers_models.Offerer)
        .filter_by(id=offerer_id)
        .populate_existing()
        .with_for_update(key_share=True)
        .one_or_none()
    )
    if not offerer:
        raise NotFound()

    form = offerer_forms.CommentAndTagOffererForm()
    if not form.validate():
        mark_transaction_as_invalid()
        flash(response_utils.build_form_error_msg(form), "warning")
        if request_utils.is_request_from_htmx():
            return _render_offerers_to_validate([offerer_id])
        return _redirect_after_offerer_validation_action()

    # Don't pass directly form.tags.data to set_offerer_pending() because this would remove non-homologation tags
    saved_homologation_tags = set(_filter_homologation_tags(offerer.tags))
    tags_to_add = set(form.tags.data) - saved_homologation_tags
    tags_to_remove = saved_homologation_tags - set(form.tags.data)

    offerers_api.set_offerer_pending(
        offerer, current_user, comment=form.comment.data, tags_to_add=tags_to_add, tags_to_remove=tags_to_remove
    )

    flash(Markup("L'entité juridique <b>{name}</b> a été mise en attente").format(name=offerer.name), "success")
    if request_utils.is_request_from_htmx():
        return _render_offerers_to_validate([offerer_id])
    return _redirect_after_offerer_validation_action()


def _offerer_batch_action(
    api_function: typing.Callable,
    success_message: str,
    form_class: typing.Callable,
) -> response_utils.BackofficeResponse:
    form = form_class()
    if not form.validate():
        flash(response_utils.build_form_error_msg(form), "warning")
        return _render_offerers_to_validate(offerers_id=form.object_ids_list)

    offerers = (
        db.session.query(offerers_models.Offerer)
        .filter(offerers_models.Offerer.id.in_(form.object_ids_list))
        .populate_existing()
        .with_for_update(key_share=True)
        .all()
    )

    if hasattr(form, "tags"):
        tags = form.tags.data
        previous_tags = set.intersection(*[set(offerer.tags) for offerer in offerers])
        deleted_tags = list(previous_tags.difference(set(tags)))
    else:
        deleted_tags = []

    for offerer in offerers:
        kwargs = {}
        if hasattr(form, "tags"):
            kwargs["tags_to_add"] = form.tags.data
            kwargs["tags_to_remove"] = deleted_tags
        if hasattr(form, "comment"):
            kwargs["comment"] = form.comment.data
        if hasattr(form, "review_all_offers"):
            kwargs["review_all_offers"] = bool(form.review_all_offers.data)
        if hasattr(form, "rejection_reason"):
            kwargs["rejection_reason"] = offerers_models.OffererRejectionReason(form.rejection_reason.data)

        api_function(offerer, current_user, **kwargs)

    flash(success_message, "success")

    return _render_offerers_to_validate(offerers_id=form.object_ids_list)


@validation_blueprint.route("/offerer/batch-validate-form", methods=["GET", "POST"])
@access_control.permission_required(perm_models.Permissions.VALIDATE_OFFERER)
def get_batch_validate_offerer_form() -> response_utils.BackofficeResponse:
    form = offerer_forms.BatchOffererValidationForm()

    if form.object_ids.data:
        information = _get_validation_action_information(form.object_ids_list)
    else:
        information = None

    return render_template(
        "components/dynamic/modal_form.html",
        target_id="#offerers-table",
        information=information,
        form=form,
        dst=url_for("backoffice.validation.batch_validate_offerer"),
        div_id="batch-validate-modal",
        title="Valider les entités juridiques",
        button_text="Valider les entités juridiques",
    )


@validation_blueprint.route("/offerer/batch-validate", methods=["POST"])
@access_control.permission_required(perm_models.Permissions.VALIDATE_OFFERER)
def batch_validate_offerer() -> response_utils.BackofficeResponse:
    try:
        return _offerer_batch_action(
            offerers_api.validate_offerer,
            "Les entités juridiques sélectionnées ont été validées",
            offerer_forms.BatchOffererValidationForm,
        )
    except offerers_exceptions.OffererAlreadyValidatedException:
        mark_transaction_as_invalid()
        flash("Au moins une des entités juridiques a déjà été validée", "warning")
        return ""


@validation_blueprint.route("/offerer/batch-pending-form", methods=["GET", "POST"])
@access_control.permission_required(perm_models.Permissions.VALIDATE_OFFERER)
def get_batch_offerer_pending_form() -> response_utils.BackofficeResponse:
    form = offerer_forms.BatchCommentAndTagOffererForm()
    if form.object_ids.data:
        if not form.validate():
            mark_transaction_as_invalid()
            flash(response_utils.build_form_error_msg(form), "warning")
            return _redirect_after_offerer_validation_action()

        offerers = (
            db.session.query(offerers_models.Offerer)
            .filter(offerers_models.Offerer.id.in_(form.object_ids_list))
            .options(
                sa_orm.load_only(offerers_models.Offerer.id),
                sa_orm.joinedload(offerers_models.Offerer.tags).load_only(
                    offerers_models.OffererTag.id, offerers_models.OffererTag.label
                ),
            )
            .all()
        )
        tags = list(set.intersection(*[set(offerer.tags) for offerer in offerers]))

        if len(tags) > 0:
            form.tags.data = tags

    return render_template(
        "components/dynamic/modal_form.html",
        target_id="#offerers-table",
        form=form,
        dst=url_for("backoffice.validation.batch_set_offerer_pending"),
        div_id="batch-pending-modal",
        title="Mettre en attente les entités juridiques",
        button_text="Mettre en attente les entités juridiques",
    )


@validation_blueprint.route("/offerer/batch-pending", methods=["POST"])
@access_control.permission_required(perm_models.Permissions.VALIDATE_OFFERER)
def batch_set_offerer_pending() -> response_utils.BackofficeResponse:
    return _offerer_batch_action(
        offerers_api.set_offerer_pending,
        "Les entités juridiques sélectionnées ont été mises en attente",
        offerer_forms.BatchCommentAndTagOffererForm,
    )


@validation_blueprint.route("/offerer/batch-reject-form", methods=["GET", "POST"])
@access_control.permission_required(perm_models.Permissions.VALIDATE_OFFERER)
def get_batch_reject_offerer_form() -> response_utils.BackofficeResponse:
    form = offerer_forms.BatchOffererRejectionForm()

    if form.object_ids.data:
        information = _get_validation_action_information(form.object_ids_list)
    else:
        information = None

    return render_template(
        "components/dynamic/modal_form.html",
        target_id="#offerers-table",
        information=information,
        form=form,
        dst=url_for("backoffice.validation.batch_reject_offerer"),
        div_id="batch-reject-modal",
        title="Rejeter les entités juridiques",
        button_text="Rejeter les entités juridiques",
    )


@validation_blueprint.route("/offerer/batch-reject", methods=["POST"])
@access_control.permission_required(perm_models.Permissions.VALIDATE_OFFERER)
def batch_reject_offerer() -> response_utils.BackofficeResponse:
    try:
        return _offerer_batch_action(
            offerers_api.reject_offerer,
            "Les entités juridiques sélectionnées ont été rejetées",
            offerer_forms.BatchOffererRejectionForm,
        )
    except offerers_exceptions.OffererAlreadyRejectedException:
        mark_transaction_as_invalid()
        flash("Une des entités juridiques a déjà été rejetée", "warning")
        return ""


# #
# USER OFFERER
# #


def _get_serialized_user_offerer_last_comment(
    offerer: offerers_models.Offerer, user_id: int | None = None
) -> str | None:
    last = max(
        (
            action
            for action in offerer.action_history
            if bool(action.comment)
            and action.userId == user_id
            and action.actionType
            in (
                history_constants.ActionType.USER_OFFERER_NEW,
                history_constants.ActionType.USER_OFFERER_PENDING,
                history_constants.ActionType.USER_OFFERER_VALIDATED,
                history_constants.ActionType.USER_OFFERER_REJECTED,
                history_constants.ActionType.USER_OFFERER_DELETED,
                history_constants.ActionType.COMMENT,
            )
        ),
        key=lambda action: action.actionDate,
        default=None,
    )
    if last is not None:
        return last.comment

    return None


def _display_users_offerers(user_offerers_ids: list[int]) -> response_utils.BackofficeResponse:
    items = []
    if user_offerers_ids:
        items = validation_repository.list_users_offerers_to_be_validated(
            user_offerers_ids=user_offerers_ids,
        ).all()

    return render_template(
        "offerer/user_offerer_validation_rows.html",
        items=items,
    )


@validation_blueprint.route("/user-offerer", methods=["GET"])
def list_offerers_attachments_to_validate() -> response_utils.BackofficeResponse:
    form = offerer_forms.UserOffererValidationListForm(formdata=request_utils.get_query_params())
    if not form.validate():
        mark_transaction_as_invalid()
        return render_template("offerer/user_offerer_validation.html", rows=[], form=form), 400

    # new and pending attachments by default
    if not form.status.data:
        form.status.data = [ValidationStatus.NEW.value]

    users_offerers = validation_repository.list_users_offerers_to_be_validated(
        q=form.q.data,
        regions=form.regions.data,
        tags=form.tags.data,
        status=form.status.data,
        last_instructor_ids=form.instructors.data,
        offerer_status=form.offerer_status.data,
        from_datetime=date_utils.date_to_localized_datetime(form.from_date.data, datetime.datetime.min.time()),
        to_datetime=date_utils.date_to_localized_datetime(form.to_date.data, datetime.datetime.max.time()),
    )

    sorted_users_offerers: sa_orm.Query = users_offerers.order_by(
        getattr(getattr(offerers_models.UserOfferer, form.sort.data), form.order.data)()
    )

    paginated_users_offerers = search_utils.paginate(
        query=sorted_users_offerers,
        page=int(form.data["page"]),
        per_page=int(form.data["limit"]),
    )

    form_url = partial(url_for, ".list_offerers_attachments_to_validate", **form.raw_data)
    next_pages_urls = search_utils.pagination_links(form_url, int(form.data["page"]), paginated_users_offerers.pages)

    date_created_sort_url = form_url(
        sort="dateCreated", order="desc" if form.sort.data == "dateCreated" and form.order.data == "asc" else "asc"
    )

    form.page.data = 1  # Reset to first page when form is submitted ("Appliquer" clicked)

    autocomplete.prefill_bo_users_choices(form.instructors)

    return render_template(
        "offerer/user_offerer_validation.html",
        rows=paginated_users_offerers,
        form=form,
        next_pages_urls=next_pages_urls,
        date_created_sort_url=date_created_sort_url,
    )


def _redirect_after_user_offerer_validation_action(offerer_id: int) -> response_utils.BackofficeResponse:
    dst_url = url_for("backoffice.offerer.get", offerer_id=offerer_id, active_tab="users")

    if referrer := request.referrer:
        referrer_path = urlparse(referrer).path
        dst_path = urlparse(dst_url).path

        if referrer_path != dst_path:
            return request_utils.safe_redirect_back(request, dst_url + "#offerer_details_frame")

    return redirect(dst_url + "#offerer_details_frame", code=303)


def _redirect_after_user_offerer_validation_action_list() -> response_utils.BackofficeResponse:
    return request_utils.safe_redirect_back(
        request, url_for("backoffice.validation.list_offerers_attachments_to_validate")
    )


user_offerer_blueprint = backoffice_blueprint.child_backoffice_blueprint(
    "user_offerer",
    __name__,
    url_prefix="/pro/user_offerer/<int:user_offerer_id>",
    permission=perm_models.Permissions.VALIDATE_OFFERER,
)


def _load_user_offerer(user_offerer_id: int) -> offerers_models.UserOfferer:
    user_offerer = (
        db.session.query(offerers_models.UserOfferer)
        .filter_by(id=user_offerer_id)
        .options(
            sa_orm.joinedload(offerers_models.UserOfferer.user).load_only(users_models.User.email),
            sa_orm.joinedload(offerers_models.UserOfferer.offerer).load_only(
                offerers_models.Offerer.id, offerers_models.Offerer.name
            ),
        )
        .one_or_none()
    )

    if not user_offerer:
        raise NotFound()

    return user_offerer


@validation_blueprint.route("/user-offerer/<int:user_offerer_id>/validate", methods=["GET"])
@access_control.permission_required(perm_models.Permissions.VALIDATE_OFFERER)
def get_validate_user_offerer_form(user_offerer_id: int) -> response_utils.BackofficeResponse:
    user_offerer = _load_user_offerer(user_offerer_id)

    form = offerer_forms.OptionalCommentForm()

    kwargs = {
        "form": form,
        "dst": url_for("backoffice.validation.validate_user_offerer", user_offerer_id=user_offerer.id),
        "div_id": f"validate-modal-{user_offerer.id}",  # must be consistent with parameter passed to build_lazy_modal
        "title": f"Valider le rattachement à {user_offerer.offerer.name.upper()}",
        "information": Markup("Compte pro : <strong>{email}</strong>").format(email=user_offerer.user.email),
        "button_text": "Valider le rattachement",
        "ajax_submit": request_utils.is_request_from_htmx(),
    }
    if kwargs["ajax_submit"]:
        kwargs["target_id"] = f"#user-offerer-row-{user_offerer_id}"

    return render_template("components/dynamic/modal_form.html", **kwargs)


@validation_blueprint.route("/user-offerer/<int:user_offerer_id>/validate", methods=["POST"])
@access_control.permission_required(perm_models.Permissions.VALIDATE_OFFERER)
def validate_user_offerer(user_offerer_id: int) -> response_utils.BackofficeResponse:
    user_offerer = _load_user_offerer(user_offerer_id)

    form = offerer_forms.OptionalCommentForm()
    if not form.validate():
        mark_transaction_as_invalid()
        flash(response_utils.build_form_error_msg(form), "warning")
        if request_utils.is_request_from_htmx():
            return _display_users_offerers([user_offerer.id])
        return _redirect_after_user_offerer_validation_action(user_offerer.offerer.id)

    try:
        offerers_api.validate_offerer_attachment(user_offerer, current_user, comment=form.comment.data)
    except offerers_exceptions.UserOffererAlreadyValidatedException:
        mark_transaction_as_invalid()
        flash(
            Markup(
                "Le rattachement de <b>{email}</b> à l'entité juridique <b>{offerer_name}</b> est déjà validé"
            ).format(email=user_offerer.user.email, offerer_name=user_offerer.offerer.name),
            "warning",
        )
        if request_utils.is_request_from_htmx():
            return _display_users_offerers([])
        return _redirect_after_user_offerer_validation_action(user_offerer.offerer.id)

    flash(
        Markup("Le rattachement de <b>{email}</b> à l'entité juridique <b>{offerer_name}</b> a été validé").format(
            email=user_offerer.user.email, offerer_name=user_offerer.offerer.name
        ),
        "success",
    )
    if request_utils.is_request_from_htmx():
        return _display_users_offerers([user_offerer_id])
    return _redirect_after_user_offerer_validation_action(user_offerer.offerer.id)


@validation_blueprint.route("/user-offerer/batch-validate", methods=["GET"])
@access_control.permission_required(perm_models.Permissions.VALIDATE_OFFERER)
def get_batch_validate_user_offerer_form() -> response_utils.BackofficeResponse:
    form = offerer_forms.BatchOptionalCommentForm(request.args)
    return render_template(
        "components/dynamic/modal_form.html",
        target_id="#validate-user-offerer-table",
        form=form,
        dst=url_for("backoffice.validation.batch_validate_user_offerer"),
        div_id="batch-validate-modal",
        title="Valider le rattachement",
        button_text="Valider le rattachement",
    )


@validation_blueprint.route("/user-offerer/batch-reject", methods=["GET"])
@access_control.permission_required(perm_models.Permissions.VALIDATE_OFFERER)
def get_batch_reject_user_offerer_form() -> response_utils.BackofficeResponse:
    form = offerer_forms.BatchOptionalCommentForm(request.args)
    return render_template(
        "components/dynamic/modal_form.html",
        target_id="#validate-user-offerer-table",
        form=form,
        dst=url_for("backoffice.validation.batch_reject_user_offerer"),
        div_id="batch-reject-modal",
        title="Rejeter le rattachement",
        button_text="Rejeter le rattachement",
    )


@validation_blueprint.route("/user-offerer/batch-pending", methods=["GET"])
@access_control.permission_required(perm_models.Permissions.VALIDATE_OFFERER)
def get_batch_user_offerer_pending_form() -> response_utils.BackofficeResponse:
    form = offerer_forms.BatchOptionalCommentForm(request.args)
    return render_template(
        "components/dynamic/modal_form.html",
        target_id="#validate-user-offerer-table",
        form=form,
        dst=url_for("backoffice.validation.batch_set_user_offerer_pending"),
        div_id="batch-pending-modal",
        title="Mettre en attente le rattachement",
        button_text="Mettre en attente le rattachement",
    )


@validation_blueprint.route("/user-offerer/<int:user_offerer_id>/reject", methods=["GET"])
@access_control.permission_required(perm_models.Permissions.VALIDATE_OFFERER)
def get_reject_user_offerer_form(user_offerer_id: int) -> response_utils.BackofficeResponse:
    user_offerer = _load_user_offerer(user_offerer_id)

    form = offerer_forms.OptionalCommentForm()

    kwargs = {
        "form": form,
        "dst": url_for("backoffice.validation.reject_user_offerer", user_offerer_id=user_offerer.id),
        "div_id": f"reject-modal-{user_offerer.id}",  # must be consistent with parameter passed to build_lazy_modal
        "title": f"Rejeter le rattachement à {user_offerer.offerer.name.upper()}",
        "button_text": "Rejeter le rattachement",
        "ajax_submit": request_utils.is_request_from_htmx(),
    }
    if kwargs["ajax_submit"]:
        kwargs["target_id"] = f"#user-offerer-row-{user_offerer_id}"

    return render_template("components/dynamic/modal_form.html", **kwargs)


@validation_blueprint.route("/user-offerer/<int:user_offerer_id>/reject", methods=["POST"])
@access_control.permission_required(perm_models.Permissions.VALIDATE_OFFERER)
def reject_user_offerer(user_offerer_id: int) -> response_utils.BackofficeResponse:
    user_offerer = _load_user_offerer(user_offerer_id)

    form = offerer_forms.OptionalCommentForm()
    if not form.validate():
        mark_transaction_as_invalid()
        flash(response_utils.build_form_error_msg(form), "warning")
        if request_utils.is_request_from_htmx():
            return _display_users_offerers([user_offerer.id])
        return _redirect_after_user_offerer_validation_action(user_offerer.offerer.id)

    offerers_api.reject_offerer_attachment(user_offerer, current_user, form.comment.data)

    flash(
        Markup("Le rattachement de <b>{email}</b> à l'entité juridique <b>{offerer_name}</b> a été rejeté").format(
            email=user_offerer.user.email, offerer_name=user_offerer.offerer.name
        ),
        "success",
    )
    if request_utils.is_request_from_htmx():
        return _display_users_offerers([user_offerer.id])
    return _redirect_after_user_offerer_validation_action(user_offerer.offerer.id)


@validation_blueprint.route("/user-offerer/<int:user_offerer_id>/pending", methods=["GET"])
@access_control.permission_required(perm_models.Permissions.VALIDATE_OFFERER)
def get_user_offerer_pending_form(user_offerer_id: int) -> response_utils.BackofficeResponse:
    user_offerer = _load_user_offerer(user_offerer_id)

    form = offerer_forms.OptionalCommentForm()

    kwargs = {
        "form": form,
        "dst": url_for("backoffice.validation.set_user_offerer_pending", user_offerer_id=user_offerer.id),
        "div_id": f"pending-modal-{user_offerer.id}",  # must be consistent with parameter passed to build_lazy_modal
        "title": f"Mettre en attente le rattachement à {user_offerer.offerer.name.upper()}",
        "button_text": "Mettre en attente le rattachement",
        "ajax_submit": request_utils.is_request_from_htmx(),
    }

    if kwargs["ajax_submit"]:
        kwargs["target_id"] = f"#user-offerer-row-{user_offerer_id}"

    return render_template("components/dynamic/modal_form.html", **kwargs)


@validation_blueprint.route("/user-offerer/<int:user_offerer_id>/pending", methods=["POST"])
@access_control.permission_required(perm_models.Permissions.VALIDATE_OFFERER)
def set_user_offerer_pending(user_offerer_id: int) -> response_utils.BackofficeResponse:
    user_offerer = _load_user_offerer(user_offerer_id)

    form = offerer_forms.OptionalCommentForm()
    if not form.validate():
        mark_transaction_as_invalid()
        flash(response_utils.build_form_error_msg(form), "warning")
        if request_utils.is_request_from_htmx():
            return _display_users_offerers([user_offerer.id])
        return _redirect_after_user_offerer_validation_action(user_offerer.offerer.id)

    offerers_api.set_offerer_attachment_pending(user_offerer, current_user, form.comment.data)
    flash(
        Markup(
            "Le rattachement de <b>{email}</b> à l'entité juridique <b>{offerer_name}</b> a été mis en attente"
        ).format(email=user_offerer.user.email, offerer_name=user_offerer.offerer.name),
        "success",
    )
    if request_utils.is_request_from_htmx():
        return _display_users_offerers([user_offerer.id])
    return _redirect_after_user_offerer_validation_action(user_offerer.offerer.id)


def _user_offerer_batch_action(
    api_function: typing.Callable[[offerers_models.UserOfferer, users_models.User, str | None], None],
    success_message: str,
) -> response_utils.BackofficeResponse:
    form = offerer_forms.BatchOptionalCommentForm()
    if not form.validate():
        flash(response_utils.build_form_error_msg(form), "warning")
        return _display_users_offerers([])

    user_offerers = (
        db.session.query(offerers_models.UserOfferer)
        .filter(offerers_models.UserOfferer.id.in_(form.object_ids_list))
        .all()
    )

    for user_offerer in user_offerers:
        api_function(user_offerer, current_user, form.comment.data)
    flash(success_message, "success")

    return _display_users_offerers(form.object_ids_list)


@validation_blueprint.route("/user-offerer/batch-pending", methods=["POST"])
@access_control.permission_required(perm_models.Permissions.VALIDATE_OFFERER)
def batch_set_user_offerer_pending() -> response_utils.BackofficeResponse:
    return _user_offerer_batch_action(
        offerers_api.set_offerer_attachment_pending, "Les rattachements ont été mis en attente"
    )


@validation_blueprint.route("/user-offerer/batch-reject", methods=["POST"])
@access_control.permission_required(perm_models.Permissions.VALIDATE_OFFERER)
def batch_reject_user_offerer() -> response_utils.BackofficeResponse:
    try:
        return _user_offerer_batch_action(
            offerers_api.reject_offerer_attachment, "Les rattachements sélectionnés ont été rejetés"
        )
    except offerers_exceptions.UserOffererAlreadyValidatedException:
        mark_transaction_as_invalid()
        flash("Au moins un des rattachements est déjà rejeté", "warning")
        return _redirect_after_user_offerer_validation_action_list()


@validation_blueprint.route("/user-offerer/batch-validate", methods=["POST"])
@access_control.permission_required(perm_models.Permissions.VALIDATE_OFFERER)
def batch_validate_user_offerer() -> response_utils.BackofficeResponse:
    try:
        return _user_offerer_batch_action(
            offerers_api.validate_offerer_attachment, "Les rattachements sélectionnés ont été validés"
        )
    except offerers_exceptions.UserOffererAlreadyValidatedException:
        mark_transaction_as_invalid()
        flash("Au moins un des rattachements est déjà validé", "warning")
        return _display_users_offerers([])
