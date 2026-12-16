import { screen } from '@testing-library/react'
import { Route, Routes } from 'react-router'
import { axe } from 'vitest-axe'
import createFetchMock from 'vitest-fetch-mock'

import { sharedCurrentUserFactory } from '@/commons/utils/factories/storeFactories'
import { noop } from '@/commons/utils/noop'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'
import { SnackBarContainer } from '@/components/SnackBarContainer/SnackBarContainer'

import {
  DEFAULT_ACTIVITY_VALUES,
  DEFAULT_ADDRESS_FORM_VALUES,
  DEFAULT_DOCUMENTS_PAYLOAD,
  DEFAULT_OFFERER_FORM_VALUES,
} from './constants'
import { Component as SignupJourney } from './SignupJourney'
import {
  type Offerer,
  SignupJourneyContext,
  type SignupJourneyContextValues,
} from './SignupJourneyContext'

const fetchMock = createFetchMock(vi)
fetchMock.enableMocks()

const renderOffererAuthenticationScreen = (
  contextValue: SignupJourneyContextValues,
  initialRoute = '/inscription/structure/recherche'
) => {
  return renderWithProviders(
    <>
      <SignupJourneyContext.Provider value={contextValue}>
        <Routes>
          <Route
            path="/inscription/structure/recherche"
            element={<div>Offerer screen</div>}
          />
          <Route
            path="/inscription/structure/identification"
            element={<div>Identification screen</div>}
          />
        </Routes>
        <SignupJourney />
      </SignupJourneyContext.Provider>
      <SnackBarContainer />
    </>,
    {
      user: sharedCurrentUserFactory(),
      initialRouterEntries: [initialRoute],
    }
  )
}

describe('SignupJourney', () => {
  let contextValue: SignupJourneyContextValues
  let offerer: Offerer
  beforeEach(() => {
    offerer = {
      ...DEFAULT_OFFERER_FORM_VALUES,
      siret: '123 456 789 33333',
      name: 'Test name',
      street: '3 Rue de Valois',
      city: 'Paris',
      latitude: 0,
      longitude: 0,
      postalCode: '75001',
      publicName: '',
      isOpenToPublic: 'true',
    }
    contextValue = {
      setActivity: () => {},
      activity: DEFAULT_ACTIVITY_VALUES,
      offerer,
      setOfferer: () => {},
      initialAddress: DEFAULT_ADDRESS_FORM_VALUES,
      setInitialAddress: noop,
      documentsPayload: DEFAULT_DOCUMENTS_PAYLOAD,
      addFiles: noop,
    }
  })
  it('should render without accessibility violations', async () => {
    const { container } = renderOffererAuthenticationScreen(
      contextValue,
      '/inscription/structure/identification'
    )

    expect(await axe(container)).toHaveNoViolations()
  })

  it('should redirect to offerer screen if there is no offerer siret', () => {
    contextValue.offerer = DEFAULT_OFFERER_FORM_VALUES
    renderOffererAuthenticationScreen(
      contextValue,
      '/inscription/structure/identification'
    )
    expect(screen.queryByText('Identification')).not.toBeInTheDocument()
    expect(screen.getByText('Offerer screen')).toBeInTheDocument()
  })

  it('should redirect to offerer screen if there is no offerer siren', () => {
    contextValue.offerer = {
      ...DEFAULT_OFFERER_FORM_VALUES,
      siret: '12345678933333',
      siren: '',
    }
    renderOffererAuthenticationScreen(
      contextValue,
      '/inscription/structure/identification'
    )
    expect(screen.queryByText('Identification')).not.toBeInTheDocument()
    expect(screen.getByText('Offerer screen')).toBeInTheDocument()
  })

  it('should not redirect to offerer screen on offerer screen', () => {
    contextValue.offerer = {
      ...DEFAULT_OFFERER_FORM_VALUES,
      siret: '',
      siren: '',
    }
    renderOffererAuthenticationScreen(contextValue)
    expect(screen.queryByText('Identification')).not.toBeInTheDocument()
    expect(screen.getByText('Offerer screen')).toBeInTheDocument()
  })
})
