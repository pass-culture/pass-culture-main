import z from 'zod'

import {
  zEditVenueBodyModel,
  zPatchOfferBodyModel,
  zThingStockUpsertBodyModel,
} from '@/apiClient/zod/zod.gen'

export const zCombinedSchema = zPatchOfferBodyModel
  .extend(zThingStockUpsertBodyModel.shape)
  .extend(zEditVenueBodyModel.shape)
  .extend({
    bookingLimitDatetime: z.iso.date().nullish().default(null),
  })

export type TarifModalitesFormInputValues = z.input<typeof zCombinedSchema>
export type TarifModalitesFormValues = z.output<typeof zCombinedSchema>
