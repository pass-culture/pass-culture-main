import { IndividualOffersContainer } from 'pages/IndividualOffers/IndividualOffersContainer/IndividualOffersContainer'

import styles from './IndividualOffers.module.scss'

export const IndividualOffers = () => {
  return (
    <>
      <h1 className={styles['title']}>Offres individuelles</h1>
      <IndividualOffersContainer
        categories={categoriesOptions}
        currentPageNumber={currentPageNumber}
        initialSearchFilters={apiFilters}
        isLoading={offersQuery.isLoading}
        offers={offersQuery.data}
        redirectWithSelectedFilters={redirectWithSelectedFilters}
        venueAddresses={venueAddresses}
      />
    </>
  )
}

// Lazy-loaded by react-router
// ts-unused-exports:disable-next-line
export const Component = IndividualOffers
