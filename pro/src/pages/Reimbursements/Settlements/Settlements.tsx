import { useCallback, useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router'
import useSWR from 'swr'

import { api } from '@/apiClient/api'
import type { getFinanceSettlementsData } from '@/apiClient/v1'
import {
  GET_OFFERER_BANK_ACCOUNTS_AND_ATTACHED_VENUES_QUERY_KEY,
  GET_SETTLEMENTS_QUERY_KEY,
} from '@/commons/config/swrQueryKeys'
import { useActiveStep } from '@/commons/hooks/useActiveStep'
import { useAppSelector } from '@/commons/hooks/useAppSelector'
import { useSnackBar } from '@/commons/hooks/useSnackBar'
import { ensureSelectedAdminOfferer } from '@/commons/store/user/selectors'
import {
  LOCAL_STORAGE_KEY,
  localStorageManager,
} from '@/commons/utils/localStorageManager'
import { Spinner } from '@/ui-kit/Spinner/Spinner'
import { getPanelId, getTabId } from '@/ui-kit/Tabs/Tabs'

import { TAB_NAMES } from '../components/ReimbursementsTabs/constants'
import { BannerReimbursementsInfo } from '../ReimbursementsInvoices/BannerReimbursementsInfo'
import { DEFAULT_INVOICES_FILTERS } from '../ReimbursementsInvoices/constants'
import { SettlementsFilters } from './components/SettlementsFilters/SettlementsFilters'
import { SettlementTable } from './components/SettlementTable/SettlementTable'

function extractFilters(
  urlParams: URLSearchParams
): Omit<getFinanceSettlementsData['query'], 'offererId'> {
  const bankAccountId = urlParams.get('bankAccountId')
  const nameSearch = urlParams.get('nameSearch')
  return {
    periodBeginningDate:
      urlParams.get('periodBeginningDate') ??
      DEFAULT_INVOICES_FILTERS.periodBeginningDate,
    periodEndingDate:
      urlParams.get('periodEndingDate') ??
      DEFAULT_INVOICES_FILTERS.periodEndingDate,
    ...(bankAccountId && { bankAccountId: Number(bankAccountId) }),
    ...(nameSearch && { nameSearch }),
  }
}

export const Settlements = (): JSX.Element => {
  const [searchParams, setSearchParams] = useSearchParams()
  const selectedAdminOfferer = useAppSelector(ensureSelectedAdminOfferer)
  const snackBar = useSnackBar()
  const offererId = selectedAdminOfferer?.id
  const activeStep = useActiveStep(TAB_NAMES)

  const [hideBanner, setHideBanner] = useState(
    localStorageManager.getItem(LOCAL_STORAGE_KEY.HIDE_FINANCE_BANNER) === '1'
  )

  useEffect(() => {
    if (searchParams.size === 0) {
      setSearchParams(DEFAULT_INVOICES_FILTERS)
    }
  }, [searchParams, setSearchParams])

  const handleResetFilters = useCallback(() => {
    setSearchParams(DEFAULT_INVOICES_FILTERS)
  }, [setSearchParams])

  const getOffererBankAccountsAndAttachedVenuesQuery = useSWR(
    offererId
      ? [GET_OFFERER_BANK_ACCOUNTS_AND_ATTACHED_VENUES_QUERY_KEY, offererId]
      : null,
    ([, selectedOffererId]) =>
      api.getOffererBankAccountsAndAttachedVenues({
        path: {
          offerer_id: selectedOffererId,
        },
      }),
    {
      onError: () =>
        snackBar.error(
          'Impossible de récupérer les informations relatives à vos comptes bancaires.'
        ),
    }
  )

  const {
    isLoading,
    data: { settlements, hasSettlement },
  } = useSWR(
    offererId && searchParams.size > 0
      ? [GET_SETTLEMENTS_QUERY_KEY, offererId, searchParams]
      : null,
    async () => {
      const result = await api.getSettlements({
        query: { offererId, ...extractFilters(searchParams) },
      })
      return result
    },
    {
      fallbackData: { settlements: [], hasSettlement: false },
    }
  )

  const isPageLoading =
    getOffererBankAccountsAndAttachedVenuesQuery.isLoading || isLoading

  const resultsRef = useRef<HTMLDivElement>(null)
  const hasShownResults = useRef(false)
  // A new search replaces the panel with the spinner: bring the focus back
  useEffect(() => {
    if (isPageLoading || searchParams.size === 0) {
      return
    }
    if (hasShownResults.current) {
      resultsRef.current?.focus()
    }
    hasShownResults.current = true
  }, [isPageLoading, searchParams])

  if (isPageLoading) {
    return <Spinner />
  }

  const bankAccounts =
    getOffererBankAccountsAndAttachedVenuesQuery.data?.bankAccounts ?? []

  const onCloseBanner = () => {
    localStorageManager.setItem(LOCAL_STORAGE_KEY.HIDE_FINANCE_BANNER, '1')
    setHideBanner(true)
  }

  return (
    <div
      id={getPanelId(activeStep)}
      role="tabpanel"
      aria-labelledby={getTabId(activeStep)}
    >
      {!hideBanner && <BannerReimbursementsInfo onClose={onCloseBanner} />}

      <SettlementsFilters
        bankAccounts={bankAccounts}
        onReset={handleResetFilters}
      />

      <div ref={resultsRef} tabIndex={-1}>
        <SettlementTable
          settlements={settlements}
          isLoading={isLoading}
          hasSettlement={hasSettlement}
          hasBankAccount={bankAccounts.length > 0}
          onFilterReset={handleResetFilters}
        />
      </div>
    </div>
  )
}

// Lazy-loaded by react-router
// ts-unused-exports:disable-next-line
export const Component = Settlements
