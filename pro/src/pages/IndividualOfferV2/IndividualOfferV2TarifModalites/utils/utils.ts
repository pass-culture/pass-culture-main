import { format } from 'date-fns'

import type {
  GetIndividualOfferResponseModelV2,
  GetStocksResponseModel,
  GetVenueResponseModel,
} from '@/apiClient/v1'
import { convertEuroToPacificFranc } from '@/commons/utils/convertEuroToPacificFranc'
import { FORMAT_ISO_DATE_ONLY } from '@/commons/utils/date'
import { getAccessibilityInfoFromVenue } from '@/commons/utils/getAccessibilityInfoFromVenue'
import { getDepartmentCode } from '@/commons/utils/getDepartmentCode'
import { getLocalDepartementDateTimeFromUtc } from '@/commons/utils/timezone'
import { getInitialValuesFromOffer as getLocationInitialValues } from '@/pages/IndividualOffer/IndividualOfferLocation/commons/utils/getInitialValuesFromOffer'

type GetInitialValuesParams = {
  offer: GetIndividualOfferResponseModelV2
  venue: GetVenueResponseModel
  stocks?: GetStocksResponseModel
}

function normalizeLocation(
  location: ReturnType<typeof getLocationInitialValues>['location']
) {
  if (!location) {
    return null
  }

  const street = location.street ?? ''

  if (location.isVenueLocation) {
    return { ...location, isVenueLocation: true as const, street }
  }

  return { ...location, isVenueLocation: false as const, street }
}

export function getInitialValues({
  offer,
  venue,
  stocks,
}: GetInitialValuesParams) {
  const stock = stocks?.stocks?.[0]
  const locationValues = getLocationInitialValues(offer, {
    offerVenue: venue,
  })
  const location = normalizeLocation(locationValues.location)

  const computeInitialPrice = venue.isCaledonian
    ? convertEuroToPacificFranc(stock?.price ?? 0)
    : (stock?.price ?? 0)

  return {
    ...locationValues,
    location,
    accessibility: getAccessibilityInfoFromVenue(venue).accessibility,
    bookingEmail: offer.bookingEmail,
    bookingContact: offer.bookingContact,
    externalTicketOfficeUrl: offer.externalTicketOfficeUrl,
    withdrawalDetails: offer.withdrawalDetails ?? venue.withdrawalDetails,
    id: stock?.id,
    offerId: offer.id,
    price: stock?.price ? computeInitialPrice : undefined,
    quantity: stock?.quantity ?? null,
    hasBookingLimit: Boolean(stock?.bookingLimitDatetime),
    bookingLimitDatetime: stock?.bookingLimitDatetime
      ? format(
          getLocalDepartementDateTimeFromUtc(
            stock.bookingLimitDatetime,
            getDepartmentCode(offer, venue)
          ),
          FORMAT_ISO_DATE_ONLY
        )
      : null,
  }
}
