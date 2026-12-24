import { generatePath } from 'react-router'

import {
  INDIVIDUAL_OFFER_WIZARD_STEP_IDS,
  OFFER_WIZARD_MODE,
} from '@/commons/core/Offers/constants'

interface GetIndividualOfferPathArgs {
  isCreation?: boolean
  mode: OFFER_WIZARD_MODE
  step: INDIVIDUAL_OFFER_WIZARD_STEP_IDS
  isOnboarding?: boolean
}

const routes = {
  [INDIVIDUAL_OFFER_WIZARD_STEP_IDS.DESCRIPTION]: {
    [OFFER_WIZARD_MODE.CREATION]: `/offre/individuelle/:offerId/creation/description`,
    [OFFER_WIZARD_MODE.EDITION]: `/offre/individuelle/:offerId/edition/description`,
  },
  [INDIVIDUAL_OFFER_WIZARD_STEP_IDS.LOCATION]: {
    [OFFER_WIZARD_MODE.CREATION]: `/offre/individuelle/:offerId/creation/localisation`,
    [OFFER_WIZARD_MODE.EDITION]: `/offre/individuelle/:offerId/edition/localisation`,
  },
  [INDIVIDUAL_OFFER_WIZARD_STEP_IDS.MEDIA]: {
    [OFFER_WIZARD_MODE.CREATION]: `/offre/individuelle/:offerId/creation/media`,
    [OFFER_WIZARD_MODE.EDITION]: `/offre/individuelle/:offerId/edition/media`,
  },
  [INDIVIDUAL_OFFER_WIZARD_STEP_IDS.TIMETABLE]: {
    [OFFER_WIZARD_MODE.CREATION]: `/offre/individuelle/:offerId/creation/horaires`,
    [OFFER_WIZARD_MODE.EDITION]: `/offre/individuelle/:offerId/edition/horaires`,
  },
  [INDIVIDUAL_OFFER_WIZARD_STEP_IDS.TARIFS]: {
    [OFFER_WIZARD_MODE.CREATION]: `/offre/individuelle/:offerId/creation/tarifs`,
    [OFFER_WIZARD_MODE.EDITION]: `/offre/individuelle/:offerId/edition/tarifs`,
  },
  [INDIVIDUAL_OFFER_WIZARD_STEP_IDS.PRACTICAL_INFOS]: {
    [OFFER_WIZARD_MODE.CREATION]:
      '/offre/individuelle/:offerId/creation/informations_pratiques',
    [OFFER_WIZARD_MODE.EDITION]:
      '/offre/individuelle/:offerId/edition/informations_pratiques',
  },
  [INDIVIDUAL_OFFER_WIZARD_STEP_IDS.SUMMARY]: {
    [OFFER_WIZARD_MODE.CREATION]: `/offre/individuelle/:offerId/creation/recapitulatif`,
    [OFFER_WIZARD_MODE.EDITION]: '',
  },
  [INDIVIDUAL_OFFER_WIZARD_STEP_IDS.CONFIRMATION]: {
    [OFFER_WIZARD_MODE.CREATION]: `/offre/individuelle/:offerId/creation/confirmation`,
    [OFFER_WIZARD_MODE.EDITION]: '',
  },
  [INDIVIDUAL_OFFER_WIZARD_STEP_IDS.BOOKINGS]: {
    [OFFER_WIZARD_MODE.CREATION]: '',
    [OFFER_WIZARD_MODE.EDITION]: '/offre/individuelle/:offerId/reservations',
  },
  [INDIVIDUAL_OFFER_WIZARD_STEP_IDS.EXPOSURE]: {
    [OFFER_WIZARD_MODE.CREATION]: '',
    [OFFER_WIZARD_MODE.EDITION]: '/offre/individuelle/:offerId/visibilite',
  },
  [INDIVIDUAL_OFFER_WIZARD_STEP_IDS.DESCRIPTION_V2]: {
    [OFFER_WIZARD_MODE.CREATION]: `/offre/individuelle/v2/:offerId/creation/description`,
    [OFFER_WIZARD_MODE.EDITION]: `/offre/individuelle/v2/:offerId/edition/description_v2`,
  },
  [INDIVIDUAL_OFFER_WIZARD_STEP_IDS.TARIFS_V2]: {
    [OFFER_WIZARD_MODE.CREATION]: `/offre/individuelle/v2/:offerId/creation/tarifs-modalites`,
    [OFFER_WIZARD_MODE.EDITION]: `/offre/individuelle/v2/:offerId/edition/tarifs-modalites`,
  },
  [INDIVIDUAL_OFFER_WIZARD_STEP_IDS.NFD]: {
    [OFFER_WIZARD_MODE.CREATION]: `/offre/individuelle/v2/:offerId?/creation/nature-format-domaine`,
    [OFFER_WIZARD_MODE.EDITION]: ``,
  },
  [INDIVIDUAL_OFFER_WIZARD_STEP_IDS.PUBLICATION_V2]: {
    [OFFER_WIZARD_MODE.CREATION]: `/offre/individuelle/v2/:offerId/creation/publication`,
    [OFFER_WIZARD_MODE.EDITION]: ``,
  },
  [INDIVIDUAL_OFFER_WIZARD_STEP_IDS.SUMMARY_V2]: {
    [OFFER_WIZARD_MODE.CREATION]: `/offre/individuelle/v2/:offerId/creation/recapitulatif`,
    [OFFER_WIZARD_MODE.EDITION]: ``,
  },
  [INDIVIDUAL_OFFER_WIZARD_STEP_IDS.CONFIRMATION_V2]: {
    [OFFER_WIZARD_MODE.CREATION]: `/offre/individuelle/v2/:offerId/creation/confirmation`,
    [OFFER_WIZARD_MODE.EDITION]: ``,
  },
}

export const getIndividualOfferPath = ({
  isCreation = false,
  mode,
  step,
  isOnboarding = false,
}: GetIndividualOfferPathArgs): string => {
  const baseUrl = isOnboarding ? '/onboarding' : ''

  // For V2 routes, always use the routes table (which includes offerId)
  const isV2Route = [
    INDIVIDUAL_OFFER_WIZARD_STEP_IDS.NFD,
    INDIVIDUAL_OFFER_WIZARD_STEP_IDS.DESCRIPTION_V2,
    INDIVIDUAL_OFFER_WIZARD_STEP_IDS.TARIFS_V2,
    INDIVIDUAL_OFFER_WIZARD_STEP_IDS.SUMMARY_V2,
    INDIVIDUAL_OFFER_WIZARD_STEP_IDS.PUBLICATION_V2,
    INDIVIDUAL_OFFER_WIZARD_STEP_IDS.CONFIRMATION_V2,
  ].includes(step)

  if (isV2Route) {
    return `${baseUrl}${routes[step][mode]}`
  }

  if (isCreation) {
    return `${baseUrl}/offre/individuelle/creation/${step}`
  }

  return `${baseUrl}${routes[step][mode]}`
}

interface GetIndividualOfferUrlArgs {
  offerId?: number
  mode: OFFER_WIZARD_MODE
  step: INDIVIDUAL_OFFER_WIZARD_STEP_IDS
  isOnboarding?: boolean
}

export const getIndividualOfferUrl = ({
  offerId,
  mode,
  step,
  isOnboarding = false,
}: GetIndividualOfferUrlArgs) =>
  generatePath(
    getIndividualOfferPath({
      isCreation: offerId === undefined,
      mode,
      step,
      isOnboarding,
    }),
    { offerId: offerId?.toString() }
  )
