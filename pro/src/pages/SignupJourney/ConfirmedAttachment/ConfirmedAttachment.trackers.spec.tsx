import { screen } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'

import * as useAnalytics from '@/app/App/analytics/firebase'
import { Events } from '@/commons/core/FirebaseEvents/constants'
import { sharedCurrentUserFactory } from '@/commons/utils/factories/storeFactories'
import { noop } from '@/commons/utils/noop'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'
import { SIGNUP_STEP_IDS } from '@/components/SignupStepper/constants'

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
import { ConfirmedAttachment } from './ConfirmedAttachment'

const mockLogEvent = vi.fn()

const renderConfirmedAttachmentScreen = (
  contextValue: SignupJourneyContextValues
) => {
  return renderWithProviders(
    <SignupJourneyContext.Provider value={contextValue}>
      <ConfirmedAttachment />
    </SignupJourneyContext.Provider>,
    { user: sharedCurrentUserFactory() }
  )
}
describe('ConfirmedAttachment trackers', () => {
  let contextValue: SignupJourneyContextValues

  beforeEach(() => {
    contextValue = {
      offerer: {
        ...DEFAULT_OFFERER_FORM_VALUES,
        name: 'Offerer Name',
        siret: '12345678933333',
      },
      setActivity: () => {},
      activity: DEFAULT_ACTIVITY_VALUES,
      setOfferer: () => {},
      initialAddress: DEFAULT_ADDRESS_FORM_VALUES,
      setInitialAddress: noop,
      documentsPayload: DEFAULT_DOCUMENTS_PAYLOAD,
      addFiles: noop,
    }
    vi.spyOn(useAnalytics, 'useAnalytics').mockImplementation(() => ({
      logEvent: mockLogEvent,
    }))
  })
  it('should redirect user on offerer page on continue button click', async () => {
    renderConfirmedAttachmentScreen(contextValue)

    await userEvent.click(screen.getByText('Accéder à mon espace'))

    expect(mockLogEvent).toHaveBeenCalledTimes(1)
    expect(mockLogEvent).toHaveBeenNthCalledWith(
      1,
      Events.CLICKED_ONBOARDING_FORM_NAVIGATION,
      {
        to: SIGNUP_STEP_IDS.COMPLETED,
        used: SignupJourneyAction.WaitingLinkButton,
      }
    )
  })
})
