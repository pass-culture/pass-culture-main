import logging
from operator import attrgetter

from flask import flash
from flask import redirect
from flask import render_template
from flask import request
from flask import url_for
from flask_login import current_user
from markupsafe import Markup
from sqlalchemy.orm import joinedload
from sqlalchemy.orm import load_only
from werkzeug.exceptions import Forbidden
from werkzeug.exceptions import NotFound

from pcapi.core import mails
from pcapi.core.bookings import models as bookings_models
from pcapi.core.permissions import models as perm_models
from pcapi.core.users import api as users_api
from pcapi.core.users import constants as users_constants
from pcapi.core.users import models as users_models
from pcapi.core.users.email import update as email_update
from pcapi.models import db
from pcapi.routes.backoffice import blueprint as backoffice_blueprint
from pcapi.routes.backoffice.users import forms
from pcapi.routes.backoffice.utils import access_control
from pcapi.routes.backoffice.utils import request as request_utils
from pcapi.routes.backoffice.utils import response as response_utils
from pcapi.utils.requests import ExternalAPIException
from pcapi.utils.transaction_manager import mark_transaction_as_invalid


logger = logging.getLogger(__name__)

# This blueprint is for common actions on User, which can be beneficiary, pro, admin...
# Currently targets actions related to "Fraude & Conformité"
users_blueprint = backoffice_blueprint.child_backoffice_blueprint(
    "users",
    __name__,
    url_prefix="/users",
)


def _get_user_page_url(user: users_models.User) -> str:
    if user.backoffice_profile:
        return url_for("backoffice.bo_users.get_bo_user", user_id=user.id)
    if user.has_any_pro_role:
        return url_for("backoffice.pro_user.get", user_id=user.id)
    return url_for("backoffice.public_accounts.get_public_account", user_id=user.id)


def _redirect_to_user_page(user: users_models.User) -> response_utils.BackofficeResponse:
    url = _get_user_page_url(user)
    return request_utils.safe_redirect_back(request, url)


def _check_user_role_vs_backoffice_permission(user: users_models.User, unsuspend: bool = False) -> None:
    def _check_public_account_role() -> None:
        if unsuspend:
            if not access_control.has_current_user_permission(perm_models.Permissions.UNSUSPEND_USER):
                raise Forbidden()
        else:
            if not access_control.has_current_user_permission(perm_models.Permissions.SUSPEND_USER):
                raise Forbidden()

    if user.has_admin_role or user.backoffice_profile:
        if not access_control.has_current_user_permission(perm_models.Permissions.MANAGE_ADMIN_ACCOUNTS):
            raise Forbidden()
    elif user.has_any_pro_role:
        if not access_control.has_current_user_permission(perm_models.Permissions.PRO_FRAUD_ACTIONS):
            if not user.is_beneficiary:
                raise Forbidden()
            # user has pro or non attached pro role but is also beneficiary
            _check_public_account_role()
    else:  # not pro, not admin
        _check_public_account_role()


@users_blueprint.route("/<int:user_id>", methods=["GET"])
@access_control.permission_required_in(
    [
        perm_models.Permissions.READ_PUBLIC_ACCOUNT,
        perm_models.Permissions.READ_PRO_ENTITY,
        perm_models.Permissions.READ_ADMIN_ACCOUNTS,
    ]
)
def get_user(user_id: int) -> response_utils.BackofficeResponse:
    user = (
        db.session.query(users_models.User)
        .filter_by(id=user_id)
        .options(joinedload(users_models.User.backoffice_profile).load_only())
        .one_or_none()
    )
    if not user:
        raise NotFound()

    return redirect(
        location=_get_user_page_url(user),
        code=303,
    )


@users_blueprint.route("/<int:user_id>/suspend", methods=["POST"])
@access_control.permission_required_in(
    [
        perm_models.Permissions.SUSPEND_USER,
        perm_models.Permissions.PRO_FRAUD_ACTIONS,
        perm_models.Permissions.MANAGE_ADMIN_ACCOUNTS,
    ]
)
def suspend_user(user_id: int) -> response_utils.BackofficeResponse:
    user = (
        db.session.query(users_models.User)
        .filter_by(id=user_id)
        .populate_existing()
        .with_for_update(key_share=True)
        .one_or_none()
    )
    if not user:
        raise NotFound()

    _check_user_role_vs_backoffice_permission(user)

    form = forms.SuspendUserForm()
    if form.validate():
        users_api.suspend_account(
            user,
            reason=users_constants.SuspensionReason[form.reason.data],
            actor=current_user,
            comment=form.comment.data,
            is_backoffice_action=True,
        )
        email = user.email
        if getattr(form, "clear_email", None) and form.clear_email.data:
            email_update.clear_email_by_admin(user, author=current_user)
        flash(
            Markup("Le compte de l'utilisateur <b>{email}</b> ({user_id}) a été suspendu").format(
                email=email, user_id=user.id
            ),
            "success",
        )
    else:
        mark_transaction_as_invalid()
        flash("Les données envoyées sont invalides", "warning")

    return _redirect_to_user_page(user)


@users_blueprint.route("/<int:user_id>/unsuspend", methods=["POST"])
@access_control.permission_required_in(
    [
        perm_models.Permissions.UNSUSPEND_USER,
        perm_models.Permissions.PRO_FRAUD_ACTIONS,
        perm_models.Permissions.MANAGE_ADMIN_ACCOUNTS,
    ]
)
def unsuspend_user(user_id: int) -> response_utils.BackofficeResponse:
    user = (
        db.session.query(users_models.User)
        .filter_by(id=user_id)
        .populate_existing()
        .with_for_update(key_share=True)
        .one_or_none()
    )
    if not user:
        raise NotFound()

    _check_user_role_vs_backoffice_permission(user, unsuspend=True)

    form = forms.UnsuspendUserForm()
    if form.validate():
        users_api.unsuspend_account(user, current_user, comment=form.comment.data)
        if getattr(form, "reset_password", None) and form.reset_password.data:
            users_api.request_secure_password_reset(user)
        flash(
            Markup("Le compte de l'utilisateur <b>{email}</b> ({user_id}) a été réactivé").format(
                email=user.email, user_id=user.id
            ),
            "success",
        )
    else:
        mark_transaction_as_invalid()
        flash("Les données envoyées sont invalides", "warning")

    return _redirect_to_user_page(user)


def _render_batch_suspend_users_form(form: forms.BatchSuspendUsersForm) -> str:
    return render_template(
        "components/dynamic/modal_form.html",
        form=form,
        dst=url_for(".batch_suspend_users"),
        target_id="#batch-suspend-users-modal-content",
        modal_content_id="batch-suspend-users-modal-content",
        close_on_validation=False,
        title="Suspendre des utilisateurs en masse",
        information="Ajouter tous les ID d'utilisateurs à suspendre séparés par des virgules",
        button_text="Continuer",
    )


@users_blueprint.route("/batch-suspend-form", methods=["GET"])
@access_control.permission_required(perm_models.Permissions.BENEFICIARY_FRAUD_ACTIONS)
def get_batch_suspend_users_form() -> response_utils.BackofficeResponse:
    form = forms.BatchSuspendUsersForm(suspension_type=forms.SuspensionUserType.PUBLIC)
    return _render_batch_suspend_users_form(form)


def _check_users_to_suspend(ids_list: set[int]) -> tuple[list[users_models.User], list[str]]:
    users: list[users_models.User] = (
        db.session.query(users_models.User)
        .filter(users_models.User.id.in_(ids_list))
        .options(
            load_only(users_models.User.email, users_models.User.id, users_models.User.roles),
            joinedload(users_models.User.userBookings).load_only(bookings_models.Booking.status),
        )
        .all()
    )

    errors = []

    if len(users) != len(ids_list):
        ids_not_found = ids_list - {user.id for user in users}
        errors.append(f"ID non trouvés : {', '.join(str(id_) for id_ in sorted(ids_not_found))}")

    admins = [user for user in users if user.has_admin_role]
    if admins:
        data = ", ".join(f"{user.id} ({user.email})" for user in sorted(admins, key=attrgetter("id")))
        errors.append(f"ID correspondant à un utilisateur admin : {data}")

    pros = [user for user in users if user.has_any_pro_role]
    if pros:
        data = ", ".join(f"{user.id} ({user.email})" for user in sorted(pros, key=attrgetter("id")))
        errors.append(f"ID correspondant à un utilisateur pro : {data}")

    return users, errors


@users_blueprint.route("/batch-suspend", methods=["POST"])
@access_control.permission_required(perm_models.Permissions.BENEFICIARY_FRAUD_ACTIONS)
def batch_suspend_users() -> response_utils.BackofficeResponse:
    form = forms.BatchSuspendUsersForm()
    if not form.validate():
        mark_transaction_as_invalid()
        return _render_batch_suspend_users_form(form), 400

    users, errors = _check_users_to_suspend(form.get_user_ids())
    if errors:
        form.user_ids.errors += errors
        mark_transaction_as_invalid()
        return _render_batch_suspend_users_form(form), 400

    cancellable_bookings_count = len(
        [
            booking
            for user in users
            for booking in user.userBookings
            if booking.status == bookings_models.BookingStatus.CONFIRMED
        ]
    )
    return render_template(
        "accounts/batch_suspend.html",
        form=form,
        dst=url_for(".confirm_batch_suspend_users"),
        div_id="batch-suspend-users-form",
        users_count=len(users),
        cancellable_bookings_count=cancellable_bookings_count,
    )


@users_blueprint.route("/batch-suspend/confirm", methods=["POST"])
@access_control.permission_required(perm_models.Permissions.BENEFICIARY_FRAUD_ACTIONS)
def confirm_batch_suspend_users() -> response_utils.BackofficeResponse:
    form = forms.BatchSuspendUsersForm()
    if not form.validate():
        mark_transaction_as_invalid()
        return _render_batch_suspend_users_form(form), 400

    users, errors = _check_users_to_suspend(form.get_user_ids())
    if errors:
        form.user_ids.errors += errors
        mark_transaction_as_invalid()
        return _render_batch_suspend_users_form(form), 400

    for user in users:
        users_api.suspend_account(
            user,
            reason=users_constants.SuspensionReason[form.reason.data],
            actor=current_user,
            comment=form.comment.data,
        )

    if len(users) > 1:
        flash(f"{len(users)} comptes d'utilisateurs ont été suspendus", "success")
    else:
        mark_transaction_as_invalid()
        flash(f"{len(users)} compte d'utilisateur a été suspendu", "success")

    return redirect(url_for("backoffice.fraud.list_blacklisted_domain_names"), code=303)


@users_blueprint.route("/<int:user_id>/redirect-to-brevo", methods=["GET"])
@access_control.permission_required_in(
    [
        perm_models.Permissions.READ_PUBLIC_ACCOUNT,
        perm_models.Permissions.READ_PRO_ENTITY,
    ]
)
def redirect_to_brevo_user_page(user_id: int) -> response_utils.BackofficeResponse:
    user = db.session.query(users_models.User).filter_by(id=user_id).one_or_none()

    if not user:
        raise NotFound()
    try:
        user_url = mails.get_contact_url(user.email, user.has_any_pro_role)
    except ExternalAPIException as exp:
        mark_transaction_as_invalid()
        flash("Impossible de rediriger vers Brevo suite a une erreur inconnue", "warning")
        logger.error(
            "Brevo search: Unknown error",
            extra={
                "exception": exp,
                "request_type": "search",
                "user_id": user_id,
            },
        )
        return _redirect_to_user_page(user)

    if not user_url:
        flash(Markup("L'adresse <b>{email}</b> n'existe pas dans Brevo").format(email=user.email), "warning")
        return _redirect_to_user_page(user)

    return redirect(user_url)
