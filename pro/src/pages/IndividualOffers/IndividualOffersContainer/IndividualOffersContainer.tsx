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
  DEFAULT_SEARCH_FILTERS,
  DEFAULT_SEARCH_FILTERS_AS_RECORD,
  type FormFilters,
  type FormFiltersAsRecord,
  IndividualOffersFilters,
} from 'pages/IndividualOffers/IndividualOffersContainer/components/IndividualOffersFilters/IndividualOffersFilters'
import { ArchivedOffersTables } from 'pages/IndividualOffers/IndividualOffersContainer/components/IndividualOfferTable/ArchivedOffersTables'
import { PendingOffersTables } from 'pages/IndividualOffers/IndividualOffersContainer/components/IndividualOfferTable/PendingOffersTables'
import { PublishedOffersTables } from 'pages/IndividualOffers/IndividualOffersContainer/components/IndividualOfferTable/PublishedOffersTables'
import { countOffersQueryAndKey } from 'pages/IndividualOffers/IndividualOffersContainer/components/IndividualOfferTable/utils'
import { useId, useRef, useState } from 'react'
import useSWR from 'swr'
import { Tabs } from 'ui-kit/Tabs/Tabs'

import { isEqual } from '@/commons/utils/isEqual'
import fullCheckIcon from '@/icons/full-check.svg'
import fullDownIcon from '@/icons/full-down.svg'
import fullMoreIcon from '@/icons/full-more.svg'
import fullUpIcon from '@/icons/full-up.svg'
import strokeFilterIcon from '@/icons/stroke-filter.svg'

import { api } from 'apiClient/api'
import type { OffersCountResponseModel } from 'apiClient/v1'
import emptyImageSrc from './assets/EmptyTablet.png'
import styles from './IndividualOffersContainer.module.scss'

export type SortTypes = 'sort_desc' | 'sort_asc'
type OfferTypes = 'thing' | 'event'
type OfferStatuses = 'published' | 'pending' | 'archived'

function formatOffersCounts(
  thingsCount: OffersCountResponseModel | null,
  eventsCount: OffersCountResponseModel | null,
  selectedTab: 'thing' | 'event'
) {
  const maybeThingsTotalCapped = `${thingsCount?.totalIsCapped ? '+' : ''}`
  const thingsCountLabel = thingsCount
    ? ` (${thingsCount.total})${maybeThingsTotalCapped}`
    : ''
  const maybeEventTotalCapped = `${eventsCount?.totalIsCapped ? '+' : ''}`
  const eventsCountLabel = eventsCount
    ? ` (${eventsCount.total})${maybeEventTotalCapped}`
    : ''

  const countsByStatus =
    selectedTab === 'thing'
      ? thingsCount?.countByStatusGroup
      : eventsCount?.countByStatusGroup

  const publishedCount =
    countsByStatus?.LIVE !== undefined ? ` (${countsByStatus.LIVE})` : ''
  const pendingCount =
    countsByStatus?.AWAITING !== undefined
      ? ` (${countsByStatus.AWAITING})`
      : ''
  const archivedCount =
    countsByStatus?.ARCHIVED !== undefined
      ? ` (${countsByStatus.ARCHIVED})`
      : ''
  const ariaOfferType = selectedTab === 'thing' ? 'biens' : 'évènements'
  const ariaPublishedCount =
    countsByStatus?.LIVE !== undefined
      ? `${countsByStatus.LIVE} ${ariaOfferType} publiés`
      : ''
  const ariaArchivedCount =
    countsByStatus?.ARCHIVED !== undefined
      ? `${countsByStatus.ARCHIVED} ${ariaOfferType} archivés`
      : ''
  const ariaPendingCount =
    countsByStatus?.AWAITING !== undefined
      ? `${countsByStatus.AWAITING} ${ariaOfferType} en attente`
      : ''

  return {
    thingsCountLabel,
    eventsCountLabel,
    publishedCount,
    pendingCount,
    archivedCount,
    ariaPublishedCount,
    ariaPendingCount,
    ariaArchivedCount,
  }
}

const countFiltersNumber = (filters: FormFiltersAsRecord): number => {
  return Object.keys(filters).reduce(
    (prev: number, currentFilterKey: string) => {
      if (
        !isEqual(
          DEFAULT_SEARCH_FILTERS_AS_RECORD[
            currentFilterKey as keyof FormFiltersAsRecord
          ],
          filters[currentFilterKey as keyof FormFiltersAsRecord]
        )
      ) {
        return ++prev
      }
      return prev
    },
    0
  )
}

export const IndividualOffersContainer = (): JSX.Element => {
  const selectedPartnerVenue = useAppSelector(ensureSelectedPartnerVenue)
  const filterButtonRef = useRef<HTMLButtonElement>(null)
  const [selectedTab, setSelectedTab] = useState<OfferTypes>('thing')
  const [selectedStatus, setSelectedStatus] =
    useState<OfferStatuses>('published')
  const [selectedSort, setSelectedSort] = useState<SortTypes>('sort_asc')
  const [isDetailedModalOpen, setIsDetailedModalOpen] = useState(false)
  const [searchFilters, setSearchFilters] = useState<FormFilters>(
    DEFAULT_SEARCH_FILTERS
  )
  const [thingsCount, setThingsCount] =
    useState<OffersCountResponseModel | null>(null)
  const [eventsCount, setEventsCount] =
    useState<OffersCountResponseModel | null>(null)
  const [initialThingsCount, setInitialThingsCount] =
    useState<OffersCountResponseModel | null>(null)
  const [initialEventsCount, setInitialEventsCount] =
    useState<OffersCountResponseModel | null>(null)
  const [nameOrEan, setNameOrEan] = useState<string | null>(null)

  const searchButtonId = useId()
  const { query, key } = countOffersQueryAndKey({
    nameOrEan,
    isThing: selectedTab === 'thing',
    venueId: selectedPartnerVenue.id,
    searchFilters,
  })
  const countQuery = useSWR(key, () => api.getOffersCounts(query))

  if (countQuery.data) {
    if (!initialThingsCount) {
      setInitialThingsCount(countQuery.data.things)
    }
    if (!initialEventsCount) {
      setInitialEventsCount(countQuery.data.events)
    }
    if (
      thingsCount === null ||
      (selectedTab === 'thing' && !isEqual(countQuery.data.things, thingsCount))
    ) {
      setThingsCount(countQuery.data.things)
    }
    if (
      eventsCount === null ||
      (selectedTab === 'event' && !isEqual(countQuery.data.events, eventsCount))
    ) {
      setEventsCount(countQuery.data.events)
    }
  }

  if (
    !countQuery.isLoading &&
    initialEventsCount?.total === 0 &&
    initialEventsCount?.total === 0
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
    ariaPublishedCount,
    ariaPendingCount,
    ariaArchivedCount,
  } = formatOffersCounts(thingsCount, eventsCount, selectedTab)

  const titleSortLabel =
    selectedSort === 'sort_desc' ? 'Trier : de Z à A' : 'Trier : de A à Z'
  const dateSortLabel =
    selectedSort === 'sort_desc'
      ? "Trier par : Plus anciennes d'abord"
      : "Trier par : Plus récentes d'abord"

  const resetToInitialFiltersAndSort = () => {
    setSelectedSort('sort_asc')
    setSearchFilters(DEFAULT_SEARCH_FILTERS)
    setThingsCount(null)
    setEventsCount(null)
  }

  return (
    <div>
      <output aria-live="polite" className={styles['visually-hidden']}>
        {!countQuery.isLoading && thingsCount && eventsCount && (
          <p>
            {thingsCount.total} biens et {eventsCount.total} évènements chargés.
            {ariaPublishedCount}
            {ariaArchivedCount}
            {ariaPendingCount}
          </p>
        )}
      </output>
      <form
        className={styles['offers-table-search']}
        onSubmit={(e) => {
          e.preventDefault()
          e.stopPropagation()
          setThingsCount(null)
          setEventsCount(null)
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
        onClick={(tab) => {
          resetToInitialFiltersAndSort()
          setSelectedTab(tab)
        }}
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
            iconAlt={
              selectedSort === 'sort_desc'
                ? 'Cliquez pour trier par ordre décroissant'
                : 'Cliquez pour trier par ordre croissant'
            }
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
            badgeAlt={
              countFiltersNumber(searchFilters as FormFiltersAsRecord)
                ? `${countFiltersNumber(searchFilters as FormFiltersAsRecord)} filtres actifs.`
                : ''
            }
            badge={
              countFiltersNumber(searchFilters as FormFiltersAsRecord)
                ? countFiltersNumber(
                    searchFilters as FormFiltersAsRecord
                  ).toString(10)
                : undefined
            }
            onClick={() => setIsDetailedModalOpen(!isDetailedModalOpen)}
            ref={filterButtonRef}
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
            requestAnimationFrame(() => {
              filterButtonRef.current?.focus()
            })
          }}
          initialFilters={searchFilters}
        />
      )}
    </div>
  )
}
