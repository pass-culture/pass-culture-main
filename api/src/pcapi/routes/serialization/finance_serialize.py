import datetime
import enum
import logging
import typing
from dataclasses import dataclass

import pydantic
from pydantic import RootModel

from pcapi.core.finance import models
from pcapi.core.finance.utils import cents_to_full_unit
from pcapi.core.offerers import models as offerers_models
from pcapi.routes.serialization import HttpBodyModel
from pcapi.routes.serialization import HttpQueryParamsModel
from pcapi.serialization.utils import ArgsAsListBeforeValidator
from pcapi.utils.date import get_naive_utc_now


logger = logging.getLogger(__name__)


class InvoiceDisplayedStatus(enum.Enum):
    PAID = "PAID"
    PENDING = "PENDING"


# Query models
INVOICE_STATUS_FILTER_MAPPING: typing.Final = {
    InvoiceDisplayedStatus.PAID: [models.InvoiceStatus.PAID],
    InvoiceDisplayedStatus.PENDING: [models.InvoiceStatus.PENDING, models.InvoiceStatus.PENDING_PAYMENT],
}


class InvoiceListQueryModel(HttpQueryParamsModel):
    offerer_id: int
    bank_account_id: int | None = None
    status: InvoiceDisplayedStatus | None = None
    period_beginning_date: datetime.date | None = None
    period_ending_date: datetime.date | None = None
    amount_positive_only: bool | None = None
    amount_negative_only: bool | None = None

    def get_status_list(self) -> list[models.InvoiceStatus] | None:
        if self.status is None:
            return None

        return INVOICE_STATUS_FILTER_MAPPING[self.status]


class GetCombinedInvoicesQueryModel(HttpQueryParamsModel):
    invoice_references: typing.Annotated[list[str], ArgsAsListBeforeValidator]


class SettlementListQueryModel(HttpQueryParamsModel):
    offerer_id: int
    period_beginning_date: datetime.date | None = None
    period_ending_date: datetime.date | None = None
    bank_account_id: int | None = None
    name_search: str | None = pydantic.Field(default=None, min_length=1)


class GetRejectedBankAccountsQueryModel(HttpQueryParamsModel):
    offerer_id: int


# Response Models
INVOICE_STATUS_MAPPING: typing.Final = {
    models.InvoiceStatus.PAID: InvoiceDisplayedStatus.PAID,
    models.InvoiceStatus.PENDING: InvoiceDisplayedStatus.PENDING,
    models.InvoiceStatus.PENDING_PAYMENT: InvoiceDisplayedStatus.PENDING,
}


class InvoiceResponseModel(HttpBodyModel):
    reference: str
    date: datetime.date
    amount: float
    url: str
    status: InvoiceDisplayedStatus

    @classmethod
    def build(cls, invoice: models.Invoice) -> typing.Self:
        return cls(
            reference=invoice.reference,
            date=invoice.date.date(),
            amount=float(-cents_to_full_unit(invoice.amount)),
            url=invoice.url,
            status=INVOICE_STATUS_MAPPING[invoice.status],
        )


class InvoiceListResponseModel(HttpBodyModel):
    hasInvoice: bool
    invoices: list[InvoiceResponseModel]


class SettlementDisplayedStatus(enum.Enum):
    EXECUTED = "EXECUTED"
    REJECTED_UNRESOLVED = "REJECTED_UNRESOLVED"
    REJECTED_PROCESSED = "REJECTED_PROCESSED"
    REJECTED_SOLVED = "REJECTED_SOLVED"


@dataclass
class SettlementData:
    displayed_status: SettlementDisplayedStatus
    resolving_settlements: list[models.Settlement]
    detached_venues: list[offerers_models.Venue]


def get_settlement_data(settlement: models.Settlement) -> SettlementData:
    """
    Note: when a settlement is rejected, the corresponding bank account becomes invalid and the venues are detached from the bank account

    displayed_status is:
    - EXECUTED = the settlement is not rejected
    - REJECTED_SOLVED = the settlement is rejected and the invoices are linked to a new (non-rejected) settlement
    - REJECTED_UNRESOLVED = the settlement is rejected and the venues previously linked to the bank account are not linked to another bank account
    - REJECTED_PROCESSED = the settlement is rejected and the venues are linked to another bank account

    resolving_settlements are the settlements that "resolve" the current one, i.e that include its invoices
    (filled only when displayed_status is REJECTED_SOLVED)

    detached_venues are the venues previously linked to the settlement bank account and that are not currently linked to another account
    (filled only when displayed_status is REJECTED_UNRESOLVED)

    Note: this "python-side" processing trades efficiency for clarity
    If a performance issue appears, the logic can be translated in SQL
    """
    if settlement.status in {models.SettlementStatus.ISSUED, models.SettlementStatus.EXECUTED}:
        return SettlementData(
            displayed_status=SettlementDisplayedStatus.EXECUTED, resolving_settlements=[], detached_venues=[]
        )

    # the settlement status is set to TRANSFERRED when the invoices are transferred
    # so the settlement cannot be REJECTED_SOLVED if the status is not TRANSFERRED
    if settlement.status == models.SettlementStatus.TRANSFERRED:
        # check if the rejected settlement invoices have been paid by another settlement
        resolving_settlements = []
        for invoice in settlement.invoices:
            resolving_settlement = next(
                (s for s in invoice.settlements if s.status == models.SettlementStatus.EXECUTED), None
            )

            if resolving_settlement:
                resolving_settlements.append(resolving_settlement)
            else:
                # the invoice is not linked to any valid settlement -> the settlement will not be "solved"
                break

        if len(resolving_settlements) == len(settlement.invoices):
            # all invoices are linked to a valid settlement
            return SettlementData(
                displayed_status=SettlementDisplayedStatus.REJECTED_SOLVED,
                resolving_settlements=resolving_settlements,
                detached_venues=[],
            )

    # check that all detached venues are linked to another bank account
    now = get_naive_utc_now()
    detached_venues = settlement.bankAccount.get_detached_venues_at(now)
    if detached_venues:
        return SettlementData(
            displayed_status=SettlementDisplayedStatus.REJECTED_UNRESOLVED,
            resolving_settlements=[],
            detached_venues=detached_venues,
        )

    # all venues are linked to a valid bank account, but an invoice is not yet processed
    return SettlementData(
        displayed_status=SettlementDisplayedStatus.REJECTED_PROCESSED, resolving_settlements=[], detached_venues=[]
    )


class SettlementResponseModel(HttpBodyModel):
    id: int
    label: str | None
    date: datetime.date | None
    amount: float
    bank_account: str
    status: SettlementDisplayedStatus
    invoices: list[InvoiceResponseModel]
    resolved_by: list[str]

    @classmethod
    def build(cls, settlement: models.Settlement) -> typing.Self:
        # sort invoices in sync with the GET invoices route
        invoices = sorted(settlement.invoices, key=lambda i: i.date, reverse=True)

        # these fields are computed differently depending on the settlement amount sign
        label: str | None
        date: datetime.date | None
        bank_account: str
        status: SettlementDisplayedStatus
        resolved_by: list[str]

        if settlement.amount > 0:
            # the settlement is paid by the offerer, it has no batch
            label = None
            date = settlement.settlementDate
            bank_account = "pass Culture"  # allows the offerer to easily identify that this settlement is paid to us
            status = SettlementDisplayedStatus.EXECUTED
            resolved_by = []
        else:
            # the settlement is outgoing, it must have a batch
            assert settlement.batch is not None
            settlement_data = get_settlement_data(settlement)

            label = settlement.batch.get_displayed_name()
            date = settlement.batch.dateValidated.date() if settlement.batch.dateValidated else None
            bank_account = settlement.bankAccount.label
            status = settlement_data.displayed_status
            resolved_by = sorted(
                {s.batch.get_displayed_name() for s in settlement_data.resolving_settlements if s.batch is not None}
            )

        return cls(
            id=settlement.id,
            label=label,
            date=date,
            amount=float(-cents_to_full_unit(settlement.amount)),
            bank_account=bank_account,
            status=status,
            invoices=[InvoiceResponseModel.build(invoice) for invoice in invoices],
            resolved_by=resolved_by,
        )


class SettlementListResponseModel(HttpBodyModel):
    has_settlement: bool
    settlements: list[SettlementResponseModel]


class LinkedVenue(HttpBodyModel):
    """A venue that is already linked to a bank account."""

    id: int
    publicName: str = pydantic.Field(alias="commonName")
    state: offerers_models.VenueState | None


class ManagedVenue(HttpBodyModel):
    id: int
    name: str
    common_name: str
    siret: str | None
    bank_account_id: int | None
    has_pricing_point: bool
    state: offerers_models.VenueState | None


def _obfuscate_iban(iban: str) -> str:
    return f"XXXX XXXX XXXX {iban[-4:]}"


class BankAccountResponseModel(HttpBodyModel):
    id: int
    is_active: bool
    label: str
    iban: str = pydantic.Field(alias="obfuscatedIban")
    ds_application_id: int | None
    status: models.BankAccountApplicationStatus
    date_created: datetime.datetime
    linked_venues: list[LinkedVenue]

    @pydantic.field_validator("iban", mode="after")
    @classmethod
    def obfuscate_iban(cls, iban: str) -> str:
        return _obfuscate_iban(iban)


class DetachedVenueResponseModel(HttpBodyModel):
    id: int
    publicName: str


class RejectedBankAccountResponseModel(HttpBodyModel):
    id: int
    label: str
    obfuscatedIban: str
    rejectedSettlementLabel: str
    detachedVenues: list[DetachedVenueResponseModel]

    @classmethod
    def build(
        cls,
        bank_account: models.BankAccount,
        rejected_settlement_label: str,
        detached_venues: list[offerers_models.Venue],
    ) -> typing.Self:
        return cls(
            id=bank_account.id,
            label=bank_account.label,
            obfuscatedIban=_obfuscate_iban(bank_account.iban),
            rejectedSettlementLabel=rejected_settlement_label,
            detachedVenues=[DetachedVenueResponseModel.model_validate(venue) for venue in detached_venues],
        )


class RejectedBankAccountsResponseModel(RootModel):
    root: list[RejectedBankAccountResponseModel]
