/* istanbul ignore file */

import { Outlet, useLocation } from 'react-router'

import { ContentLayout } from '@/app/App/layouts/ContentLayout/ContentLayout'
import { FullLayout } from '@/app/App/layouts/FullLayout/FullLayout'
import { HeadlineOfferContextProvider } from '@/commons/context/HeadlineOfferContext/HeadlineOfferContext'
import { IndividualOfferContextProvider } from '@/commons/context/IndividualOfferContext/IndividualOfferContext'
import { OFFER_WIZARD_MODE } from '@/commons/core/Offers/constants'
import { useOfferWizardMode } from '@/commons/hooks/useOfferWizardMode'

import styles from './IndividualOfferWizard.module.scss'

const IndividualOfferWizardConsumer = () => {
  const { pathname } = useLocation()
  const mode = useOfferWizardMode()

  const isOnboarding = pathname.includes('onboarding')

  if (isOnboarding || mode === OFFER_WIZARD_MODE.CREATION) {
    return (
      <FullLayout
        showConnectedAs
        headerPropsOverride={{ showBackToPartnerSpaceButton: !isOnboarding }}
      >
        <div className={styles['offer-creation-container']}>
          <Outlet />
        </div>
      </FullLayout>
    )
  }

  return (
    <ContentLayout>
      <Outlet />
    </ContentLayout>
  )
}

export const IndividualOfferWizard = () => {
  return (
    <IndividualOfferContextProvider>
      <HeadlineOfferContextProvider>
        <IndividualOfferWizardConsumer />
      </HeadlineOfferContextProvider>
    </IndividualOfferContextProvider>
  )
}

// Lazy-loaded by react-router
// ts-unused-exports:disable-next-line
export const Component = IndividualOfferWizard
