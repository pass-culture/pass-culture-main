import { Button } from 'design-system/Button/Button'
import {
  ButtonColor,
  ButtonSize,
  ButtonVariant,
  IconPositionEnum,
} from 'design-system/Button/types'
import { SearchInput } from 'design-system/SearchInput/SearchInput'
import { type ChangeEvent, type SubmitEvent, useId, useState } from 'react'
import { Accordion } from 'ui-kit/Accordion/Accordion'
import { Tabs } from 'ui-kit/Tabs/Tabs'

import type { ListOffersOfferResponseModel } from '@/apiClient/v1'
import {
  DEFAULT_PAGE,
  NUMBER_OF_OFFERS_PER_PAGE,
} from '@/commons/core/Offers/constants'
import { hasSearchFilters } from '@/commons/core/Offers/utils/hasSearchFilters'
import type { Audience } from '@/commons/core/shared/types'
import type { SelectOption } from '@/commons/custom_types/form'
import { useStoredFilterConfig } from '@/components/OffersTableSearch/utils'
import fullCheckIcon from '@/icons/full-check.svg'
import fullDownIcon from '@/icons/full-down.svg'
import fullUpIcon from '@/icons/full-up.svg'
import strokeFilterIcon from '@/icons/stroke-filter.svg'

import type { IndividualOffersFilters } from '../common/types'
import styles from './IndividualOffersContainer.module.scss'

export type IndividualOffersContainerProps = {
  currentPageNumber: number
  isLoading: boolean
  initialSearchFilters: IndividualOffersFilters
  redirectWithSelectedFilters: (
    filters: Partial<IndividualOffersFilters> & {
      audience?: Audience
    }
  ) => void
  venueAddresses: SelectOption<number>[]
  categories?: SelectOption[]
  offers?: ListOffersOfferResponseModel[]
}

type SortTypes = 'title_desc' | 'title_asc'
type OfferTypes = 'thing' | 'event'
type OfferStatuses = 'published' | 'waiting' | 'archived'

export const IndividualOffersContainer = ({
  currentPageNumber,
  isLoading,
  initialSearchFilters,
  redirectWithSelectedFilters,
  offers = [],
}: IndividualOffersContainerProps): JSX.Element => {
  const { onApplyFilters } = useStoredFilterConfig('individual')
  const [selectedTab, setSelectedTab] = useState<OfferTypes>('thing')
  const [selectedStatus, setSelectedStatus] =
    useState<OfferStatuses>('published')
  const [selectedSort, setSelectedSort] = useState<SortTypes>('title_desc')
  const [selectedFilters, setSelectedFilters] = useState(initialSearchFilters)

  const searchButtonId = useId()

  const currentPageOffersSubset = offers.slice(
    (currentPageNumber - 1) * NUMBER_OF_OFFERS_PER_PAGE,
    currentPageNumber * NUMBER_OF_OFFERS_PER_PAGE
  )

  const hasOffers = currentPageOffersSubset.length > 0

  const hasFilters = hasSearchFilters({
    searchFilters: initialSearchFilters,
    ignore: ['nameOrIsbn', 'venueId'],
  })
  const hasFiltersOrNameSearch = hasFilters || !!initialSearchFilters.nameOrIsbn

  const userHasNoOffers = !isLoading && !hasOffers && !hasFiltersOrNameSearch

  const applySelectedFiltersAndRedirect = (
    filters: Partial<IndividualOffersFilters> & {
      audience?: Audience
    }
  ) => {
    redirectWithSelectedFilters(filters)
  }

  const applyFilters = (filters: IndividualOffersFilters) => {
    onApplyFilters(filters)
    applySelectedFiltersAndRedirect({ ...filters, page: DEFAULT_PAGE })
  }

  /* Filter form */
  const updateSearchFilters = (patch: Partial<IndividualOffersFilters>) => {
    setSelectedFilters((prev) => ({ ...prev, ...patch }))
  }

  const handleNameChange = (event: ChangeEvent<HTMLInputElement>) => {
    const value = event.currentTarget.value
    updateSearchFilters({
      nameOrIsbn: value === '' ? undefined : value,
    })
  }

  const requestFilteredOffers = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault()
    applyFilters(selectedFilters)
  }
  /* filter form */

  return (
    <div>
      <form
        onSubmit={requestFilteredOffers}
        className={styles['offers-table-search']}
      >
        <div className={styles['offers-table-search-input-wrapper']}>
          <SearchInput
            label="Nom de l’offre ou EAN-13"
            disabled={userHasNoOffers}
            onChange={handleNameChange}
            value={selectedFilters.nameOrIsbn ?? ''}
            name="nameOrIsbn"
          />
        </div>
        <Button
          type="submit"
          disabled={userHasNoOffers}
          id={searchButtonId}
          label="Rechercher"
        />
      </form>

      <Tabs
        className={styles['offers-table-tabs']}
        navLabel="Catégorie des offres"
        type="tabs"
        onClick={setSelectedTab}
        selectedKey={selectedTab}
        items={[
          {
            label: 'Biens',
            key: 'thing',
          },
          {
            label: 'Évènement',
            key: 'event',
          },
        ]}
      />

      <div className={styles['offers-table-header']}>
        <div className={styles['offers-table-statuses']}>
          <Button
            label="Publiées"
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
          />
          <Button
            label="En attente"
            color={
              selectedStatus === 'waiting'
                ? ButtonColor.BRAND
                : ButtonColor.NEUTRAL
            }
            variant={
              selectedStatus === 'waiting'
                ? ButtonVariant.SECONDARY
                : ButtonVariant.TERTIARY
            }
            size={ButtonSize.SMALL}
            icon={selectedStatus === 'waiting' ? fullCheckIcon : undefined}
            onClick={() => setSelectedStatus('waiting')}
          />
          <Button
            label="Archivées"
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
          />
        </div>
        {/*<Tabs
          navLabel="Status des offres"
          type="tabs"
          onClick={setSelectedStatus}
          selectedKey={selectedStatus}
          items={[
            {
              label: 'Publiées',
              key: 'published',
            },
            {
              label: 'En attente',
              key: 'waiting',
            },
            {
              label: 'Archivées',
              key: 'archived',
            },
          ]}
        />*/}
        <div className={styles['offers-table-header-actions']}>
          <Button
            label="Trier de A à Z"
            color={ButtonColor.NEUTRAL}
            variant={ButtonVariant.SECONDARY}
            iconPosition={IconPositionEnum.RIGHT}
            icon={selectedSort === 'title_desc' ? fullDownIcon : fullUpIcon}
            onClick={() =>
              setSelectedSort(
                selectedSort === 'title_desc' ? 'title_asc' : 'title_desc'
              )
            }
          />
          <Button
            label="Filtrer"
            color={ButtonColor.NEUTRAL}
            variant={ButtonVariant.SECONDARY}
            iconPosition={IconPositionEnum.RIGHT}
            icon={strokeFilterIcon}
            onClick={() =>
              setSelectedSort(
                selectedSort === 'title_desc' ? 'title_asc' : 'title_desc'
              )
            }
          />
        </div>
      </div>
      <div className={styles['offers-table-accordions']}>
        <Accordion label="Offres épuisées">Mes offres épuisées</Accordion>
        <Accordion label="Offres actives">Mes offres actives</Accordion>
      </div>
    </div>
  )
}
