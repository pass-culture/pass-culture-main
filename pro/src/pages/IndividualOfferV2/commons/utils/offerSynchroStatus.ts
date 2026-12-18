import type { GetIndividualOfferResponseModelV2 } from '@/apiClient/v1'
import { isOfferDisabled } from '@/commons/core/Offers/utils/isOfferDisabled'
import { isAllocineProvider } from '@/commons/core/Providers/utils/utils'

// TODO (cmoinier) when NFD is done evaluate if these utils are necessary
export const isOfferSynchronized = (
  offer?: GetIndividualOfferResponseModelV2 | null
): boolean => {
  if (!offer) {
    return false
  }
  return Boolean(offer.lastProvider)
}

export const isOfferAllocineSynchronized = (
  offer?: GetIndividualOfferResponseModelV2 | null
): boolean => {
  if (!offer) {
    return false
  }
  return isAllocineProvider(offer.lastProvider)
}

export const isOfferProductBasedButNotSynchronized = (
  offer?: GetIndividualOfferResponseModelV2 | null
): boolean => {
  if (!offer) {
    return false
  }
  return Boolean(offer.productId) && !isOfferSynchronized(offer)
}

export const offerDisabledOrSynchro = (
  offer: GetIndividualOfferResponseModelV2,
  isClosed: boolean
) => isOfferDisabled(offer) || isOfferSynchronized(offer) || isClosed

export const disableAllFields = (
  offer: GetIndividualOfferResponseModelV2,
  hasPublishedOfferWithSameEan: boolean,
  isClosed: boolean
) => isOfferDisabled(offer) || hasPublishedOfferWithSameEan || isClosed

export const disableAllFieldsButQuantity = (
  offer: GetIndividualOfferResponseModelV2,
  allFieldsDisabled: boolean
) =>
  !allFieldsDisabled &&
  isOfferSynchronized(offer) &&
  !isOfferAllocineSynchronized(offer)
