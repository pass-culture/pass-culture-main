import type {
  GetIndividualOfferResponseModelV2,
  PatchOfferBodyModel,
  ThingStocksBulkUpsertBodyModel,
  ThingStockUpsertBodyModel,
} from '@/apiClient/v1'
import { convertPacificFrancToEuro } from '@/commons/utils/convertEuroToPacificFranc'
import { trimStringsInObject } from '@/commons/utils/trimStringsInObject'
import { isOfferSynchronized } from '@/pages/IndividualOfferV2/commons/utils/offerSynchroStatus'

export type StockFormValues = Pick<
  ThingStockUpsertBodyModel,
  'id' | 'price' | 'quantity' | 'bookingLimitDatetime'
>

type OfferFormValues = Pick<
  PatchOfferBodyModel,
  | 'bookingContact'
  | 'bookingEmail'
  | 'externalTicketOfficeUrl'
  | 'location'
  | 'url'
  | 'withdrawalDetails'
>

export const serializeOffer = (
  offer: GetIndividualOfferResponseModelV2,
  formValues: OfferFormValues,
  isNotify: boolean
): PatchOfferBodyModel => {
  const canEditLocation = !isOfferSynchronized(offer)

  return trimStringsInObject({
    ...(canEditLocation &&
      formValues.location !== null && { location: formValues.location }),
    ...(canEditLocation && formValues.url !== null && { url: formValues.url }),
    bookingContact: formValues.bookingContact ?? null,
    bookingEmail: isNotify ? (formValues.bookingEmail ?? null) : null,
    externalTicketOfficeUrl: formValues.externalTicketOfficeUrl || null,
    withdrawalDetails: formValues.withdrawalDetails ?? null,
  })
}

export const serializeStocks = (
  formValues: StockFormValues,
  offerId: number,
  hasBookingLimit: boolean,
  isCaledonian: boolean
): ThingStocksBulkUpsertBodyModel => ({
  stocks: [
    {
      id: formValues.id,
      offerId,
      price: isCaledonian
        ? convertPacificFrancToEuro(Number(formValues.price))
        : formValues.price,
      quantity: formValues.quantity ?? null,
      // The API converts the date to the end of that day in the offer's timezone
      bookingLimitDatetime: hasBookingLimit
        ? formValues.bookingLimitDatetime || null
        : null,
    },
  ],
})
