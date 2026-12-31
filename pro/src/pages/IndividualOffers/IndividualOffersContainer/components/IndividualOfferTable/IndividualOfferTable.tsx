import classNames from 'classnames'
import { GET_THING_OFFER_QUERY_KEY } from 'commons/config/swrQueryKeys'
import { useAppSelector } from 'commons/hooks/useAppSelector'
import { ensureSelectedPartnerVenue } from 'commons/store/user/selectors'
import { withVenueHelpers } from 'commons/utils/withVenueHelpers'
import strokeNoBooking from 'icons/stroke-no-booking.svg'
import { getIndividualOfferColumns } from 'pages/IndividualOffers/IndividualOffersContainer/components/IndividualOfferColumns/IndividualOfferColumns'
import { useState } from 'react'
import useSWR from 'swr'
import { Accordion } from 'ui-kit/Accordion/Accordion'
import { Table, TableVariant } from 'ui-kit/Table/Table'

import {
  type EventOfferResponseModel,
  type ListEventOffersResponseModel,
  type ListThingOffersResponseModel,
  OfferStatus,
  type ThingOfferResponseModel,
} from '@/apiClient/v1'
import { useActiveFeature } from '@/commons/hooks/useActiveFeature'

import styles from './IndividualOfferTable.module.scss'

export type IndividualOfferTableProps = {
  label: string
  isThing: boolean
  offerStatus: OfferStatus
  doApiCall: (
    cusror: string | null
  ) => Promise<ListThingOffersResponseModel | ListEventOffersResponseModel>
  searchButtonId: string
}

export const IndividualOfferTable = ({
  label,
  isThing,
  offerStatus,
  doApiCall,
  searchButtonId,
}: IndividualOfferTableProps): JSX.Element | null => {
  const isNFDEnabled = useActiveFeature('WIP_NFD')
  const selectedPartnerVenue = useAppSelector(ensureSelectedPartnerVenue)
  const isClosed = withVenueHelpers(selectedPartnerVenue).isClosed
  const [nextPageCursor, setNextPageCursor] = useState<string | null>(null)
  const [selectedOfferIds, setSelectedOfferIds] = useState<
    Set<string | number>
  >(new Set())
  const [loadedOffers, setLoadedOffers] = useState<
    ThingOfferResponseModel[] | EventOfferResponseModel[] | undefined
  >()

  const {
    data: offers,
    isLoading,
    mutate: mutateCurrentPage,
  } = useSWR(
    [GET_THING_OFFER_QUERY_KEY, isThing, offerStatus, nextPageCursor],
    () => doApiCall(nextPageCursor)
  )

  if (offers?.total === 0) {
    return null
  }

  return (
    <Accordion label={label} titleTag="h2">
      <Table
        className={classNames(styles['offers-table'], {
          [styles['things']]: isThing,
        })}
        title="Offres individuelles"
        a11ySummary="Chaque ligne correspond à une offre individuelle. Les colonnes présentent son nom, sa localisation, ses stocks, sa publication et ses réservations."
        columns={getIndividualOfferColumns({
          isThing: isThing,
          offerStatus: offerStatus,
          searchButtonId: searchButtonId,
          isNFDEnabled: isNFDEnabled,
          onOfferRemoved: async (offerId) => {
            setLoadedOffers((previous) =>
              previous?.filter((offer) => offer.id !== offerId)
            )
            setSelectedOfferIds(new Set())
            await mutateCurrentPage(
              (current) =>
                current && {
                  ...current,
                  offers: current.offers.filter(
                    (offer) => offer.id !== offerId
                  ),
                  total: Math.max(0, current.total - 1),
                },
              { revalidate: false }
            )
          },
          onOfferImageUploaded: async (offerId, url) => {
            setLoadedOffers((previous) =>
              previous?.map((offer) =>
                offer.id === offerId ? { ...offer, thumbUrl: url } : offer
              )
            )
            await mutateCurrentPage(
              (current) =>
                current && {
                  ...current,
                  offers: current.offers.map((offer) =>
                    offer.id === offerId ? { ...offer, thumbUrl: url } : offer
                  ),
                },
              { revalidate: false }
            )
          },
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
