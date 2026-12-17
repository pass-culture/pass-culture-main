import { addYears, isBefore, isSameDay, startOfDay } from 'date-fns'
import z from 'zod'

import { zPatchOfferPublishBodyModel } from '@/apiClient/zod/zod.gen'
import { buildDateTime, isDateValid } from '@/commons/utils/date'

function isDateInFuture(value: string) {
  const dateTime = isDateValid(value) && buildDateTime(value, '00:00')

  return dateTime && !isBefore(dateTime, startOfDay(new Date()))
}

function isDateWithinTwoYears(value: string) {
  const twoYearsFromNow = addYears(new Date(), 2)

  return isDateValid(value) && new Date(value) < twoYearsFromNow
}

function isDateTimeInFuture(value: string, date: string) {
  if (!value || !isDateValid(date)) {
    return false
  }
  const dateTime = buildDateTime(date, value)
  const now = new Date()

  //  Invalid when the date is today and the time is in the past
  return !isBefore(dateTime, now) || !isSameDay(dateTime, now)
}

function isDateBeforeNextBookingLimit(
  value: string,
  nextBookingLimitDatetime: string
) {
  if (!value || !isDateValid(value)) {
    return false
  }
  if (!nextBookingLimitDatetime) {
    return true
  }
  const dateTime = buildDateTime(value, '00:00')
  const nextBookingLimitDate = new Date(nextBookingLimitDatetime)
  if (Number.isNaN(nextBookingLimitDate.getTime())) {
    return true
  }

  return (
    isBefore(dateTime, nextBookingLimitDate) ||
    isSameDay(dateTime, nextBookingLimitDate)
  )
}

function validateScheduledDateTime({
  date,
  time,
  dateField,
  timeField,
  label,
  nextBookingLimitDatetime,
}: {
  date: string | undefined
  time: string | undefined
  dateField: string
  timeField: string
  label: string
  nextBookingLimitDatetime: string
}):
  | {
      message: string
      path: [string]
    }
  | undefined {
  let dateError: string | undefined
  if (!date) {
    dateError = `Veuillez sélectionner une date de ${label}`
  } else if (!isDateInFuture(date)) {
    dateError = 'Veuillez indiquer une date dans le futur'
  } else if (!isDateWithinTwoYears(date)) {
    dateError = 'Veuillez indiquer une date dans les 2 ans à venir'
  } else if (!isDateBeforeNextBookingLimit(date, nextBookingLimitDatetime)) {
    dateError = 'Veuillez indiquer une date avant la date limite de réservation'
  }
  if (dateError) {
    return {
      message: dateError,
      path: [dateField],
    }
  }

  if (!time) {
    return {
      message: `Veuillez sélectionner une heure de ${label}`,
      path: [timeField],
    }
  } else if (!isDateTimeInFuture(time, date ?? '')) {
    return {
      message: 'Veuillez indiquer une heure dans le futur',
      path: [timeField],
    }
  }

  return undefined
}

export const getValidationSchema = (nextBookingLimitDatetime: string) =>
  zPatchOfferPublishBodyModel
    .extend({
      publicationMode: z.enum(['now', 'later']),
      publicationDate: z.string().optional(),
      publicationTime: z.string().optional(),
      bookingAllowedMode: z.enum(['now', 'later']),
      bookingAllowedDate: z.string().optional(),
      bookingAllowedTime: z.string().optional(),
    })
    .superRefine((values, ctx) => {
      if (values.publicationMode === 'later') {
        const issue = validateScheduledDateTime({
          date: values.publicationDate,
          time: values.publicationTime,
          dateField: 'publicationDate',
          timeField: 'publicationTime',
          label: 'publication',
          nextBookingLimitDatetime,
        })
        if (issue) ctx.addIssue({ code: 'custom', ...issue })
      }

      if (values.bookingAllowedMode === 'later') {
        const issue = validateScheduledDateTime({
          date: values.bookingAllowedDate,
          time: values.bookingAllowedTime,
          dateField: 'bookingAllowedDate',
          timeField: 'bookingAllowedTime',
          label: 'réservabilité',
          nextBookingLimitDatetime,
        })
        if (issue) ctx.addIssue({ code: 'custom', ...issue })
      }
    })

export type PublicationFormValues = z.input<
  ReturnType<typeof getValidationSchema>
>
