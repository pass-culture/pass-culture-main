import { getValidationSchema } from './validationSchema'

const OFFER_ID = 12

const SCHEDULED_FIELDS = [
  {
    mode: 'publicationMode',
    date: 'publicationDate',
    time: 'publicationTime',
    label: 'publication',
  },
  {
    mode: 'bookingAllowedMode',
    date: 'bookingAllowedDate',
    time: 'bookingAllowedTime',
    label: 'réservabilité',
  },
] as const

const DEFAULT_VALUES = {
  id: OFFER_ID,
  publicationMode: 'now',
  publicationDate: '',
  publicationTime: '',
  bookingAllowedMode: 'now',
  bookingAllowedDate: '',
  bookingAllowedTime: '',
}

describe('IndividualOfferV2Publication validationSchema', () => {
  beforeEach(() => {
    vi.setSystemTime(new Date('2024-01-15T12:00:00'))
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it.each([
    {
      dateValue: '',
      timeValue: '',
      invalidField: 'date',
      getMessage: (label: string) =>
        `Veuillez sélectionner une date de ${label}`,
    },
    {
      dateValue: '2024-01-16',
      timeValue: '',
      invalidField: 'time',
      getMessage: (label: string) =>
        `Veuillez sélectionner une heure de ${label}`,
    },
    {
      dateValue: '2024-01-14',
      timeValue: '11:00',
      invalidField: 'date',
      getMessage: () => 'Veuillez indiquer une date dans le futur',
    },
    {
      dateValue: '2026-01-16',
      timeValue: '11:00',
      invalidField: 'date',
      getMessage: () => 'Veuillez indiquer une date dans les 2 ans à venir',
    },
    {
      dateValue: '2024-01-21',
      timeValue: '11:00',
      invalidField: 'date',
      getMessage: () =>
        'Veuillez indiquer une date avant la date limite de réservation',
    },
    {
      dateValue: '2024-01-15',
      timeValue: '11:00',
      invalidField: 'time',
      getMessage: () => 'Veuillez indiquer une heure dans le futur',
    },
  ] as const)(
    'should reject scheduled date "$dateValue" and time "$timeValue" on $invalidField',
    ({ dateValue, timeValue, invalidField, getMessage }) => {
      const schema = getValidationSchema('2024-01-20T12:00:00')

      for (const fields of SCHEDULED_FIELDS) {
        const result = schema.safeParse({
          ...DEFAULT_VALUES,
          [fields.mode]: 'later',
          [fields.date]: dateValue,
          [fields.time]: timeValue,
        })

        expect(result.error?.issues).toEqual(
          expect.arrayContaining([
            expect.objectContaining({
              path: [fields[invalidField]],
              message: getMessage(fields.label),
            }),
          ])
        )
      }
    }
  )

  it('should accept valid scheduled dates and times', () => {
    const schema = getValidationSchema('2024-01-20T12:00:00')

    for (const { mode, date, time } of SCHEDULED_FIELDS) {
      expect(
        schema.safeParse({
          ...DEFAULT_VALUES,
          [mode]: 'later',
          [date]: '2024-01-16',
          [time]: '11:00',
        }).success
      ).toBe(true)
      expect(
        schema.safeParse({ ...DEFAULT_VALUES, [mode]: 'now' }).success
      ).toBe(true)
    }
  })

  it('should validate the generated publication API fields', () => {
    const schema = getValidationSchema('')
    const values = {
      id: OFFER_ID,
      publicationMode: 'now',
      bookingAllowedMode: 'now',
    }

    expect(schema.safeParse(values).success).toBe(true)
    expect(schema.safeParse({ ...values, id: 1.5 }).success).toBe(false)
    expect(
      schema.safeParse({ ...values, publicationDatetime: 'invalid' }).success
    ).toBe(false)
  })
})
