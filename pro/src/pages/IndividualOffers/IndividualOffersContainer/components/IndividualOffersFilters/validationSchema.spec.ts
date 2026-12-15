import { validationSchema } from './validationSchema'

const base = {
  physical: false,
  digital: false,
  manual: false,
  synchronized: false,
}

describe('IndividualOffersFilters validationSchema', () => {
  it('should accept filters without dates', () => {
    expect(validationSchema.safeParse(base).success).toBe(true)
  })

  it('should accept past dates with end after start', () => {
    const result = validationSchema.safeParse({
      ...base,
      startDate: '2020-01-01',
      endDate: '2020-02-01',
    })

    expect(result.success).toBe(true)
  })

  it('should accept same start and end date', () => {
    const result = validationSchema.safeParse({
      ...base,
      startDate: '2020-01-01',
      endDate: '2020-01-01',
    })

    expect(result.success).toBe(true)
  })

  it('should reject end date before start date', () => {
    const result = validationSchema.safeParse({
      ...base,
      startDate: '2020-02-01',
      endDate: '2020-01-01',
    })

    expect(result.success).toBe(false)
    expect(result.error?.issues[0]).toMatchObject({
      message: 'La date de fin doit être supérieure à la date de début',
      path: ['endDate'],
    })
  })

  it.each(['startDate', 'endDate'])('should reject future %s', (field) => {
    const result = validationSchema.safeParse({
      ...base,
      [field]: '2999-01-01',
    })

    expect(result.success).toBe(false)
    expect(result.error?.issues[0]).toMatchObject({
      message: 'La date ne doit pas être dans le futur',
      path: [field],
    })
  })

  it('should reject invalid date format', () => {
    const result = validationSchema.safeParse({
      ...base,
      startDate: '01/01/2020',
    })

    expect(result.success).toBe(false)
  })

  it('should reject non boolean flags', () => {
    expect(
      validationSchema.safeParse({ ...base, physical: 'yes' }).success
    ).toBe(false)
  })
})
