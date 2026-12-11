import logging

import pcapi.utils.cron as cron_decorators
from pcapi.models.feature import FeatureToggle
from pcapi.utils.blueprint import Blueprint

from . import api
from . import constants


blueprint = Blueprint(__name__, __name__)
logger = logging.getLogger(__name__)


@blueprint.cli.command("import_book_club_chronicle")
@cron_decorators.log_cron
def import_book_club_chronicle() -> None:
    if FeatureToggle.ENABLE_CHRONICLES_SYNC.is_active():
        api.import_club_chronicles(constants.BOOK_CLUB_FORM_ID)


@blueprint.cli.command("import_cine_club_chronicle")
@cron_decorators.log_cron
def import_cine_club_chronicle() -> None:
    if FeatureToggle.ENABLE_CHRONICLES_SYNC.is_active():
        api.import_club_chronicles(constants.CINE_CLUB_FORM_ID)


@blueprint.cli.command("import_album_club_chronicle")
@cron_decorators.log_cron
def import_album_club_chronicle() -> None:
    if FeatureToggle.ENABLE_CHRONICLES_SYNC.is_active():
        api.import_club_chronicles(constants.ALBUM_CLUB_FORM_ID)


@blueprint.cli.command("import_concert_club_chronicle")
@cron_decorators.log_cron
def import_concert_club_chronicle() -> None:
    if FeatureToggle.ENABLE_CHRONICLES_SYNC.is_active():
        api.import_club_chronicles(constants.CONCERT_CLUB_FORM_ID)


@blueprint.cli.command("import_scene_club_chronicle")
@cron_decorators.log_cron
def import_scene_club_chronicle() -> None:
    if FeatureToggle.ENABLE_CHRONICLES_SYNC.is_active():
        api.import_club_chronicles(constants.SCENE_CLUB_FORM_ID)


@blueprint.cli.command("import_music_club_chronicle")
@cron_decorators.log_cron
def import_music_club_chronicle() -> None:
    if FeatureToggle.ENABLE_CHRONICLES_SYNC.is_active():
        api.import_club_chronicles(constants.MUSIC_CLUB_FORM_ID)


@blueprint.cli.command("import_art_club_chronicle")
@cron_decorators.log_cron
def import_art_club_chronicle() -> None:
    if FeatureToggle.ENABLE_CHRONICLES_SYNC.is_active():
        api.import_club_chronicles(constants.ART_CLUB_FORM_ID)
