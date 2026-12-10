import {
  type EventOfferResponseModel,
  type GetIndividualOfferResponseModelV2,
  type ListOffersOfferResponseModel,
  OfferStatus,
  type ThingOfferResponseModel,
} from '@/apiClient/v1'

type OfferEnhancementCardsVisibility = {
  shouldDisplayHighlightAction: boolean
  shouldDisplayHeadlineAction: boolean
}

export const getOfferEnhancementActionsVisibility = (
  offer: GetIndividualOfferResponseModelV2 | ListOffersOfferResponseModel | null
): OfferEnhancementCardsVisibility => {
  if (!offer) {
    return {
      shouldDisplayHighlightAction: false,
      shouldDisplayHeadlineAction: false,
    }
  }

  const isProduct = !!offer.productId
  const hasImage = !!offer.thumbUrl

  // Headline offers without an image are forbidden, and product-based offers
  // cannot have their image edited, so an imageless product-based offer can
  // never become a headline.
  const isNotAProductWithoutImage = !isProduct || hasImage

  return {
    shouldDisplayHighlightAction:
      ![OfferStatus.PENDING, OfferStatus.REJECTED, OfferStatus.DRAFT].includes(
        offer.status
      ) && offer.isEvent,
    shouldDisplayHeadlineAction:
      offer.status === OfferStatus.ACTIVE && isNotAProductWithoutImage,
  }
}

export const getOfferEnhancementActionsVisibilityForStatus = (
  offer: ThingOfferResponseModel | EventOfferResponseModel | null,
  status: OfferStatus,
  isEvent: boolean
): OfferEnhancementCardsVisibility => {
  if (!offer) {
    return {
      shouldDisplayHighlightAction: false,
      shouldDisplayHeadlineAction: false,
    }
  }

  const isProduct = !!offer.productId
  const hasImage = !!offer.thumbUrl

  // Headline offers without an image are forbidden, and product-based offers
  // cannot have their image edited, so an imageless product-based offer can
  // never become a headline.
  const isNotAProductWithoutImage = !isProduct || hasImage

  return {
    shouldDisplayHighlightAction:
      ![OfferStatus.PENDING, OfferStatus.REJECTED, OfferStatus.DRAFT].includes(
        status
      ) && isEvent,
    shouldDisplayHeadlineAction:
      status === OfferStatus.ACTIVE && isNotAProductWithoutImage,
  }
}
