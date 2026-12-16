import collections.abc
import datetime
import logging
import typing
from contextlib import contextmanager

from pcapi.connectors.dms import models as ds_models
from pcapi.models import db
from pcapi.utils import date as date_utils
from pcapi.utils.lock import lock


logger = logging.getLogger(__name__)


def import_ds_applications(
    procedure_number: int,
    callback: typing.Callable[[int, datetime.datetime | None, bool], list],
    ignore_previous: bool = False,
    set_without_continuation: bool = False,
    forced_since: datetime.datetime | None = None,
) -> None:
    logger.info(
        "[DS] Start import of all applications from Démarche Numérique for procedure %s",
        procedure_number,
        extra={"procedure": procedure_number},
    )
    last_import = (
        db.session.query(ds_models.LatestDmsImport)
        .filter(ds_models.LatestDmsImport.procedureId == procedure_number)
        .order_by(ds_models.LatestDmsImport.latestImportDatetime.desc())
        .first()
    )
    if last_import and last_import.isProcessing:
        if date_utils.get_naive_utc_now() < last_import.latestImportDatetime + datetime.timedelta(days=1):
            logger.info("[DS] Procedure %s is already being processed.", procedure_number)
        else:
            last_import.isProcessing = False
            db.session.add(last_import)
            db.session.commit()
            logger.info(
                "[DS] Procedure %s stopped after having been in treatment since %s",
                procedure_number,
                last_import.latestImportDatetime,
            )

    else:
        if ignore_previous:
            since = None
        elif forced_since:
            since = forced_since
        elif last_import:
            since = last_import.latestImportDatetime
        else:
            since = None

        current_import = ds_models.LatestDmsImport(
            procedureId=procedure_number,
            latestImportDatetime=date_utils.get_naive_utc_now(),
            isProcessing=True,
            processedApplications=[],
        )
        db.session.add(current_import)
        db.session.commit()

        application_numbers = callback(procedure_number, since, set_without_continuation)

        current_import.processedApplications = application_numbers
        current_import.isProcessing = False
        db.session.commit()


DS_LOCK_FORMAT = "dms:application:%d:lock"
DS_LOCK_TIME = 30


@contextmanager
def lock_ds_application(application_id: int) -> collections.abc.Generator[None]:
    lock_name = DS_LOCK_FORMAT % (application_id,)
    with lock(lock_name, ttl=DS_LOCK_TIME, timeout=DS_LOCK_TIME):
        yield
