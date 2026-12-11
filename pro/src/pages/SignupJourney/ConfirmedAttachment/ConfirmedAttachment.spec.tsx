import { screen } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'

import { sharedCurrentUserFactory } from '@/commons/utils/factories/storeFactories'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'

import { ConfirmedAttachment } from './ConfirmedAttachment'

vi.mock('@/app/AppRouter/utils/getUserDefaultPath', () => ({
  getUserDefaultPath: vi.fn(() => '/accueil'),
}))

const renderConfirmedAttachmentScreen = () => {
  return renderWithProviders(null, {
    user: sharedCurrentUserFactory(),
    initialRouterEntries: ['/inscription/structure/rattachement-en-cours'],
    routes: [
      {
        path: '/inscription/structure/rattachement-en-cours',
        element: <ConfirmedAttachment />,
      },
      { path: '/accueil', element: <div>Accueil</div> },
    ],
  })
}

describe('screens:SignupJourney::ConfirmedAttachment', () => {
  it('should render component', () => {
    renderConfirmedAttachmentScreen()

    expect(screen.getByText('Votre demande a été envoyée')).toBeVisible()
  })

  it('should navigate to the user default path on continue button click', async () => {
    renderConfirmedAttachmentScreen()

    await userEvent.click(
      screen.getByRole('link', { name: 'Accéder à mon espace' })
    )

    expect(screen.getByText('Accueil')).toBeVisible()
  })
})
