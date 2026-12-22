import { IndividualOffersContainer } from 'pages/IndividualOffers/IndividualOffersContainer/IndividualOffersContainer'

import { HeadlineOfferContextProvider } from '@/commons/context/HeadlineOfferContext/HeadlineOfferContext'

import styles from './IndividualOffers.module.scss'

export const IndividualOffers = () => {
  return (
    <>
      <h1 className={styles['title']}>Offres individuelles</h1>
      <HeadlineOfferContextProvider>
        <IndividualOffersContainer />
      </HeadlineOfferContextProvider>
    </>
  )
}

// Lazy-loaded by react-router
// ts-unused-exports:disable-next-line
export const Component = IndividualOffers
