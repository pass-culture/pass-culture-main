import { useAppSelector } from 'commons/hooks/useAppSelector'
import { ensureSelectedPartnerVenue } from 'commons/store/user/selectors'
import { withVenueHelpers } from 'commons/utils/withVenueHelpers'
import strokeNoBooking from 'icons/stroke-no-booking.svg'
import { getIndividualOfferColumns } from 'pages/IndividualOffers/IndividualOffersContainer/components/IndividualOfferColumns/IndividualOfferColumns'
import type { FormFilters } from 'pages/IndividualOffers/IndividualOffersContainer/components/IndividualOffersFilters/IndividualOffersFilters'
import { searchOffersQueryAndKey } from 'pages/IndividualOffers/IndividualOffersContainer/components/IndividualOfferTable/utils'
import type { SortTypes } from 'pages/IndividualOffers/IndividualOffersContainer/IndividualOffersContainer'
import { useState } from 'react'
import useSWR from 'swr'
import { Accordion } from 'ui-kit/Accordion/Accordion'
import { Table, TableVariant } from 'ui-kit/Table/Table'

import {
  type EventOfferResponseModel,
  OfferStatus,
  type ThingOfferResponseModel,
} from '@/apiClient/v1'
import { useActiveFeature } from '@/commons/hooks/useActiveFeature'

import { api } from 'apiClient/api'

export type IndividualOfferTableProps = {
  label: string
  isThing: boolean
  offerStatus: OfferStatus
  sortType: SortTypes
  searchButtonId: string
  searchFilters: FormFilters
  nameOrEan: string | null
}

export const IndividualOfferTable = ({
  nameOrEan,
  label,
  isThing,
  offerStatus,
  sortType,
  searchButtonId,
  searchFilters,
}: IndividualOfferTableProps): JSX.Element | null => {
  const isNFDEnabled = useActiveFeature('WIP_NFD')
  const selectedPartnerVenue = useAppSelector(ensureSelectedPartnerVenue)
  const isClosed = withVenueHelpers(selectedPartnerVenue).isClosed
  const [nextPageCursor, setNextPageCursor] = useState<
    string | undefined | null
  >(undefined)
  const [selectedOfferIds, setSelectedOfferIds] = useState<
    Set<string | number>
  >(new Set())
  const [loadedOffers, setLoadedOffers] = useState<
    ThingOfferResponseModel[] | EventOfferResponseModel[] | undefined
  >()

  // Identifies the search (everything but the pagination cursor) so that
  // the loaded pages are dropped whenever the search changes, even if the
  // new results are already in the SWR cache.
  const searchKey = searchOffersQueryAndKey({
    nameOrEan,
    venueId: selectedPartnerVenue?.id,
    isThing,
    sortType,
    status: offerStatus,
    searchFilters,
  }).key.join('|')
  const [previousSearchKey, setPreviousSearchKey] = useState(searchKey)

  if (searchKey !== previousSearchKey) {
    setLoadedOffers(undefined)
    setNextPageCursor(undefined)
    setPreviousSearchKey(searchKey)
  }

  const { key, query } = searchOffersQueryAndKey({
    nameOrEan,
    venueId: selectedPartnerVenue?.id,
    isThing,
    sortType,
    status: offerStatus,
    searchFilters,
    nextCursor: nextPageCursor,
  })
  const apiCall = isThing ? api.listThingOffers : api.listEventOffers
  const { data: offers, isLoading } = useSWR(key, () => apiCall(query))

  if (offers?.total === 0) {
    return null
  }

  return (
    <Accordion label={label} titleTag="h2">
      <Table
        title="Offres individuelles"
        a11ySummary="Chaque ligne correspond à une offre individuelle. Les colonnes présentent son nom, sa localisation, ses stocks, sa publication et ses réservations."
        columns={getIndividualOfferColumns({
          isThing: isThing,
          offerStatus: offerStatus,
          searchButtonId: searchButtonId,
          isNFDEnabled: isNFDEnabled,
        })}
        data={
          loadedOffers && loadedOffers.length > 0
            ? [...(loadedOffers ?? []), ...(offers?.offers ?? [])]
            : (offers?.offers ?? [])
        }
        isLoading={!loadedOffers && isLoading}
        isMoreLoading={!!loadedOffers && isLoading}
        variant={TableVariant.COLLAPSE}
        selectable={!isClosed}
        selectedIds={selectedOfferIds}
        onSelectionChange={(offers) =>
          setSelectedOfferIds(new Set(offers.map((r) => r.id)))
        }
        isRowSelectable={() =>
          offerStatus === OfferStatus.PENDING ||
          offerStatus === OfferStatus.REJECTED
        }
        noResult={{
          message: 'Aucune offre trouvée pour votre recherche',
          resetMessage: 'Afficher toutes les offres',
          onFilterReset: () => {
            //resetFilters(true),
          },
        }}
        noData={{
          hasNoData: offers?.offers?.length === 0,
          message: {
            icon: strokeNoBooking,
            title: 'Vous n’avez pas encore créé d’offre',
            subtitle: '',
          },
        }}
        loadMore={
          offers?.nextCursor
            ? () => {
                setLoadedOffers((prev) => [
                  ...(prev ?? []),
                  ...(offers?.offers ?? []),
                ])
                setNextPageCursor(offers?.nextCursor)
              }
            : undefined
        }
      ></Table>
    </Accordion>
  )
}
