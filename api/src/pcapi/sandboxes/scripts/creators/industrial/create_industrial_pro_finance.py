import datetime
import logging

from pcapi.core.finance import factories
from pcapi.core.finance import models
from pcapi.core.object_storage import store_public_object
from pcapi.core.offerers import factories as offerers_factories
from pcapi.core.users import factories as users_factories
from pcapi.core.users import models as users_models
from pcapi.sandboxes.scripts.utils.helpers import log_func_duration
from pcapi.utils import date as date_utils
from pcapi.utils.pdf import generate_pdf_from_html


logger = logging.getLogger(__name__)


@log_func_duration
def create_industrial_pro_finance() -> None:
    """
    Here we create some finance objects to test their behavior on PC Pro
    We do not create cashflows, pricings or stocks as they are not needed to display the settlements / invoices / bank accounts
    """

    logger.info("create_industrial_pro_finance")

    user = users_factories.ProFactory.create(email="pro_finance@example.com")

    create_various_settlements(user=user)

    create_rejected_settlement(user=user)

    create_rejected_processed_solved_settlements(user=user)


@log_func_duration
def create_various_settlements(user: users_models.User) -> None:
    now = date_utils.get_naive_utc_now()

    offerer = offerers_factories.OffererFactory.create(name="Entité pro finance avec virements")
    offerers_factories.UserOffererFactory.create(offerer=offerer, user=user)

    # venue
    venue_1 = offerers_factories.VenueFactory.create(
        name="Structure pro finance 1", managingOfferer=offerer, pricing_point="self"
    )
    venue_2 = offerers_factories.VenueFactory.create(
        name="Structure pro finance 2", managingOfferer=offerer, pricing_point="self"
    )
    venue_3 = offerers_factories.VenueFactory.create(
        name="Structure pro finance 3", managingOfferer=offerer, pricing_point="self"
    )
    venue_4 = offerers_factories.VenueFactory.create(
        name="Structure pro avec rejet", managingOfferer=offerer, pricing_point="self"
    )

    # bank account
    bank_account_1 = factories.BankAccountFactory.create(
        label="Compte bancaire 1", offerer=offerer, status=models.BankAccountApplicationStatus.ACCEPTED
    )
    bank_account_2 = factories.BankAccountFactory.create(
        label="Compte bancaire 2", offerer=offerer, status=models.BankAccountApplicationStatus.ACCEPTED
    )
    bank_account_3 = factories.BankAccountFactory.create(
        label="Compte bancaire 3", offerer=offerer, status=models.BankAccountApplicationStatus.ACCEPTED
    )
    reject_date = now - datetime.timedelta(days=4)
    refused_bank_account = factories.BankAccountFactory.create(
        label="Compte bancaire refusé", offerer=offerer, status=models.BankAccountApplicationStatus.REFUSED
    )

    # venue - bank account link
    offerers_factories.VenueBankAccountLinkFactory.create(venue=venue_1, bankAccount=bank_account_1)
    offerers_factories.VenueBankAccountLinkFactory.create(venue=venue_2, bankAccount=bank_account_2)
    offerers_factories.VenueBankAccountLinkFactory.create(venue=venue_3, bankAccount=bank_account_3)
    offerers_factories.VenueBankAccountLinkFactory.create(
        venue=venue_4, bankAccount=refused_bank_account, timespan=[now - datetime.timedelta(days=365), reject_date]
    )
    offerers_factories.VenueBankAccountLinkFactory.create(
        venue=venue_4, bankAccount=bank_account_1, timespan=[reject_date + datetime.timedelta(days=1), None]
    )

    # settlement batch
    batch_1 = factories.SettlementBatchFactory.create(name="VIR1", dateValidated=now - datetime.timedelta(days=10))
    batch_2 = factories.SettlementBatchFactory.create(name="VIR2", dateValidated=now - datetime.timedelta(days=8))
    batch_3 = factories.SettlementBatchFactory.create(name="VIR3-1", dateValidated=now - datetime.timedelta(days=6))
    batch_4 = factories.SettlementBatchFactory.create(name="VIR4", dateValidated=reject_date)

    # settlement on batch 1, bank account 1, two invoices (positive and negative amount)
    assert batch_1.dateValidated is not None
    invoice_date = batch_1.dateValidated - datetime.timedelta(days=15)
    settlement_1 = factories.SettlementFactory.create(
        status=models.SettlementStatus.EXECUTED,
        amount=-10000,
        bankAccount=bank_account_1,
        batch=batch_1,
        invoices=[
            factories.InvoiceFactory.create(amount=-15000, bankAccount=bank_account_1, date=invoice_date),
            factories.InvoiceFactory.create(amount=5000, bankAccount=bank_account_1, date=invoice_date),
        ],
    )
    _generate_fake_invoice_pdfs_from_settlement(settlement_1)

    # settlement on batch 1, bank account 1, three invoices
    settlement_2 = factories.SettlementFactory.create(
        status=models.SettlementStatus.EXECUTED,
        amount=-30000,
        bankAccount=bank_account_1,
        batch=batch_1,
        invoices=[
            factories.InvoiceFactory.create(amount=-5000, bankAccount=bank_account_1, date=invoice_date),
            factories.InvoiceFactory.create(amount=-10000, bankAccount=bank_account_1, date=invoice_date),
            factories.InvoiceFactory.create(amount=-15000, bankAccount=bank_account_1, date=invoice_date),
        ],
    )
    _generate_fake_invoice_pdfs_from_settlement(settlement_2)

    # settlement on batch 2, bank account 2, two invoices
    assert batch_2.dateValidated is not None
    invoice_date = batch_2.dateValidated - datetime.timedelta(days=15)
    settlement_3 = factories.SettlementFactory.create(
        status=models.SettlementStatus.EXECUTED,
        amount=-5000,
        bankAccount=bank_account_2,
        batch=batch_2,
        invoices=[
            factories.InvoiceFactory.create(amount=-3000, bankAccount=bank_account_2, date=invoice_date),
            factories.InvoiceFactory.create(amount=-2000, bankAccount=bank_account_2, date=invoice_date),
        ],
    )
    _generate_fake_invoice_pdfs_from_settlement(settlement_3)

    # settlement on batch 3, bank account 2, one invoice
    assert batch_3.dateValidated is not None
    invoice_date = batch_3.dateValidated - datetime.timedelta(days=15)
    settlement_4 = factories.SettlementFactory.create(
        status=models.SettlementStatus.EXECUTED,
        amount=-4000,
        bankAccount=bank_account_2,
        batch=batch_3,
        invoices=[
            factories.InvoiceFactory.create(amount=-4000, bankAccount=bank_account_2, date=invoice_date),
        ],
    )
    _generate_fake_invoice_pdfs_from_settlement(settlement_4)

    # rejected settlement on batch 4, refused bank account
    # when a settlement is rejected, the bank account is refused and the linked venues are detached, and the invoice is set to PENDING_PAYMENT
    assert batch_4.dateValidated is not None
    invoice_date = batch_4.dateValidated - datetime.timedelta(days=15)
    settlement_6 = factories.SettlementFactory.create(
        status=models.SettlementStatus.REJECTED,
        amount=-30000,
        bankAccount=refused_bank_account,
        batch=batch_4,
        invoices=[
            factories.InvoiceFactory.create(
                amount=-30000,
                bankAccount=refused_bank_account,
                date=invoice_date,
                status=models.InvoiceStatus.PENDING_PAYMENT,
            ),
        ],
    )
    _generate_fake_invoice_pdfs_from_settlement(settlement_6)

    # debit note settlement paid by offerer: no batch, one invoice
    settlement_debit_note = factories.SettlementFactory.create(
        status=models.SettlementStatus.EXECUTED,
        amount=9000,
        bankAccount=bank_account_3,
        settlementDate=now - datetime.timedelta(days=9),
        batch=None,
        invoices=[
            factories.InvoiceFactory.create(
                amount=9000, bankAccount=bank_account_3, date=now - datetime.timedelta(days=5)
            ),
        ],
    )
    _generate_fake_invoice_pdfs_from_settlement(settlement_debit_note)

    # pending invoices
    pending_invoice = factories.InvoiceFactory.create(
        amount=-1000,
        bankAccount=bank_account_1,
        date=now - datetime.timedelta(days=3),
        status=models.InvoiceStatus.PENDING,
    )
    _generate_fake_invoice_pdfs(pending_invoice)

    pending_payment_invoice = factories.InvoiceFactory.create(
        amount=-2000,
        bankAccount=bank_account_1,
        date=now - datetime.timedelta(days=1),
        status=models.InvoiceStatus.PENDING_PAYMENT,
    )
    _generate_fake_invoice_pdfs(pending_payment_invoice)


@log_func_duration
def create_rejected_settlement(user: users_models.User) -> None:
    """Create a rejected settlement with venues detached from the bank account"""

    now = date_utils.get_naive_utc_now()

    offerer = offerers_factories.OffererFactory.create(name="Entité pro finance avec rejet")
    offerers_factories.UserOffererFactory.create(offerer=offerer, user=user)

    # the bank account is refused and the venue link is valid until rejected settlement occured
    reject_date = now - datetime.timedelta(days=5)
    venue = offerers_factories.VenueFactory.create(
        name="Structure pro finance détachée", managingOfferer=offerer, pricing_point="self"
    )
    bank_account = factories.BankAccountFactory.create(
        label="Compte bancaire refusé", offerer=offerer, status=models.BankAccountApplicationStatus.REFUSED
    )
    offerers_factories.VenueBankAccountLinkFactory.create(
        venue=venue, bankAccount=bank_account, timespan=[now - datetime.timedelta(days=365), reject_date]
    )
    # add valid bank accounts to test the "re-linking" of venues
    factories.BankAccountFactory.create(label="Compte bancaire OK 1", offerer=offerer)
    factories.BankAccountFactory.create(label="Compte bancaire OK 2", offerer=offerer)

    batch = factories.SettlementBatchFactory.create(name="VIR10", dateValidated=reject_date)
    assert batch.dateValidated is not None
    invoice = factories.InvoiceFactory.create(
        amount=-10000,
        bankAccount=bank_account,
        date=batch.dateValidated - datetime.timedelta(days=10),
        status=models.InvoiceStatus.PENDING_PAYMENT,
    )
    settlement = factories.SettlementFactory.create(
        status=models.SettlementStatus.REJECTED,
        amount=-10000,
        bankAccount=bank_account,
        batch=batch,
        invoices=[invoice],
    )
    _generate_fake_invoice_pdfs_from_settlement(settlement)


@log_func_duration
def create_rejected_processed_solved_settlements(user: users_models.User) -> None:
    """
    A rejected settlement is considered 'processed' if the structures previously linked to the rejected bank account are linked to a valid bank account
    A rejected settlement is considered 'solved' if a new settlement is executed and is linked to the rejected settlement invoices
    """

    now = date_utils.get_naive_utc_now()

    offerer = offerers_factories.OffererFactory.create(name="Entité pro finance avec rejets traités")
    offerers_factories.UserOffererFactory.create(offerer=offerer, user=user)

    # one bank account is refused and the venue link is valid until the first rejected setllement
    first_batch_date = now - datetime.timedelta(days=5)
    venue_1 = offerers_factories.VenueFactory.create(
        name="Structure pro finance avec rejets résolus", managingOfferer=offerer, pricing_point="self"
    )
    bank_account_1 = factories.BankAccountFactory.create(
        label="Compte bancaire refusé 1", offerer=offerer, status=models.BankAccountApplicationStatus.REFUSED
    )
    offerers_factories.VenueBankAccountLinkFactory.create(
        venue=venue_1, bankAccount=bank_account_1, timespan=[now - datetime.timedelta(days=365), first_batch_date]
    )

    # the invoice should be set to PENDING_PAYMENT, but as it is linked to a later valid settlement we leave it PAID
    batch_1 = factories.SettlementBatchFactory.create(name="VIR11", dateValidated=first_batch_date)
    assert batch_1.dateValidated is not None
    invoice_1 = factories.InvoiceFactory.create(
        amount=-10000, bankAccount=bank_account_1, date=batch_1.dateValidated - datetime.timedelta(days=10)
    )
    settlement_1 = factories.SettlementFactory.create(
        status=models.SettlementStatus.REJECTED,
        amount=invoice_1.amount,
        bankAccount=bank_account_1,
        batch=batch_1,
        invoices=[invoice_1],
    )
    _generate_fake_invoice_pdfs_from_settlement(settlement_1)

    # one bank account is refused and the venue links are valid until the next rejected settlement
    second_batch_date = now - datetime.timedelta(days=4)
    venue_2 = offerers_factories.VenueFactory.create(
        name="Structure pro finance avec rejets traités 1", managingOfferer=offerer, pricing_point="self"
    )
    venue_3 = offerers_factories.VenueFactory.create(
        name="Structure pro finance avec rejets traités 2", managingOfferer=offerer, pricing_point="self"
    )
    bank_account_2 = factories.BankAccountFactory.create(
        label="Compte bancaire refusé 2", offerer=offerer, status=models.BankAccountApplicationStatus.REFUSED
    )
    for v in (venue_2, venue_3):
        offerers_factories.VenueBankAccountLinkFactory.create(
            venue=v, bankAccount=bank_account_2, timespan=[now - datetime.timedelta(days=365), second_batch_date]
        )

    batch_2 = factories.SettlementBatchFactory.create(name="VIR12", dateValidated=second_batch_date)
    assert batch_2.dateValidated is not None
    invoice_2 = factories.InvoiceFactory.create(
        amount=-8000,
        bankAccount=bank_account_2,
        date=batch_2.dateValidated - datetime.timedelta(days=10),
        status=models.InvoiceStatus.PENDING_PAYMENT,
    )
    settlement_2 = factories.SettlementFactory.create(
        status=models.SettlementStatus.REJECTED,
        amount=invoice_2.amount,
        bankAccount=bank_account_2,
        batch=batch_2,
        invoices=[invoice_2],
    )
    _generate_fake_invoice_pdfs_from_settlement(settlement_2)

    # another valid bank account is now linked to the venue (previously linked to the first bank account)
    bank_account_3 = factories.BankAccountFactory.create(label="Compte bancaire OK 1", offerer=offerer)
    offerers_factories.VenueBankAccountLinkFactory.create(
        venue=venue_1, bankAccount=bank_account_3, timespan=[now - datetime.timedelta(days=3), None]
    )
    settlement_1.status = models.SettlementStatus.TRANSFERRED

    # add another valid bank account
    factories.BankAccountFactory.create(label="Compte bancaire OK 2", offerer=offerer)

    # a new settlement is executed on the new bank account, linked to the first rejected settlement invoice
    third_batch_date = now - datetime.timedelta(days=2)
    batch_3 = factories.SettlementBatchFactory.create(name="VIR13", dateValidated=third_batch_date)
    factories.SettlementFactory.create(
        status=models.SettlementStatus.EXECUTED,
        amount=invoice_1.amount,
        bankAccount=bank_account_3,
        batch=batch_3,
        invoices=[invoice_1],
    )


def _generate_fake_invoice_pdfs_from_settlement(settlement: models.Settlement) -> None:
    for invoice in settlement.invoices:
        _generate_fake_invoice_pdfs(invoice)


def _generate_fake_invoice_pdfs(invoice: models.Invoice) -> None:
    pdf_title = f"Justificatif n°{invoice.reference}"
    status = f"Statut : {invoice.status.value}"
    amount = f"Montant : {invoice.amount}"
    invoice_settlements = [s.batch.get_displayed_name() for s in invoice.settlements if s.batch]

    invoice_pdf = "<h1>{title}</h1><h2>{status}</h2><h2>{amount}</h2><h2>Virements associés</h2><ul>{settlement_list}</ul>".format(
        title=pdf_title,
        status=status,
        amount=amount,
        settlement_list="".join([f"<li>{settlement_label}</li>" for settlement_label in invoice_settlements]),
    )

    store_public_object(
        folder="invoices",
        object_id=invoice.storage_object_id,
        blob=generate_pdf_from_html(invoice_pdf),
        content_type="application/pdf",
    )
