import type { ActivityFormValues } from './ActivityForm'

export const defaultActivityFormValues: ActivityFormValues = {
  activity: undefined,
  otherActivityComment: undefined,
  socialUrls: [{ url: '' }],
  targetCustomer: {
    individual: false,
    educational: false,
  },
  phoneNumber: '',
  culturalDomains: undefined,
}
