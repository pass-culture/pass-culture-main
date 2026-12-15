import { useAppSelector } from 'commons/hooks/useAppSelector'
import { ensureSelectedPartnerVenue } from 'commons/store/user/selectors'
import { EmptyIndividualOffersContainer } from 'pages/IndividualOffers/IndividualOffersContainer/components/EmptyIndividualOffersContainer/EmptyIndividualOffersContainer'
import type { FormFilters } from 'pages/IndividualOffers/IndividualOffersContainer/components/IndividualOffersFilters/IndividualOffersFilters'
import { searchOffersQueryAndKey } from 'pages/IndividualOffers/IndividualOffersContainer/components/IndividualOfferTable/utils'
import type { SortTypes } from 'pages/IndividualOffers/IndividualOffersContainer/IndividualOffersContainer'
import useSWR from 'swr'

import { api } from 'apiClient/api'
import { OfferStatus, type OffersCountsResponseModel } from 'apiClient/v1'
import archivedImage from '../../assets/EmptyDigitalWindow.png'
import { IndividualOfferTable } from './IndividualOfferTable'

type PublishedIndividualOffersContainerProps = {
  isThing: boolean
  counts: OffersCountsResponseModel
  searchButtonId: string
  sortType: SortTypes
  searchFilters: FormFilters
  nameOrEan: string | null
}

export const ArchivedOffersTables = ({
  isThing,
  counts,
  searchButtonId,
  sortType,
  searchFilters,
  nameOrEan,
}: PublishedIndividualOffersContainerProps): JSX.Element => {
  const selectedPartnerVenue = useAppSelector(ensureSelectedPartnerVenue)

  const apiCall = isThing ? api.listThingOffers : api.listEventOffers

  const { query: expiredQuery, key: expiredKey } = searchOffersQueryAndKey({
    nameOrEan,
    venueId: selectedPartnerVenue.id,
    isThing,
    sortType,
    status: OfferStatus.EXPIRED,
    searchFilters,
  })
  const { data: initialExpliredOffers } = useSWR(expiredKey, () =>
    apiCall(expiredQuery)
  )

  const { query: inactiveQuery, key: inactiveKey } = searchOffersQueryAndKey({
    nameOrEan,
    venueId: selectedPartnerVenue.id,
    isThing,
    sortType,
    status: OfferStatus.INACTIVE,
    searchFilters,
  })
  const { data: initialInactiveOffers } = useSWR(inactiveKey, () =>
    apiCall(inactiveQuery)
  )

  const { query: rejectedQuery, key: rejectedKey } = searchOffersQueryAndKey({
    nameOrEan,
    venueId: selectedPartnerVenue.id,
    isThing,
    sortType,
    status: OfferStatus.REJECTED,
    searchFilters,
  })
  const { data: initialRejectedtOffers } = useSWR(rejectedKey, () =>
    apiCall(rejectedQuery)
  )

  if (
    (isThing && counts.things.total === 0) ||
    (!isThing && counts.events.total === 0) ||
    (initialExpliredOffers?.total === 0 &&
      initialInactiveOffers?.total === 0 &&
      initialRejectedtOffers?.total === 0)
  ) {
    return (
      <EmptyIndividualOffersContainer
        imgSrc={archivedImage}
        offerStatus={OfferStatus.INACTIVE}
      />
    )
  }

  return (
    <>
      <IndividualOfferTable
        key={`${selectedPartnerVenue.id}-${OfferStatus.EXPIRED}-${isThing}`}
        isThing={isThing}
        offerStatus={OfferStatus.EXPIRED}
        label="Offres expirées"
        searchButtonId={searchButtonId}
        searchFilters={searchFilters}
        sortType={sortType}
        nameOrEan={nameOrEan}
      />

      <IndividualOfferTable
        key={`${selectedPartnerVenue.id}-${OfferStatus.INACTIVE}-${isThing}`}
        isThing={isThing}
        offerStatus={OfferStatus.INACTIVE}
        label="Offres désactivées"
        searchButtonId={searchButtonId}
        searchFilters={searchFilters}
        sortType={sortType}
        nameOrEan={nameOrEan}
      />

      <IndividualOfferTable
        key={`${selectedPartnerVenue.id}-${OfferStatus.REJECTED}-${isThing}`}
        isThing={isThing}
        offerStatus={OfferStatus.REJECTED}
        label="Offres non conformes"
        searchButtonId={searchButtonId}
        searchFilters={searchFilters}
        sortType={sortType}
        nameOrEan={nameOrEan}
      />
    </>
  )
}
