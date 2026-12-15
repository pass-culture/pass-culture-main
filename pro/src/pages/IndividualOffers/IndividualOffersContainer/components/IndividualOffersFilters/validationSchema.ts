import { isAfter, isEqual } from 'date-fns'
import * as z from 'zod'

const isoDateMax = (maxDate: Date) => (isoDate: string) =>
  isAfter(maxDate, new Date(isoDate))

export const validationSchema = z
  .object({
    physical: z.boolean(),
    digital: z.boolean(),
    manual: z.boolean(),
    synchronized: z.boolean(),
    startDate: z.iso
      .date()
      .refine(isoDateMax(new Date()), {
        error: 'La date ne doit pas être dans le futur',
      })
      .optional(),
    endDate: z.iso
      .date()
      .refine(isoDateMax(new Date()), {
        error: 'La date ne doit pas être dans le futur',
      })
      .optional(),
  })
  .refine(
    (schema) => {
      const startDate = schema.startDate
        ? new Date(schema.startDate)
        : new Date()
      const endDate = schema.endDate ? new Date(schema.endDate) : new Date()

      return isAfter(endDate, startDate) || isEqual(endDate, startDate)
    },
    {
      error: 'La date de fin doit être supérieure à la date de début',
      path: ['endDate'],
    }
  )
