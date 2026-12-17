import re
import typing
from urllib.parse import urlparse

import sqlalchemy.orm as sa_orm
import wtforms
from flask_wtf import FlaskForm
from wtforms import fields as wtforms_fields
from wtforms import validators

from pcapi.connectors import acceslibre as acceslibre_connector
from pcapi.connectors.dms.models import GraphQLApplicationStates
from pcapi.core.geography import constants as geography_constants
from pcapi.core.offerers import constants as offerers_constants
from pcapi.core.offerers import models as offerers_models
from pcapi.core.permissions import models as perm_models
from pcapi.models import db
from pcapi.routes.backoffice import filters
from pcapi.routes.backoffice.forms import empty as empty_forms
from pcapi.routes.backoffice.forms import fields
from pcapi.routes.backoffice.forms import utils
from pcapi.routes.backoffice.forms.constants import area_choices
from pcapi.routes.backoffice.utils import tags as tags_utils
from pcapi.routes.backoffice.utils.access_control import has_current_user_permission
from pcapi.routes.backoffice.utils.geography import get_regions_choices
from pcapi.utils import siren as siren_utils
from pcapi.utils import string as string_utils


DIGITS_AND_WHITESPACES_REGEX = re.compile(r"^[\d\s]+$")


class EditVenueForm(utils.PCForm):
    tags = fields.PCTomSelectField(
        "Tags", multiple=True, choices=[], validate_choice=False, endpoint="backoffice.autocomplete_criteria"
    )
    name = fields.PCStringField(
        "Nom juridique",
        validators=[
            validators.DataRequired("Information obligatoire"),
            validators.Length(min=1, max=140, message="doit contenir entre %(min)d et %(max)d caractères"),
        ],
    )
    public_name = fields.PCOptStringField(
        "Nom d'usage",
        validators=(wtforms.validators.Length(max=255, message="doit contenir moins de %(max)d caractères"),),
    )
    siret = fields.PCOptSiretField("SIRET")
    postal_address_autocomplete = fields.PcPostalAddressAutocomplete(
        "Adresse",
        street="street",
        ban_id="ban_id",
        insee_code="insee_code",
        city="city",
        postal_code="postal_code",
        latitude="latitude",
        longitude="longitude",
        is_manual_address="is_manual_address",
        required=True,
        has_reset=True,
        has_manual_editing=True,
        limit=10,
    )
    street = fields.PCStringField(
        "Adresse",
        initially_hidden=True,
        validators=(
            wtforms.validators.Length(
                min=1, max=200, message="L'adresse doit contenir entre %(min)d et %(max)d caractères"
            ),
        ),
    )
    postal_code = fields.PCPostalCodeField("Code postal", initially_hidden=True)  # match Address.postalCode case
    city = fields.PCStringField(
        "Ville",
        initially_hidden=True,
        validators=(
            wtforms.validators.Length(min=1, max=50, message="doit contenir entre %(min)d et %(max)d caractères"),
        ),
    )
    latitude = fields.PCStringField("Latitude", initially_hidden=True)
    longitude = fields.PCStringField("Longitude", initially_hidden=True)
    ban_id = fields.PCOptStringField(
        "Identifiant Base Adresse Nationale",
        initially_hidden=True,
        validators=(wtforms.validators.Length(max=20, message="doit contenir au maximum %(max)d caractères"),),
    )
    insee_code = fields.PCOptStringField(
        "Code INSEE",
        initially_hidden=True,
        validators=(wtforms.validators.Length(max=5, message="doit contenir au maximum %(max)d caractères"),),
    )
    is_manual_address = fields.PCOptHiddenField("Édition manuelle de l'adresse")
    booking_email = fields.PCEmailField("Email (notifications de réservation)")
    phone_number = fields.PCPhoneNumberField("Numéro de téléphone")  # match Venue.contact.postal_code case
    acceslibre_url = fields.PCOptStringField(
        "URL chez acceslibre",
        validators=(wtforms.validators.Optional(), wtforms.validators.URL()),
    )
    volunteering_url = fields.PCOptStringField(
        "URL chez JeVeuxAider.gouv.fr",
        validators=(wtforms.validators.Optional(), wtforms.validators.URL()),
    )

    def __init__(self, venue: offerers_models.Venue, *args: typing.Any, **kwargs: typing.Any) -> None:
        # save venue in order to validate the siret field
        self.venue = venue
        super().__init__(*args, **kwargs)

    def validate_public_name(self, public_name: fields.PCOptStringField) -> fields.PCOptStringField:
        # venue.publicName is no longer nullable in the database.
        # When cleared in the form, it is reset to the same (new) value as venue.name.
        if not public_name.data:
            public_name.data = self._fields["name"].data
        return public_name

    def filter_siret(self, raw_siret: str | None) -> str | None:
        # 'siret' field is disabled when user does not have permission, so it is not sent by the web browser,
        # force to ensure that is not considered as removed.
        if raw_siret is None and not has_current_user_permission(perm_models.Permissions.MOVE_SIRET):
            return self.venue.siret
        return raw_siret

    def validate_siret(self, siret: fields.PCStringField) -> fields.PCStringField:
        if siret.data:
            if not siren_utils.is_siret_or_ridet(siret.data):
                raise validators.ValidationError("Le format du SIRET n'est pas valide")

            if siret.data[:9] != self.venue.managingOfferer.siren:
                raise validators.ValidationError(
                    "Les 9 premiers caractères du SIRET doivent correspondre au SIREN de l'entité juridique"
                )

        return siret

    def validate_latitude(self, latitude: fields.PCOptStringField) -> fields.PCOptStringField:
        try:
            float_data = float(latitude.data)
        except ValueError:
            raise validators.ValidationError("La latitude doit s'écrire en degrés décimaux")
        if not -geography_constants.MAX_LATITUDE < float_data <= geography_constants.MAX_LATITUDE:
            raise validators.ValidationError(
                f"La latitude doit être comprise entre -{geography_constants.MAX_LATITUDE} et +{geography_constants.MAX_LATITUDE}"
            )
        return latitude

    def validate_longitude(self, longitude: fields.PCOptStringField) -> fields.PCOptStringField:
        try:
            float_data = float(longitude.data)
        except ValueError:
            raise validators.ValidationError("La longitude doit s'écrire en degrés décimaux")
        if not -geography_constants.MAX_LONGITUDE <= float_data <= geography_constants.MAX_LONGITUDE:
            raise validators.ValidationError(
                f"La longitude doit être comprise entre -{geography_constants.MAX_LONGITUDE} et +{geography_constants.MAX_LONGITUDE}"
            )
        return longitude

    def validate_acceslibre_url(self, acceslibre_url: fields.PCOptStringField) -> fields.PCOptStringField:
        if acceslibre_url.data and not (
            acceslibre_url.data.startswith("https://") or acceslibre_url.data.startswith("http://")
        ):
            raise validators.ValidationError("L'URL doit commencer par https:// ou http://")
        if acceslibre_url.data and len(acceslibre_url.data.split("/")) < 5:
            raise validators.ValidationError("L'URL doit contenir au moins cinq parties séparées par '/'")
        if acceslibre_url.data and (
            acceslibre_url.data.split("/")[-2] == "" or not utils.is_slug(acceslibre_url.data.split("/")[-2])
        ):
            raise validators.ValidationError(
                "L'URL doit se terminer par /<slug-chez-acceslibre>/ (un slug n'est composé que de minuscules et de tirets du milieu)"
            )
        if not acceslibre_connector.id_exists_at_acceslibre(slug=acceslibre_url.data.split("/")[-2]):
            raise validators.ValidationError("Cette URL n'existe pas chez acceslibre")
        if self.venue.isOpenToPublic is False and acceslibre_url.data:
            raise validators.ValidationError(
                "Vous ne pouvez pas ajouter d'url à ce partenaire culturel car il n'est pas ouvert au public"
            )

        return acceslibre_url

    def validate_volunteering_url(self, volunteering_url: fields.PCOptStringField) -> fields.PCOptStringField | None:
        if not volunteering_url.data:
            return None
        parsed = urlparse(str(volunteering_url.data))
        if parsed.netloc.replace("www.", "") != offerers_constants.JE_VEUX_AIDER_GOUV_BASE_URL:
            raise validators.ValidationError("Veuillez renseigner une URL provenant de la plateforme jeveuxaider.gouv")

        if not parsed.path.startswith("/organisations"):
            raise validators.ValidationError(
                "Veuillez renseigner l’URL de votre page organisation. Ex : https://www.jeveuxaider.gouv.fr/organisations/exemple"
            )

        return volunteering_url


class FraudForm(FlaskForm):
    confidence_level = fields.PCSelectField(
        "Validation des offres",
        choices=utils.choices_from_enum(
            offerers_models.OffererConfidenceLevel, formatter=filters.format_confidence_level
        ),
        default_text="Suivre les règles",
        validators=(wtforms.validators.Optional(""),),
    )
    comment = fields.PCOptCommentField("Commentaire visible uniquement par l'équipe Fraude et Conformité")

    def filter_confidence_level(self, raw_confidence_level: str | None) -> str | None:
        if not raw_confidence_level:
            return None  # instead of empty string
        return raw_confidence_level


class CommentForm(FlaskForm):
    comment = fields.PCCommentField("Commentaire interne pour le partenaire culturel")


def _get_all_venue_labels_query() -> sa_orm.Query:
    return db.session.query(offerers_models.VenueLabel).order_by(offerers_models.VenueLabel.label)


class GetVenuesListForm(utils.PCForm):
    class Meta:
        csrf = False

    q = fields.PCOptSearchField("ID ou liste d'ID de partenaire culturel, nom du partenaire culturel")
    activity = fields.PCSelectMultipleField(
        "Activité du partenaire culturel",
        choices=utils.choices_from_enum(offerers_models.Activity, formatter=filters.format_activity),
    )
    venue_label = fields.PCQuerySelectMultipleField(
        "Label",
        query_factory=_get_all_venue_labels_query,
        get_pk=lambda venue_label: venue_label.id,
        get_label=lambda venue_label: venue_label.label,
    )
    criteria = fields.PCTomSelectField(
        "Tags", multiple=True, choices=[], validate_choice=False, endpoint="backoffice.autocomplete_criteria"
    )
    offerer = fields.PCTomSelectField(
        "Entités juridiques",
        multiple=True,
        choices=[],
        validate_choice=False,
        endpoint="backoffice.autocomplete_offerers",
    )
    regions = fields.PCSelectMultipleField("Régions", choices=get_regions_choices())
    department = fields.PCSelectMultipleField("Départements", choices=area_choices)
    provider = fields.PCTomSelectField(
        "Partenaire technique",
        multiple=True,
        choices=[],
        validate_choice=False,
        endpoint="backoffice.autocomplete_providers",
    )
    only_validated_offerers = fields.PCSwitchBooleanField(
        "Uniquement les entités juridiques validées",
        full_row=True,
    )
    state = fields.PCSelectMultipleField(
        "État de fermeture",
        choices=utils.choices_from_enum(offerers_models.VenueState),
    )
    limit = fields.PCLimitField(
        "Nombre maximum de résultats",
        choices=(
            wtforms_fields.SelectChoice(100, "Afficher 100 résultats maximum"),
            wtforms_fields.SelectChoice(500, "Afficher 500 résultats maximum"),
            wtforms_fields.SelectChoice(1000, "Afficher 1000 résultats maximum"),
            wtforms_fields.SelectChoice(3000, "Afficher 3000 résultats maximum"),
        ),
        default="100",
        coerce=int,
        validators=(wtforms.validators.Optional(),),
    )
    order = wtforms.HiddenField(
        "order", default="desc", validators=(wtforms.validators.Optional(), wtforms.validators.AnyOf(("asc", "desc")))
    )

    def __init__(self, *args: typing.Any, **kwargs: typing.Any) -> None:
        super().__init__(*args, **kwargs)
        self._fields.move_to_end("q", last=False)
        if self.is_empty():
            # default value checked does not work in wtforms.BooleanField
            self.only_validated_offerers.data = True

    def is_empty(self) -> bool:
        return not any(
            (
                self.q.data,
                self.activity.data,
                self.venue_label.data,
                self.department.data,
                self.criteria.data,
                self.offerer.data,
                self.regions.data,
                self.state.data,
                self.provider.data,
            )
        )


class BatchEditVenuesForm(empty_forms.BatchForm):
    criteria = fields.PCTomSelectField(
        "Tags", multiple=True, choices=[], validate_choice=False, endpoint="backoffice.autocomplete_criteria"
    )


class RemovePricingPointForm(utils.PCForm):
    comment = fields.PCCommentField("Commentaire interne")
    override_revenue_check = fields.PCSwitchBooleanField(
        "Ignorer la limite de revenus annuels (accord de la comptabilité nécessaire)",
        full_row=True,
    )


class PricingPointForm(utils.PCForm):
    allow_self = True

    new_pricing_point = fields.PCSelectWithPlaceholderValueField(
        "Nouveau point de valorisation", choices=[], coerce=int
    )

    def __init__(self, venue: offerers_models.Venue, *args: typing.Any, **kwargs: typing.Any) -> None:
        super().__init__(*args, **kwargs)
        self.new_pricing_point.choices = [
            wtforms_fields.SelectChoice(offerer_venue.id, f"{offerer_venue.name} ({offerer_venue.siret})")
            for offerer_venue in venue.managingOfferer.managedVenues
            if offerer_venue.siret and (self.allow_self or offerer_venue.id != venue.id)
        ]


class RemoveSiretForm(RemovePricingPointForm, PricingPointForm):
    allow_self = False
    comment = fields.PCCommentField("Commentaire qui apparaîtra sur le partenaire culturel")


class CloseVenueForm(utils.PCForm):
    comment = fields.PCOptCommentField("Motif de la fermeture (optionnel)")
    dont_send_email = fields.PCSwitchBooleanField(
        "Ne pas envoyer de mail au partenaire culturel",
        full_row=True,
    )


class ReopenVenueForm(utils.PCForm):
    comment = fields.PCOptCommentField("Motif de la réouverture (optionnel)")


class VenueValidationListForm(utils.PCForm):
    class Meta:
        csrf = False

    q = fields.PCOptSearchField("Nom, SIREN, SIRET, code postal, dép., ville, email, nom de compte pro, ID DN CB")
    regions = fields.PCSelectMultipleField("Régions", choices=get_regions_choices())
    tags = fields.PCQuerySelectMultipleField(
        "Tags",
        query_factory=tags_utils.get_all_offerer_tags_query,
        get_pk=lambda tag: tag.id,
        get_label=lambda tag: tag.label or tag.name,
    )
    status = fields.PCSelectMultipleField(
        "États",
        choices=utils.choices_from_enum(
            offerers_models.VenueValidationStatus, formatter=filters.format_validation_status
        ),
    )
    ae_documents_received = fields.PCSelectMultipleField(
        "Documents reçus",
        choices=[
            wtforms_fields.SelectChoice("yes", "Oui"),
            wtforms_fields.SelectChoice("no", "Non"),
        ],
    )
    instructors = fields.PCTomSelectField(
        "Dernier instructeur",
        multiple=True,
        choices=[],
        validate_choice=False,
        endpoint="backoffice.autocomplete_bo_users",
    )
    dms_adage_status = fields.PCSelectMultipleField(
        "États du dossier DN ADAGE",
        choices=utils.choices_from_enum(GraphQLApplicationStates, filters.format_dms_application_status),
    )
    from_date = fields.PCDateField("Demande à partir du", validators=(wtforms.validators.Optional(),))
    to_date = fields.PCDateField("Demande jusqu'au", validators=(wtforms.validators.Optional(),))

    page = wtforms.HiddenField("page", default="1", validators=(wtforms.validators.Optional(),))
    limit = fields.PCLimitField(
        "Nombre maximum de résultats",
        choices=(
            wtforms_fields.SelectChoice(10, "Afficher 10 résultats maximum"),
            wtforms_fields.SelectChoice(25, "Afficher 25 résultats maximum"),
            wtforms_fields.SelectChoice(50, "Afficher 50 résultats maximum"),
            wtforms_fields.SelectChoice(100, "Afficher 100 résultats maximum"),
        ),
        default="100",
        coerce=int,
        validators=(wtforms.validators.Optional(),),
    )

    order = wtforms.HiddenField(
        "order", default="desc", validators=(wtforms.validators.Optional(), wtforms.validators.AnyOf(("asc", "desc")))
    )
    sort = wtforms.HiddenField(
        "sort",
        default="dateCreated",
        validators=(wtforms.validators.Optional(), wtforms.validators.AnyOf(("dateCreated",))),
    )

    def validate_q(self, q: fields.PCOptSearchField) -> fields.PCOptSearchField:
        if q.data:
            # Remove spaces from SIREN, IDs, postal code
            if DIGITS_AND_WHITESPACES_REGEX.match(q.data):
                q.data = re.sub(r"\s+", "", q.data)
            if string_utils.is_numeric(q.data) and len(q.data) not in (
                2,  # department
                3,  # department
                5,  # postal code
                siren_utils.RID7_LENGTH,
                siren_utils.SIREN_LENGTH,
                siren_utils.RIDET_LENGTH,
                siren_utils.SIRET_LENGTH,
                offerers_constants.DN_TOKEN_LENGTH,
            ):
                raise wtforms.validators.ValidationError(
                    "Le nombre de chiffres ne correspond pas à un SIREN, SIRET, RIDET, code postal, département ou ID DN CB"
                )
        return q


class OptionalCommentForm(FlaskForm):
    comment = fields.PCOptCommentField("Commentaire interne (optionnel)")


class VenueValidationForm(OptionalCommentForm):
    review_all_offers = fields.PCSwitchBooleanField("Revue manuelle de toutes les offres")


class BatchVenueValidationForm(empty_forms.BatchForm, VenueValidationForm):
    pass


class VenueRejectionForm(OptionalCommentForm):
    rejection_reason = fields.PCSelectField(
        "Raison du rejet",
        choices=utils.choices_from_enum(
            offerers_models.OffererRejectionReason, filters.format_offerer_rejection_reason
        ),
    )


class BatchVenueRejectionForm(empty_forms.BatchForm, VenueRejectionForm):
    pass


class CommentAndTagVenueForm(OptionalCommentForm):
    tags = fields.PCQuerySelectMultipleField(
        "Tags Homologation",
        query_factory=tags_utils.get_validation_tags_query,
        get_pk=lambda tag: tag.id,
        get_label=lambda tag: tag.label or tag.name,
    )


class BatchCommentAndTagVenueForm(empty_forms.BatchForm, CommentAndTagVenueForm):
    pass
