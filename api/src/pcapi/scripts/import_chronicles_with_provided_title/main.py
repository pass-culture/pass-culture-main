"""
gh workflow run on_dispatch_pcapi_console_job.yaml \
  -f ENVIRONMENT_SHORT_NAME=tst \
  -f RESOURCES="512Mi/.5" \
  -f BRANCH_NAME=igabriele/PC-44711 \
  -f NAMESPACE=import_chronicles_with_provided_title \
  -f SCRIPT_ARGUMENTS="";

Following PC-44212 (https://github.com/pass-culture/pass-culture-main/pull/25199),
import the book, cine and scene club chronicles whose product was answered with the "other" choice, submitted before the chronicle import kept them.
"""

import argparse
import logging
import typing
from datetime import datetime

import sqlalchemy as sa

from pcapi import settings
from pcapi.connectors import typeform
from pcapi.core.chronicles import api as chronicles_api
from pcapi.core.chronicles import constants as chronicles_constants
from pcapi.core.chronicles import models as chronicles_models
from pcapi.flask_app import create_app
from pcapi.models import db
from pcapi.utils import date as date_utils
from pcapi.utils.transaction_manager import atomic


logger = logging.getLogger(__name__)


def get_all_responses(form_id: str) -> typing.Iterator[typeform.TypeformResponse]:
    yielded_response_ids: set[str] = set()
    since: datetime | None = None
    while True:
        responses = typeform.get_responses(
            form_id=form_id,
            num_results=settings.TYPEFORM_IMPORT_CHUNK_SIZE,
            sort="submitted_at,asc",
            since=since,
        )
        new_responses = [response for response in responses if response.response_id not in yielded_response_ids]
        if not new_responses:
            return
        for response in new_responses:
            yielded_response_ids.add(response.response_id)
            yield response
        since = max(date_utils.to_naive_utc_datetime(response.date_submitted) for response in responses)


def has_other_choice_product(response: typeform.TypeformResponse, club_data: chronicles_constants.ClubData) -> bool:
    return any(
        answer.field_id == club_data.club_enum.PRODUCT_IDENTIFIER_FIELD_ID.value
        and hasattr(club_data.club_enum, "OTHER_CHOICE_ID")
        and answer.choice_id == club_data.club_enum.OTHER_CHOICE_ID.value
        for answer in response.answers
    )


def chronicle_exists(response_id: str) -> bool:
    return db.session.query(
        sa.exists().where(chronicles_models.Chronicle.externalId == response_id),
    ).scalar()


def import_club_chronicles(club_data: chronicles_constants.ClubData, apply: bool) -> None:
    last_chronicle_date = chronicles_api._get_last_chronicle_date(club_data.club_type)
    if last_chronicle_date is None:
        logger.info(
            "Import chronicles with provided title: no chronicle yet, nothing to import",
            extra={"club_type": club_data.club_type.value},
        )
        return

    scanned_count = 0
    matched_count = 0
    already_present_count = 0
    imported_count = 0
    for response in get_all_responses(club_data.club_enum.FORM_ID.value):
        # We don't want to break the next cron import
        if date_utils.to_naive_utc_datetime(response.date_submitted) > last_chronicle_date:
            break
        scanned_count += 1
        if not has_other_choice_product(response, club_data):
            continue
        matched_count += 1
        if chronicle_exists(response.response_id):
            already_present_count += 1
            continue
        with atomic(apply=apply):
            chronicles_api.save_chronicle(
                response,
                club_constants=club_data.club_enum,
                club_type=club_data.club_type,
                product_identifier_type=club_data.product_identifier_type,
            )
            if chronicle_exists(response.response_id):
                imported_count += 1

    logger.info(
        "Import chronicles with provided title: done",
        extra={
            "apply": apply,
            "club_type": club_data.club_type.value,
            "last_chronicle_date": last_chronicle_date.isoformat(),
            "scanned_count": scanned_count,
            "matched_count": matched_count,
            "already_present_count": already_present_count,
            "imported_count": imported_count,
            "ignored_count": matched_count - already_present_count - imported_count,
        },
    )


def main(apply: bool) -> None:
    for club_data in (
        chronicles_constants.BOOK_CLASS,
        chronicles_constants.CINE_CLASS,
        chronicles_constants.SCENE_CLASS,
    ):
        import_club_chronicles(club_data, apply)


if __name__ == "__main__":
    create_app().app_context().push()

    # Only `prd` sets the real Typeform backend: force it so the script can be evaluated on staging.
    settings.TYPEFORM_BACKEND = "pcapi.connectors.typeform.TypeformBackend"

    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    main(apply=args.apply)

    if args.apply:
        logger.info("Finished")
        db.session.commit()
    else:
        logger.info("Finished dry run, rollback")
        db.session.rollback()
