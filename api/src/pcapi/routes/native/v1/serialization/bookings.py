from pcapi.routes.serialization import HttpBodyModel


class OfferImageResponse(HttpBodyModel):
    url: str
    credit: str | None = None


class BookOfferRequest(HttpBodyModel):
    stock_id: int
    quantity: int


class BookingDisplayStatusRequest(HttpBodyModel):
    ended: bool


class BookOfferResponse(HttpBodyModel):
    booking_id: int
