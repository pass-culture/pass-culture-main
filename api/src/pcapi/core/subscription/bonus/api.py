import datetime
import logging
import typing
from functools import partial

from dateutil.relativedelta import relativedelta
from pydantic import BaseModel
from pydantic import ValidationError
from redis.exceptions import RedisError

from pcapi import settings
from pcapi.connectors import api_particulier
from pcapi.core.external.attributes import api as external_attributes_api
from pcapi.core.external.batch import trigger_events
from pcapi.core.finance import deposit_api
from pcapi.core.finance import models as finance_models
from pcapi.core.mails import transactional as transactional_mails
from pcapi.core.subscription import models as subscription_models
from pcapi.core.subscription.bonus import constants as bonus_constants
from pcapi.core.subscription.bonus import fraud_check_api as bonus_fraud_api
from pcapi.core.subscription.bonus import schemas as bonus_schemas
from pcapi.core.subscription.bonus import staging_api
from pcapi.core.subscription.bonus import statistics_api
from pcapi.core.users import models as users_models
from pcapi.models.feature import FeatureToggle
from pcapi.utils import date as date_utils
from pcapi.utils import string as string_utils
from pcapi.utils.redis import get_redis_client
from pcapi.utils.transaction_manager import atomic
from pcapi.utils.transaction_manager import on_commit


logger = logging.getLogger(__name__)

_QF_CACHE_KEY = "pcapi:cache:bonus_credit:quotient_familial"


class _ApiParticulierResult[
    ResponseT: (
        api_particulier.QuotientFamilialResponse,
        api_particulier.DisabledAdultAllowanceResponse,
        api_particulier.DisabledChildEducationAllowanceResponse,
    )
](BaseModel):
    response: ResponseT | None
    status: subscription_models.FraudCheckStatus
    reason_codes: list[subscription_models.FraudReasonCode]
    http_status_code: int | None
    error_code: str | None = None
    request_id: str | None = None


def apply_for_quotient_familial_bonus(quotient_familial_fraud_check: subscription_models.BeneficiaryFraudCheck) -> None:
    """
    Gets the lowest Quotient Familial from the fraud check custodian, over the year when the beneficiary is 17
    and updates the fraud check. Then gives the bonus recredit to the beneficiary if eligible.
    """
    cache_name = f"{_QF_CACHE_KEY}:{quotient_familial_fraud_check.id}"
    qf_result = _get_qf_most_relevant_result(quotient_familial_fraud_check, cache_name)
    if not qf_result:
        logger.error(
            "No Quotient Familial was found",
            extra={"beneficiary_fraud_check_id": quotient_familial_fraud_check.id},
        )
        return

    user = quotient_familial_fraud_check.user
    granted_after_attempts: int | None = None
    with atomic():
        if qf_result.status == subscription_models.FraudCheckStatus.KO:
            _update_quotient_familial_fraud_check_content(quotient_familial_fraud_check, qf_result)
            _decline_bonus(quotient_familial_fraud_check, qf_result)

            if not user.received_bonus_credit:
                transactional_mails.send_bonus_declined_email(user)

        elif qf_result.status == subscription_models.FraudCheckStatus.OK:
            given_recredit, attempts_count = _grant_bonus(quotient_familial_fraud_check, qf_result)

            if given_recredit:
                granted_after_attempts = attempts_count
                trigger_events.track_has_received_bonus(user.id)
                transactional_mails.send_bonus_granted_email(user)

        else:
            raise NotImplementedError(f"no handler was implemented for {qf_result.status}")

        external_attributes_api.update_external_user(user)

    get_redis_client().delete(cache_name)
    statistics_api.record_bonus_attempt(
        subscription_models.FraudCheckType.QF_BONUS_CREDIT, qf_result.reason_codes, granted_after_attempts
    )


def _get_qf_most_relevant_result(
    quotient_familial_fraud_check: subscription_models.BeneficiaryFraudCheck, cache_name: str
) -> _ApiParticulierResult[api_particulier.QuotientFamilialResponse] | None:
    if not _has_quotient_familial_eligible_age(quotient_familial_fraud_check.user):
        return _ApiParticulierResult(
            response=None,
            status=subscription_models.FraudCheckStatus.KO,
            reason_codes=[subscription_models.FraudReasonCode.NOT_ELIGIBLE],
            http_status_code=None,
            error_code=None,
        )

    most_relevant_result: _ApiParticulierResult[api_particulier.QuotientFamilialResponse] | None = None
    unhandled_api_particulier_errors = []
    is_result_conclusive = False
    for month in _get_months_when_user_is_17(quotient_familial_fraud_check.user):
        try:
            qf_result = _get_and_cache_quotient_familial_result(quotient_familial_fraud_check, month, cache_name)
        except api_particulier.ParticulierApiRateLimitExceeded:
            raise
        except api_particulier.ParticulierApiException as e:
            unhandled_api_particulier_errors.append(e)
            continue

        if not most_relevant_result:
            most_relevant_result = qf_result
        else:
            most_relevant_result = max(most_relevant_result, qf_result, key=_get_result_relevance)

        is_result_conclusive = _is_result_conclusive(most_relevant_result)
        if is_result_conclusive:
            break

    if unhandled_api_particulier_errors and not is_result_conclusive:
        raise unhandled_api_particulier_errors[-1]

    return most_relevant_result


def _get_months_when_user_is_17(user: users_models.User) -> list[datetime.date]:
    birth_date = user.validatedBirthDate
    if not birth_date:
        raise ValueError("Beneficiaries applying for the bonus are expected to have a non-null birth date")

    MONTHS_IN_A_YEAR = 12
    cutoff_month = _get_quotient_familial_retention_cutoff_month()
    seventeenth_birth_month = birth_date.replace(day=1) + relativedelta(years=17)

    months_when_user_is_17 = []
    for month_offset in range(MONTHS_IN_A_YEAR):
        month = seventeenth_birth_month + relativedelta(months=month_offset)
        if month >= cutoff_month:
            months_when_user_is_17.append(month)

    return months_when_user_is_17


def _get_and_cache_quotient_familial_result(
    quotient_familial_fraud_check: subscription_models.BeneficiaryFraudCheck, at_date: datetime.date, cache_name: str
) -> _ApiParticulierResult[api_particulier.QuotientFamilialResponse]:
    source_data = quotient_familial_fraud_check.source_data()
    if not isinstance(source_data, bonus_schemas.QuotientFamilialBonusCreditContent):
        raise TypeError(f"QuotientFamilialBonusCreditContent was expected while {type(source_data)} was given")

    cached_result: str | None = None
    try:
        redis_client = get_redis_client()
        cache_key = at_date.isoformat()
        cached_result = typing.cast(str | None, redis_client.hget(cache_name, cache_key))
    except RedisError:
        logger.exception(
            "Redis cache read error during QF", extra={"beneficiary_fraud_check_id": quotient_familial_fraud_check.id}
        )
    if cached_result:
        try:
            return _ApiParticulierResult[api_particulier.QuotientFamilialResponse].model_validate_json(cached_result)
        except ValidationError:
            logger.exception(
                "Pydantic deserialization error during QF",
                extra={"beneficiary_fraud_check_id": quotient_familial_fraud_check.id},
            )

    user = quotient_familial_fraud_check.user
    if settings.ENABLE_PARTICULIER_API_MOCK:
        qf_result = _call_api_particulier(
            quotient_familial_fraud_check,
            lambda: staging_api.get_and_mock_quotient_familial(source_data.custodian, at_date, user),
        )
    else:
        qf_result = _call_api_particulier(
            quotient_familial_fraud_check, lambda: api_particulier.get_quotient_familial(source_data.custodian, at_date)
        )

    if qf_result.response:
        qf_result.status, qf_result.reason_codes = _get_quotient_familial_bonus_status(user, qf_result.response.data)

    try:
        redis_client.hset(cache_name, cache_key, value=qf_result.model_dump_json())
        redis_client.expire(cache_name, bonus_constants.QUOTIENT_FAMILIAL_CACHE_TTL, nx=True)
    except RedisError:
        logger.exception(
            "Redis cache write error during QF", extra={"beneficiary_fraud_check_id": quotient_familial_fraud_check.id}
        )

    return qf_result


def _get_quotient_familial_bonus_status(
    user: users_models.User, quotient_familial_data: api_particulier.QuotientFamilialData
) -> tuple[subscription_models.FraudCheckStatus, list[subscription_models.FraudReasonCode]]:
    if not _is_user_part_of_tax_household(user, quotient_familial_data.enfants, quotient_familial_data.allocataires):
        return subscription_models.FraudCheckStatus.KO, [subscription_models.FraudReasonCode.NOT_IN_TAX_HOUSEHOLD]

    if quotient_familial_data.quotient_familial.valeur > bonus_constants.QUOTIENT_FAMILIAL_THRESHOLD:
        return subscription_models.FraudCheckStatus.KO, [subscription_models.FraudReasonCode.QUOTIENT_FAMILIAL_TOO_HIGH]

    return (subscription_models.FraudCheckStatus.OK, [])


def _is_user_part_of_tax_household(
    user: users_models.User,
    tax_household_children: list[api_particulier.ApiParticulierPerson],
    tax_householders: list[api_particulier.ApiParticulierPerson],
) -> bool:
    for child in tax_household_children:
        if _does_user_match_person(user, child):
            return True

    for householder in tax_householders:
        if _does_user_match_person(user, householder):
            return True

    return False


def does_names_match(name_1: str | None, name_2: str | None) -> bool:
    if name_1 is None or name_2 is None:
        return False
    names_1 = string_utils.normalize_name(name_1).split()
    names_2 = string_utils.normalize_name(name_2).split()
    return all(name in names_2 for name in names_1) or all(name in names_1 for name in names_2)


def _does_user_match_person(user: users_models.User, person: api_particulier.ApiParticulierPerson) -> bool:
    has_first_name_match = does_names_match(user.firstName, person.prenoms)
    has_last_name_match = does_names_match(user.lastName, person.nom_naissance) or does_names_match(
        user.lastName, person.nom_usage
    )
    has_birth_day_match = user.validatedBirthDate == person.date_naissance
    has_gender_match = user.gender == person.sexe

    return has_first_name_match and has_last_name_match and has_birth_day_match and has_gender_match


def _get_result_relevance(result: _ApiParticulierResult[typing.Any]) -> tuple[int, int]:
    RELEVANT_STATUSES = [subscription_models.FraudCheckStatus.KO, subscription_models.FraudCheckStatus.OK]
    if result.status in RELEVANT_STATUSES:
        status_relevance = RELEVANT_STATUSES.index(result.status)
    else:
        status_relevance = -1

    RELEVANT_REASON_CODES = [
        subscription_models.FraudReasonCode.PERSON_NOT_FOUND,
        subscription_models.FraudReasonCode.APPLICATION_NOT_FOUND,
        subscription_models.FraudReasonCode.NOT_IN_TAX_HOUSEHOLD,
        subscription_models.FraudReasonCode.QUOTIENT_FAMILIAL_TOO_HIGH,
        subscription_models.FraudReasonCode.NOT_RECIPIENT,
    ]
    if not result.reason_codes:
        reason_relevance = -1
    else:
        reason_relevance = max(
            RELEVANT_REASON_CODES.index(reason_code) if reason_code in RELEVANT_REASON_CODES else -1
            for reason_code in result.reason_codes
        )

    return (status_relevance, reason_relevance)


def _is_result_conclusive(result: _ApiParticulierResult[typing.Any]) -> bool:
    if result.status == subscription_models.FraudCheckStatus.OK:
        return True

    CONCLUSIVE_KO_REASONS = [
        subscription_models.FraudReasonCode.APPLICATION_NOT_FOUND,
        subscription_models.FraudReasonCode.PERSON_NOT_FOUND,
        # Even if we request last year QF, API Particulier returns the current month household children.
        # This means that the returned children never change across all the requests for a given user.
        subscription_models.FraudReasonCode.NOT_IN_TAX_HOUSEHOLD,
    ]
    return any(ko_reason in result.reason_codes for ko_reason in CONCLUSIVE_KO_REASONS)


def _update_quotient_familial_fraud_check_content(
    fraud_check: subscription_models.BeneficiaryFraudCheck,
    qf_result: _ApiParticulierResult[api_particulier.QuotientFamilialResponse],
) -> None:
    quotient_familial_data = qf_result.response.data if qf_result.response else None
    if not quotient_familial_data:
        return

    if not fraud_check.resultContent:
        fraud_check.resultContent = {}

    if not fraud_check.resultContent.get("quotient_familial"):
        fraud_check.resultContent["quotient_familial"] = {}

    quotient_familial_content = bonus_schemas.QuotientFamilialContent.from_api_particulier_quotient_familial(
        quotient_familial_data.quotient_familial
    )
    fraud_check.resultContent["quotient_familial"].update(**quotient_familial_content.model_dump(mode="json"))

    tax_household_children = [
        bonus_schemas.BonusCreditPerson.from_api_particulier_person(child) for child in quotient_familial_data.enfants
    ]
    fraud_check.resultContent["children"] = [child.model_dump(mode="json") for child in tax_household_children]

    tax_householders = [
        bonus_schemas.BonusCreditHouseholder.from_api_particulier_person(householder)
        for householder in quotient_familial_data.allocataires
    ]
    fraud_check.resultContent["householders"] = [
        householder.model_dump(mode="json") for householder in tax_householders
    ]


def apply_for_adult_disability_bonus(aah_fraud_check: subscription_models.BeneficiaryFraudCheck) -> None:
    """
    Checks eligibility to either the adult disability allowance (AAH).

    The handling of the user health information must be very delicate to implement GDPR regulations, to avoid leaking
    the info in any ways possible: through our own database leaks, or through external providers leaks like logging,
    monitoring or email services.

    Refer to the ADR about degraded implementation of health information if needed.
    """
    user = aah_fraud_check.user
    source_data = aah_fraud_check.source_data()
    if not isinstance(source_data, bonus_schemas.AdultDisabilityBonusCreditContent):
        raise ValueError(f"AdultDisabilityBonusCreditContent was expected while {type(source_data)} was given")

    if settings.ENABLE_PARTICULIER_API_MOCK:
        aah_result = _call_api_particulier(
            aah_fraud_check,
            lambda: staging_api.get_and_mock_disabled_adult_allowance(source_data.person, user),
        )
    else:
        aah_result = _call_api_particulier(
            aah_fraud_check, lambda: api_particulier.get_disabled_adult_allowance(source_data.person)
        )

    if aah_result.response:
        aah_result.status, aah_result.reason_codes = _get_adult_disability_bonus_status(aah_result.response.data)

    granted_after_attempts: int | None = None
    with atomic():
        if aah_result.status == subscription_models.FraudCheckStatus.KO:
            _decline_bonus(aah_fraud_check, aah_result)

            is_manual_attempt = aah_fraud_check.reason and aah_fraud_check.reason.startswith(
                (bonus_constants.BACKOFFICE_ORIGIN_START, bonus_constants.DISABILITY_ENDPOINT_ORIGIN)
            )
            if is_manual_attempt and not user.received_bonus_credit:
                transactional_mails.send_bonus_declined_email(user)

        elif aah_result.status == subscription_models.FraudCheckStatus.OK:
            given_recredit, attempts_count = _grant_bonus(aah_fraud_check, aah_result)

            if given_recredit:
                granted_after_attempts = attempts_count
                trigger_events.track_has_received_bonus(user.id)
                transactional_mails.send_bonus_granted_email(user)

        else:
            raise NotImplementedError(f"no handler was implemented for {aah_result.status}")

        external_attributes_api.update_external_user(user)

    statistics_api.record_bonus_attempt(
        subscription_models.FraudCheckType.AAH_BONUS_CREDIT, aah_result.reason_codes, granted_after_attempts
    )


def _get_adult_disability_bonus_status(
    aah_data: api_particulier.DisabledAdultAllowanceData,
) -> tuple[subscription_models.FraudCheckStatus, list[subscription_models.FraudReasonCode]]:
    if aah_data.est_beneficiaire:
        return subscription_models.FraudCheckStatus.OK, []

    return subscription_models.FraudCheckStatus.KO, [subscription_models.FraudReasonCode.NOT_RECIPIENT]


def apply_for_disabled_child_education_bonus(aeeh_fraud_check: subscription_models.BeneficiaryFraudCheck) -> None:
    """
    Checks eligibility to either the disabled child education allowance (AEEH).

    The handling of the user health information must be very delicate to implement GDPR regulations, to avoid leaking
    the info in any ways possible: through our own database leaks, or through external providers leaks like logging,
    monitoring or email services.

    Refer to the ADR about degraded implementation of health information if needed.
    """
    user = aeeh_fraud_check.user
    source_data = aeeh_fraud_check.source_data()
    if not isinstance(source_data, bonus_schemas.DisabledChildEducationBonusCreditContent):
        raise ValueError(f"DisabledChildEducationBonusCreditContent was expected while {type(source_data)} was given")

    if settings.ENABLE_PARTICULIER_API_MOCK:
        aeeh_result = _call_api_particulier(
            aeeh_fraud_check,
            lambda: staging_api.get_and_mock_disabled_child_education_allowance(source_data.person, user),
        )
    else:
        aeeh_result = _call_api_particulier(
            aeeh_fraud_check, lambda: api_particulier.get_disabled_child_education_allowance(source_data.person)
        )

    if aeeh_result.response:
        aeeh_result.status, aeeh_result.reason_codes = _get_disabled_child_education_bonus_status(
            aeeh_result.response.data
        )

    granted_after_attempts: int | None = None
    with atomic():
        if aeeh_result.status == subscription_models.FraudCheckStatus.KO:
            _decline_bonus(aeeh_fraud_check, aeeh_result)

            is_manual_attempt = aeeh_fraud_check.reason and aeeh_fraud_check.reason.startswith(
                (bonus_constants.BACKOFFICE_ORIGIN_START, bonus_constants.DISABILITY_ENDPOINT_ORIGIN)
            )
            if is_manual_attempt and not user.received_bonus_credit:
                transactional_mails.send_bonus_declined_email(user)

        elif aeeh_result.status == subscription_models.FraudCheckStatus.OK:
            given_recredit, attempts_count = _grant_bonus(aeeh_fraud_check, aeeh_result)

            if given_recredit:
                granted_after_attempts = attempts_count
                trigger_events.track_has_received_bonus(user.id)
                transactional_mails.send_bonus_granted_email(user)

        else:
            raise NotImplementedError(f"no handler was implemented for {aeeh_result.status}")

        external_attributes_api.update_external_user(user)

    statistics_api.record_bonus_attempt(
        subscription_models.FraudCheckType.AEEH_BONUS_CREDIT, aeeh_result.reason_codes, granted_after_attempts
    )


def _get_disabled_child_education_bonus_status(
    aeeh_data: api_particulier.DisabledChildEducationAllowanceData,
) -> tuple[subscription_models.FraudCheckStatus, list[subscription_models.FraudReasonCode]]:
    if aeeh_data.status in [
        api_particulier.DisabledChildEducationAllowanceStatus.RECIPIENT,
        api_particulier.DisabledChildEducationAllowanceStatus.RIGHT_OPENING,
    ]:
        return subscription_models.FraudCheckStatus.OK, []
    return subscription_models.FraudCheckStatus.KO, [subscription_models.FraudReasonCode.NOT_RECIPIENT]


def _call_api_particulier[
    ResponseT: (
        api_particulier.QuotientFamilialResponse,
        api_particulier.DisabledAdultAllowanceResponse,
        api_particulier.DisabledChildEducationAllowanceResponse,
    )
](
    fraud_check: subscription_models.BeneficiaryFraudCheck, fetch: typing.Callable[[], ResponseT]
) -> _ApiParticulierResult[ResponseT]:
    """
    Run fetch() and format the API Particulier business errors into a result.
    """
    if not deposit_api.can_receive_bonus_credit(fraud_check.user):
        return _ApiParticulierResult(
            response=None,
            status=subscription_models.FraudCheckStatus.KO,
            reason_codes=[subscription_models.FraudReasonCode.NOT_ELIGIBLE],
            http_status_code=None,
            error_code=None,
        )

    response: ResponseT | None = None
    reason_codes = []
    error_code: str | None = None
    request_id: str | None = None

    try:
        response = fetch()
    except api_particulier.ParticulierApiApplicationNotFound as e:
        status = subscription_models.FraudCheckStatus.KO
        reason_codes = [subscription_models.FraudReasonCode.APPLICATION_NOT_FOUND]
        http_status_code, error_code, request_id = e.status_code, e.error_code, e.request_id
    except api_particulier.ParticulierApiPersonNotFound as e:
        status = subscription_models.FraudCheckStatus.KO
        reason_codes = [subscription_models.FraudReasonCode.PERSON_NOT_FOUND]
        http_status_code, error_code, request_id = e.status_code, e.error_code, e.request_id
    except api_particulier.ParticulierApiException as e:
        with atomic():
            if not fraud_check.resultContent:
                fraud_check.resultContent = {}
            fraud_check.resultContent["http_status_code"] = e.status_code
            fraud_check.resultContent["error_code"] = e.error_code
            fraud_check.resultContent["request_id"] = e.request_id

        raise

    else:
        # the caller should apply business logic to the response to know the real status
        status = subscription_models.FraudCheckStatus.SUSPICIOUS
        http_status_code = 200

    return _ApiParticulierResult(
        response=response,
        status=status,
        reason_codes=reason_codes,
        http_status_code=http_status_code,
        error_code=error_code,
        request_id=request_id,
    )


def _decline_bonus(
    fraud_check: subscription_models.BeneficiaryFraudCheck,
    result: _ApiParticulierResult[typing.Any],
) -> None:
    fraud_check.status = result.status
    fraud_check.reasonCodes = result.reason_codes

    if not fraud_check.resultContent:
        fraud_check.resultContent = {}

    if result.http_status_code:
        fraud_check.resultContent["http_status_code"] = result.http_status_code

    if result.error_code:
        fraud_check.resultContent["error_code"] = result.error_code

    if result.request_id:
        fraud_check.resultContent["request_id"] = result.request_id


def _grant_bonus(
    fraud_check: subscription_models.BeneficiaryFraudCheck,
    result: _ApiParticulierResult[typing.Any],
) -> tuple[finance_models.Recredit | None, int | None]:
    user = fraud_check.user

    if not fraud_check.resultContent:
        fraud_check.resultContent = {}

    if result.http_status_code:
        fraud_check.resultContent["http_status_code"] = result.http_status_code

    if result.error_code:
        fraud_check.resultContent["error_code"] = result.error_code

    given_recredit = deposit_api.recredit_bonus_credit(user)
    attempts_count: int | None = None

    if given_recredit:
        attempts_count = bonus_fraud_api.count_manual_attempts(user)
        bonus_fraud_api.delete_bonus_fraud_checks(user)

    return given_recredit, attempts_count


def get_user_is_eligible_for_qf_bonification(user: users_models.User, *, is_from_backoffice: bool = False) -> bool:
    excluded_statuses = {
        bonus_schemas.QFBonificationStatus.GRANTED,
        bonus_schemas.QFBonificationStatus.NOT_ELIGIBLE,
    }
    if not is_from_backoffice:
        excluded_statuses |= {
            bonus_schemas.QFBonificationStatus.TOO_MANY_RETRIES,
            bonus_schemas.QFBonificationStatus.STARTED,
        }
    return get_user_qf_bonification_status(user) not in excluded_statuses


def get_user_is_eligible_for_disability_bonification(
    user: users_models.User, *, is_from_backoffice: bool = False
) -> bool:
    excluded_statuses = {
        bonus_schemas.DisabilityBonificationStatus.GRANTED,
        bonus_schemas.DisabilityBonificationStatus.NOT_ELIGIBLE,
    }
    if not is_from_backoffice:
        excluded_statuses |= {
            bonus_schemas.DisabilityBonificationStatus.TOO_MANY_RETRIES,
            bonus_schemas.DisabilityBonificationStatus.STARTED,
        }
    return get_user_disability_bonification_status(user) not in excluded_statuses


def get_user_qf_bonification_status(user: users_models.User) -> bonus_schemas.QFBonificationStatus:
    deposit = user.deposit
    if not deposit:
        return bonus_schemas.QFBonificationStatus.NOT_ELIGIBLE

    has_received_bonus = finance_models.RecreditType.BONUS_CREDIT in [
        recredit.recreditType for recredit in deposit.recredits
    ]
    if has_received_bonus:
        return bonus_schemas.QFBonificationStatus.GRANTED

    if not deposit_api.can_receive_bonus_credit(user):
        return bonus_schemas.QFBonificationStatus.NOT_ELIGIBLE

    has_eligible_age = _has_quotient_familial_eligible_age(user)
    if not has_eligible_age:
        return bonus_schemas.QFBonificationStatus.NOT_ELIGIBLE

    qf_bonus_credit_fraud_checks = bonus_fraud_api.get_bonus_credit_fraud_checks(
        user, subscription_models.FraudCheckType.QF_BONUS_CREDIT, excluded_origin=bonus_constants.AUTOMATIC_ORIGIN
    )
    bonus_fraud_check = qf_bonus_credit_fraud_checks[-1] if qf_bonus_credit_fraud_checks else None
    bonus_fraud_check_status = bonus_fraud_check.status if bonus_fraud_check is not None else None

    if bonus_fraud_check_status in (
        subscription_models.FraudCheckStatus.STARTED,
        subscription_models.FraudCheckStatus.PENDING,
    ):
        return bonus_schemas.QFBonificationStatus.STARTED

    has_never_completely_tried = bonus_fraud_check_status in (
        None,
        subscription_models.FraudCheckStatus.CANCELED,
        subscription_models.FraudCheckStatus.ERROR,
    )

    if has_never_completely_tried:
        return bonus_schemas.QFBonificationStatus.ELIGIBLE

    if bonus_fraud_check_status == subscription_models.FraudCheckStatus.KO:
        reason_codes = (bonus_fraud_check.reasonCodes if bonus_fraud_check else None) or []

        number_of_user_retries = sum(
            1
            for fraud_check in qf_bonus_credit_fraud_checks
            if not (fraud_check.reason and fraud_check.reason.startswith(bonus_constants.BACKOFFICE_ORIGIN_START))
        )
        if number_of_user_retries >= bonus_constants.MAX_QF_BONUS_RETRIES:
            return bonus_schemas.QFBonificationStatus.TOO_MANY_RETRIES

        if subscription_models.FraudReasonCode.NOT_IN_TAX_HOUSEHOLD in reason_codes:
            return bonus_schemas.QFBonificationStatus.NOT_IN_TAX_HOUSEHOLD

        if subscription_models.FraudReasonCode.QUOTIENT_FAMILIAL_TOO_HIGH in reason_codes:
            return bonus_schemas.QFBonificationStatus.QUOTIENT_FAMILIAL_TOO_HIGH

        if subscription_models.FraudReasonCode.PERSON_NOT_FOUND in reason_codes:
            return bonus_schemas.QFBonificationStatus.CUSTODIAN_NOT_FOUND

        if subscription_models.FraudReasonCode.APPLICATION_NOT_FOUND in reason_codes:
            return bonus_schemas.QFBonificationStatus.APPLICATION_NOT_FOUND

    return bonus_schemas.QFBonificationStatus.KO


def _has_quotient_familial_eligible_age(user: users_models.User) -> bool:
    if user.age == 18:
        return True

    if user.age != 19:
        return False

    if user.birth_date is None:
        return False

    nineteenth_birthday = user.birth_date + relativedelta(years=19)
    is_19th_birthday_too_late = (
        datetime.datetime.combine(nineteenth_birthday, datetime.datetime.min.time())
        > settings.EXTENDED_BIRTHDAY_BONUS_CUTOFF_DATETIME
    )
    if is_19th_birthday_too_late:
        return False

    # we need to be able to fetch at least the QF of the user when they are 17 years and 11 months old
    eighteenth_birthday = user.birth_date + relativedelta(years=18)
    quotient_familial_cutoff_month = _get_quotient_familial_retention_cutoff_month()
    is_18th_birthday_late_enough = eighteenth_birthday.replace(day=1) > quotient_familial_cutoff_month
    return is_18th_birthday_late_enough


def _get_quotient_familial_retention_cutoff_month() -> datetime.date:
    api_particulier_cutoff_date = datetime.date.today() - relativedelta(
        months=bonus_constants.QUOTIENT_FAMILIAL_MONTH_RETENTION
    )
    return api_particulier_cutoff_date.replace(day=1)


def get_user_disability_bonification_status(user: users_models.User) -> bonus_schemas.DisabilityBonificationStatus:
    """
    Get only the AEEH bonus credit status.
    The AAH bonus credit status follows it closely: both are created and handled at the same time.
    """
    deposit = user.deposit
    if not deposit:
        return bonus_schemas.DisabilityBonificationStatus.NOT_ELIGIBLE

    has_received_bonus = finance_models.RecreditType.BONUS_CREDIT in [
        recredit.recreditType for recredit in deposit.recredits
    ]
    if has_received_bonus:
        return bonus_schemas.DisabilityBonificationStatus.GRANTED

    if not deposit_api.can_receive_bonus_credit(user):
        return bonus_schemas.DisabilityBonificationStatus.NOT_ELIGIBLE

    has_eligible_age = False
    if user.age == 18:
        has_eligible_age = True
    elif user.age == 19 and user.birth_date is not None:
        nineteenth_birthday = user.birth_date + relativedelta(years=19)
        has_eligible_age = (
            settings.CREDIT_V3_DECREE_DATETIME.date()
            <= nineteenth_birthday
            <= settings.EXTENDED_BIRTHDAY_BONUS_CUTOFF_DATETIME.date()
        )

    if not has_eligible_age:
        return bonus_schemas.DisabilityBonificationStatus.NOT_ELIGIBLE

    aeeh_bonus_credit_fraud_checks = bonus_fraud_api.get_bonus_credit_fraud_checks(
        user, subscription_models.FraudCheckType.AEEH_BONUS_CREDIT, excluded_origin=bonus_constants.AUTOMATIC_ORIGIN
    )
    if not aeeh_bonus_credit_fraud_checks:
        return bonus_schemas.DisabilityBonificationStatus.ELIGIBLE

    aeeh_bonus_fraud_check = aeeh_bonus_credit_fraud_checks[-1]
    aeeh_fraud_check_status = aeeh_bonus_fraud_check.status
    is_pending_fraud_check = aeeh_fraud_check_status in (
        subscription_models.FraudCheckStatus.STARTED,
        subscription_models.FraudCheckStatus.PENDING,
    )
    if is_pending_fraud_check:
        return bonus_schemas.DisabilityBonificationStatus.STARTED

    has_never_completely_tried = aeeh_fraud_check_status in (
        None,
        subscription_models.FraudCheckStatus.CANCELED,
        subscription_models.FraudCheckStatus.ERROR,
    )
    if has_never_completely_tried:
        return bonus_schemas.DisabilityBonificationStatus.ELIGIBLE

    if aeeh_fraud_check_status == subscription_models.FraudCheckStatus.KO:
        reason_codes = (aeeh_bonus_fraud_check.reasonCodes if aeeh_bonus_fraud_check else None) or []

        if aeeh_bonus_fraud_check:
            fraud_created_date_in_user_departement_tz = date_utils.utc_datetime_to_department_timezone(
                aeeh_bonus_fraud_check.dateCreated, user.departementCode
            ).date()
            today_user_departement_tz = date_utils.utc_datetime_to_department_timezone(
                date_utils.get_naive_utc_now(), user.departementCode
            ).date()
            # normally, fraud_created_date_in_user_departement_tz can't be > today, but you never know.
            if fraud_created_date_in_user_departement_tz >= today_user_departement_tz:
                return bonus_schemas.DisabilityBonificationStatus.TOO_MANY_RETRIES

        if subscription_models.FraudReasonCode.PERSON_NOT_FOUND in reason_codes:
            return bonus_schemas.DisabilityBonificationStatus.PERSON_NOT_FOUND

        if subscription_models.FraudReasonCode.APPLICATION_NOT_FOUND in reason_codes:
            return bonus_schemas.DisabilityBonificationStatus.APPLICATION_NOT_FOUND

        if subscription_models.FraudReasonCode.NOT_RECIPIENT in reason_codes:
            return bonus_schemas.DisabilityBonificationStatus.NOT_RECIPIENT

    return bonus_schemas.DisabilityBonificationStatus.KO


def get_user_remaining_bonus_attempts(user: users_models.User) -> int:
    qf_bonification_status = get_user_qf_bonification_status(user)

    if qf_bonification_status in (
        bonus_schemas.QFBonificationStatus.TOO_MANY_RETRIES,
        bonus_schemas.QFBonificationStatus.GRANTED,
    ):
        return 0

    ko_qf_bonus_credit_fraud_checks = [
        fraud_check
        for fraud_check in user.beneficiaryFraudChecks
        if fraud_check.type == subscription_models.FraudCheckType.QF_BONUS_CREDIT
        and fraud_check.status == subscription_models.FraudCheckStatus.KO
        if not (fraud_check.reason and fraud_check.reason.startswith(bonus_constants.BACKOFFICE_ORIGIN_START))
    ]
    return bonus_constants.MAX_QF_BONUS_RETRIES - len(ko_qf_bonus_credit_fraud_checks)


def create_and_start_automatic_bonus_credit_applications(user: users_models.User, origin: str) -> None:
    from pcapi.core.subscription.bonus import tasks as bonus_tasks

    if not deposit_api.can_receive_bonus_credit(user):
        return

    qf_fraud_check = bonus_fraud_api.create_qf_bonus_credit_fraud_check(
        user, origin=f"{bonus_constants.AUTOMATIC_ORIGIN} through beneficiary activation"
    )
    aah_fraud_check, aeeh_fraud_check = bonus_fraud_api.create_disability_bonus_credit_fraud_checks(
        user, origin=f"{bonus_constants.AUTOMATIC_ORIGIN} through beneficiary activation"
    )

    if not FeatureToggle.ENABLE_BONUS_CREDIT.is_active():
        return

    payload = bonus_tasks.BonusTaskPayload(fraud_check_id=qf_fraud_check.id).model_dump()
    on_commit(partial(bonus_tasks.apply_for_quotient_familial_bonus_task.delay, payload))

    aah_payload = bonus_tasks.BonusTaskPayload(fraud_check_id=aah_fraud_check.id).model_dump()
    on_commit(partial(bonus_tasks.apply_for_adult_disability_bonus_task.apply_async, (aah_payload,), countdown=0))

    aeeh_payload = bonus_tasks.BonusTaskPayload(fraud_check_id=aeeh_fraud_check.id).model_dump()
    on_commit(
        partial(
            bonus_tasks.apply_for_disabled_child_education_bonus_task.apply_async,
            (aeeh_payload,),
            countdown=bonus_constants.DISABILITY_COUNTDOWN,
        )
    )
