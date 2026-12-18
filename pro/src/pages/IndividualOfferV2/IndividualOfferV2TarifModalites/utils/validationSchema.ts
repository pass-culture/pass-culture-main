import { format } from 'date-fns'
import z from 'zod'

import { FieldEnum } from '@/apiClient/v1'
import {
  zLocationBodyModelV2,
  zLocationOnlyOnVenueBodyModelV2,
  zPatchOfferBodyModel,
  zThingStockUpsertBodyModel,
} from '@/apiClient/zod/zod.gen'
import { OFFER_WIZARD_MODE } from '@/commons/core/Offers/constants'
import {
  convertEuroToPacificFranc,
  convertPacificFrancToEuro,
} from '@/commons/utils/convertEuroToPacificFranc'
import { checkCoords } from '@/commons/utils/coords'
import { FORMAT_ISO_DATE_ONLY } from '@/commons/utils/date'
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

const ADDRESS_FIELD_ERRORS = {
  addressAutocomplete:
    'Veuillez sélectionner une adresse parmi les suggestions',
  street: 'Veuillez renseigner une adresse postale',
  postalCode: 'Veuillez renseigner un code postal',
  city: 'Veuillez renseigner une ville',
  coords: 'Veuillez renseigner les coordonnées GPS',
}

const QUANTITY_FIELD_ERRORS = {
  too_big:
    'Veuillez modifier la quantité. Celle-ci ne peut pas être supérieure à 1 million',
  invalid_type: 'Doit être un nombre',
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
  if (issue.path?.[0] === 'location') {
    const field = issue.path[1]
    if (field === 'street' || field === 'city') {
      if (issue.code === 'invalid_type' || issue.code === 'too_small') {
        return ADDRESS_FIELD_ERRORS[field]
      }
    }
    if (
      field === 'postalCode' &&
      (issue.code === 'invalid_type' ||
        issue.code === 'too_small' ||
        issue.code === 'too_big' ||
        issue.code === 'invalid_format')
    ) {
      return isEmpty(issue.input)
        ? ADDRESS_FIELD_ERRORS.postalCode
        : 'Veuillez renseigner un code postal valide'
    }
  }
  if (issue.path?.[0] === 'quantity') {
    if (issue.code === 'too_big' || issue.code === 'invalid_type') {
      return QUANTITY_FIELD_ERRORS[issue.code]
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

const zOtherLocation = zLocationBodyModelV2
  .extend({
    addressAutocomplete: z.string().nullish(),
    coords: z.string().nullish(),
    street: z.string().trim().pipe(zLocationBodyModelV2.shape.street),
    postalCode: z.string().trim().pipe(zLocationBodyModelV2.shape.postalCode),
    city: z.string().trim().pipe(zLocationBodyModelV2.shape.city),
  })
  .superRefine(
    (address, ctx) => {
      if (
        address.isManualEdition !== undefined &&
        typeof address.isManualEdition !== 'boolean'
      ) {
        return
      }
      const field = address.isManualEdition ? 'coords' : 'addressAutocomplete'
      const value = address[field]
      if (isEmpty(value)) {
        ctx.addIssue({
          code: 'custom',
          path: [field],
          message: ADDRESS_FIELD_ERRORS[field],
        })
      } else if (
        field === 'coords' &&
        typeof value === 'string' &&
        !checkCoords(value)
      ) {
        ctx.addIssue({
          code: 'custom',
          path: ['coords'],
          message: 'Veuillez respecter le format attendu',
        })
      }
    },
    {
      when: ({ value }) => typeof value === 'object' && value !== null,
    }
  )

const zFormSchema = zPatchOfferBodyModel
  .pick({
    bookingContact: true,
    bookingEmail: true,
    externalTicketOfficeUrl: true,
    url: true,
    withdrawalDetails: true,
  })
  .extend(
    zThingStockUpsertBodyModel.pick({
      id: true,
      offerId: true,
      price: true,
      quantity: true,
    }).shape
  )
  .extend({
    location: z
      .discriminatedUnion('isVenueLocation', [
        zOtherLocation,
        zLocationOnlyOnVenueBodyModelV2,
      ])
      .transform((location) => {
        if (location.isVenueLocation) {
          return location
        }
        const { addressAutocomplete, coords, ...apiLocation } = location
        return apiLocation
      })
      .nullish()
      .default(null),
    hasBookingLimit: z.boolean().default(false),
    bookingLimitDatetime: z
      .union([z.literal(''), z.iso.date()])
      .nullish()
      .default(null)
      .refine(
        (date) => !date || date >= format(new Date(), FORMAT_ISO_DATE_ONLY),
        { message: 'La date doit être dans le futur' }
      ),
  })

type ValidationOptions = {
  isCaledonian: boolean
  mode: OFFER_WIZARD_MODE
  bookingsQuantity: number
  isThing: boolean
}

const DEFAULT_VALIDATION_OPTIONS: ValidationOptions = {
  isCaledonian: false,
  mode: OFFER_WIZARD_MODE.CREATION,
  bookingsQuantity: 0,
  isThing: false,
}

export const getValidationSchema = (
  mandatoryFields: string[] = [],
  options: ValidationOptions = DEFAULT_VALIDATION_OPTIONS
) => {
  const { isCaledonian, mode, bookingsQuantity, isThing } = options
  const minQuantity = mode === OFFER_WIZARD_MODE.CREATION ? 1 : bookingsQuantity
  const bookingQuantityMessage =
    bookingsQuantity > 0
      ? 'Veuillez indiquer un nombre supérieur ou égal au nombre de réservations'
      : 'Doit être positif'
  const minQuantityMessage =
    mode === OFFER_WIZARD_MODE.CREATION
      ? 'Veuillez indiquer un nombre supérieur à 0'
      : bookingQuantityMessage
  const maxPrice = isCaledonian
    ? PRICE_TABLE_ENTRY_MAX_PRICE_IN_XPF
    : PRICE_TABLE_ENTRY_MAX_PRICE_IN_EUR

  const negativePriceError = isCaledonian
    ? 'Le prix ne peut pas être inférieur à 0F'
    : 'Le prix ne peut pas être inferieur à 0€'

  const schema = zFormSchema.extend({
    price: z
      .number({ error: 'Veuillez renseigner un prix' })
      .min(
        isThing ? 0.01 : 0,
        isThing
          ? 'Une offre de nature Bien ne peut pas être gratuite'
          : negativePriceError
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
