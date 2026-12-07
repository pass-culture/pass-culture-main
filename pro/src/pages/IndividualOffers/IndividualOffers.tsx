import { IndividualOffersContainer } from 'pages/IndividualOffers/IndividualOffersContainer/IndividualOffersContainer'

import styles from './IndividualOffers.module.scss'

export const IndividualOffers = () => {
  return (
    <>
      <h1 className={styles['title']}>Offres individuelles</h1>
      <IndividualOffersContainer />
    </>
  )
}

// Lazy-loaded by react-router
// ts-unused-exports:disable-next-line
export const Component = IndividualOffers
