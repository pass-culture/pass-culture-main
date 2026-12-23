import { FullLayout } from '@/app/App/layouts/FullLayout/FullLayout'

import { OfferTypeScreen } from './OfferType/OfferType'
import styles from './OfferType.module.scss'

export const OfferType = (): JSX.Element => (
  <FullLayout
    showConnectedAs
    headerPropsOverride={{ showBackToPartnerSpaceButton: true }}
  >
    <div className={styles['container']}>
      <h1 className={styles['title']}>Créer une offre collective</h1>
      <OfferTypeScreen />
    </div>
  </FullLayout>
)

// Lazy-loaded by react-router
// ts-unused-exports:disable-next-line
export const Component = OfferType
