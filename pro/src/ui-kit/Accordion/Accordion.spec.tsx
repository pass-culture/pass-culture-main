import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { Accordion } from './Accordion'

describe('Accordion', () => {
  it('is expanded by default and links its button to the panel', () => {
    render(
      <Accordion label="Offers" headingLevel={2}>
        <p>Offer details</p>
      </Accordion>
    )

    const button = screen.getByRole('button', { name: 'Offers' })
    const panel = document.getElementById(
      button.getAttribute('aria-controls') as string
    )

    expect(button).toHaveAttribute('aria-expanded', 'true')
    expect(panel).toContainElement(screen.getByText('Offer details'))
  })

  it('toggles its content and expanded state', async () => {
    const user = userEvent.setup()

    render(
      <Accordion label="Offers" initialState={false} headingLevel={2}>
        <p>Offer details</p>
      </Accordion>
    )

    const button = screen.getByRole('button', { name: 'Offers' })

    expect(button).toHaveAttribute('aria-expanded', 'false')
    expect(screen.queryByText('Offer details')).not.toBeInTheDocument()

    await user.click(button)

    expect(button).toHaveAttribute('aria-expanded', 'true')
    expect(screen.getByText('Offer details')).toBeInTheDocument()

    await user.click(button)

    expect(button).toHaveAttribute('aria-expanded', 'false')
    expect(screen.queryByText('Offer details')).not.toBeInTheDocument()
  })
})
