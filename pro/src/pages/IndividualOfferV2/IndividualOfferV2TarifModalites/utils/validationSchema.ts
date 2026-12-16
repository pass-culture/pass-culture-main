import z from 'zod'

import { FieldEnum } from '@/apiClient/v1'
import {
  zPatchOfferBodyModel,
  zThingStockUpsertBodyModel,
} from '@/apiClient/zod/zod.gen'
import { OFFER_WIZARD_MODE } from '@/commons/core/Offers/constants'
import {
  convertEuroToPacificFranc,
  convertPacificFrancToEuro,
} from '@/commons/utils/convertEuroToPacificFranc'
import {
  PRICE_TABLE_ENTRY_MAX_PRICE_IN_EUR,
  PRICE_TABLE_ENTRY_MAX_PRICE_IN_XPF,
} from '@/pages/IndividualOffer/IndividualOfferPriceTable/commons/constants'

const MANDATORY_FIELD_ERRORS: Partial<
  Record<FieldEnum, { path: string[]; message: string }>
> = {
  [FieldEnum.PRICE]: {
    path: ['price'],
    message: 'Veuillez renseigner un prix',
  },
  [FieldEnum.BOOKING_LIMIT]: {
    path: ['bookingLimitDatetime'],
    message: 'Veuillez sélectionner une date',
  },
}

const getValueAtPath = (values: unknown, path: string[]): unknown =>
  path.reduce<unknown>(
    (current, key) => (current as Record<string, unknown> | null)?.[key],
    values
  )

const isEmpty = (value: unknown) =>
  value === undefined ||
  value === null ||
  (typeof value === 'string' && value.trim() === '')

export const getValidationError: z.core.$ZodErrorMap = (issue) => {
  if (issue.path?.[0] === 'quantity') {
    if (issue.code === 'too_big') {
      return 'Veuillez modifier la quantité. Celle-ci ne peut pas être supérieure à 1 million'
    }
    if (issue.code === 'invalid_type') {
      return 'Doit être un nombre'
    }
  }
  if (issue.code === 'invalid_format') {
    return Object.values(MANDATORY_FIELD_ERRORS).find(
      ({ path }) =>
        path.length === issue.path?.length &&
        path.every((key, index) => key === issue.path?.[index])
    )?.message
  }
  return undefined
}

export const zCombinedSchema = zPatchOfferBodyModel
  .extend(zThingStockUpsertBodyModel.shape)
  .extend({
    hasBookingLimit: z.boolean().default(false),
    bookingLimitDatetime: z
      .union([z.literal(''), z.iso.date()])
      .nullish()
      .default(null),
  })

type ValidationOptions = {
  isCaledonian: boolean
  mode: OFFER_WIZARD_MODE
  bookingsQuantity: number
}

export const getValidationSchema = (
  mandatoryFields: string[] = [],
  options: ValidationOptions = {
    isCaledonian: false,
    mode: OFFER_WIZARD_MODE.CREATION,
    bookingsQuantity: 0,
  }
) => {
  const { isCaledonian, mode, bookingsQuantity } = options
  const minQuantity = mode === OFFER_WIZARD_MODE.CREATION ? 1 : bookingsQuantity
  const minQuantityMessage =
    mode === OFFER_WIZARD_MODE.CREATION
      ? 'Veuillez indiquer un nombre supérieur à 0'
      : bookingsQuantity > 0
        ? 'Veuillez indiquer un nombre supérieur ou égal au nombre de réservations'
        : 'Doit être positif'
  const maxPrice = isCaledonian
    ? PRICE_TABLE_ENTRY_MAX_PRICE_IN_XPF
    : PRICE_TABLE_ENTRY_MAX_PRICE_IN_EUR

  const schema = zCombinedSchema.extend({
    price: z
      .number({ error: 'Veuillez renseigner un prix' })
      .min(
        0,
        isCaledonian
          ? 'Le prix ne peut pas être inférieur à 0F'
          : 'Le prix ne peut pas être inferieur à 0€'
      )
      .refine(
        (price) =>
          (isCaledonian
            ? convertEuroToPacificFranc(convertPacificFrancToEuro(price))
            : price) <= maxPrice,
        `Veuillez renseigner un prix inférieur à ${maxPrice} ${isCaledonian ? 'F' : '€'}`
      ),
    quantity: z
      .number()
      .min(minQuantity, minQuantityMessage)
      .nullish()
      .pipe(zThingStockUpsertBodyModel.shape.quantity),
  })

  const fieldsToValidate = new Set([
    ...mandatoryFields,
    FieldEnum.BOOKING_LIMIT,
  ])
  return [...fieldsToValidate].reduce((currentSchema, field) => {
    const fieldError = MANDATORY_FIELD_ERRORS[field as FieldEnum]
    if (!fieldError) {
      return currentSchema
    }
    return currentSchema.refine(
      (values) =>
        (field === FieldEnum.BOOKING_LIMIT && !values.hasBookingLimit) ||
        !isEmpty(getValueAtPath(values, fieldError.path)),
      {
        ...fieldError,
        when: ({ value }) => typeof value === 'object' && value !== null,
      }
    )
  }, schema)
}

export type TarifModalitesFormInputValues = z.input<
  ReturnType<typeof getValidationSchema>
>
export type TarifModalitesFormValues = z.output<
  ReturnType<typeof getValidationSchema>
>
