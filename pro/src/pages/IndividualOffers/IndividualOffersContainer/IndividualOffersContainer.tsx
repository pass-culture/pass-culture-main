import { useAppSelector } from 'commons/hooks/useAppSelector'
import { ensureSelectedPartnerVenue } from 'commons/store/user/selectors'
import { Button } from 'design-system/Button/Button'
import {
  ButtonColor,
  ButtonSize,
  ButtonVariant,
  IconPositionEnum,
} from 'design-system/Button/types'
import { SearchInput } from 'design-system/SearchInput/SearchInput'
import {
  type FormFilters,
  IndividualOffersFilters,
} from 'pages/IndividualOffers/IndividualOffersContainer/components/IndividualOffersFilters/IndividualOffersFilters'
import { ArchivedOffersTables } from 'pages/IndividualOffers/IndividualOffersContainer/components/IndividualOfferTable/ArchivedOffersTables'
import { PendingOffersTables } from 'pages/IndividualOffers/IndividualOffersContainer/components/IndividualOfferTable/PendingOffersTables'
import { PublishedOffersTables } from 'pages/IndividualOffers/IndividualOffersContainer/components/IndividualOfferTable/PublishedOffersTables'
import { countOffersQueryAndKey } from 'pages/IndividualOffers/IndividualOffersContainer/components/IndividualOfferTable/utils'
import { useId, useState } from 'react'
import useSWR, { type SWRResponse } from 'swr'
import { Tabs } from 'ui-kit/Tabs/Tabs'

import fullCheckIcon from '@/icons/full-check.svg'
import fullDownIcon from '@/icons/full-down.svg'
import fullMoreIcon from '@/icons/full-more.svg'
import fullUpIcon from '@/icons/full-up.svg'
import strokeFilterIcon from '@/icons/stroke-filter.svg'

import { api } from 'apiClient/api'
import type { OffersCountsResponseModel } from 'apiClient/v1'
import emptyImageSrc from './assets/EmptyTablet.png'
import styles from './IndividualOffersContainer.module.scss'

export type SortTypes = 'sort_desc' | 'sort_asc'
type OfferTypes = 'thing' | 'event'
type OfferStatuses = 'published' | 'pending' | 'archived'

function formatOffersCounts(
  countQuery: SWRResponse<OffersCountsResponseModel>,
  selectedTab: 'thing' | 'event'
) {
  const maybeThingsTotalCapped = `${countQuery.data?.things.totalIsCapped ? '+' : ''}`
  const thingsCountLabel = countQuery.data
    ? ` (${countQuery.data.things.total})${maybeThingsTotalCapped}`
    : ''
  const maybeEventTotalCapped = `${countQuery.data?.events.totalIsCapped ? '+' : ''}`
  const eventsCountLabel = countQuery.data
    ? ` (${countQuery.data.events.total})${maybeEventTotalCapped}`
    : ''

  const countsByStatus =
    selectedTab === 'thing'
      ? countQuery.data?.things.countByStatusGroup
      : countQuery.data?.events.countByStatusGroup

  const publishedCount = countsByStatus?.LIVE ? ` (${countsByStatus.LIVE})` : ''
  const pendingCount = countsByStatus?.AWAITING
    ? ` (${countsByStatus.AWAITING})`
    : ''
  const archivedCount = countsByStatus?.ARCHIVED
    ? ` (${countsByStatus.ARCHIVED})`
    : ''
  return {
    thingsCountLabel,
    eventsCountLabel,
    publishedCount,
    pendingCount,
    archivedCount,
  }
}

export const IndividualOffersContainer = (): JSX.Element => {
  const selectedPartnerVenue = useAppSelector(ensureSelectedPartnerVenue)

  const [selectedTab, setSelectedTab] = useState<OfferTypes>('thing')
  const [selectedStatus, setSelectedStatus] =
    useState<OfferStatuses>('published')
  const [selectedSort, setSelectedSort] = useState<SortTypes>('sort_asc')
  const [isDetailedModalOpen, setIsDetailedModalOpen] = useState(false)
  const [searchFilters, setSearchFilters] = useState<FormFilters>({
    physical: false,
    digital: false,
    manual: false,
    synchronized: false,
  })
  const [nameOrEan, setNameOrEan] = useState<string | null>(null)

  const searchButtonId = useId()
  const { query, key } = countOffersQueryAndKey({
    nameOrEan,
    isThing: selectedTab === 'thing',
    venueId: selectedPartnerVenue.id,
    searchFilters,
  })
  const countQuery = useSWR(key, () => api.getOffersCounts(query))

  if (
    !countQuery.isLoading &&
    countQuery?.data?.things.total === 0 &&
    countQuery?.data?.events.total === 0
  ) {
    return (
      <div className={styles['offers-table-no-offers']}>
        <img alt="" aria-hidden src={emptyImageSrc} />
        <p className={styles['offers-table-no-offers-text']}>
          Vous n'avez pas encore créé d'offre
        </p>
        <Button
          as="router-link"
          label="Créer une offre"
          to="/offre/individuelle/creation/description"
          icon={fullMoreIcon}
        />
      </div>
    )
  }

  const {
    thingsCountLabel,
    eventsCountLabel,
    publishedCount,
    pendingCount,
    archivedCount,
  } = formatOffersCounts(countQuery, selectedTab)

  const titleSortLabel =
    selectedSort === 'sort_desc' ? 'Trier : de Z à A' : 'Trier : de A à Z'
  const dateSortLabel =
    selectedSort === 'sort_desc'
      ? "Trier par : Plus anciennes d'abord"
      : "Trier par : Plus récentes d'abord"

  return (
    <div>
      <form
        className={styles['offers-table-search']}
        onSubmit={(e) => {
          e.preventDefault()
          e.stopPropagation()
          setNameOrEan(e.target.nameOrIsbn.value)
        }}
      >
        <div className={styles['offers-table-search-input-wrapper']}>
          <SearchInput label="Nom de l’offre ou EAN-13" name="nameOrIsbn" />
        </div>
        <Button type="submit" id={searchButtonId} label="Rechercher" />
      </form>

      <Tabs
        className={styles['offers-table-tabs']}
        navLabel="Catégorie des offres"
        onClick={setSelectedTab}
        selectedKey={selectedTab}
        items={[
          {
            label: `Biens${thingsCountLabel}`,
            key: 'thing',
          },
          {
            label: `Évènement${eventsCountLabel}`,
            key: `event`,
          },
        ]}
      />

      <div className={styles['offers-table-header']}>
        <div className={styles['offers-table-statuses']}>
          <Button
            label={`Publiées${publishedCount}`}
            color={
              selectedStatus === 'published'
                ? ButtonColor.BRAND
                : ButtonColor.NEUTRAL
            }
            variant={
              selectedStatus === 'published'
                ? ButtonVariant.SECONDARY
                : ButtonVariant.TERTIARY
            }
            size={ButtonSize.SMALL}
            icon={selectedStatus === 'published' ? fullCheckIcon : undefined}
            onClick={() => setSelectedStatus('published')}
            aria-pressed={selectedStatus === 'published'}
          />
          <Button
            label={`En attente${pendingCount}`}
            color={
              selectedStatus === 'pending'
                ? ButtonColor.BRAND
                : ButtonColor.NEUTRAL
            }
            variant={
              selectedStatus === 'pending'
                ? ButtonVariant.SECONDARY
                : ButtonVariant.TERTIARY
            }
            size={ButtonSize.SMALL}
            icon={selectedStatus === 'pending' ? fullCheckIcon : undefined}
            onClick={() => setSelectedStatus('pending')}
            aria-pressed={selectedStatus === 'pending'}
          />
          <Button
            label={`Archivées${archivedCount}`}
            color={
              selectedStatus === 'archived'
                ? ButtonColor.BRAND
                : ButtonColor.NEUTRAL
            }
            variant={
              selectedStatus === 'archived'
                ? ButtonVariant.SECONDARY
                : ButtonVariant.TERTIARY
            }
            size={ButtonSize.SMALL}
            icon={selectedStatus === 'archived' ? fullCheckIcon : undefined}
            onClick={() => setSelectedStatus('archived')}
            aria-pressed={selectedStatus === 'archived'}
          />
        </div>
        <div className={styles['offers-table-header-actions']}>
          <Button
            label={selectedTab === 'thing' ? titleSortLabel : dateSortLabel}
            color={ButtonColor.NEUTRAL}
            variant={ButtonVariant.SECONDARY}
            iconPosition={IconPositionEnum.RIGHT}
            icon={selectedSort === 'sort_desc' ? fullUpIcon : fullDownIcon}
            onClick={() =>
              setSelectedSort(
                selectedSort === 'sort_desc' ? 'sort_asc' : 'sort_desc'
              )
            }
          />
          <Button
            label="Filtrer"
            color={ButtonColor.NEUTRAL}
            variant={ButtonVariant.SECONDARY}
            iconPosition={IconPositionEnum.RIGHT}
            icon={strokeFilterIcon}
            onClick={() => setIsDetailedModalOpen(!isDetailedModalOpen)}
          />
        </div>
      </div>
      <div className={styles['offers-table-accordions']}>
        {!countQuery.isLoading &&
          countQuery.data &&
          selectedStatus === 'published' && (
            <PublishedOffersTables
              isThing={selectedTab === 'thing'}
              counts={countQuery.data}
              searchButtonId={searchButtonId}
              sortType={selectedSort}
              searchFilters={searchFilters}
              nameOrEan={nameOrEan}
            />
          )}
        {!countQuery.isLoading &&
          countQuery.data &&
          selectedStatus === 'pending' && (
            <PendingOffersTables
              isThing={selectedTab === 'thing'}
              counts={countQuery.data}
              searchButtonId={searchButtonId}
              searchFilters={searchFilters}
              sortType={selectedSort}
              nameOrEan={nameOrEan}
            />
          )}
        {!countQuery.isLoading &&
          countQuery.data &&
          selectedStatus === 'archived' && (
            <ArchivedOffersTables
              isThing={selectedTab === 'thing'}
              counts={countQuery.data}
              searchButtonId={searchButtonId}
              searchFilters={searchFilters}
              sortType={selectedSort}
              nameOrEan={nameOrEan}
            />
          )}
      </div>
      {isDetailedModalOpen && (
        <IndividualOffersFilters
          isThing={selectedTab === 'thing'}
          onClose={(filters?: FormFilters) => {
            if (filters) {
              setSearchFilters(filters)
            }
            setIsDetailedModalOpen(false)
          }}
          initialFilters={searchFilters}
        />
      )}
    </div>
  )
}
