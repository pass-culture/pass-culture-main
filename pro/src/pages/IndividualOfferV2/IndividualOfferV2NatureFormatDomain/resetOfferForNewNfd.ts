import { api } from '@/apiClient/api'
import type {
  FormatEnum,
  GetIndividualOfferResponseModelV2,
  NatureEnum,
} from '@/apiClient/v1'

export const resetOfferForNewNfd = async (
  offer: GetIndividualOfferResponseModelV2,
  nature: NatureEnum,
  format: FormatEnum
) => {
  const path = { offer_id: offer.id }
  await api.deleteDraftOfferStocks({ path })

  if (offer.activeMediation?.thumbUrl || offer.thumbUrl) {
    await api.deleteThumbnail({ path })
  }

  return api.patchOffer({
    path,
    body: {
      nature,
      format,
      name: offer.name,
      description: null,
      durationMinutes: null,
      extraData: { ean: null },
      hasCulturalOutreachClaim: false,
      artistOfferLinks: [],
      audioDisabilityCompliant: false,
      mentalDisabilityCompliant: false,
      motorDisabilityCompliant: false,
      visualDisabilityCompliant: false,
      bookingAllowedDatetime: null,
      bookingContact: null,
      bookingEmail: null,
      externalTicketOfficeUrl: null,
      isDuo: false,
      isNational: false,
      location: { isVenueLocation: true },
      publicationDatetime: null,
      url: null,
      withdrawalDelay: null,
      withdrawalDetails: null,
      withdrawalType: null,
    },
  })
}
