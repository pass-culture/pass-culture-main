import { withUserPermissions } from '@/commons/auth/withUserPermissions'

import type { CustomRouteGroupChild } from './types'
import { mustBeAuthenticated } from './utils'

export const routesSignupJourney: CustomRouteGroupChild[] = [
  {
    lazy: () => import('@/pages/SignupJourney/Offerer/Offerer'),
    loader: withUserPermissions(mustBeAuthenticated),
    path: 'recherche',
    handle: {
      title: 'Structure - Parcours d’inscription',
    },
  },
  {
    lazy: () => import('@/pages/SignupJourney/Offerers/Offerers'),
    loader: withUserPermissions(mustBeAuthenticated),
    path: 'rattachement',
    handle: {
      title: 'Rattachement à une structure - Parcours d’inscription',
    },
  },
  {
    lazy: () =>
      import('@/pages/SignupJourney/ConfirmedAttachment/ConfirmedAttachment'),
    loader: withUserPermissions(mustBeAuthenticated),
    path: 'rattachement/confirmation-rattachement',
    handle: {
      title:
        'Confirmation rattachement à une structure - Parcours d’inscription',
    },
  },
  {
    lazy: () =>
      import('@/pages/SignupJourney/Authentication/OffererAuthentication'),
    loader: withUserPermissions(mustBeAuthenticated),
    path: 'identification',
    handle: {
      title: 'Identification - Parcours d’inscription',
    },
  },
  {
    lazy: () => import('@/pages/SignupJourney/Activity/Activity'),
    loader: withUserPermissions(mustBeAuthenticated),
    path: 'activite',
    handle: {
      title: 'Activité - Parcours d’inscription',
    },
  },
  {
    lazy: () => import('@/pages/SignupJourney/Documents/Documents'),
    loader: withUserPermissions(mustBeAuthenticated),
    path: 'documents',
    handle: {
      title: 'Justificatifs - Parcours d’inscription',
    },
    featureName: 'WIP_ENABLE_SIGNUP_DOCS_UPLOAD',
  },
  {
    lazy: () => import('@/pages/SignupJourney/Validation/Validation'),
    loader: withUserPermissions(mustBeAuthenticated),
    path: 'confirmation',
    handle: {
      title: 'Validation - Parcours d’inscription',
    },
  },
]
