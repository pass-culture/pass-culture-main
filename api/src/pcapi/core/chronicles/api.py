import logging
import re
from collections import defaultdict
from datetime import datetime
from functools import partial

import sqlalchemy as sa
import sqlalchemy.orm as sa_orm
from dateutil.relativedelta import relativedelta
from sqlalchemy.dialects import postgresql

from pcapi.connectors import typeform
from pcapi.core import search
from pcapi.core.offers import models as offers_models
from pcapi.core.users import models as users_models
from pcapi.models import db
from pcapi.utils import date as date_utils
from pcapi.utils.transaction_manager import atomic
from pcapi.utils.transaction_manager import mark_transaction_as_invalid
from pcapi.utils.transaction_manager import on_commit

from . import constants
from . import models


logger = logging.getLogger(__name__)

EMPTY_ANSWER = typeform.TypeformAnswer(field_id="")


def anonymize_unlinked_chronicles() -> None:
    db.session.query(models.Chronicle).filter(
        models.Chronicle.userId.is_(None),
        models.Chronicle.email != constants.ANONYMIZED_EMAIL,
        models.Chronicle.dateCreated < date_utils.get_naive_utc_now() - relativedelta(years=2),
    ).update({"email": constants.ANONYMIZED_EMAIL}, synchronize_session=False)


def import_book_club_chronicles() -> None:
    form_id = constants.BOOK_CLUB_FORM_ID
    get_last_chronicle_date = partial(_get_last_chronicle_date, models.ChronicleClubType.BOOK_CLUB)
    for form in typeform.get_responses_generator(get_last_chronicle_date, form_id):
        save_book_club_chronicle(form)


def import_cine_club_chronicles() -> None:
    form_id = constants.CINE_CLUB_FORM_ID
    get_last_chronicle_date = partial(_get_last_chronicle_date, models.ChronicleClubType.CINE_CLUB)
    for form in typeform.get_responses_generator(get_last_chronicle_date, form_id):
        save_cine_club_chronicle(form)


def import_album_club_chronicles() -> None:
    form_id = constants.ALBUM_CLUB_FORM_ID
    get_last_chronicle_date = partial(_get_last_chronicle_date, models.ChronicleClubType.ALBUM_CLUB)
    for form in typeform.get_responses_generator(get_last_chronicle_date, form_id):
        save_album_club_chronicle(form)


def import_concert_club_chronicles() -> None:
    form_id = constants.CONCERT_CLUB_FORM_ID
    get_last_chronicle_date = partial(_get_last_chronicle_date, models.ChronicleClubType.CONCERT_CLUB)
    for form in typeform.get_responses_generator(get_last_chronicle_date, form_id):
        save_concert_club_chronicle(form)


def import_scene_club_chronicles() -> None:
    form_id = constants.SCENE_CLUB_FORM_ID
    get_last_chronicle_date = partial(_get_last_chronicle_date, models.ChronicleClubType.SCENE_CLUB)
    for form in typeform.get_responses_generator(get_last_chronicle_date, form_id):
        save_scene_club_chronicle(form)


def import_music_club_chronicles() -> None:
    form_id = constants.MUSIC_CLUB_FORM_ID
    get_last_chronicle_date = partial(_get_last_chronicle_date, models.ChronicleClubType.MUSIC_CLUB)
    for form in typeform.get_responses_generator(get_last_chronicle_date, form_id):
        save_music_club_chronicle(form)


def _get_last_chronicle_date(club_type: models.ChronicleClubType) -> datetime | None:
    return (
        db.session.query(models.Chronicle.dateCreated)
        .filter(models.Chronicle.clubType == club_type)
        .order_by(models.Chronicle.dateCreated.desc())
        .limit(1)
        .scalar()
    )


def _extract_ean(answer: typeform.TypeformAnswer) -> str | None:
    ean = None
    if not answer.choice_id:
        return None
    if answer.text and (match := re.search(pattern=r"(^|[^\d])([0-9]{13})([^\d]|$)", string=answer.text)):
        ean = match.group(2)
        return ean
    # Try to find the ean in db by its choice id.
    # This case could happen if the answer was deleted by an admin in typeform.
    ean = (
        db.session.query(models.Chronicle.productIdentifier)
        .filter(
            models.Chronicle.identifierChoiceId == answer.choice_id,
            models.Chronicle.productIdentifier.is_not(None),
        )
        .limit(1)
        .scalar()
    )
    return ean


def _extract_offer_id(answer: typeform.TypeformAnswer) -> str | None:
    offer_id = None
    if not answer.choice_id:
        return None
    # an example of text that would match: `my super event - 12345678`
    if answer.text and (match := re.search(pattern=r"(^|[^\da-zA-Z])([0-9]{6,})([^\da-zA-Z]|$)", string=answer.text)):
        offer_id = match.group(2)
        return offer_id
    # Try to find the offer_id in db by its choice id.
    # This case could happen if the answer was deleted by an admin in typeform.
    offer_id = (
        db.session.query(models.Chronicle.productIdentifier)
        .filter(
            models.Chronicle.identifierChoiceId == answer.choice_id,
            models.Chronicle.productIdentifier.is_not(None),
        )
        .limit(1)
        .scalar()
    )
    return offer_id


def _extract_allocine_id(answer: typeform.TypeformAnswer) -> str | None:
    if not answer.choice_id:
        return None
    if answer.text:
        match = re.search(r"-\s+(\d+)", answer.text)
        if match:
            movie_id = match.group(1)
            return movie_id
    movie_id = (
        db.session.query(models.Chronicle.productIdentifier)
        .filter(
            models.Chronicle.identifierChoiceId == answer.choice_id,
            models.Chronicle.productIdentifier.is_not(None),
        )
        .limit(1)
        .scalar()
    )
    return movie_id


@atomic()
def save_chronicle(
    form: typeform.TypeformResponse,
    club_constants: type[constants.BookClub]
    | type[constants.CineClub]
    | type[constants.AlbumClub]
    | type[constants.ConcertClub]
    | type[constants.SceneClub]
    | type[constants.MusicClub],
    club_type: models.ChronicleClubType,
    product_identifier_type: models.ChronicleProductIdentifierType,
) -> None:
    logger.info(
        "Import chronicle: starting",
        extra={
            "club_name": f"{club_type.value.lower()} club",
            "response_id": form.response_id,
        },
    )
    answer_dict: dict = {}
    for answer in form.answers:
        answer_dict[answer.field_id] = answer

    age = None
    if hasattr(club_constants, "AGE_ID"):
        try:
            age = int(answer_dict.get(club_constants.AGE_ID.value, EMPTY_ANSWER).text)
        except (TypeError, ValueError):
            age = None

    city = None
    if hasattr(club_constants, "CITY_ID"):
        city = answer_dict.get(club_constants.CITY_ID.value, EMPTY_ANSWER).text

    is_identity_diffusible = (
        answer_dict.get(club_constants.DIFFUSIBLE_PERSONAL_DATA_QUESTION_ID.value, EMPTY_ANSWER).choice_id
        == club_constants.DIFFUSIBLE_PERSONAL_DATA_ANSWER_ID.value
    )
    is_social_media_diffusible = (
        answer_dict.get(club_constants.SOCIAL_MEDIA_QUESTION_ID.value, EMPTY_ANSWER).choice_id
        == club_constants.SOCIAL_MEDIA_ANSWER_ID.value
    )
    content = answer_dict.get(club_constants.CHRONICLE_ID.value, EMPTY_ANSWER).text
    user_id = None
    if form.email:
        user_id = (
            db.session.query(
                users_models.User.id,
            )
            .filter(
                users_models.User.email == form.email,
            )
            .limit(1)
            .scalar()
        )

    product_answer = answer_dict.get(club_constants.PRODUCT_IDENTIFIER_FIELD_ID.value, EMPTY_ANSWER)
    product_choice_id = product_answer.choice_id
    product_identifier: str | None = None
    provided_title: str | None = None

    if hasattr(club_constants, "OTHER_CHOICE_ID") and product_choice_id == club_constants.OTHER_CHOICE_ID.value:
        product_choice_id = None
        provided_title = product_answer.other_text
    else:
        match product_identifier_type:
            case models.ChronicleProductIdentifierType.EAN:
                product_identifier = _extract_ean(product_answer)
            case models.ChronicleProductIdentifierType.ALLOCINE_ID:
                product_identifier = _extract_allocine_id(product_answer)
            case models.ChronicleProductIdentifierType.OFFER_ID:
                product_identifier = _extract_offer_id(product_answer)

    try:
        if content and (product_identifier or provided_title) and form.email:
            offers = get_offers(product_identifier_type, product_identifier)
            products = get_products(product_identifier_type, product_identifier)
            chronicle = models.Chronicle(
                age=age,
                city=city,
                content=content,
                dateCreated=form.date_submitted,
                identifierChoiceId=product_choice_id,
                email=form.email,
                firstName=answer_dict.get(club_constants.NAME_ID.value, EMPTY_ANSWER).text,
                externalId=form.response_id,
                isIdentityDiffusible=is_identity_diffusible,
                isSocialMediaDiffusible=is_social_media_diffusible,
                offers=offers,
                products=products,
                userId=user_id,
                isActive=False,
                productIdentifierType=product_identifier_type,
                productIdentifier=product_identifier,
                providedTitle=provided_title,
                clubType=club_type,
            )
            db.session.add(chronicle)
            db.session.flush()
            logger.info(
                "Import chronicle: success",
                extra={
                    "club_name": f"{club_type.value.lower()} club",
                    "response_id": form.response_id,
                },
            )
            offer_to_index = offers if offers else [offer for product in products for offer in product.offers]
            on_commit(
                partial(
                    search.async_index_offer_ids,
                    [offer.id for offer in offer_to_index],
                    reason=search.IndexationReason.CHRONICLE_CREATION,
                )
            )
        else:
            logger.info(
                "Import chronicle: ignored",
                extra={
                    "club_name": f"{club_type.value.lower()} club",
                    "response_id": form.response_id,
                    "has_product_identifier": bool(product_identifier),
                    "has_content": bool(content),
                    "has_email": bool(form.email),
                },
            )
    except sa.exc.IntegrityError:
        # the chronicle is already in db
        mark_transaction_as_invalid()


def get_offers(
    product_identifier_type: models.ChronicleProductIdentifierType, product_identifier: str | None
) -> list[offers_models.Offer]:
    if not product_identifier:
        return []

    oldest_existing_chronicle_id = (
        db.session.query(models.Chronicle.id)
        .filter(
            models.Chronicle.productIdentifierType == product_identifier_type,
            models.Chronicle.productIdentifier == product_identifier,
        )
        .order_by(models.Chronicle.id.desc())
        .limit(1)
        .scalar()
    )

    # if it is not the first offer on this product identifier, ignore the product identifier and
    # use the same products as the other chronicles
    if oldest_existing_chronicle_id:
        return (
            db.session.query(offers_models.Offer)
            .join(models.OfferChronicle, offers_models.Offer.id == models.OfferChronicle.offerId)
            .filter(models.OfferChronicle.chronicleId == oldest_existing_chronicle_id)
            .options(sa.orm.load_only(offers_models.Offer.id))
            .all()
        )

    # if it is the first chronicle on this product identifier
    if product_identifier_type == models.ChronicleProductIdentifierType.OFFER_ID:
        return (
            db.session.query(offers_models.Offer)
            .filter(offers_models.Offer.id == product_identifier)
            .options(sa.orm.load_only(offers_models.Offer.id))
            .all()
        )

    return []


def get_products(
    product_identifier_type: models.ChronicleProductIdentifierType, product_identifier: str | None
) -> list[offers_models.Product]:
    if not product_identifier:
        return []

    oldest_existing_chronicle_id = (
        db.session.query(models.Chronicle.id)
        .filter(
            models.Chronicle.productIdentifierType == product_identifier_type,
            models.Chronicle.productIdentifier == product_identifier,
        )
        .order_by(models.Chronicle.id.desc())
        .limit(1)
        .scalar()
    )

    # if it is not the first product on this products identifier, ignore the product identifier and
    # use the same products as the other chronicles
    if oldest_existing_chronicle_id:
        return (
            db.session.query(offers_models.Product)
            .join(models.ProductChronicle, offers_models.Product.id == models.ProductChronicle.productId)
            .filter(models.ProductChronicle.chronicleId == oldest_existing_chronicle_id)
            .options(sa.orm.load_only(offers_models.Product.id))
            .all()
        )

    # if it is the first chronicle on this product identifier
    match product_identifier_type:
        case models.ChronicleProductIdentifierType.EAN:
            return (
                db.session.query(offers_models.Product)
                .filter(offers_models.Product.ean == product_identifier)
                .options(sa.orm.load_only(offers_models.Product.id))
                .all()
            )

        case models.ChronicleProductIdentifierType.ALLOCINE_ID:
            return (
                db.session.query(offers_models.Product)
                .filter(offers_models.Product.extraData.op("->")("allocineId") == product_identifier)
                .options(sa.orm.load_only(offers_models.Product.id))
                .all()
            )
        case _:
            return []


def save_book_club_chronicle(form: typeform.TypeformResponse) -> None:
    save_chronicle(
        form=form,
        club_constants=constants.BookClub,
        club_type=models.ChronicleClubType.BOOK_CLUB,
        product_identifier_type=models.ChronicleProductIdentifierType.EAN,
    )


def save_cine_club_chronicle(form: typeform.TypeformResponse) -> None:
    save_chronicle(
        form=form,
        club_constants=constants.CineClub,
        club_type=models.ChronicleClubType.CINE_CLUB,
        product_identifier_type=models.ChronicleProductIdentifierType.ALLOCINE_ID,
    )


def save_album_club_chronicle(form: typeform.TypeformResponse) -> None:
    save_chronicle(
        form=form,
        club_constants=constants.AlbumClub,
        club_type=models.ChronicleClubType.ALBUM_CLUB,
        product_identifier_type=models.ChronicleProductIdentifierType.EAN,
    )


def save_concert_club_chronicle(form: typeform.TypeformResponse) -> None:
    save_chronicle(
        form=form,
        club_constants=constants.ConcertClub,
        club_type=models.ChronicleClubType.CONCERT_CLUB,
        product_identifier_type=models.ChronicleProductIdentifierType.OFFER_ID,
    )


def save_scene_club_chronicle(form: typeform.TypeformResponse) -> None:
    save_chronicle(
        form=form,
        club_constants=constants.SceneClub,
        club_type=models.ChronicleClubType.SCENE_CLUB,
        product_identifier_type=models.ChronicleProductIdentifierType.OFFER_ID,
    )


def save_music_club_chronicle(form: typeform.TypeformResponse) -> None:
    save_chronicle(
        form=form,
        club_constants=constants.MusicClub,
        club_type=models.ChronicleClubType.MUSIC_CLUB,
        product_identifier_type=models.ChronicleProductIdentifierType.OFFER_ID,
    )


def get_offer_published_chronicles(offer: offers_models.Offer, limit: int | None = None) -> list[models.Chronicle]:
    if offer.productId:
        chronicles_query = (
            db.session.query(models.Chronicle)
            .join(models.Chronicle.products)
            .filter(offers_models.Product.id == offer.productId)
        )
    else:
        chronicles_query = (
            db.session.query(models.Chronicle).join(models.Chronicle.offers).filter(offers_models.Offer.id == offer.id)
        )

    chronicles_query = chronicles_query.filter(models.Chronicle.isPublished).order_by(models.Chronicle.id.desc())
    if limit is not None:
        chronicles_query = chronicles_query.limit(limit)
    return chronicles_query.all()


def get_offers_published_chronicles(offers: list[offers_models.Offer], limit: int) -> dict[int, list[models.Chronicle]]:
    """Return the `limit` latest published chronicles of each offer, by offer id, in at most two queries.

    Like `get_offer_published_chronicles`, chronicles come from the product when the offer has one.
    """
    chronicles_by_product_id = _get_latest_published_chronicles(
        models.ProductChronicle.productId,
        models.ProductChronicle.chronicleId,
        {offer.productId for offer in offers if offer.productId},
        limit,
    )
    chronicles_by_offer_id = _get_latest_published_chronicles(
        models.OfferChronicle.offerId,
        models.OfferChronicle.chronicleId,
        {offer.id for offer in offers if not offer.productId},
        limit,
    )
    return {
        offer.id: (
            chronicles_by_product_id.get(offer.productId, [])
            if offer.productId
            else chronicles_by_offer_id.get(offer.id, [])
        )
        for offer in offers
    }


def _get_latest_published_chronicles(
    link_id_column: sa_orm.InstrumentedAttribute[int],
    link_chronicle_id_column: sa_orm.InstrumentedAttribute[int],
    link_ids: set[int],
    limit: int,
) -> dict[int, list[models.Chronicle]]:
    if not link_ids:
        return {}

    # One LATERAL subquery per link id, ordered and limited on the link table so that PostgreSQL
    # reads the (link id, chronicle id) unique index backwards. The publication filter is an EXISTS
    # rather than a join: a join lets the planner walk the whole chronicle primary key instead.
    link_ids_table = (
        sa.func.unnest(sa.cast(sa.bindparam("link_ids", sorted(link_ids)), postgresql.ARRAY(sa.BigInteger)))
        .table_valued("link_id")
        .render_derived(name="link_ids")
    )
    published_chronicle = sa_orm.aliased(models.Chronicle, name="published_chronicle")
    latest_chronicles = (
        sa.select(link_chronicle_id_column.label("chronicle_id"))
        .where(
            link_id_column == link_ids_table.c.link_id,
            sa.exists().where(published_chronicle.id == link_chronicle_id_column, published_chronicle.isPublished),
        )
        .order_by(link_chronicle_id_column.desc())
        .limit(limit)
        .lateral("latest_chronicles")
    )
    rows = db.session.execute(
        sa.select(link_ids_table.c.link_id, models.Chronicle)
        .select_from(link_ids_table)
        .join(latest_chronicles, sa.true())
        .join(models.Chronicle, models.Chronicle.id == latest_chronicles.c.chronicle_id)
        .order_by(link_ids_table.c.link_id, models.Chronicle.id.desc())
    ).all()

    chronicles_by_link_id: dict[int, list[models.Chronicle]] = defaultdict(list)
    for link_id, chronicle in rows:
        chronicles_by_link_id[link_id].append(chronicle)
    return chronicles_by_link_id


def get_product_identifier(chronicle: models.Chronicle, product: offers_models.Product) -> str | None:
    match chronicle.productIdentifierType:
        case models.ChronicleProductIdentifierType.ALLOCINE_ID:
            return str(product.extraData.get("allocineId")) if product.extraData else None
        case models.ChronicleProductIdentifierType.EAN:
            return product.ean
        case models.ChronicleProductIdentifierType.VISA:
            return product.extraData.get("visa") if product.extraData else None
        case _:
            raise ValueError()
