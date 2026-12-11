import type { ActivityContext } from './SignupJourneyContext'

export const DEFAULT_ACTIVITY_VALUES: ActivityContext = {
  activity: undefined,
  otherActivityComment: undefined,
  socialUrls: [''],
  targetCustomer: undefined,
  phoneNumber: '',
  culturalDomains: undefined,
}

export const DEFAULT_ADDRESS_FORM_VALUES = {
  addressAutocomplete: '',
  banId: '',
  'search-addressAutocomplete': '',
  city: '',
  latitude: 0,
  longitude: 0,
  street: '',
  postalCode: '',
  inseeCode: '',
  coords: '',
  manuallySetAddress: false,
}

export const DEFAULT_OFFERER_FORM_VALUES = {
  siret: '',
  publicName: '',
  hasVenueWithSiret: false,
  isDiffusible: true,
  ...DEFAULT_ADDRESS_FORM_VALUES,
  isOpenToPublic: undefined,
}

export const DEFAULT_DOCUMENTS_PAYLOAD = {
  documentTypes: [],
  files: [],
}

export enum SignupJourneyAction {
  NewOfferer = 'NewOfferer',
  JoinModal = 'JoinModal',
  WaitingLinkButton = 'WaitingLinkButton',
  LinkModalActionButton = 'LinkModalActionButton',
}
