import { screen } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'

import { api } from '@/apiClient/api'
import * as useAnalytics from '@/app/App/analytics/firebase'
import { Events } from '@/commons/core/FirebaseEvents/constants'
import { sharedCurrentUserFactory } from '@/commons/utils/factories/storeFactories'
import { noop } from '@/commons/utils/noop'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'

import {
  DEFAULT_ACTIVITY_VALUES,
  DEFAULT_ADDRESS_FORM_VALUES,
  DEFAULT_DOCUMENTS_PAYLOAD,
  DEFAULT_OFFERER_FORM_VALUES,
  SignupJourneyAction,
} from '../constants'
import {
  SignupJourneyContext,
  type SignupJourneyContextValues,
} from '../SignupJourneyContext'
import { Offerers } from './Offerers'

const mockLogEvent = vi.fn()
vi.mock('@/apiClient/api', () => ({
  api: {
    getVenuesOfOffererFromSiret: vi.fn(),
  },
}))

const renderOfferersScreen = (contextValue: SignupJourneyContextValues) => {
  return renderWithProviders(
    <SignupJourneyContext.Provider value={contextValue}>
      <Offerers />
    </SignupJourneyContext.Provider>,
    { user: sharedCurrentUserFactory() }
  )
}
describe('Offerers trackers', () => {
  let contextValue: SignupJourneyContextValues

  beforeEach(() => {
    contextValue = {
      setActivity: () => {},
      offerer: {
        ...DEFAULT_OFFERER_FORM_VALUES,
        name: 'Offerer Name',
        siret: '12345678933334',
      },
      activity: DEFAULT_ACTIVITY_VALUES,
      setOfferer: () => {},
      initialAddress: DEFAULT_ADDRESS_FORM_VALUES,
      setInitialAddress: noop,
      documentsPayload: DEFAULT_DOCUMENTS_PAYLOAD,
      addFiles: noop,
    }

    vi.spyOn(api, 'getVenuesOfOffererFromSiret').mockResolvedValue({
      offererName: 'Offerer Name',
      offererSiren: '123456789',
      venues: [
        {
          id: 0,
          siret: '12345678913334',
          name: 'Venue Name',
          publicName: 'Venue Public Name',
          isPermanent: false,
        },
      ],
    })

    vi.spyOn(useAnalytics, 'useAnalytics').mockImplementation(() => ({
      logEvent: mockLogEvent,
    }))
  })

  it('should track displaying the confirmation dialog', async () => {
    const user = userEvent.setup()
    renderOfferersScreen(contextValue)

    const buttons = await screen.findAllByText('Rejoindre cet espace')
    await user.click(buttons[0])

    expect(
      await screen.findByText('Rejoindre cet espace ?')
    ).toBeInTheDocument()

    expect(mockLogEvent).toHaveBeenCalledTimes(1)
    expect(mockLogEvent).toHaveBeenNthCalledWith(
      1,
      Events.CLICKED_ONBOARDING_FORM_NAVIGATION,
      {
        to: 'LinkModal',
        used: SignupJourneyAction.LinkModalActionButton,
      }
    )
  })

  it('should track closing the not link offerer modal', async () => {
    const user = userEvent.setup()

    renderOfferersScreen(contextValue)

    const buttons = await screen.findAllByText('Rejoindre cet espace')
    await user.click(buttons[0])

    expect(
      await screen.findByText('Rejoindre cet espace ?')
    ).toBeInTheDocument()

    await user.click(await screen.findByText('Annuler'))

    // The first one is the one called when opening the modal
    expect(mockLogEvent).toHaveBeenCalledTimes(2)
    expect(mockLogEvent).toHaveBeenNthCalledWith(
      2,
      Events.CLICKED_ONBOARDING_FORM_NAVIGATION,
      {
        from: 'LinkModal',
        to: '/',
        used: SignupJourneyAction.LinkModalActionButton,
      }
    )
  })
})
