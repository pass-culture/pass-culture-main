import { screen } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'
import { axe } from 'vitest-axe'

import { apiAdage } from '@/apiClient/api'
import {
  defaultAdageUser,
  defaultCollectiveTemplateOffer,
} from '@/commons/utils/factories/adageFactories'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'
import { AdageUserContextProvider } from '@/pages/AdageIframe/app/providers/AdageUserContext'

import { OfferShareLink, type OfferShareLinkProps } from '../OfferShareLink'

vi.mock('@/apiClient/api', () => ({
  apiAdage: {
    logTrackingCtaShare: vi.fn(),
  },
}))

vi.mock('@/commons/utils/config', async () => {
  return {
    ...(await vi.importActual('@/commons/utils/config')),
    LOGS_DATA: true,
  }
})

const renderOfferShareLink = (props: OfferShareLinkProps) => {
  return renderWithProviders(
    <AdageUserContextProvider adageUser={defaultAdageUser}>
      <OfferShareLink {...props} />
    </AdageUserContextProvider>
  )
}

describe('OfferShareLink', () => {
  const defaultProps: OfferShareLinkProps = {
    offer: { ...defaultCollectiveTemplateOffer, isTemplate: true },
  }

  it('should render without accessibility violations', async () => {
    const { container } = renderOfferShareLink(defaultProps)

    expect(await axe(container)).toHaveNoViolations()
  })

  it('should open email provider on click', () => {
    renderOfferShareLink(defaultProps)

    const shareLink = screen
      .getByRole('link', {
        name: /Partager par email/i,
      })
      .getAttribute('href')

    expect(shareLink).toContain('mailto')
  })

  it('should open the mail client outside of the iframe', () => {
    renderOfferShareLink(defaultProps)

    const shareLink = screen.getByRole('link', { name: /Partager par email/i })

    expect(shareLink).toHaveAttribute('target', '_blank')
  })

  it('should log a tracking event when clicking the share button', async () => {
    const logSpy = vi.spyOn(apiAdage, 'logTrackingCtaShare')
    renderOfferShareLink(defaultProps)

    const shareLink = screen.getByRole('link', {
      name: /Partager par email/i,
    })

    shareLink.addEventListener('click', (e) => {
      e.preventDefault()
    })

    await userEvent.click(shareLink)

    expect(logSpy).toHaveBeenCalled()
  })
})
