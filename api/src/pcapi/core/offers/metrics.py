from prometheus_client import Counter


create_offer_requests_counter = Counter(
    "create_offer_requests_total",
    "Total number of offer creation requests",
    labelnames=["origin", "provider_id", "provider_label", "subcategory_id", "status", "error_type"],
)
