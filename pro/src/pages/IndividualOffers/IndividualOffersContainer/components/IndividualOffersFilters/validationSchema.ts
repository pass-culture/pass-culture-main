import { isAfter, isEqual } from 'date-fns'
import * as z from 'zod'

export const validationSchema = z
  .object({
    physical: z.boolean(),
    digital: z.boolean(),
    manual: z.boolean(),
    synchronized: z.boolean(),
    startDate: z.iso.date({ error: 'La date doit être valide' }).optional(),
    endDate: z.iso.date({ error: 'La date doit être valide' }).optional(),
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
