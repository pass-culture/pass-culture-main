import { type SubmitEventHandler, useId, useRef, useState } from 'react'

import {
  type FilterConfigType,
  useStoredFilterConfig,
} from '@/components/OffersTableSearch/utils'
import { SearchInput } from '@/design-system/SearchInput/SearchInput'
import { Separator } from '@/design-system/Separator/Separator'
import { ButtonFilter } from '@/ui-kit/ButtonFilter/ButtonFilter'

import { OffersTableFilterBar } from '../OffersTableFilterBar/OffersTableFilterBar'
import styles from './OffersTableSearch.module.scss'

export type OffersTableSearchProps = {
  type: FilterConfigType
  onSubmit: SubmitEventHandler<HTMLFormElement>
  isDisabled: boolean
  hasActiveFilters: boolean
  nameInputProps: {
    label: string
    disabled: boolean
    onChange: (e: React.ChangeEvent<HTMLInputElement>) => void
    value: string
  }
  onResetFilters: () => void
  children: React.ReactNode
  searchButtonId?: string
}

export const OffersTableSearch = ({
  type,
  onSubmit,
  isDisabled,
  hasActiveFilters,
  nameInputProps,
  onResetFilters,
  children,
  searchButtonId,
}: OffersTableSearchProps) => {
  const { onFiltersToggle, filtersVisibility } = useStoredFilterConfig(type)
  const [isExpanded, setIsExpanded] = useState(filtersVisibility)
  const searchButtonRef = useRef<HTMLButtonElement>(null)

  const toggleFiltersVisibility = () => {
    const willBeExpanded = !isExpanded

    onFiltersToggle(willBeExpanded)
    setIsExpanded(willBeExpanded)
  }

  const collapseableFilterBarId = useId()

  return (
    <form onSubmit={onSubmit} className={styles['offers-table-search']}>
      <div className={styles['offers-table-search-name-and-toggle-row']}>
        <div className={styles['offers-table-search-input-wrapper']}>
          <SearchInput
            label={nameInputProps.label}
            disabled={nameInputProps.disabled}
            onChange={nameInputProps.onChange}
            value={nameInputProps.value}
            name="nameOrIsbn"
          />
        </div>
        <ButtonFilter
          isActive={hasActiveFilters}
          isOpen={isExpanded}
          onClick={toggleFiltersVisibility}
          aria-controls={collapseableFilterBarId}
          aria-expanded={isExpanded}
        >
          Filtrer
          {hasActiveFilters && (
            // TODO (igabriele, 2025-11-27): Check "Filtrer actifs" wording + accessibility.
            <span className={styles['visually-hidden']}>actifs</span>
          )}
        </ButtonFilter>
      </div>
      <OffersTableFilterBar
        id={collapseableFilterBarId}
        isDisabled={!hasActiveFilters}
        isHidden={!isExpanded}
        onReset={() => {
          onResetFilters()
          searchButtonRef.current?.focus()
        }}
      >
        {children}
      </OffersTableFilterBar>

      <Separator
        ref={searchButtonRef}
        className={styles['offers-table-search-separator']}
        button={{
          type: 'submit',
          disabled: isDisabled,
          id: searchButtonId,
          label: 'Rechercher',
        }}
      />
    </form>
  )
}
