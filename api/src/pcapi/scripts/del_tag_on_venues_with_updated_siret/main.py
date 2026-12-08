"""
Job console documentation here: https://www.notion.so/passcultureapp/Documentation-Job-Console-769beeacd5a146de9c97b6f8ee544276

You can start the job from the infra repository with github cli :

gh workflow run on_dispatch_pcapi_console_job.yaml \
  -f ENVIRONMENT_SHORT_NAME=tst \
  -f RESOURCES="512Mi/.5" \
  -f BRANCH_NAME=PC-44953-script-fermeture-auto-j-90-ne-pas-fermer-une-structure-dont-le-siret-a-ete-modifie-apres-la-detection \
  -f NAMESPACE=del_tag_on_venues_with_updated_siret \
  -f SCRIPT_ARGUMENTS="";

"""

import argparse
import logging
import typing
from collections.abc import Mapping

import pydantic
from google.cloud import bigquery
from google.cloud.bigquery import ArrayQueryParameter

from pcapi import settings
from pcapi.connectors.big_query.queries.base import MalformedRow
from pcapi.core.criteria import api as criteria_api
from pcapi.core.criteria import constants as criteria_constants
from pcapi.core.criteria import models as criteria_models
from pcapi.core.history import api as history_api
from pcapi.core.offerers import models as offerers_models
from pcapi.models import db
from pcapi.utils.transaction_manager import atomic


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
        SELECT siret
        FROM `{settings.BIG_QUERY_CLEANED_TABLE_BASENAME}.siret_data`
        WHERE siret IN UNNEST(@sirets)
        QUALIFY
            ROW_NUMBER() OVER (PARTITION BY siret ORDER BY update_date DESC) = 1
            AND etatAdministratifEtablissement = 'A'
    """
    rows = run_query(raw_query, page_size=page_size, sirets=sirets)
    for index, row in enumerate(rows):
        try:
            yield ClosedVenueSirenModel(**typing.cast(Mapping, row))
        except (pydantic.ValidationError, TypeError) as err:
            raise MalformedRow(msg=str(row), index=index, model=ClosedVenueSirenModel, raw_query=raw_query) from err


def main(apply: bool) -> None:
    # Get the affected venues
    affected_venues = {
        venue.siret: venue
        for venue in db.session.query(offerers_models.Venue)
        .join(offerers_models.Venue.criteria)
        .filter(criteria_models.Criterion.name == criteria_constants.CLOSURE_DETECTED_LABEL)
        .all()
    }
    # Ensure their siret is actually valid
    sirets = tuple(k for k in affected_venues if k)
    assert all(sirets)
    for siret_model in execute_query(sirets):  # type: ignore [arg-type]
        siret = siret_model.siret
        logger.info("Identified venue with siret=%s", siret)
        with atomic(apply=apply):
            venue = affected_venues[siret]
            old_criteria = [c.name for c in venue.criteria]
            closure_request_tag = criteria_api.get_closure_request_tag()
            venue.criteria.remove(closure_request_tag)
            new_criteria = [c.name for c in venue.criteria]
            venue_snapshot = history_api.ObjectUpdateSnapshot(venue, None)  # type: ignore[arg-type]
            venue_snapshot.set("criteria", old_criteria, new_criteria)
            venue_snapshot.add_action()


if __name__ == "__main__":
    from pcapi.flask_integration.backend import create_app

    app = create_app()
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
