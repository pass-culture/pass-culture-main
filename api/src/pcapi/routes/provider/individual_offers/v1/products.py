import copy
import logging
from datetime import UTC
from datetime import datetime

import sqlalchemy as sa
import sqlalchemy.orm as sa_orm
from flask import request

from pcapi import settings
from pcapi.core.categories.genres import show
from pcapi.core.finance import utils as finance_utils
from pcapi.core.offers import api as offers_api
from pcapi.core.offers import exceptions as offers_exceptions
from pcapi.core.offers import metrics as offers_metrics
from pcapi.core.offers import models as offers_models
from pcapi.core.offers import schemas as offers_schemas
from pcapi.core.offers import tasks as offers_tasks
from pcapi.core.offers import validation as offers_validation
from pcapi.core.providers.constants import TITELIVE_MUSIC_GENRES_BY_GTL_ID
from pcapi.core.providers.constants import TITELIVE_MUSIC_TYPES
from pcapi.models import api_errors
from pcapi.models import db
from pcapi.routes.provider import blueprints
from pcapi.routes.provider import spectree_schemas
from pcapi.routes.provider import utils as provider_utils
from pcapi.routes.provider.documentation_constants import http_responses
from pcapi.routes.provider.documentation_constants import tags
from pcapi.routes.provider.individual_offers.v1.serializers import products as products_serializers
from pcapi.routes.provider.services import authorization
from pcapi.routes.provider.services.authentication import api_key_required
from pcapi.routes.provider.services.authentication import current_api_key
from pcapi.serialization.decorator import spectree_serialize
from pcapi.serialization.spec_tree import ExtendResponse as SpectreeResponse
from pcapi.utils import chunks as chunks_utils
from pcapi.utils import image_conversion
from pcapi.utils.transaction_manager import atomic

from . import constants
from . import serialization
from . import utils


logger = logging.getLogger(__name__)


@blueprints.provider_blueprint.route("/public/offers/v1/show_types", methods=["GET"])
@atomic()
@api_key_required
@spectree_serialize(
    api=spectree_schemas.public_api_schema,
    tags=[tags.OFFER_ATTRIBUTES],
    response_model=serialization.GetShowTypesResponse,
    resp=SpectreeResponse(
        **(
            {"HTTP_200": (serialization.GetShowTypesResponse, http_responses.HTTP_200_MESSAGE)}
            # errors
            | http_responses.HTTP_40X_SHARED_BY_API_ENDPOINTS
        )
    ),
)
def get_show_types() -> serialization.GetShowTypesResponse:
    """
    Get Show Types

    Return show types.
    """
    # Individual offers API only relies on show subtypes, not show types.
    # To make it simpler for the provider using this API, we only expose show subtypes and call them show types.
    return serialization.GetShowTypesResponse(
        [
            serialization.ShowTypeResponse(
                id=show_type_slug, label=show_type.label, family_label=show.SHOW_TYPES_BY_SLUG[show_type_slug].label
            )
            for show_type_slug, show_type in show.SHOW_SUB_TYPES_BY_SLUG.items()
        ]
    )


@blueprints.provider_blueprint.route("/public/offers/v1/music_types/all", methods=["GET"])
@atomic()
@api_key_required
@spectree_serialize(
    api=spectree_schemas.public_api_schema,
    tags=[tags.OFFER_ATTRIBUTES],
    response_model=serialization.GetTiteliveMusicTypesResponse,
    resp=SpectreeResponse(
        **(
            {"HTTP_200": (serialization.GetTiteliveMusicTypesResponse, http_responses.HTTP_200_MESSAGE)}
            # errors
            | http_responses.HTTP_40X_SHARED_BY_API_ENDPOINTS
        )
    ),
)
def get_all_titelive_music_types() -> serialization.GetTiteliveMusicTypesResponse:
    """
    Get Music Types

    Return music types. Not all the music types returned by this endpoint are suitable
    for events. For events, use the [Get events music types endpoint](/rest-api#tag/Offer-Attributes/operation/GetEventTiteliveMusicTypes).
    """
    return serialization.GetTiteliveMusicTypesResponse(
        [
            serialization.TiteliveMusicTypeResponse(
                id=TITELIVE_MUSIC_GENRES_BY_GTL_ID[music_type.gtl_id], label=music_type.label
            )
            for music_type in TITELIVE_MUSIC_TYPES
        ]
    )


@blueprints.provider_blueprint.route("/public/offers/v1/music_types/event", methods=["GET"])
@atomic()
@api_key_required
@spectree_serialize(
    api=spectree_schemas.public_api_schema,
    tags=[tags.OFFER_ATTRIBUTES],
    response_model=serialization.GetTiteliveEventMusicTypesResponse,
    resp=SpectreeResponse(
        **(
            {"HTTP_200": (serialization.GetTiteliveEventMusicTypesResponse, http_responses.HTTP_200_MESSAGE)}
            # errors
            | http_responses.HTTP_40X_SHARED_BY_API_ENDPOINTS
        )
    ),
)
def get_event_titelive_music_types() -> serialization.GetTiteliveEventMusicTypesResponse:
    """
    Get Events Music Types

    Return eligible music types for events.
    """
    return serialization.GetTiteliveEventMusicTypesResponse(
        [
            serialization.TiteliveEventMusicTypeResponse(
                id=TITELIVE_MUSIC_GENRES_BY_GTL_ID[music_type.gtl_id], label=music_type.label
            )
            for music_type in TITELIVE_MUSIC_TYPES
            if music_type.can_be_event
        ]
    )


@blueprints.provider_blueprint.route("/public/offers/v1/products", methods=["POST"])
@atomic()
@api_key_required
@spectree_serialize(
    api=spectree_schemas.public_api_schema,
    tags=[tags.PRODUCT_OFFERS],
    response_model=serialization.ProductOfferResponse,
    resp=SpectreeResponse(
        **(
            {"HTTP_201": (serialization.ProductOfferResponse, "The product offer have been created successfully")}
            # errors
            | http_responses.HTTP_40X_SHARED_BY_API_ENDPOINTS
            | http_responses.HTTP_400_BAD_REQUEST
            | http_responses.HTTP_404_VENUE_NOT_FOUND
        )
    ),
)
def post_product_offer(body: products_serializers.ProductOfferCreation) -> serialization.ProductOfferResponse:
    """
    Create Product Offer

    Create a product in authorized categories.
    """
    metrics_data = {
        "origin": "provider_product_offer",
        "provider_id": current_api_key.provider.id,
        "provider_label": current_api_key.provider.name,
        "subcategory_id": body.category_related_fields.subcategory_id,
    }

    try:
        authorization.get_venue_provider_or_raise_404(body.location.venue_id)
        venue = utils.get_venue_with_offerer_address(body.location.venue_id)
        offerer_address = utils.extract_offerer_address_from_location(body.location, venue=venue)

        create_offer_schema = offers_schemas.CreateOffer(
            name=body.name,
            subcategoryId=body.category_related_fields.subcategory_id,
            audioDisabilityCompliant=body.accessibility.audio_disability_compliant,
            mentalDisabilityCompliant=body.accessibility.mental_disability_compliant,
            motorDisabilityCompliant=body.accessibility.motor_disability_compliant,
            visualDisabilityCompliant=body.accessibility.visual_disability_compliant,
            bookingContact=body.booking_contact,
            bookingEmail=body.booking_email,
            description=body.description,
            externalTicketOfficeUrl=body.external_ticket_office_url,
            ean=body.category_related_fields.ean if hasattr(body.category_related_fields, "ean") else None,
            extraData=serialization.deserialize_extra_data(body.category_related_fields, venue_id=venue.id),
            idAtProvider=body.id_at_provider,
            isDuo=body.enable_double_bookings,
            url=body.location.url if isinstance(body.location, serialization.DigitalLocation) else None,
            withdrawalDetails=body.withdrawal_details,
        )  # type: ignore[call-arg]
        offer = offers_api.create_offer(
            create_offer_schema,
            venue=venue,
            provider=current_api_key.provider,
            offerer_address=offerer_address,
        )

        if body.image:
            utils.save_image(body.image, offer)

        if body.stock:
            offers_api.create_stock(
                offer=offer,
                price=finance_utils.cents_to_full_unit(body.stock.price),
                quantity=serialization.deserialize_quantity(body.stock.quantity),
                booking_limit_datetime=body.stock.booking_limit_datetime,
                creating_provider=current_api_key.provider,
            )

        offers_api.update_offer_fraud_information(offer, user=None)

        updates = body.dict(by_alias=True, exclude_unset=True)
        now = datetime.now(UTC).replace(tzinfo=None)
        publication_datetime = updates.get("publicationDatetime", now)

        # if publication_datetime is explicitly set to None, the offer
        # is a draft and it should not be finalized.
        if publication_datetime:
            offers_api.finalize_offer(
                offer,
                publication_datetime=body.publication_datetime,  # type: ignore[arg-type]
                booking_allowed_datetime=body.booking_allowed_datetime,
            )

        provider_utils.public_api_add_log_extra(venue_id=venue.id, ean=create_offer_schema.ean)
        if body.stock:
            provider_utils.public_api_add_log_extra(
                stock_price=body.stock.price,
                stock_quantity=body.stock.quantity,
                stock_booking_limit=body.stock.booking_limit_datetime,
            )

        if publication_datetime:
            provider_utils.public_api_add_log_extra(
                publication_datetime=body.publication_datetime,
                booking_allowed_datetime=body.booking_allowed_datetime,
            )
    except Exception as exp:
        offers_metrics.create_offer_requests_counter.labels(
            status="failure",
            error_type=type(exp).__name__,
            **metrics_data,
        ).inc()
        raise

    offers_metrics.create_offer_requests_counter.labels(
        status="success",
        error_type=None,
        **metrics_data,
    ).inc()

    return serialization.ProductOfferResponse.build_product_offer(offer)


@blueprints.provider_blueprint.route("/public/offers/v1/products/ean", methods=["POST"])
@atomic()
@api_key_required
@spectree_serialize(
    api=spectree_schemas.public_api_schema,
    tags=[tags.PRODUCT_EAN_OFFERS],
    on_success_status=204,
    resp=SpectreeResponse(
        **(
            {"HTTP_204": (None, "The product offers have been created successfully")}
            # errors
            | http_responses.HTTP_40X_SHARED_BY_API_ENDPOINTS
            | http_responses.HTTP_400_BAD_REQUEST
            | http_responses.HTTP_404_VENUE_NOT_FOUND
        )
    ),
)
def post_product_offer_by_ean(body: products_serializers.ProductsOfferByEanCreation) -> None:
    """
    Batch Upsert Product Offers by EAN

    This endpoint allows for the batch upsert (update or insert) of product offers and their corresponding stock levels using the **European Article Number (EAN-13)**. It performs the following operations:

    1. **Create Offers:** If a venue does not have an existing offer for a product identified by its EAN, the endpoint creates a new offer.

    2. **Update Offer Stocks:** It updates the stock levels for the product offers. If the stock quantity is set to `0`, the product offer stock is deleted.

    The upsert process is **asynchronous**, meaning the operation may take some time to complete. The success response from this endpoint indicates only that the upsert job has been successfully added to the queue.

    **WARNING:** As it is an asynchronous you won't be given any feedback if one or more EANs is rejected.
    To make sure that your EANs won't be rejected please use [**this endpoint**](/rest-api#tag/Product-Offer-Bulk-Operations/operation/CheckEansAvailability)
    """
    venue_provider = authorization.get_venue_provider_or_raise_404(body.location.venue_id)
    venue = utils.get_venue_with_offerer_address(venue_provider.venueId)
    address_id = None
    address_label = None

    if body.location.type == "address":
        address = provider_utils.get_address_or_raise_404(body.location.address_id)
        address_id = address.id
        address_label = body.location.address_label

    chunk_size = settings.PUBLIC_API_EAN_PRODUCTS_BATCH_SIZE
    for products in chunks_utils.get_chunks(body.products, chunk_size=chunk_size):
        offers_metrics.create_offer_requests_counter.labels(
            origin="provider_product_offer_by_ean",
            provider_id=current_api_key.provider.id,
            provider_label=current_api_key.provider.name,
            subcategory_id="ean",
            status="sucess",
            error_type=None,
        ).inc(len(products))

        payload = offers_schemas.CreateOrUpdateEANOffersRequest(
            serialized_products_stocks=_serialize_products_from_body(products),
            venue_id=venue.id,
            provider_id=current_api_key.provider.id,
            address_id=address_id,
            address_label=address_label,
        )
        offers_tasks.create_or_update_ean_offers_celery_etl.delay(payload.model_dump())


def _serialize_products_from_body(
    products: list[products_serializers.ProductOfferByEanCreation],
) -> dict:
    stock_details = {}
    for product in products:
        stock_details[product.ean] = {
            "quantity": product.stock.quantity,
            "price": product.stock.price,
            "booking_limit_datetime": product.stock.booking_limit_datetime,
            "publication_datetime": product.publication_datetime,
            "booking_allowed_datetime": product.booking_allowed_datetime,
            "external_ticket_office_url": product.external_ticket_office_url,
        }
    return stock_details


@blueprints.provider_blueprint.route("/public/offers/v1/products/<int:product_id>", methods=["GET"])
@atomic()
@api_key_required
@spectree_serialize(
    api=spectree_schemas.public_api_schema,
    tags=[tags.PRODUCT_OFFERS],
    response_model=serialization.ProductOfferResponse,
    resp=SpectreeResponse(
        **(
            {"HTTP_200": (serialization.ProductOfferResponse, "The product offer")}
            # errors
            | http_responses.HTTP_40X_SHARED_BY_API_ENDPOINTS
            | http_responses.HTTP_404_PRODUCT_NOT_FOUND
        )
    ),
)
def get_product(product_id: int) -> serialization.ProductOfferResponse:
    """
    Get Product Offer

    Return a product offer by id.
    """
    offer: offers_models.Offer | None = (
        utils.retrieve_offer_relations_query(utils.retrieve_offer_query(product_id))
        .filter(sa.not_(offers_models.Offer.isEvent))
        .one_or_none()
    )
    if not offer:
        raise api_errors.ApiErrors({"product_id": ["The product offer could not be found"]}, status_code=404)

    return serialization.ProductOfferResponse.build_product_offer(offer)


@blueprints.provider_blueprint.route("/public/offers/v1/products/ean", methods=["GET"])
@atomic()
@api_key_required
@spectree_serialize(
    api=spectree_schemas.public_api_schema,
    tags=[tags.PRODUCT_EAN_OFFERS],
    response_model=serialization.ProductOffersByEanResponse,
    resp=SpectreeResponse(
        **(
            {"HTTP_200": (serialization.ProductOffersByEanResponse, "The product offers")}
            # errors
            | http_responses.HTTP_40X_SHARED_BY_API_ENDPOINTS
        )
    ),
)
def get_product_by_ean(
    query: serialization.GetProductsListByEansQuery,
) -> serialization.ProductOffersByEanResponse:
    """
    Get Product Offers by EANs

    Return all the product offers of a given venue matching given EANs (European Article Number, EAN-13).
    """
    utils.check_venue_id_is_tied_to_api_key(query.venueId)
    offers: list[offers_models.Offer] | None = (
        utils.retrieve_offer_relations_query(_retrieve_offer_by_eans_query(query.eans, query.venueId))  # type: ignore[arg-type]
        .filter(sa.not_(offers_models.Offer.isEvent))
        .all()
    )

    if not offers:
        return serialization.ProductOffersByEanResponse(products=[])

    return serialization.ProductOffersByEanResponse(
        products=[serialization.ProductOfferResponse.build_product_offer(offer) for offer in offers]
    )


@blueprints.provider_blueprint.route("/public/offers/v1/products/ean/check_availability", methods=["GET"])
@atomic()
@api_key_required
@spectree_serialize(
    api=spectree_schemas.public_api_schema,
    tags=[tags.PRODUCT_EAN_OFFERS],
    response_model=serialization.AvailableEANsResponse,
    resp=SpectreeResponse(
        **(
            {"HTTP_200": (serialization.AvailableEANsResponse, "EANs by availability")}
            # errors
            | http_responses.HTTP_40X_SHARED_BY_API_ENDPOINTS
        )
    ),
)
def check_eans_availability(
    query: serialization.GetAvailableEANsListQuery,
) -> serialization.AvailableEANsResponse:
    """
    Check EAN Availability for Bulk Upsert

    This endpoint checks the availability of a list of EANs (European Article Numbers) for a bulk upsert operation.
    The response contains the EANs categorized by their availability status.

    **Response Structure**

    - `available`: A list of EANs that are available for upsert.

    - `rejected`: A list of EANs that are not available for upsert, sorted by their rejection reasons.

    **Rejection Reasons**

    An EAN can be rejected for the following reasons:

    - `notFound`: The EAN is not present in our database.

    - `subcategoryNotAllowed`: The product identified by the EAN does not belong to an allowed category (only paper books, CDs, and vinyl records are permitted).

    - `notCompliantWithCgu`: The product identified by the EAN does not comply with our CGU (General Terms and Conditions).
    """
    eans_to_check = set(query.eans)
    existing_products = (
        db.session.query(offers_models.Product)
        .filter(
            offers_models.Product.ean.in_(eans_to_check),
        )
        .all()
    )

    rejected_eans_because_subcategory_is_not_allowed = []
    rejected_eans_for_cgu_violation = []
    available_eans = []

    for product in existing_products:
        assert product.ean
        product_ean = product.ean
        eans_to_check.remove(product_ean)

        if product.subcategoryId not in offers_tasks.ALLOWED_PRODUCT_SUBCATEGORIES:
            rejected_eans_because_subcategory_is_not_allowed.append(product_ean)
        elif not product.can_be_synchronized:
            rejected_eans_for_cgu_violation.append(product_ean)
        else:
            available_eans.append(product_ean)

    return serialization.AvailableEANsResponse.build_response(
        available=available_eans,
        # rejected
        not_compliant_with_cgu=rejected_eans_for_cgu_violation,
        not_found=list(eans_to_check),  # remaining EANs are the ones that were not found
        subcategory_not_allowed=rejected_eans_because_subcategory_is_not_allowed,
    )


def _retrieve_offer_by_eans_query(eans: list[str], venueId: int) -> sa_orm.Query:
    return (
        utils._retrieve_offer_tied_to_user_query()
        .filter(
            offers_models.Offer.ean.in_(eans),
            offers_models.Offer.venueId == venueId,
        )
        .order_by(offers_models.Offer.id.desc())
    )


@blueprints.provider_blueprint.route("/public/offers/v1/products", methods=["GET"])
@atomic()
@api_key_required
@spectree_serialize(
    api=spectree_schemas.public_api_schema,
    tags=[tags.PRODUCT_OFFERS],
    response_model=serialization.ProductOffersResponse,
    resp=SpectreeResponse(
        **(
            {"HTTP_200": (serialization.ProductOffersResponse, "The product offers")}
            # errors
            | http_responses.HTTP_40X_SHARED_BY_API_ENDPOINTS
            | http_responses.HTTP_404_VENUE_NOT_FOUND
        )
    ),
)
def get_products(
    query: serialization.GetOffersQueryParams,
) -> serialization.ProductOffersResponse:
    """
    Get Product Offers

    Return fitered products.

    Results are paginated (by default `50` products by page).
    """
    if query.venue_id:
        authorization.get_venue_provider_or_raise_404(query.venue_id)

    total_offers_query = utils.get_filtered_offers_linked_to_provider(query, is_event=False)

    return serialization.ProductOffersResponse(
        products=[serialization.ProductOfferResponse.build_product_offer(offer) for offer in total_offers_query],
    )


def _check_offer_can_be_edited(offer: offers_models.Offer) -> None:
    allowed_product_subcategory_ids = [category.id for category in serialization.ALLOWED_PRODUCT_SUBCATEGORIES]
    if offer.subcategoryId not in allowed_product_subcategory_ids:
        raise api_errors.ApiErrors(
            {
                "product.subcategory": [
                    "Only "
                    + ", ".join(subcategory.id for subcategory in serialization.ALLOWED_PRODUCT_SUBCATEGORIES)
                    + " products can be edited"
                ]
            }
        )


@blueprints.provider_blueprint.route("/public/offers/v1/products", methods=["PATCH"])
@atomic()
@api_key_required
@spectree_serialize(
    api=spectree_schemas.public_api_schema,
    tags=[tags.PRODUCT_OFFERS],
    response_model=serialization.ProductOfferResponse,
    resp=SpectreeResponse(
        **(
            {"HTTP_200": (serialization.ProductOfferResponse, "The product offer have been edited successfully")}
            # errors
            | http_responses.HTTP_40X_SHARED_BY_API_ENDPOINTS
            | http_responses.HTTP_400_BAD_REQUEST
            | http_responses.HTTP_404_PRODUCT_NOT_FOUND
        )
    ),
)
def edit_product(body: products_serializers.ProductOfferEdition) -> serialization.ProductOfferResponse:
    """
    Update Product Offer

    Will update only the non-blank fields. If you want some fields to keep their current values, leave them `undefined`.
    """
    query = utils.retrieve_offer_query(body.offer_id)
    query = utils.retrieve_offer_relations_query(query)
    query = utils.load_venue_and_provider_query(query)
    query = query.filter(sa.not_(offers_models.Offer.isEvent))

    offer = query.one_or_none()

    if not offer:
        raise api_errors.ApiErrors({"offerId": ["The product offer could not be found"]}, status_code=404)

    utils.log_offer_edition_without_last_provider(offer, body)

    _check_offer_can_be_edited(offer)
    utils.check_offer_subcategory(body, offer.subcategoryId)

    utils.check_location_belongs_to_offer_venue(offer, body.location)
    offerer_address = utils.extract_offerer_address_from_location(body.location, venue=offer.venue)
    venue_provider = authorization.get_venue_provider_or_raise_404(offer.venueId)

    updates = body.dict(by_alias=True, exclude_unset=True)
    accessibility = updates.get("accessibility", {})
    extra_data = copy.deepcopy(offer.extraData)

    publication_datetime = updates.get("publicationDatetime", offer.publicationDatetime)
    # TODO(jbaudet): remove this part, do not use isActive once
    # the public API does not allow it anymore
    if "publicationDatetime" not in updates and updates.get("isActive") is not None:
        publication_datetime = datetime.now(UTC) if updates["isActive"] else None

    updated_offer = offers_api.update_offer(
        offer,
        audio_disability_compliant=accessibility.get("audioDisabilityCompliant", offers_api.UNCHANGED),
        mental_disability_compliant=accessibility.get("mentalDisabilityCompliant", offers_api.UNCHANGED),
        motor_disability_compliant=accessibility.get("motorDisabilityCompliant", offers_api.UNCHANGED),
        visual_disability_compliant=accessibility.get("visualDisabilityCompliant", offers_api.UNCHANGED),
        booking_allowed_datetime=updates.get("bookingAllowedDatetime", offers_api.UNCHANGED),
        booking_contact=updates.get("bookingContact", offers_api.UNCHANGED),
        booking_email=updates.get("bookingEmail", offers_api.UNCHANGED),
        description=updates.get("description", offers_api.UNCHANGED),
        external_ticket_office_url=updates.get("externalTicketOfficeUrl", offers_api.UNCHANGED),
        extra_data=(
            serialization.deserialize_extra_data(body.category_related_fields, extra_data, venue_id=offer.venueId)
            if "categoryRelatedFields" in updates
            else extra_data
        ),
        id_at_provider=updates.get("idAtProvider", offers_api.UNCHANGED),
        is_duo=updates.get("enableDoubleBookings", offers_api.UNCHANGED),
        name=updates.get("name", offers_api.UNCHANGED),
        publication_datetime=publication_datetime,
        withdrawal_details=updates.get("itemCollectionDetails", offers_api.UNCHANGED),
        mandatory_extra_data_fields=utils.mandatory_extra_data_fields(offer.subcategoryId),
        editable_fields=utils.get_editable_fields(offer.lastProvider),
        offerer_address=offerer_address,
        venue_provider=venue_provider,
    )
    db.session.flush()

    if body.image:
        utils.save_image(body.image, updated_offer)

    if "stock" in updates:
        offers_tasks.upsert_product_stock(updated_offer, body.stock, current_api_key.provider)
        db.session.refresh(offer)  # to ensure that `offer.activeStocks` is correctly populated

    provider_utils.public_api_add_log_extra(venue_id=offer.venueId, publication_datetime=publication_datetime)
    if "stock" in updates and body.stock:
        provider_utils.public_api_add_log_extra(stock_price=body.stock.price, stock_quantity=body.stock.quantity)

    return serialization.ProductOfferResponse.build_product_offer(offer)


@blueprints.provider_blueprint.route("/public/offers/v1/products/categories", methods=["GET"])
@atomic()
@api_key_required
@spectree_serialize(
    api=spectree_schemas.public_api_schema,
    tags=[tags.PRODUCT_OFFERS],
    response_model=serialization.GetProductCategoriesResponse,
    resp=SpectreeResponse(
        **(
            {"HTTP_200": (serialization.GetProductCategoriesResponse, "The product categories have been returned")}
            # errors
            | http_responses.HTTP_40X_SHARED_BY_API_ENDPOINTS
        )
    ),
)
def get_product_categories() -> serialization.GetProductCategoriesResponse:
    """
    Get Product Categories

    Return all product categories with their conditional fields, and whether they are required for product creation.
    """
    # Individual offers API only relies on subcategories, not categories.
    # To make it simpler for the provider using this API, we only expose subcategories and call them categories.
    product_categories_response = [
        serialization.ProductCategoryResponse.build(subcategory)
        for subcategory in serialization.ALLOWED_PRODUCT_SUBCATEGORIES
    ]
    return serialization.GetProductCategoriesResponse(product_categories_response)


@blueprints.provider_blueprint.route("/public/offers/v1/<int:offer_id>/image", methods=["POST"])
@atomic()
@api_key_required
@spectree_serialize(
    api=spectree_schemas.public_api_schema,
    tags=[tags.IMAGE],
    on_success_status=204,
    resp=SpectreeResponse(
        **({"HTTP_204": (None, "Image updated successfully")} | http_responses.HTTP_40X_SHARED_BY_API_ENDPOINTS),
    ),
)
def upload_image(offer_id: int, form: serialization.ImageUploadFile) -> None:
    """
    Upload an Image

    Upload an image for given offer.
    """
    offer = utils.retrieve_offer_relations_query(utils.retrieve_offer_query(offer_id)).one_or_none()
    if not offer:
        raise api_errors.ApiErrors({"offerId": ["The offer could not be found"]}, status_code=404)
    try:
        image_as_bytes = request.files["file"].read()
    except Exception as err:
        logger.exception("Error while reading image file", extra={"offer_id": offer_id, "err": err})
        raise api_errors.ApiErrors({"file": ["The image is not valid."]}, status_code=400)
    try:
        offers_api.create_mediation(
            user=None,
            offer=offer,
            credit=form.credit,
            image_as_bytes=image_as_bytes,
        )
    except offers_exceptions.ImageValidationError as error:
        if isinstance(error, offers_exceptions.ImageTooSmall):
            message = f"The image is too small. It must be above {constants.MIN_IMAGE_WIDTH}x{constants.MIN_IMAGE_HEIGHT} pixels."
        elif isinstance(error, offers_exceptions.ImageTooLarge):
            message = f"The image is too large. It must be below {constants.MAX_IMAGE_WIDTH}x{constants.MAX_IMAGE_HEIGHT} pixels."
        elif isinstance(error, offers_exceptions.UnacceptedFileType):
            message = f"The image format is not accepted. It must be in {offers_validation.ACCEPTED_THUMBNAIL_FORMATS}."
        elif isinstance(error, offers_exceptions.UnidentifiedImage):
            message = "The file is not a valid image."
        elif isinstance(error, offers_exceptions.FileSizeExceeded):
            message = f"The file is too large. It must be less than {offers_validation.MAX_THUMBNAIL_SIZE} bytes."
        else:
            message = "The image is not valid."
        raise api_errors.ApiErrors(errors={"file": message})
    except image_conversion.ImageRatioError as error:
        raise api_errors.ApiErrors(
            errors={"file": f"Bad image ratio: expected {str(error.expected)[:4]}, found {str(error.found)[:4]}"}
        )
