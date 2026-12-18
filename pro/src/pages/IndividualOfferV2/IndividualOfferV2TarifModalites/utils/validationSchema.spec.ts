import { FieldEnum } from '@/apiClient/v1'
import { OFFER_WIZARD_MODE } from '@/commons/core/Offers/constants'

import { getValidationError, getValidationSchema } from './validationSchema'

describe('pricing and stock validation', () => {
  const validate = (
    values: { price?: number; quantity?: number | null },
    options = {
      isCaledonian: false,
      mode: OFFER_WIZARD_MODE.CREATION,
      bookingsQuantity: 0,
      isThing: false,
    }
  ) =>
    getValidationSchema([FieldEnum.PRICE, FieldEnum.STOCK], options).safeParse(
      { offerId: 1, price: 10, quantity: null, ...values },
      { error: getValidationError }
    )

  it.each([
    [{ price: undefined }, 'Veuillez renseigner un prix'],
    [{ price: Number.NaN }, 'Veuillez renseigner un prix'],
    [{ price: -1 }, 'Le prix ne peut pas être inferieur à 0€'],
    [{ price: 301 }, 'Veuillez renseigner un prix inférieur à 300 €'],
    [{ quantity: 0 }, 'Veuillez indiquer un nombre supérieur à 0'],
    [{ quantity: Number.NaN }, 'Doit être un nombre'],
    [{ quantity: 1.5 }, 'Doit être un nombre'],
    [
      { quantity: 1_000_001 },
      'Veuillez modifier la quantité. Celle-ci ne peut pas être supérieure à 1 million',
    ],
  ])('rejects invalid values %o', (values, message) => {
    const result = validate(values)
    expect(result.success).toBe(false)
    if (!result.success) {
      expect(result.error.issues[0].message).toBe(message)
    }
  })

  it.each([
    { mandatoryFields: [], expectsRequiredError: false },
    { mandatoryFields: [FieldEnum.PRICE], expectsRequiredError: true },
  ])(
    'applies the required price rule according to mandatoryFields: $mandatoryFields',
    ({ mandatoryFields, expectsRequiredError }) => {
      const result = getValidationSchema(mandatoryFields).safeParse({
        offerId: 1,
        price: undefined,
      })

      expect(result.success).toBe(false)
      if (!result.success) {
        expect(
          result.error.issues.some(
            (issue) =>
              issue.code === 'custom' &&
              issue.path[0] === 'price' &&
              issue.message === 'Veuillez renseigner un prix'
          )
        ).toBe(expectsRequiredError)
      }
    }
  )

  describe('booking deadline', () => {
    const options = {
      isCaledonian: false,
      mode: OFFER_WIZARD_MODE.CREATION,
      bookingsQuantity: 0,
      isThing: false,
    }
    const values = { offerId: 1, price: 10, quantity: null }

    it.each([undefined, null, ''])(
      'requires a date when enabled and the value is %s',
      (bookingLimitDatetime) => {
        const result = getValidationSchema([], options).safeParse({
          ...values,
          hasBookingLimit: true,
          bookingLimitDatetime,
        })

        expect(result.success).toBe(false)
        if (!result.success) {
          expect(result.error.issues[0]).toMatchObject({
            path: ['bookingLimitDatetime'],
            message: 'Veuillez sélectionner une date',
          })
        }
      }
    )

    it('accepts a date when enabled and an empty value when disabled', () => {
      const schema = getValidationSchema([FieldEnum.BOOKING_LIMIT], options)

      expect(
        schema.safeParse({
          ...values,
          hasBookingLimit: true,
          bookingLimitDatetime: '2040-04-25',
        }).success
      ).toBe(true)
      expect(
        schema.safeParse({
          ...values,
          hasBookingLimit: false,
          bookingLimitDatetime: '',
        }).success
      ).toBe(true)
    })

    it('accepts today and rejects past dates', () => {
      vi.useFakeTimers({ now: new Date(2030, 0, 15, 23, 30), toFake: ['Date'] })
      const schema = getValidationSchema([], options)

      expect(
        schema.safeParse({
          ...values,
          hasBookingLimit: true,
          bookingLimitDatetime: '2030-01-15',
        }).success
      ).toBe(true)
      const result = schema.safeParse({
        ...values,
        hasBookingLimit: true,
        bookingLimitDatetime: '2030-01-14',
      })
      expect(result.error?.issues[0]).toMatchObject({
        path: ['bookingLimitDatetime'],
        message: 'La date doit être dans le futur',
      })
      vi.useRealTimers()
    })

    it('reports the missing date even if the price is invalid', () => {
      const result = getValidationSchema([], options).safeParse({
        ...values,
        price: Number.NaN,
        hasBookingLimit: true,
        bookingLimitDatetime: '',
      })

      expect(result.success).toBe(false)
      if (!result.success) {
        expect(result.error.issues).toEqual(
          expect.arrayContaining([
            expect.objectContaining({
              path: ['bookingLimitDatetime'],
              message: 'Veuillez sélectionner une date',
            }),
          ])
        )
      }
    })
  })

  it('accepts free offers for non-things offers, unlimited stock and the maximum values', () => {
    expect(validate({ price: 0, quantity: null }).success).toBe(true)
    expect(validate({ price: 300, quantity: 1_000_000 }).success).toBe(true)
  })

  it('does not accept free offers for things offers', () => {
    const options = {
      isCaledonian: false,
      mode: OFFER_WIZARD_MODE.CREATION,
      bookingsQuantity: 0,
      isThing: true,
    }
    const values = { offerId: 1, price: 0, quantity: 12 }
    const result = getValidationSchema([], options).safeParse({
      ...values,
    })
    expect(result.success).toBe(false)
    if (!result.success) {
      expect(result.error.issues[0].message).toBe(
        'Une offre de nature Bien ne peut pas être gratuite'
      )
    }
  })

  it('validates the maximum in Pacific francs', () => {
    const options = {
      isCaledonian: true,
      mode: OFFER_WIZARD_MODE.CREATION,
      bookingsQuantity: 0,
      isThing: false,
    }
    expect(validate({ price: 23_865 }, options).success).toBe(true)
    const result = validate({ price: 23_870 }, options)
    expect(result.success).toBe(false)
    if (!result.success) {
      expect(result.error.issues[0].message).toBe(
        'Veuillez renseigner un prix inférieur à 23865 F'
      )
    }
  })

  it('allows zero in edition, but not less than existing bookings', () => {
    const options = {
      isCaledonian: false,
      mode: OFFER_WIZARD_MODE.EDITION,
      bookingsQuantity: 0,
      isThing: false,
    }
    expect(validate({ quantity: 0 }, options).success).toBe(true)
    const result = validate(
      { quantity: 2 },
      { ...options, bookingsQuantity: 3 }
    )
    expect(result.success).toBe(false)
    if (!result.success) {
      expect(result.error.issues[0].message).toBe(
        'Veuillez indiquer un nombre supérieur ou égal au nombre de réservations'
      )
    }
  })
})

describe('address validation', () => {
  const schema = getValidationSchema()
  const location = {
    isVenueLocation: false,
    isManualEdition: true,
    street: ' ',
    postalCode: ' ',
    city: ' ',
    latitude: '',
    longitude: '',
    coords: '',
  }

  it('treats whitespace-only manual fields as empty', () => {
    const result = schema.safeParse(
      { offerId: 1, price: 10, location },
      { error: getValidationError }
    )

    expect(result.success).toBe(false)
    if (!result.success) {
      expect(result.error.issues).toEqual(
        expect.arrayContaining([
          expect.objectContaining({
            path: ['location', 'street'],
            message: 'Veuillez renseigner une adresse postale',
          }),
          expect.objectContaining({
            path: ['location', 'postalCode'],
            message: 'Veuillez renseigner un code postal',
          }),
          expect.objectContaining({
            path: ['location', 'city'],
            message: 'Veuillez renseigner une ville',
          }),
          expect.objectContaining({
            path: ['location', 'coords'],
            message: 'Veuillez renseigner les coordonnées GPS',
          }),
        ])
      )
    }
  })

  it('reports the missing autocomplete address even if the price is invalid', () => {
    const result = schema.safeParse(
      {
        offerId: 1,
        price: Number.NaN,
        location: { ...location, isManualEdition: false },
      },
      { error: getValidationError }
    )

    expect(result.success).toBe(false)
    if (!result.success) {
      expect(result.error.issues).toEqual(
        expect.arrayContaining([
          expect.objectContaining({
            path: ['location', 'addressAutocomplete'],
            message: 'Veuillez sélectionner une adresse parmi les suggestions',
          }),
        ])
      )
    }
  })

  it('reports the missing autocomplete address even if API fields are missing', () => {
    const result = schema.safeParse(
      {
        offerId: 1,
        price: 10,
        location: { isVenueLocation: false, isManualEdition: false },
      },
      { error: getValidationError }
    )

    expect(result.success).toBe(false)
    if (!result.success) {
      expect(result.error.issues).toEqual(
        expect.arrayContaining([
          expect.objectContaining({
            path: ['location', 'street'],
            message: 'Veuillez renseigner une adresse postale',
          }),
          expect.objectContaining({
            path: ['location', 'addressAutocomplete'],
            message: 'Veuillez sélectionner une adresse parmi les suggestions',
          }),
        ])
      )
    }
  })

  it('accepts an automatic address when the manual flag is undefined', () => {
    const result = schema.safeParse({
      offerId: 1,
      price: 10,
      location: {
        ...location,
        isManualEdition: undefined,
        addressAutocomplete: '1 rue de Paris',
        street: '1 rue de Paris',
        postalCode: '75001',
        city: 'Paris',
      },
    })

    expect(result.success).toBe(true)
  })
})
