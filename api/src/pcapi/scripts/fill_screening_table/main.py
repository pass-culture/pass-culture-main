"""
Job console documentation here: https://www.notion.so/passcultureapp/Documentation-Job-Console-769beeacd5a146de9c97b6f8ee544276

You can start the job from the infra repository with github cli :

gh workflow run on_dispatch_pcapi_console_job.yaml \
  -f ENVIRONMENT_SHORT_NAME=tst \
  -f RESOURCES="512Mi/.5" \
  -f BRANCH_NAME=PC-43886-api-seances-speciales-rattrapage \
  -f NAMESPACE=fill_screening_table \
  -f SCRIPT_ARGUMENTS="";

"""

import argparse
import csv
import enum
import logging
import os
import pathlib
import typing
from dataclasses import dataclass

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from pcapi.core.offers import constants as offers_constants
from pcapi.core.offers import models as offers_models
from pcapi.models import db
from pcapi.utils.transaction_manager import atomic


logger = logging.getLogger(__name__)

CSV_FILENAME = "output.csv"
MAX_DRY_RUN_BATCHES = 5


def write_file(rows: list[list[str]], mode: typing.Literal["a", "w"] = "a") -> None:
    csv_path = pathlib.Path(os.environ.get("OUTPUT_DIRECTORY", ".")) / CSV_FILENAME
    with open(csv_path, mode, encoding="utf-8") as csv_file:
        csv.writer(csv_file, dialect=csv.excel, delimiter=";", quoting=csv.QUOTE_NONNUMERIC).writerows(rows)


@dataclass(frozen=True)
class ConvertedFeature:
    screening_data: dict | None
    errors: list[str]


class VideoFeatures(enum.StrEnum):
    THREE_D = "3D"
    ICE = "ICE"
    ICE_3D = "ICE_3D"


def convert_features(stock_id: int, features: set[str]) -> ConvertedFeature:
    errors = []

    if not features & {"VF", "VO", "ICE", "3D"}:
        errors.append("no_known_feature")
    elif features - {"VF", "VO", "ICE", "3D"}:
        errors.append("unknown_feature")

    language_features = {"VF", "VO"} & features
    if language_features == {"VF"}:
        language = offers_constants.LanguageFeatures.VF
    elif language_features == {"VO"}:
        language = offers_constants.LanguageFeatures.VO
    else:
        errors.append("no_language")

    if errors:
        return ConvertedFeature(screening_data=None, errors=errors)

    video_features = {"3D", "ICE"} & features
    if video_features == {"3D", "ICE"}:
        video_format = VideoFeatures.ICE_3D
    elif video_features == {"3D"}:
        video_format = VideoFeatures.THREE_D
    elif video_features == {"ICE"}:
        video_format = VideoFeatures.ICE
    else:
        video_format = None

    return ConvertedFeature(
        screening_data={
            "stockId": stock_id,
            "language": language,
            "videoFormat": video_format,
            "accessibility": [],
            "specialEventType": None,
        },
        errors=[],
    )


def get_batch(batch_size: int, excluded_stock_ids: set[int]) -> list[tuple[int, list[str]]]:
    query = db.session.query(offers_models.Stock.id, offers_models.Stock.features).filter(
        sa.func.cardinality(offers_models.Stock.features) > 0,
        ~sa.exists().where(offers_models.Screening.stockId == offers_models.Stock.id),
    )
    if excluded_stock_ids:
        query = query.filter(offers_models.Stock.id.not_in(excluded_stock_ids))
    query = query.limit(batch_size)
    return [(stock_id, features) for stock_id, features in query]


def upsert_screenings(screenings: list[dict]) -> int:
    if not screenings:
        return 0
    statement = (
        postgresql.insert(offers_models.Screening)
        .values(screenings)
        .on_conflict_do_nothing(index_elements=["stockId"])
        .returning(offers_models.Screening.id)
    )
    return len(db.session.execute(statement).all())


def main(apply: bool, batch_size: int, max_batches: int | None) -> None:
    write_file([["stock_id", "reason", "features"]], mode="a")
    if not apply:
        # Since we use mutations to avoid inifinite loops, we have to limit the number of batches
        if max_batches:
            max_batches = min(max_batches, MAX_DRY_RUN_BATCHES)
        else:
            max_batches = MAX_DRY_RUN_BATCHES

    error_stock_ids: set[int] = set()
    batch_count = 0

    while max_batches is None or batch_count < max_batches:
        batch = get_batch(batch_size, error_stock_ids)
        if not batch:
            break

        batch_count += 1

        screenings = []
        errors_rows: list[list[str]] = []
        with atomic(apply=apply):
            for stock_id, features in batch:
                conversion = convert_features(stock_id, set(features))
                if conversion.screening_data is None:
                    error_stock_ids.add(stock_id)
                    for error in conversion.errors:
                        errors_rows.append([str(stock_id), error, ",".join(features)])
                    continue
                screenings.append(conversion.screening_data)

            upserted = upsert_screenings(screenings)

        if errors_rows:
            write_file(errors_rows)

        logger.info(
            "Batch processed",
            extra={
                "batch": batch_count,
                "stocks": len(batch),
                "created_screenings": upserted,
                "conflicts": len(screenings) - upserted,
                "errors": len(batch) - len(screenings),
            },
        )


if __name__ == "__main__":
    from pcapi.app import create_app

    create_app().app_context().push()

    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--batch-size", type=int, default=1000)
    parser.add_argument("--max-batches", type=int, default=None)
    args = parser.parse_args()

    main(apply=args.apply, batch_size=args.batch_size, max_batches=args.max_batches)

    if args.apply:
        logger.info("Finished")
        db.session.commit()
    else:
        logger.info("Finished dry run, rollback")
        db.session.rollback()
