import {
  screen,
  waitFor,
  waitForElementToBeRemoved,
} from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'
import { SWRConfig } from 'swr'
import { axe } from 'vitest-axe'

import { api } from '@/apiClient/api'
import type {
  AggregatedRevenueModel,
  StatisticsModel,
  VenueListItemResponseModel,
} from '@/apiClient/v1'
import * as useAnalytics from '@/app/App/analytics/firebase'
import * as useActiveFeature from '@/commons/hooks/useActiveFeature'
import { defaultGetOffererResponseModel } from '@/commons/utils/factories/individualApiFactories'
import { statisticsFactory } from '@/commons/utils/factories/statisticsFactories'
import { sharedCurrentUserFactory } from '@/commons/utils/factories/storeFactories'
import { makeVenueListItemResponseModel } from '@/commons/utils/factories/venueFactories'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'

import { CancelablePromise } from 'apiClient/compat'
import { Component as Income } from './Income'
import { isCollectiveAndIndividualRevenue, isCollectiveRevenue } from './utils'

const MOCK_DATA: {
  selectedOffererId: number
  venues: VenueListItemResponseModel[]
} & StatisticsModel = {
  selectedOffererId: 100,
  venues: [
    makeVenueListItemResponseModel({
      id: 1,
      managingOfferer: {
        id: defaultGetOffererResponseModel.id,
        isClosed: false,
      },
      isPermanent: true,
      hasCreatedOffer: true,
    }),
    makeVenueListItemResponseModel({
      id: 2,
      managingOfferer: {
        id: defaultGetOffererResponseModel.id,
        isClosed: false,
      },
      isPermanent: true,
      hasCreatedOffer: true,
    }),
  ],
  ...statisticsFactory({
    emptyYear: '1994',
    individualRevenueOnlyYear: '1995',
    collectiveRevenueOnlyYear: '1996',
    collectiveAndIndividualRevenueYear: '1997',
    lastYear: '1997',
  }),
}

const LABELS = {
  error: /Erreur dans le chargement des données./,
  secondVenueSelector: /Nom public de la structure 2/,
  venuesSelectorError: /Vous devez sélectionner au moins un partenaire/,
  incomeResultsLabel: /Chiffre d’affaires total/,
  forecastIncomeResultLabel: /Chiffre d’affaires total prévisionnel/,
  emptyScreen: /Aucun remboursement n'a été effectué/,
  emptyYearScreen: /Vous n’avez aucune réservation sur cette période/,
  mandatoryHelper: /\* sont obligatoires/,
}

const user = sharedCurrentUserFactory()

const renderIncome = (
  venues: VenueListItemResponseModel[] = MOCK_DATA.venues
) => {
  return renderWithProviders(
    <SWRConfig
      value={{
        // Ensure a fresh, isolated cache per test run
        provider: () => new Map(),
        dedupingInterval: 0,
        revalidateOnFocus: false,
        revalidateOnReconnect: false,
        shouldRetryOnError: false,
      }}
    >
      <Income />
    </SWRConfig>,
    {
      user,
      storeOverrides: {
        user: {
          venues,
          currentUser: user,
          selectedAdminOfferer: {
            ...defaultGetOffererResponseModel,
          },
        },
      },
    }
  )
}

vi.mock('@/apiClient/api', () => ({
  api: {
    getStatistics: vi.fn(),
  },
}))

describe('Income', () => {
  describe('when the page first renders', () => {
    beforeEach(() => {
      vi.spyOn(useActiveFeature, 'useActiveFeature').mockReturnValue(false)
      vi.spyOn(useAnalytics, 'useAnalytics').mockImplementation(() => ({
        logEvent: vi.fn(),
      }))
    })

    it('should render without accessibility violations', async () => {
      const { container } = renderIncome([])

      expect(await axe(container)).toHaveNoViolations()
    })

    it('should display an empty screen if no venues were found', async () => {
      vi.spyOn(api, 'getStatistics').mockResolvedValue({
        incomeByYear: MOCK_DATA.incomeByYear,
      })
      renderIncome([])

      expect(await screen.findByText(LABELS.emptyScreen)).toBeInTheDocument()
    })

    it('should attempt to fetch income data with all venues and display a loading spinner meanwhile', async () => {
      vi.spyOn(api, 'getStatistics').mockImplementation(
        // Keep the fetch pending so the spinner stays mounted while we assert to avoid race conditions flakiness.
        () => new Promise(() => {})
      )

      renderIncome()

      expect(await screen.findByTestId('income-spinner')).toBeInTheDocument()
      expect(api.getStatistics).toHaveBeenNthCalledWith(1, {
        query: { venueIds: MOCK_DATA.venues.map((venue) => venue.id) },
      })
    })

    it('should display an error message if income couldnt be fetched', async () => {
      vi.spyOn(api, 'getStatistics').mockRejectedValue(new Error('error'))
      renderIncome()

      expect(await screen.findByText(LABELS.error)).toBeInTheDocument()
    })

    it('should display an empty screen if no income data was found', async () => {
      vi.spyOn(api, 'getStatistics').mockResolvedValue({ incomeByYear: {} })
      renderIncome()

      expect(await screen.findByText(LABELS.emptyScreen)).toBeInTheDocument()
    })

    it('should not display a venue selector, nor the mandatory input helper if there is only one venue', async () => {
      vi.spyOn(api, 'getStatistics').mockResolvedValue({
        incomeByYear: MOCK_DATA.incomeByYear,
      })
      renderIncome([MOCK_DATA.venues[0]])

      // This is a check to avoid a false positive by testing existence
      // of element to prove conjoined non-existence of another.
      const showIncomeButtons = await screen.findAllByRole('button', {
        name: /Afficher les revenus de l'année/,
      })
      expect(showIncomeButtons.length).toBeGreaterThan(0)

      expect(
        screen.queryByRole('button', {
          name: LABELS.secondVenueSelector,
        })
      ).not.toBeInTheDocument()

      expect(screen.queryByText(LABELS.mandatoryHelper)).not.toBeInTheDocument()
    })

    it('should display a set of year filters with the last year selected by default', async () => {
      vi.spyOn(api, 'getStatistics').mockResolvedValue({
        incomeByYear: MOCK_DATA.incomeByYear,
      })
      renderIncome()

      const years = Object.keys(MOCK_DATA.incomeByYear)

      const showIncomeButtons = await screen.findAllByRole('button', {
        name: /Afficher les revenus de l'année/,
      })
      expect(showIncomeButtons).toHaveLength(years.length)

      // Years are sorted in descending order, so the last/most recent year
      // is the first item of the list of filters.
      const mostRecentYear = years.sort(
        (a, b) => Number.parseInt(b, 10) - Number.parseInt(a, 10)
      )[0]
      expect(
        screen.getByRole('button', {
          name: `Afficher les revenus de l'année ${mostRecentYear}`,
        })
      ).toHaveAttribute('aria-current', 'true')
    })

    it('should auto-focus the last year filter if there is only one venue', async () => {
      vi.spyOn(api, 'getStatistics').mockResolvedValue({
        incomeByYear: MOCK_DATA.incomeByYear,
      })
      renderIncome([MOCK_DATA.venues[0]])

      const showIncomeButtons = await screen.findAllByRole('button', {
        name: /Afficher les revenus de l'année/,
      })
      expect(showIncomeButtons.length).toBeGreaterThan(0)

      const years = Object.keys(MOCK_DATA.incomeByYear)
      // Years are sorted in descending order, so the last/most recent year
      // is the first item of the list of filters.
      const mostRecentYear = years.sort(
        (a, b) => Number.parseInt(b, 10) - Number.parseInt(a, 10)
      )[0]
      expect(
        screen.getByRole('button', {
          name: `Afficher les revenus de l'année ${mostRecentYear}`,
        })
      ).toHaveFocus()
    })

    it('should display the income results', async () => {
      vi.spyOn(api, 'getStatistics').mockResolvedValue({
        incomeByYear: MOCK_DATA.incomeByYear,
      })
      renderIncome()

      const incomeResults = await screen.findAllByText(
        LABELS.incomeResultsLabel
      )
      expect(incomeResults.length).toBeGreaterThan(0)
    })
  })

  describe('when the user changes venue selection', () => {
    beforeEach(() => {
      vi.spyOn(useActiveFeature, 'useActiveFeature').mockReturnValue(false)
      vi.spyOn(useAnalytics, 'useAnalytics').mockImplementation(() => ({
        logEvent: vi.fn(),
      }))
    })

    it('should display an error if no venues are selected and avoid fetching income data', async () => {
      vi.spyOn(api, 'getStatistics').mockResolvedValue({
        incomeByYear: MOCK_DATA.incomeByYear,
      })

      renderIncome()

      expect(
        await screen.findByRole('button', {
          name: LABELS.secondVenueSelector,
        })
      ).toBeInTheDocument()

      const deleteVenueButtons = screen.getAllByRole('button', {
        name: /Supprimer/,
      })

      for (const button of deleteVenueButtons) {
        await userEvent.click(button)
      }

      expect(
        await screen.findByText(LABELS.venuesSelectorError)
      ).toBeInTheDocument()

      // It should not attempt to fetch income data if no venues are selected.
      expect(api.getStatistics).toHaveBeenCalledTimes(1)
    })

    it('should attempt to fetch income data with the selected venues', async () => {
      vi.spyOn(api, 'getStatistics').mockImplementation(
        () =>
          new CancelablePromise<StatisticsModel>((resolve) =>
            setTimeout(
              () => resolve({ incomeByYear: MOCK_DATA.incomeByYear }),
              500
            )
          )
      )

      renderIncome()

      expect(api.getStatistics).toHaveBeenCalledOnce()

      expect(
        await screen.findByRole('button', {
          name: LABELS.secondVenueSelector,
        })
      ).toBeInTheDocument()

      const deleteVenueButtons = screen.getAllByRole('button', {
        name: /Supprimer/,
      })
      const unselectedVenue = deleteVenueButtons[0]
      await userEvent.click(unselectedVenue)

      await waitForElementToBeRemoved(() =>
        screen.queryByTestId('income-spinner')
      )

      await waitFor(() => {
        expect(api.getStatistics).toHaveBeenNthCalledWith(2, {
          query: { venueIds: [2] },
        })
      })
    })
  })

  describe('when the user changes year selection', () => {
    beforeEach(() => {
      vi.spyOn(useActiveFeature, 'useActiveFeature').mockReturnValue(false)
      vi.spyOn(useAnalytics, 'useAnalytics').mockImplementation(() => ({
        logEvent: vi.fn(),
      }))
    })

    it('should display the income results for the selected year', async () => {
      vi.spyOn(api, 'getStatistics').mockResolvedValue({
        incomeByYear: MOCK_DATA.incomeByYear,
      })
      renderIncome()
      const toLocalEur = (number: number): string =>
        number.toLocaleString('fr-FR', { style: 'currency', currency: 'EUR' })

      await screen.findAllByText(LABELS.incomeResultsLabel)
      const yearsWithData = Object.keys(MOCK_DATA.incomeByYear).filter(
        (year) => Object.keys(MOCK_DATA.incomeByYear[year]).length > 0
      )

      for (const y of yearsWithData) {
        await userEvent.click(
          screen.getByRole('button', {
            name: `Afficher les revenus de l'année ${y}`,
          })
        )

        const income = MOCK_DATA.incomeByYear[y]
        const incomeTypes = Object.keys(
          income
        ) as (keyof AggregatedRevenueModel)[]
        for (const t of incomeTypes) {
          const incomeResults = income[t]
          if (incomeResults) {
            if (isCollectiveAndIndividualRevenue(incomeResults)) {
              expect(
                await screen.findByText(toLocalEur(incomeResults.total), {
                  collapseWhitespace: false,
                })
              ).toBeInTheDocument()
              expect(
                screen.getByText(toLocalEur(incomeResults.individual), {
                  collapseWhitespace: false,
                })
              ).toBeInTheDocument()
              expect(
                screen.getByText(toLocalEur(incomeResults.collective), {
                  collapseWhitespace: false,
                })
              ).toBeInTheDocument()
            } else if (isCollectiveRevenue(incomeResults)) {
              expect(
                await screen.findByText(toLocalEur(incomeResults.collective), {
                  collapseWhitespace: false,
                })
              ).toBeInTheDocument()
            } else {
              expect(
                await screen.findByText(toLocalEur(incomeResults.individual), {
                  collapseWhitespace: false,
                })
              ).toBeInTheDocument()
            }
          }
        }
      }
    })

    it('should display en empty screen if no data is available for the selected year', async () => {
      vi.spyOn(api, 'getStatistics').mockResolvedValue({
        incomeByYear: MOCK_DATA.incomeByYear,
      })
      renderIncome()

      await screen.findAllByText(LABELS.incomeResultsLabel)

      const emptyYear = Object.keys(MOCK_DATA.incomeByYear).find(
        (year) =>
          MOCK_DATA.incomeByYear[year].revenue === null &&
          MOCK_DATA.incomeByYear[year].expectedRevenue === null
      )
      await userEvent.click(
        screen.getByRole('button', {
          name: `Afficher les revenus de l'année ${emptyYear}`,
        })
      )

      expect(
        await screen.findByText(LABELS.emptyYearScreen)
      ).toBeInTheDocument()
    })

    it('should display previsionnal income only for current year', async () => {
      vi.spyOn(api, 'getStatistics').mockResolvedValue({
        incomeByYear: MOCK_DATA.incomeByYear,
      })

      renderIncome()

      await screen.findAllByText(LABELS.incomeResultsLabel)

      await userEvent.click(
        screen.getByRole('button', {
          name: `Afficher les revenus de l'année 1997`,
        })
      )

      expect(
        screen.getByText(LABELS.forecastIncomeResultLabel)
      ).toBeInTheDocument()

      await userEvent.click(
        screen.getByRole('button', {
          name: `Afficher les revenus de l'année 1996`,
        })
      )

      expect(
        screen.queryByText(LABELS.forecastIncomeResultLabel)
      ).not.toBeInTheDocument()
    })
  })

  it('should filter venues by selected offerer and sort alphabetically by publicName', async () => {
    const venues = [
      makeVenueListItemResponseModel({
        id: 1,
        name: 'B venue name',
        publicName: 'Boris Librairie',
      }),
      makeVenueListItemResponseModel({
        id: 2,
        name: 'A venue name',
        publicName: 'Arristide Librairie',
      }),
    ]

    renderIncome(venues)

    const selector = await screen.findByRole('button', {
      name: /Partenaire\(s\) sélectionné\(s\)/i,
    })

    await userEvent.click(selector)

    const checkbox = screen.getAllByRole('checkbox')

    const label1 = checkbox[0].closest('label')
    const label2 = checkbox[1].closest('label')

    expect(label1).toHaveTextContent('Arristide Librairie')
    expect(label2).toHaveTextContent('Boris Librairie')
  })
})
