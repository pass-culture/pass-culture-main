import * as z from 'zod'

export const validationSchema = z.object({
  physical: z.boolean(),
  digital: z.boolean(),
  manual: z.boolean(),
  synchronized: z.boolean(),
})
