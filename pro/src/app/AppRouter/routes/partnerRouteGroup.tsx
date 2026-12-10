import { withUserPermissions } from '@/commons/auth/withUserPermissions'
import { PartnerLayout } from '@/layouts/PartnerLayout/PartnerLayout'

import type { CustomRouteGroup } from '../types'
import { mustBeOnboardedWithSelectedPartnerVenue } from '../utils'

export const partnerRouteGroup: CustomRouteGroup = {
  path: '',
  loader: withUserPermissions(mustBeOnboardedWithSelectedPartnerVenue),
  Component: PartnerLayout,
  children: [
    {
      path: 'accueil',
      loader: withUserPermissions(mustBeOnboardedWithSelectedPartnerVenue),
      lazy: () => import('@/pages/Homepage/Homepage'),
      handle: {
        title: 'Espace acteurs culturels',
      },
    },

    {
      lazy: () => import('@/pages/Desk/Desk'),
      loader: withUserPermissions(mustBeOnboardedWithSelectedPartnerVenue),
      path: '/guichet',
      handle: {
        title: 'Guichet',
      },
    },

    // -------------------------------------------------------------------------
    // Individual

    {
      path: 'offres',
      lazy: () => import('pages/IndividualOffers/old/OldIndividualOffers'),
      handle: {
        title: 'Offres individuelles',
      },
      disabledWithFeatureName: 'WIP_INDIVIDUAL_OFFERS_LIST_V2',
    },
    {
      path: 'offres',
      lazy: () => import('pages/IndividualOffers/IndividualOffers'),
      handle: {
        title: 'Offres individuelles',
      },
      featureName: 'WIP_INDIVIDUAL_OFFERS_LIST_V2',
    },
    {
      path: 'reservations',
      handle: {
        title: 'Réservations individuelles',
      },
      lazy: () => import('@/pages/IndividualBookings/IndividualBookings'),
    },

    // -------------------------------------------------------------------------
    // Collective

    {
      path: 'offres/collectives',
      handle: {
        title: 'Offres collectives',
      },
      lazy: () => import('@/pages/CollectiveOffers/CollectiveOffers'),
    },
  ],
}
