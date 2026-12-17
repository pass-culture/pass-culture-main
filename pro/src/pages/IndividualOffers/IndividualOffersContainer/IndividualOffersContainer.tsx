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

const formatCount = (count?: number, totalIsCapped = false) => {
  if (count === undefined) {
    return ''
  }
  const cappedSuffix = totalIsCapped ? '+' : ''
  return ` (${count}${cappedSuffix})`
}

const formatAriaCount = (
  count: number | undefined,
  offerType: string,
  status: string
) => (count === undefined ? '' : `${count} ${offerType} ${status}`)

function formatOffersCounts(
  thingsCount: OffersCountResponseModel | undefined,
  eventsCount: OffersCountResponseModel | undefined,
  selectedTab: 'thing' | 'event'
) {
  const countsByStatus =
    selectedTab === 'thing'
      ? thingsCount?.countByStatusGroup
      : eventsCount?.countByStatusGroup
  const ariaOfferType = selectedTab === 'thing' ? 'biens' : 'évènements'

  return {
    thingsCountLabel: formatCount(
      thingsCount?.total,
      thingsCount?.totalIsCapped
    ),
    eventsCountLabel: formatCount(
      eventsCount?.total,
      eventsCount?.totalIsCapped
    ),
    publishedCount: formatCount(countsByStatus?.LIVE),
    pendingCount: formatCount(countsByStatus?.AWAITING),
    archivedCount: formatCount(countsByStatus?.ARCHIVED),
    ariaPublishedCount: formatAriaCount(
      countsByStatus?.LIVE,
      ariaOfferType,
      'publiés'
    ),
    ariaPendingCount: formatAriaCount(
      countsByStatus?.AWAITING,
      ariaOfferType,
      'en attente'
    ),
    ariaArchivedCount: formatAriaCount(
      countsByStatus?.ARCHIVED,
      ariaOfferType,
      'archivés'
    ),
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
  const [nameOrEan, setNameOrEan] = useState<string | null>(null)

  const searchButtonId = useId()
  const venueId = selectedPartnerVenue.id
  const { query, key } = countOffersQueryAndKey({
    nameOrEan,
    isThing: selectedTab === 'thing',
    venueId,
    searchFilters,
  })
  const countQuery = useSWR(key, () => api.getOffersCounts(query))

  // Counts with the default filters (and the current search): they are shown
  // on the tab that is not selected. `isThing` has no effect on the request
  // without filters, so it is fixed to share the SWR key with the other counts.
  const { query: defaultFiltersQuery, key: defaultFiltersKey } =
    countOffersQueryAndKey({
      nameOrEan,
      isThing: true,
      venueId,
      searchFilters: DEFAULT_SEARCH_FILTERS,
    })
  const defaultFiltersCountQuery = useSWR(defaultFiltersKey, () =>
    api.getOffersCounts(defaultFiltersQuery)
  )

  // Counts without any filter nor search, to know if the venue has offers.
  const { query: unfilteredQuery, key: unfilteredKey } = countOffersQueryAndKey(
    {
      nameOrEan: null,
      isThing: true,
      venueId,
      searchFilters: DEFAULT_SEARCH_FILTERS,
    }
  )
  const unfilteredCountQuery = useSWR(unfilteredKey, () =>
    api.getOffersCounts(unfilteredQuery)
  )

  const thingsCount =
    selectedTab === 'thing'
      ? countQuery.data?.things
      : defaultFiltersCountQuery.data?.things
  const eventsCount =
    selectedTab === 'event'
      ? countQuery.data?.events
      : defaultFiltersCountQuery.data?.events

  if (
    !unfilteredCountQuery.isLoading &&
    unfilteredCountQuery.data?.things.total === 0 &&
    unfilteredCountQuery.data?.events.total === 0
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

  const ariaStatusCounts = [
    ariaPublishedCount,
    ariaArchivedCount,
    ariaPendingCount,
  ]
    .filter(Boolean)
    .join(', ')

  const activeFiltersCount = countFiltersNumber(
    searchFilters as FormFiltersAsRecord
  )

  const resetToInitialFiltersAndSort = () => {
    setSelectedSort('sort_asc')
    setSearchFilters(DEFAULT_SEARCH_FILTERS)
  }

  return (
    <div>
      <output aria-live="polite" className={styles['visually-hidden']}>
        {!countQuery.isLoading && thingsCount && eventsCount && (
          <p>
            {thingsCount.total} biens et {eventsCount.total} évènements chargés.
            {ariaStatusCounts && ` ${ariaStatusCounts}.`}
          </p>
        )}
      </output>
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
              activeFiltersCount ? `${activeFiltersCount} filtres actifs.` : ''
            }
            badge={
              activeFiltersCount ? activeFiltersCount.toString(10) : undefined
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
