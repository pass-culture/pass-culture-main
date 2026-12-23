import { screen } from '@testing-library/react'
import { axe } from 'vitest-axe'

import { FullLayout } from '@/app/App/layouts/FullLayout/FullLayout'
import { sharedCurrentUserFactory } from '@/commons/utils/factories/storeFactories'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'

describe('<FullLayout />', () => {
  it('should render without accessibility violations', async () => {
    const { container } = renderWithProviders(
      <FullLayout>Full Layout Content</FullLayout>
    )

    expect(await axe(container)).toHaveNoViolations()
  })

  it('should display the "connected as" banner only when asked for', () => {
    const options = {
      user: sharedCurrentUserFactory({ isImpersonated: true }),
    }

    const { unmount } = renderWithProviders(
      <FullLayout>Full Layout Content</FullLayout>,
      options
    )
    expect(
      screen.queryByText(/Vous êtes connecté en tant que/)
    ).not.toBeInTheDocument()
    unmount()

    renderWithProviders(
      <FullLayout showConnectedAs>Full Layout Content</FullLayout>,
      options
    )
    expect(
      screen.getByText(/Vous êtes connecté en tant que/)
    ).toBeInTheDocument()
  })

  it('should not display the "connected as" banner when the user is not impersonated', () => {
    renderWithProviders(
      <FullLayout showConnectedAs>Full Layout Content</FullLayout>,
      { user: sharedCurrentUserFactory({ isImpersonated: false }) }
    )

    expect(
      screen.queryByText(/Vous êtes connecté en tant que/)
    ).not.toBeInTheDocument()
  })
})
