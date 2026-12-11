import { screen, waitFor } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'
import { generatePath } from 'react-router'
import { axe } from 'vitest-axe'

import { api } from '@/apiClient/api'
import { OfferStatus, type StockStatsResponseModel } from '@/apiClient/v1'
import {
  INDIVIDUAL_OFFER_WIZARD_STEP_IDS,
  OFFER_WIZARD_MODE,
} from '@/commons/core/Offers/constants'
import { getIndividualOfferPath } from '@/commons/core/Offers/utils/getIndividualOfferUrl'
import * as useSnackBar from '@/commons/hooks/useSnackBar'
import { getIndividualOfferFactory } from '@/commons/utils/factories/individualApiFactories'
import { makeGetVenueResponseModel } from '@/commons/utils/factories/venueFactories'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'

import { StockSection, type StockSectionProps } from './StockSection'

const summaryPath = getIndividualOfferPath({
  step: INDIVIDUAL_OFFER_WIZARD_STEP_IDS.SUMMARY,
  mode: OFFER_WIZARD_MODE.CREATION,
})
const timetablePath = getIndividualOfferPath({
  step: INDIVIDUAL_OFFER_WIZARD_STEP_IDS.TIMETABLE,
  mode: OFFER_WIZARD_MODE.CREATION,
})

const renderStockSection = (props: StockSectionProps) =>
  renderWithProviders(<StockSection {...props} />, {
    routes: [
      { path: summaryPath, element: <StockSection {...props} /> },
      {
        path: timetablePath,
        element: <div>Offer creation: page horaires</div>,
      },
    ],
    initialRouterEntries: [
      generatePath(summaryPath, { offerId: String(props.offer.id) }),
    ],
    storeOverrides: {
      user: { selectedPartnerVenue: makeGetVenueResponseModel({ id: 1 }) },
    },
  })

describe('Summary stock section', () => {
  describe('for a non-event offer', () => {
    it('should render without accessibility violations', async () => {
      const { container } = renderStockSection({
        offer: getIndividualOfferFactory({
          isEvent: false,
          status: OfferStatus.ACTIVE,
          hasStocks: true,
        }),
      })

      expect(await axe(container)).toHaveNoViolations()
    })

    it('should render the sold out warning and link to schedules', async () => {
      const offer = getIndividualOfferFactory({
        isEvent: false,
        status: OfferStatus.SOLD_OUT,
        hasStocks: true,
      })
      renderStockSection({ offer })

      expect(
        screen.getByRole('heading', { name: 'Horaires et stocks' })
      ).toBeInTheDocument()
      expect(screen.getByText('Votre stock est épuisé.')).toBeInTheDocument()

      await userEvent.click(
        screen.getByRole('link', { name: 'Modifier les stocks et prix' })
      )
      expect(
        screen.getByText('Offer creation: page horaires')
      ).toBeInTheDocument()
    })

    it('should render the expired warning', () => {
      const offer = getIndividualOfferFactory({
        isEvent: false,
        status: OfferStatus.EXPIRED,
        hasStocks: true,
      })
      renderStockSection({ offer })

      expect(screen.getByText('Votre stock est expiré.')).toBeInTheDocument()
    })

    it('should render the no stock warning', () => {
      const offer = getIndividualOfferFactory({
        isEvent: false,
        status: OfferStatus.SOLD_OUT,
        hasStocks: false,
      })
      renderStockSection({ offer })

      expect(
        screen.getByText('Vous n’avez aucun stock renseigné.')
      ).toBeInTheDocument()
    })
  })

  describe('for an event offer', () => {
    it('should render stock statistics and link to schedules', async () => {
      const stocksStats: StockStatsResponseModel = {
        stockCount: 2,
        remainingQuantity: 3,
      }
      vi.spyOn(api, 'getStocksStats').mockResolvedValueOnce(stocksStats)

      const offer = getIndividualOfferFactory({
        status: OfferStatus.ACTIVE,
        isEvent: true,
        hasStocks: true,
      })
      renderStockSection({ offer })

      expect(
        await screen.findByRole('heading', { name: 'Horaires et stocks' })
      ).toBeInTheDocument()
      expect(screen.getByText('Nombre de dates :')).toBeInTheDocument()
      expect(screen.getByText('2')).toBeInTheDocument()
      expect(screen.getByText('3 places')).toBeInTheDocument()

      await userEvent.click(
        screen.getByRole('link', { name: 'Modifier les stocks et prix' })
      )
      expect(
        screen.getByText('Offer creation: page horaires')
      ).toBeInTheDocument()
    })

    it('should display an error message when stock statistics fail', async () => {
      const snackBarError = vi.fn()
      const snackBarsImport = (await vi.importActual(
        '@/commons/hooks/useSnackBar'
      )) as ReturnType<typeof useSnackBar.useSnackBar>
      vi.spyOn(useSnackBar, 'useSnackBar').mockImplementation(() => ({
        ...snackBarsImport,
        error: snackBarError,
      }))
      vi.spyOn(api, 'getStocksStats').mockRejectedValueOnce(
        new Error('API Error')
      )

      const offer = getIndividualOfferFactory({
        status: OfferStatus.ACTIVE,
        isEvent: true,
        hasStocks: true,
      })
      renderStockSection({ offer })

      await waitFor(() => {
        expect(snackBarError).toHaveBeenCalledWith(
          'Une erreur est survenue lors de la récupération des informations de votre stock'
        )
      })

      vi.spyOn(useSnackBar, 'useSnackBar').mockRestore()
    })
  })
})
