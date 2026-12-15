import datetime

import pytest

from pcapi.core import testing
from pcapi.core.finance import factories
from pcapi.core.finance import models
from pcapi.core.offerers import factories as offerers_factories
from pcapi.core.users import factories as users_factories
from pcapi.models.api_errors import OBJECT_NOT_FOUND_ERROR_MESSAGE
from pcapi.utils.date import get_naive_utc_now

from tests.conftest import TestClient


pytestmark = pytest.mark.usefixtures("db_session")

URL = "/finance/settlements"


class GetSettlementsTest:
    num_queries = testing.AUTHENTICATION_QUERIES
    num_queries += 1  # check if user_offerer exists
    num_queries += 1  # check if offerer has settlements
    num_queries += 1  # get settlements

    def test_get_settlements(self, client: TestClient):
        now = get_naive_utc_now()
        user_offerer = offerers_factories.UserOffererFactory()
        bank_account = factories.BankAccountFactory(label="account", offerer=user_offerer.offerer)
        bank_account_nc = factories.BankAccountFactory(label="account nc", offerer=user_offerer.offerer)
        old_bank_account = factories.BankAccountFactory(label="old account", offerer=user_offerer.offerer)
        new_bank_account = factories.BankAccountFactory(label="new account", offerer=user_offerer.offerer)

        batch_1 = factories.SettlementBatchFactory(name="VIR1", dateValidated=now - datetime.timedelta(days=30))
        batch_1_nc = factories.SettlementBatchFactory(name="VIR1-NC", dateValidated=now - datetime.timedelta(days=29))
        batch_2 = factories.SettlementBatchFactory(name="VIR2", dateValidated=now - datetime.timedelta(days=1))

        executed_settlement = factories.SettlementFactory(
            status=models.SettlementStatus.EXECUTED,
            amount=-20000,
            bankAccount=bank_account,
            batch=batch_1,
        )
        paid_invoice_1 = factories.InvoiceFactory(
            status=models.InvoiceStatus.PAID,
            reference="F301234567",
            amount=-10000,
            date=now - datetime.timedelta(days=31),
            bankAccount=bank_account,
            settlements=[executed_settlement],
        )
        paid_invoice_2 = factories.InvoiceFactory(
            status=models.InvoiceStatus.PAID,
            reference="F301234568",
            amount=-10000,
            date=now - datetime.timedelta(days=31),
            bankAccount=bank_account,
            settlements=[executed_settlement],
        )

        executed_settlement_nc = factories.SettlementFactory(
            status=models.SettlementStatus.EXECUTED,
            amount=-2000,
            bankAccount=bank_account_nc,
            batch=batch_1_nc,
        )
        nc_invoice = factories.InvoiceFactory(
            status=models.InvoiceStatus.PAID,
            reference="F301234569",
            amount=-2000,
            date=now - datetime.timedelta(days=30),
            bankAccount=bank_account_nc,
            settlements=[executed_settlement_nc],
        )

        transferred_settlement = factories.SettlementFactory(
            status=models.SettlementStatus.TRANSFERRED,
            amount=-3000,
            bankAccount=old_bank_account,
            batch=batch_1,
        )
        new_settlement = factories.SettlementFactory(
            status=models.SettlementStatus.EXECUTED,
            amount=-3000,
            bankAccount=new_bank_account,
            batch=batch_2,
        )
        transferred_invoice = factories.InvoiceFactory(
            status=models.InvoiceStatus.PAID,
            reference="F301234570",
            amount=-3000,
            date=now - datetime.timedelta(days=31),
            bankAccount=old_bank_account,
            settlements=[transferred_settlement, new_settlement],
        )

        # an issued settlement should not appear in the result
        factories.SettlementFactory(status=models.SettlementStatus.ISSUED, bankAccount=bank_account)
        # a settlement linked to another offerer should not appear in the result
        factories.SettlementFactory(status=models.SettlementStatus.EXECUTED)

        client = client.with_session_auth(user_offerer.user.email)
        offerer_id = user_offerer.offerer.id

        num_queries = self.num_queries
        num_queries += 1  # selectinload invoices
        num_queries += 1  # selectinload invoices -> settlements
        num_queries += 1  # selectinload venue bank account links
        with testing.assert_num_queries(num_queries):
            response = client.get(URL, params={"offererId": offerer_id})

        assert response.status_code == 200
        # settlements and invoices are sorted by descending date
        assert response.json == {
            "hasSettlement": True,
            "settlements": [
                {
                    "id": new_settlement.id,
                    "label": "VIR2",
                    "date": batch_2.dateValidated.date().isoformat(),
                    "amount": 30.0,
                    "bankAccount": "new account",
                    "status": "EXECUTED",
                    "invoices": [
                        {
                            "reference": "F301234570",
                            "date": transferred_invoice.date.date().isoformat(),
                            "amount": 30.0,
                            "url": transferred_invoice.url,
                            "status": "PAID",
                        },
                    ],
                    "resolvedBy": [],
                },
                {
                    "id": executed_settlement_nc.id,
                    "label": "VIR1",
                    "date": batch_1_nc.dateValidated.date().isoformat(),
                    "amount": 20.0,
                    "bankAccount": "account nc",
                    "status": "EXECUTED",
                    "invoices": [
                        {
                            "reference": "F301234569",
                            "date": nc_invoice.date.date().isoformat(),
                            "amount": 20.0,
                            "url": nc_invoice.url,
                            "status": "PAID",
                        },
                    ],
                    "resolvedBy": [],
                },
                {
                    "id": executed_settlement.id,
                    "label": "VIR1",
                    "date": batch_1.dateValidated.date().isoformat(),
                    "amount": 200.0,
                    "bankAccount": "account",
                    "status": "EXECUTED",
                    "invoices": [
                        {
                            "reference": "F301234567",
                            "date": paid_invoice_1.date.date().isoformat(),
                            "amount": 100.0,
                            "url": paid_invoice_1.url,
                            "status": "PAID",
                        },
                        {
                            "reference": "F301234568",
                            "date": paid_invoice_2.date.date().isoformat(),
                            "amount": 100.0,
                            "url": paid_invoice_2.url,
                            "status": "PAID",
                        },
                    ],
                    "resolvedBy": [],
                },
                {
                    "id": transferred_settlement.id,
                    "label": "VIR1",
                    "date": batch_1.dateValidated.date().isoformat(),
                    "amount": 30.0,
                    "bankAccount": "old account",
                    "status": "REJECTED_SOLVED",
                    "invoices": [
                        {
                            "reference": "F301234570",
                            "date": transferred_invoice.date.date().isoformat(),
                            "amount": 30.0,
                            "url": transferred_invoice.url,
                            "status": "PAID",
                        },
                    ],
                    "resolvedBy": [
                        "VIR2",
                    ],
                },
            ],
        }

    def test_with_issued_settlement(self, client: TestClient):
        user_offerer = offerers_factories.UserOffererFactory()
        factories.SettlementFactory(bankAccount__offerer=user_offerer.offerer, status=models.SettlementStatus.ISSUED)

        client = client.with_session_auth(user_offerer.user.email)
        offerer_id = user_offerer.offerer.id
        num_queries = self.num_queries - 1  # no query to fetch the settlements
        with testing.assert_num_queries(num_queries):
            response = client.get(URL, params={"offererId": offerer_id})

        assert response.status_code == 200
        assert response.json == {"settlements": [], "hasSettlement": False}

    def test_with_no_settlement(self, client: TestClient):
        user_offerer = offerers_factories.UserOffererFactory()

        client = client.with_session_auth(user_offerer.user.email)
        offerer_id = user_offerer.offerer.id
        num_queries = self.num_queries - 1  # no query to fetch the settlements
        with testing.assert_num_queries(num_queries):
            response = client.get(URL, params={"offererId": offerer_id})

        assert response.status_code == 200
        assert response.json == {"settlements": [], "hasSettlement": False}

    def test_with_settlement_other_offerer(self, client: TestClient):
        user_offerer = offerers_factories.UserOffererFactory()
        factories.SettlementFactory(status=models.SettlementStatus.EXECUTED)

        client = client.with_session_auth(user_offerer.user.email)
        offerer_id = user_offerer.offerer.id
        num_queries = self.num_queries - 1  # no query to fetch the settlements
        with testing.assert_num_queries(num_queries):
            response = client.get(URL, params={"offererId": offerer_id})

        assert response.status_code == 200
        assert response.json == {"settlements": [], "hasSettlement": False}

    def test_get_settlements_rejected_unresolved(self, client: TestClient):
        now = get_naive_utc_now()

        user_offerer = offerers_factories.UserOffererFactory()
        venue = offerers_factories.VenueFactory(managingOfferer=user_offerer.offerer, pricing_point="self")

        # bank account is refused, venue was detached 5 days ago
        bank_account = factories.BankAccountFactory(
            offerer=user_offerer.offerer, status=models.BankAccountApplicationStatus.REFUSED
        )
        offerers_factories.VenueBankAccountLinkFactory(
            venue=venue,
            bankAccount=bank_account,
            timespan=[now - datetime.timedelta(days=365), now - datetime.timedelta(days=5)],
        )

        # the batch occurred 5 days ago and the settlement is rejected, in sync with the bank account status
        batch = factories.SettlementBatchFactory(name="VIR1", dateValidated=now - datetime.timedelta(days=5))
        invoice = factories.InvoiceFactory(amount=-10000, bankAccount=bank_account, date=batch.dateValidated)
        settlement = factories.SettlementFactory(
            status=models.SettlementStatus.REJECTED,
            amount=-10000,
            bankAccount=bank_account,
            batch=batch,
            invoices=[invoice],
        )

        client = client.with_session_auth(user_offerer.user.email)
        offerer_id = user_offerer.offerer.id

        num_queries = self.num_queries
        num_queries += 1  # selectinload venue bank account links
        num_queries += 1  # selectinload invoices
        num_queries += 1  # selectinload venue bank account links -> venue -> links
        num_queries += 1  # selectinload invoices -> settlements
        with testing.assert_num_queries(num_queries):
            response = client.get(URL, params={"offererId": offerer_id})

        assert response.status_code == 200
        # the settlement is "rejected unresolved" as the venue is not linked to a bank account
        assert response.json == {
            "hasSettlement": True,
            "settlements": [
                {
                    "id": settlement.id,
                    "label": "VIR1",
                    "date": batch.dateValidated.date().isoformat(),
                    "amount": 100,
                    "bankAccount": bank_account.label,
                    "status": "REJECTED_UNRESOLVED",
                    "invoices": [
                        {
                            "reference": invoice.reference,
                            "date": invoice.date.date().isoformat(),
                            "amount": 100,
                            "url": invoice.url,
                            "status": "PAID",
                        },
                    ],
                    "resolvedBy": [],
                },
            ],
        }

    def test_get_settlements_rejected_processed_solved(self, client: TestClient):
        now = get_naive_utc_now()

        user_offerer = offerers_factories.UserOffererFactory()
        venue = offerers_factories.VenueFactory(managingOfferer=user_offerer.offerer, pricing_point="self")

        # bank account is refused, venue was detached 5 days ago
        bank_account = factories.BankAccountFactory(
            offerer=user_offerer.offerer, status=models.BankAccountApplicationStatus.REFUSED
        )
        offerers_factories.VenueBankAccountLinkFactory(
            venue=venue,
            bankAccount=bank_account,
            timespan=[now - datetime.timedelta(days=365), now - datetime.timedelta(days=5)],
        )

        # the batch occurred 5 days ago with 2 rejected settlements, in sync with the bank account status
        batch = factories.SettlementBatchFactory(name="VIR1", dateValidated=now - datetime.timedelta(days=5))
        invoice_1 = factories.InvoiceFactory(
            amount=-5000,
            bankAccount=bank_account,
            date=batch.dateValidated + datetime.timedelta(minutes=1),  # add 1 minute to have consistent ordering
        )
        invoice_2 = factories.InvoiceFactory(amount=-5000, bankAccount=bank_account, date=batch.dateValidated)
        settlement_1 = factories.SettlementFactory(
            status=models.SettlementStatus.REJECTED,
            amount=-10000,
            bankAccount=bank_account,
            batch=batch,
            invoices=[invoice_1, invoice_2],
        )
        invoice_3 = factories.InvoiceFactory(amount=-2000, bankAccount=bank_account, date=batch.dateValidated)
        settlement_2 = factories.SettlementFactory(
            status=models.SettlementStatus.REJECTED,
            amount=-2000,
            bankAccount=bank_account,
            batch=batch,
            invoices=[invoice_3],
        )

        # another valid bank account is now linked to the venue
        new_bank_account = factories.BankAccountFactory(offerer=user_offerer.offerer)
        offerers_factories.VenueBankAccountLinkFactory(
            venue=venue, bankAccount=new_bank_account, timespan=[now - datetime.timedelta(days=4), None]
        )

        # two new settlements are executed on the new bank account, linked to the first rejected settlement invoices
        settlement_1.status = models.SettlementStatus.TRANSFERRED
        new_batch_1 = factories.SettlementBatchFactory(name="VIR2", dateValidated=now - datetime.timedelta(days=3))
        new_batch_2 = factories.SettlementBatchFactory(name="VIR3", dateValidated=now - datetime.timedelta(days=3))
        settlement_3 = factories.SettlementFactory(
            status=models.SettlementStatus.EXECUTED,
            amount=-5000,
            bankAccount=new_bank_account,
            batch=new_batch_1,
            invoices=[invoice_1],
        )
        settlement_4 = factories.SettlementFactory(
            status=models.SettlementStatus.EXECUTED,
            amount=-5000,
            bankAccount=new_bank_account,
            batch=new_batch_2,
            invoices=[invoice_2],
        )

        client = client.with_session_auth(user_offerer.user.email)
        offerer_id = user_offerer.offerer.id

        num_queries = self.num_queries
        num_queries += 1  # selectinload venue bank account links
        num_queries += 1  # selectinload invoices
        num_queries += 1  # selectinload venue bank account links -> venue -> links
        num_queries += 1  # selectinload invoices -> settlements
        with testing.assert_num_queries(num_queries):
            response = client.get(URL, params={"offererId": offerer_id})

        assert response.status_code == 200
        assert response.json["hasSettlement"] is True
        result_settlements = sorted(response.json["settlements"], key=lambda s: s["id"])
        assert result_settlements == [
            # the first settlement is "solved" by the two new settlements
            {
                "id": settlement_1.id,
                "label": "VIR1",
                "date": batch.dateValidated.date().isoformat(),
                "amount": 100,
                "bankAccount": bank_account.label,
                "status": "REJECTED_SOLVED",
                "invoices": [
                    {
                        "reference": invoice_1.reference,
                        "date": invoice_1.date.date().isoformat(),
                        "amount": 50,
                        "url": invoice_1.url,
                        "status": "PAID",
                    },
                    {
                        "reference": invoice_2.reference,
                        "date": invoice_2.date.date().isoformat(),
                        "amount": 50,
                        "url": invoice_2.url,
                        "status": "PAID",
                    },
                ],
                "resolvedBy": ["VIR2", "VIR3"],
            },
            # the second settlement is "processed" as the venue is linked to a new bank account
            {
                "id": settlement_2.id,
                "label": "VIR1",
                "date": batch.dateValidated.date().isoformat(),
                "amount": 20,
                "bankAccount": bank_account.label,
                "status": "REJECTED_PROCESSED",
                "invoices": [
                    {
                        "reference": invoice_3.reference,
                        "date": invoice_3.date.date().isoformat(),
                        "amount": 20,
                        "url": invoice_3.url,
                        "status": "PAID",
                    },
                ],
                "resolvedBy": [],
            },
            {
                "id": settlement_3.id,
                "label": "VIR2",
                "date": new_batch_1.dateValidated.date().isoformat(),
                "amount": 50,
                "bankAccount": new_bank_account.label,
                "status": "EXECUTED",
                "invoices": [
                    {
                        "reference": invoice_1.reference,
                        "date": invoice_1.date.date().isoformat(),
                        "amount": 50,
                        "url": invoice_1.url,
                        "status": "PAID",
                    },
                ],
                "resolvedBy": [],
            },
            {
                "id": settlement_4.id,
                "label": "VIR3",
                "date": new_batch_2.dateValidated.date().isoformat(),
                "amount": 50,
                "bankAccount": new_bank_account.label,
                "status": "EXECUTED",
                "invoices": [
                    {
                        "reference": invoice_2.reference,
                        "date": invoice_2.date.date().isoformat(),
                        "amount": 50,
                        "url": invoice_2.url,
                        "status": "PAID",
                    },
                ],
                "resolvedBy": [],
            },
        ]

    def test_get_settlements_debit_note(self, client: TestClient):
        user_offerer = offerers_factories.UserOffererFactory()
        bank_account = factories.BankAccountFactory(offerer=user_offerer.offerer)
        date = get_naive_utc_now() - datetime.timedelta(days=1)
        settlement = factories.RefundSettlementFactory(
            status=models.SettlementStatus.EXECUTED,
            amount=10000,
            bankAccount=bank_account,
            settlementDate=date,
            invoices=[factories.InvoiceFactory.create(amount=10000, bankAccount=bank_account, date=date)],
        )

        client = client.with_session_auth(user_offerer.user.email)
        offerer_id = user_offerer.offerer.id
        [invoice] = settlement.invoices

        num_queries = self.num_queries
        num_queries += 1  # selectinload venue bank account links
        num_queries += 1  # selectinload invoices
        num_queries += 1  # selectinload invoices -> settlements
        with testing.assert_num_queries(num_queries):
            response = client.get(URL, params={"offererId": offerer_id})

        assert response.status_code == 200
        assert response.json == {
            "hasSettlement": True,
            "settlements": [
                {
                    "id": settlement.id,
                    "label": None,
                    "date": date.date().isoformat(),
                    "amount": -100,
                    "bankAccount": "pass Culture",
                    "status": "EXECUTED",
                    "invoices": [
                        {
                            "reference": invoice.reference,
                            "date": invoice.date.date().isoformat(),
                            "amount": -100,
                            "url": invoice.url,
                            "status": "PAID",
                        },
                    ],
                    "resolvedBy": [],
                }
            ],
        }

    def test_get_settlements_bank_account_filter(self, client: TestClient):
        user_offerer = offerers_factories.UserOffererFactory()

        bank_account_1 = factories.BankAccountFactory(offerer=user_offerer.offerer)
        bank_account_2 = factories.BankAccountFactory(offerer=user_offerer.offerer)
        settlement_1 = factories.SettlementFactory(status=models.SettlementStatus.EXECUTED, bankAccount=bank_account_1)
        # linked to other bank account, should not appear in the result
        factories.SettlementFactory(status=models.SettlementStatus.EXECUTED, bankAccount=bank_account_2)

        client = client.with_session_auth(user_offerer.user.email)
        offerer_id = user_offerer.offerer.id
        bank_account_id = bank_account_1.id

        num_queries = self.num_queries
        num_queries += 1  # selectinload venue bank account links
        num_queries += 1  # selectinload invoices -> settlements
        with testing.assert_num_queries(num_queries):
            response = client.get(URL, params={"offererId": offerer_id, "bankAccountId": bank_account_id})

        assert response.status_code == 200
        assert len(response.json["settlements"]) == 1
        assert response.json["settlements"][0]["id"] == settlement_1.id

    def test_get_settlements_bank_account_filter_other_offerer(self, client: TestClient):
        user_offerer = offerers_factories.UserOffererFactory()

        # the bank account is not linked to the user offerer
        bank_account = factories.BankAccountFactory()
        factories.SettlementFactory(status=models.SettlementStatus.EXECUTED, bankAccount=bank_account)

        client = client.with_session_auth(user_offerer.user.email)
        offerer_id = user_offerer.offerer.id
        bank_account_id = bank_account.id
        num_queries = self.num_queries - 1  # no query to fetch the settlements
        with testing.assert_num_queries(num_queries):
            response = client.get(URL, params={"offererId": offerer_id, "bankAccountId": bank_account_id})

        assert response.status_code == 200
        assert response.json == {"hasSettlement": False, "settlements": []}

    def test_get_settlements_dates_filter(self, client: TestClient):
        user_offerer = offerers_factories.UserOffererFactory()

        bank_account = factories.BankAccountFactory(offerer=user_offerer.offerer)
        _settlement_before = factories.SettlementFactory(
            status=models.SettlementStatus.EXECUTED,
            bankAccount=bank_account,
            batch__dateValidated=datetime.datetime.fromisoformat("2021-06-01"),
        )
        _debit_note_before = factories.RefundSettlementFactory(
            status=models.SettlementStatus.EXECUTED,
            bankAccount=bank_account,
            settlementDate=datetime.datetime.fromisoformat("2021-06-01"),
        )
        settlement_lower_bound = factories.SettlementFactory(
            status=models.SettlementStatus.EXECUTED,
            bankAccount=bank_account,
            batch__dateValidated=datetime.datetime.fromisoformat("2021-07-01"),
        )
        debit_note_lower_bound = factories.RefundSettlementFactory(
            status=models.SettlementStatus.EXECUTED,
            bankAccount=bank_account,
            settlementDate=datetime.datetime.fromisoformat("2021-07-01"),
        )
        settlement_within = factories.SettlementFactory(
            status=models.SettlementStatus.EXECUTED,
            bankAccount=bank_account,
            batch__dateValidated=datetime.datetime.fromisoformat("2021-07-15"),
        )
        debit_note_within = factories.RefundSettlementFactory(
            status=models.SettlementStatus.EXECUTED,
            bankAccount=bank_account,
            settlementDate=datetime.datetime.fromisoformat("2021-07-15"),
        )
        settlement_upper_bound = factories.SettlementFactory(
            status=models.SettlementStatus.EXECUTED,
            bankAccount=bank_account,
            batch__dateValidated=datetime.datetime.fromisoformat("2021-07-31"),
        )
        debit_note_upper_bound = factories.RefundSettlementFactory(
            status=models.SettlementStatus.EXECUTED,
            bankAccount=bank_account,
            settlementDate=datetime.datetime.fromisoformat("2021-07-31"),
        )
        _settlement_after = factories.SettlementFactory(
            status=models.SettlementStatus.EXECUTED,
            bankAccount=bank_account,
            batch__dateValidated=datetime.datetime.fromisoformat("2021-08-01"),
        )
        _debit_note_after = factories.RefundSettlementFactory(
            status=models.SettlementStatus.EXECUTED,
            bankAccount=bank_account,
            settlementDate=datetime.datetime.fromisoformat("2021-08-01"),
        )

        client = client.with_session_auth(user_offerer.user.email)
        offerer_id = user_offerer.offerer.id

        num_queries = self.num_queries
        num_queries += 1  # selectinload venue bank account links
        num_queries += 1  # selectinload invoices -> settlements
        with testing.assert_num_queries(num_queries):
            response = client.get(
                URL,
                params={"offererId": offerer_id, "periodBeginningDate": "2021-07-01", "periodEndingDate": "2021-07-31"},
            )

        assert response.status_code == 200
        assert len(response.json["settlements"]) == 6
        assert {result["id"] for result in response.json["settlements"]} == {
            settlement_lower_bound.id,
            debit_note_lower_bound.id,
            settlement_within.id,
            debit_note_within.id,
            settlement_upper_bound.id,
            debit_note_upper_bound.id,
        }

    def test_get_settlements_name_filter(self, client: TestClient):
        user_offerer = offerers_factories.UserOffererFactory()

        bank_account = factories.BankAccountFactory(offerer=user_offerer.offerer)
        settlement_match_1 = factories.SettlementFactory(
            status=models.SettlementStatus.EXECUTED,
            bankAccount=bank_account,
            batch__name="VIR123",
        )
        settlement_match_2 = factories.SettlementFactory(
            status=models.SettlementStatus.EXECUTED,
            bankAccount=bank_account,
            batch__name="VIR123",
        )
        _settlement_no_match_1 = factories.SettlementFactory(
            status=models.SettlementStatus.EXECUTED,
            bankAccount=bank_account,
            batch__name="VIR1",
        )
        _settlement_no_match_2 = factories.SettlementFactory(
            status=models.SettlementStatus.EXECUTED,
            bankAccount=bank_account,
            batch__name="VIR212",
        )

        client = client.with_session_auth(user_offerer.user.email)
        offerer_id = user_offerer.offerer.id

        num_queries = self.num_queries
        num_queries += 1  # selectinload venue bank account links
        num_queries += 1  # selectinload invoices -> settlements
        with testing.assert_num_queries(num_queries):
            response = client.get(
                URL,
                params={"offererId": offerer_id, "nameSearch": "VIR12"},
            )

        assert response.status_code == 200
        assert len(response.json["settlements"]) == 2
        assert {result["id"] for result in response.json["settlements"]} == {
            settlement_match_1.id,
            settlement_match_2.id,
        }

    def test_with_settlements_filtered_out(self, client: TestClient):
        user_offerer = offerers_factories.UserOffererFactory()

        bank_account_1 = factories.BankAccountFactory(offerer=user_offerer.offerer)
        bank_account_2 = factories.BankAccountFactory(offerer=user_offerer.offerer)
        factories.SettlementFactory(status=models.SettlementStatus.EXECUTED, bankAccount=bank_account_2)

        client = client.with_session_auth(user_offerer.user.email)
        offerer_id = user_offerer.offerer.id
        bank_account_id = bank_account_1.id

        with testing.assert_num_queries(self.num_queries):
            response = client.get(URL, params={"offererId": offerer_id, "bankAccountId": bank_account_id})

        assert response.status_code == 200
        assert response.json == {"hasSettlement": True, "settlements": []}

    def test_no_access_to_offerer(self, client: TestClient):
        user = users_factories.ProFactory()
        offerer = offerers_factories.OffererFactory()
        factories.SettlementFactory(bankAccount__offerer=offerer, status=models.SettlementStatus.EXECUTED)

        params = {"offererId": offerer.id}
        client = client.with_session_auth(user.email)

        num_queries = testing.AUTHENTICATION_QUERIES
        num_queries += 1  # check if user_offerer exists
        num_queries += 1  # rollback
        num_queries += 1  # rollback
        with testing.assert_num_queries(num_queries):
            response = client.get(URL, params=params)

        assert response.status_code == 404
        assert response.json == {"global": [OBJECT_NOT_FOUND_ERROR_MESSAGE]}

    def test_no_offerer_id(self, client: TestClient):
        user = users_factories.ProFactory()

        client = client.with_session_auth(user.email)
        num_queries = testing.AUTHENTICATION_QUERIES
        num_queries += 1  # rollback
        with testing.assert_num_queries(num_queries):
            response = client.get(URL, params={})

        assert response.status_code == 400
        assert response.json == {"offererId": ["Ce champ est obligatoire"]}

    def test_invalid_name_search(self, client: TestClient):
        user = users_factories.ProFactory()
        offerer = offerers_factories.OffererFactory()

        params = {"offererId": offerer.id, "nameSearch": ""}
        client = client.with_session_auth(user.email)
        num_queries = testing.AUTHENTICATION_QUERIES
        num_queries += 1  # rollback
        with testing.assert_num_queries(num_queries):
            response = client.get(URL, params=params)

        assert response.status_code == 400
        assert response.json == {
            "nameSearch": ["Cette chaîne de caractères doit avoir une taille minimum de 1 caractères"]
        }
