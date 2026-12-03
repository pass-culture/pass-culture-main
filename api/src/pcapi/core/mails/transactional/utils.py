from decimal import Decimal

from pcapi.core.educational import models as educational_models
from pcapi.core.finance.utils import euros_to_xpf
from pcapi.core.offerers import models as offerers_models
from pcapi.core.offers import models as offers_models
from pcapi.core.users import models as users_models
from pcapi.models import db


def format_price(
    amount_in_euros: float | Decimal,
    target: users_models.User | offerers_models.Offerer | offerers_models.Venue | None,
    replace_free_amount: bool = True,
) -> str:
    # format for transactional emails
    if not amount_in_euros and replace_free_amount:
        return "Gratuit"

    if target and target.is_caledonian:
        amount_in_xpf = euros_to_xpf(amount_in_euros)
        return f"{amount_in_xpf} F"

    places = 0 if Decimal(amount_in_euros) % 1 == 0 else 2
    return f"{amount_in_euros:.{places}f} €".replace(".", ",")


def get_offer_recipients(
    offer: offers_models.Offer | educational_models.CollectiveOffer | educational_models.CollectiveOfferTemplate,
) -> list[str]:
    if isinstance(offer, offers_models.Offer) and offer.bookingEmail:
        return [offer.bookingEmail]

    elif (
        isinstance(offer, educational_models.CollectiveOffer | educational_models.CollectiveOfferTemplate)
        and offer.bookingEmails
    ):
        return offer.bookingEmails

    elif offer.venue.bookingEmail:
        return [offer.venue.bookingEmail]

    user_offerer_emails = (
        db.session.query(users_models.User.email)
        .join(users_models.User.UserOfferers)
        .filter(
            offerers_models.UserOfferer.offererId == offer.venue.managingOffererId,
            offerers_models.UserOfferer.isValidated,
        )
        .all()
    )
    return [email for (email,) in user_offerer_emails]
