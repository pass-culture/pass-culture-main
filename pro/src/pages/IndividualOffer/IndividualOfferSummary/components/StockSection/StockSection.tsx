import { useLocation } from 'react-router'
import useSWR from 'swr'

import { api } from '@/apiClient/api'
import type { GetIndividualOfferResponseModelV2 } from '@/apiClient/v1'
import { GET_STOCKS_EVENT_STATS_QUERY_KEY } from '@/commons/config/swrQueryKeys'
import {
  INDIVIDUAL_OFFER_WIZARD_STEP_IDS,
  OFFER_WIZARD_MODE,
} from '@/commons/core/Offers/constants'
import { getIndividualOfferUrl } from '@/commons/core/Offers/utils/getIndividualOfferUrl'
import { useAppSelector } from '@/commons/hooks/useAppSelector'
import { useSnackBar } from '@/commons/hooks/useSnackBar'
import { ensureSelectedPartnerVenue } from '@/commons/store/user/selectors'
import { getDepartmentCode } from '@/commons/utils/getDepartmentCode'
import { getStockWarningText } from '@/pages/IndividualOfferSummary/commons/getStockWarningText'
import { Spinner } from '@/ui-kit/Spinner/Spinner'
import { SummaryDescriptionList } from '@/ui-kit/SummaryLayout/SummaryDescriptionList'
import { SummarySection } from '@/ui-kit/SummaryLayout/SummarySection'

import { RecurrenceSection } from './RecurrenceSection/RecurrenceSection'
import styles from './StockSection.module.scss'

export interface StockSectionProps {
  offer: GetIndividualOfferResponseModelV2
  canBeDuo?: boolean
}

export const StockSection = ({ offer }: StockSectionProps): JSX.Element => {
  const selectedPartnerVenue = useAppSelector(ensureSelectedPartnerVenue)
  const { pathname } = useLocation()
  const isOnboarding = pathname.includes('onboarding')
  const snackBar = useSnackBar()

  const departmentCode = getDepartmentCode(offer, selectedPartnerVenue)
  const error =
    'Une erreur est survenue lors de la récupération des informations de votre stock'

  const getStocksEventStatsQuery = useSWR(
    offer.isEvent ? [GET_STOCKS_EVENT_STATS_QUERY_KEY, offer.id] : null,
    () => api.getStocksStats({ path: { offer_id: offer.id } }),
    {
      onError: () => snackBar.error(error),
    }
  )

  if (getStocksEventStatsQuery.isLoading) {
    return <Spinner />
  }

  const editLink = getIndividualOfferUrl({
    offerId: offer.id,
    step: INDIVIDUAL_OFFER_WIZARD_STEP_IDS.TIMETABLE,
    mode: OFFER_WIZARD_MODE.CREATION,
    isOnboarding,
  })

  const stockWarningText = getStockWarningText(offer)

  return (
    <SummarySection
      title="Horaires et stocks"
      editLink={editLink}
      aria-label="Modifier les stocks et prix"
      shouldShowDivider
    >
      {stockWarningText && (
        <SummaryDescriptionList
          className={styles['stock-section-warning']}
          descriptions={[{ text: stockWarningText }]}
        />
      )}

      <RecurrenceSection
        stocksStats={getStocksEventStatsQuery.data}
        departementCode={departmentCode}
      />
    </SummarySection>
  )
}
