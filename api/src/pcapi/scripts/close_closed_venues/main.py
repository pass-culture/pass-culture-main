"""
Job console documentation here: https://www.notion.so/passcultureapp/Documentation-Job-Console-769beeacd5a146de9c97b6f8ee544276

You can start the job from the infra repository with github cli :

gh workflow run on_dispatch_pcapi_console_job.yaml \
  -f ENVIRONMENT_SHORT_NAME=tst \
  -f RESOURCES="512Mi/.5" \
  -f BRANCH_NAME=PC-44666-backend-script-global-de-rattrapage \
  -f NAMESPACE=close_closed_venues \
  -f SCRIPT_ARGUMENTS="";

"""

import argparse
import itertools
import logging
import typing
from collections.abc import Mapping
from functools import partial

import pydantic
import sqlalchemy.orm as sa_orm
from google.cloud import bigquery
from google.cloud.bigquery import ArrayQueryParameter

import pcapi.core.criteria.api as criteria_api
from pcapi import settings
from pcapi.connectors.big_query.queries.base import MalformedRow
from pcapi.core.criteria import constants as criteria_constants
from pcapi.core.history import api as history_api
from pcapi.core.history import constants as history_constants
from pcapi.core.mails import models as mails_models
from pcapi.core.mails import send
from pcapi.core.mails.transactional.brevo_template_ids import TransactionalEmail
from pcapi.core.offerers import api as offerers_api
from pcapi.core.offerers import models as offerers_models
from pcapi.models import db
from pcapi.utils.transaction_manager import atomic
from pcapi.utils.transaction_manager import on_commit


logger = logging.getLogger(__name__)


Row = bigquery.table.Row
RowIterator = typing.Generator[Row]


class ClosedVenueSirenModel(pydantic.BaseModel):
    siret: str


def run_query(query: str, page_size: int, sirets: tuple[str]) -> RowIterator:
    client = bigquery.Client()
    job_config = bigquery.QueryJobConfig(query_parameters=[ArrayQueryParameter("sirets", "STRING", sirets)])
    query_job = client.query(query, job_config=job_config)
    return (row for row in query_job.result(page_size))


def execute_query(sirets: tuple[str], page_size: int = 1_000) -> typing.Iterator[ClosedVenueSirenModel]:
    raw_query = f"""
        SELECT
            DISTINCT siret
        FROM
            `{settings.BIG_QUERY_CLEANED_TABLE_BASENAME}.siret_data`
        WHERE
            siret IN UNNEST(@sirets) AND etatAdministratifEtablissement = 'F'
    """
    rows = run_query(raw_query, page_size=page_size, sirets=sirets)
    for index, row in enumerate(rows):
        try:
            yield ClosedVenueSirenModel(**typing.cast(Mapping, row))
        except (pydantic.ValidationError, TypeError) as err:
            raise MalformedRow(msg=str(row), index=index, model=ClosedVenueSirenModel, raw_query=raw_query) from err


def _mark_as_closed(venue: offerers_models.Venue) -> None:
    criteria_api.link_criterion_to_venue(
        criterion=criteria_api.get_or_create_criteria(
            name=criteria_constants.CLOSURE_DETECTED_LABEL,
            description=criteria_constants.CLOSURE_DETECTED_DESCRIPTION,
            category_labels=[criteria_constants.SUPPORT_CATEGORY_LABEL],
        ),
        venue=venue,
    )
    db.session.add(
        history_api.add_action(
            action_type=history_constants.ActionType.VENUE_ADD_CLOSURE_TAG,
            author=None,
            venue=venue,
        )
    )

    on_commit(partial(logger.info, "Adding closure tag to venue: done.", extra={"venue_id": venue.id}))


def _send_warning_email(venue: offerers_models.Venue) -> None:
    if not venue.bookingEmail:
        return

    on_commit(
        partial(
            send,
            recipients=[venue.bookingEmail],
            data=mails_models.TransactionalEmailData(
                template=TransactionalEmail.VENUE_SHOULD_BE_CLOSED.value,
                params={
                    "SIRET": venue.siret,
                    "VENUE_PUBLIC_NAME": venue.publicName,
                },
            ),
        )
    )


def is_offerer_opened(offerer: offerers_models.Offerer) -> bool:
    return offerer.isNew or offerer.isPending or offerer.isValidated


def main(apply: bool) -> None:
    # get all sirets
    sirets = [
        siret
        for (siret,) in db.session.query(offerers_models.Venue.siret)
        .join(offerers_models.Venue.managingOfferer)
        .filter(
            offerers_models.Venue.siret.is_not(None),
        )
    ]

    total_venues_scanned = 0
    venues_to_close_count = 0
    venue_ids = []

    # process by batches
    for batched_siret in itertools.batched(sirets, 10_000):
        print(f"Batch (total found to close={total_venues_scanned}, to close={venues_to_close_count})")
        for siret_model in execute_query(batched_siret):
            with atomic(apply=apply):
                venue = (
                    db.session.query(offerers_models.Venue)
                    .options(sa_orm.joinedload(offerers_models.Venue.managingOfferer))
                    .filter(offerers_models.Venue.siret == siret_model.siret)
                    .one()
                )
                total_venues_scanned += 1
                if not venue.is_closed and not offerers_api._has_been_tagged_as_closed(venue):
                    venues_to_close_count += 1
                    _mark_as_closed(venue)
                    venue_ids.append(venue.id)
                    if (
                        apply
                        and is_offerer_opened(venue.managingOfferer)
                        and venue.validationStatus == offerers_models.VenueValidationStatus.APPROVED
                    ):
                        _send_warning_email(venue)
    print(venues_to_close_count, total_venues_scanned)

    logger.info(f"closing {venues_to_close_count} venues", extra={"venue_ids": venue_ids})


if __name__ == "__main__":
    from pcapi.app import app

    app.app_context().push()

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
