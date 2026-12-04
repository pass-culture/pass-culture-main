import pydantic

from pcapi.connectors.clickhouse.queries import CollectiveRevenue
from pcapi.connectors.clickhouse.queries import IndividualRevenue
from pcapi.connectors.clickhouse.queries import TotalRevenue
from pcapi.routes.serialization import HttpBodyModel
from pcapi.routes.serialization import HttpQueryParamsModel


class StatisticsQueryModel(HttpQueryParamsModel):
    venue_ids: list[int] = []


class AggregatedRevenueModel(HttpBodyModel):
    revenue: CollectiveRevenue | IndividualRevenue | TotalRevenue
    expected_revenue: CollectiveRevenue | IndividualRevenue | TotalRevenue | None = pydantic.Field(
        exclude_if=lambda x: x is None,
        default=None,
    )


class StatisticsModel(HttpBodyModel):
    income_by_year: dict[str, AggregatedRevenueModel | dict[None, None]]
