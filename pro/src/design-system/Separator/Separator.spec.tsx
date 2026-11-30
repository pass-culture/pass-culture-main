import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { axe } from 'vitest-axe'

import { ButtonVariant } from '@/design-system/Button/types'

import { Separator, type SeparatorProps } from './Separator'

function renderSeparator(props: SeparatorProps = {}) {
  return render(<Separator {...props} />)
}

describe('Separator', () => {
  it.each<{ name: string; props: SeparatorProps }>([
    { name: 'thin', props: {} },
    { name: 'bold', props: { weight: 'bold' } },
    { name: 'text', props: { label: 'ou' } },
    { name: 'button', props: { button: { label: 'Ajouter' } } },
  ])(
    'should render without accessibility violations ($name)',
    async ({ props }) => {
      const { container } = renderSeparator(props)

      expect(await axe(container)).toHaveNoViolations()
    }
  )

  describe('without content', () => {
    it('should expose a separator role', () => {
      renderSeparator()

      expect(screen.getByRole('separator')).toBeInTheDocument()
    })

    it('should never be focusable', async () => {
      const user = userEvent.setup()
      renderSeparator()

      await user.tab()

      expect(document.body).toHaveFocus()
    })
  })

  describe('with a text', () => {
    it('should render the text in a paragraph, readable by screen readers', () => {
      renderSeparator({ label: 'ou' })

      const label = screen.getByText('ou')
      expect(label.tagName).toBe('P')
      expect(label.closest('[aria-hidden="true"]')).toBeNull()
    })

    it('should not expose a separator role', () => {
      const { container } = renderSeparator({ label: 'ou' })

      expect(screen.queryByRole('separator')).not.toBeInTheDocument()
      expect(container.firstChild).not.toHaveAttribute('role')
      expect(container.firstChild).not.toHaveAttribute('aria-label')
    })

    it('should hide the two line segments from screen readers', () => {
      const { container } = renderSeparator({ label: 'ou' })

      expect(container.querySelectorAll('[aria-hidden="true"]')).toHaveLength(2)
    })

    it('should never be focusable', async () => {
      const user = userEvent.setup()
      renderSeparator({ label: 'ou' })

      await user.tab()

      expect(document.body).toHaveFocus()
    })
  })

  describe('with a button', () => {
    it('should render the button with its own variant', () => {
      renderSeparator({
        button: { label: 'Ajouter', variant: ButtonVariant.SECONDARY },
      })

      expect(
        screen.getByRole('button', { name: 'Ajouter' })
      ).toBeInTheDocument()
      expect(screen.queryByRole('separator')).not.toBeInTheDocument()
    })

    it('should let the button receive focus and clicks', async () => {
      const user = userEvent.setup()
      const onClick = vi.fn()
      renderSeparator({ button: { label: 'Ajouter', onClick } })

      await user.tab()
      expect(screen.getByRole('button', { name: 'Ajouter' })).toHaveFocus()

      await user.keyboard('{Enter}')
      expect(onClick).toHaveBeenCalledTimes(1)
    })
  })

  it('should forbid a central content on a bold separator', () => {
    // @ts-expect-error Only thin separators can carry a central content
    const element = <Separator weight="bold" label="ou" />

    expect(element).toBeDefined()
  })
})
