import { screen, waitFor } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'
import { describe } from 'vitest'
import { axe } from 'vitest-axe'

import { sharedCurrentUserFactory } from '@/commons/utils/factories/storeFactories'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'

import {
  ToggleButtonGroup,
  type ToggleButtonGroupProps,
} from './ToggleButtonGroup'

const mockLeftClick = vi.fn()
const mockRightClick = vi.fn()
const defaultProps: ToggleButtonGroupProps = {
  items: [
    {
      id: 'left',
      label: 'left',
      icon: undefined,
      iconAlt: undefined,
      selected: undefined,
      handleClick: mockLeftClick,
      controls: 'form',
    },
    {
      id: 'right',
      label: 'right',
      icon: undefined,
      iconAlt: undefined,
      selected: undefined,
      handleClick: mockRightClick,
      controls: 'form_',
    },
  ],
  initialSelectedId: 'left',
}

const render = (props: ToggleButtonGroupProps = defaultProps) =>
  renderWithProviders(
    <>
      <div id="form"></div>
      <ToggleButtonGroup {...props} />
    </>,
    {
      user: sharedCurrentUserFactory(),
    }
  )

describe('ToggleButtonGroup', () => {
  it('should render', async () => {
    const { container } = render()

    expect(await axe(container)).toHaveNoViolations()
    expect(screen.getByRole('tab', { name: 'left' })).toHaveProperty(
      'ariaSelected',
      'true'
    )
  })

  it('should select right button', () => {
    render({ ...defaultProps, initialSelectedId: 'right' })

    expect(screen.getByRole('tab', { name: 'left' })).toHaveProperty(
      'ariaSelected',
      'false'
    )
    expect(screen.getByRole('tab', { name: 'right' })).toHaveProperty(
      'ariaSelected',
      'true'
    )
  })

  it('should call on click', async () => {
    render()

    // Should not call if the button is already pressed
    await userEvent.click(screen.getByRole('tab', { name: 'left' }))
    expect(mockLeftClick).not.toHaveBeenCalled()

    await userEvent.click(screen.getByRole('tab', { name: 'right' }))
    await waitFor(() => {
      expect(mockRightClick).toHaveBeenCalled()
      expect(screen.getByRole('tab', { name: 'right' })).toHaveProperty(
        'ariaSelected',
        'true'
      )
    })
    await userEvent.click(screen.getByRole('tab', { name: 'left' }))
    await waitFor(() => {
      expect(mockLeftClick).toHaveBeenCalled()
      expect(screen.getByRole('tab', { name: 'left' })).toHaveProperty(
        'ariaSelected',
        'true'
      )
    })
  })

  it('should have working keyboard navigation', async () => {
    render()

    await userEvent.click(screen.getByRole('tab', { name: 'left' }))

    await userEvent.keyboard('{ArrowLeft}')
    expect(screen.getByRole('tab', { name: 'left' })).toHaveProperty(
      'ariaSelected',
      'true'
    )
    expect(screen.getByRole('tab', { name: 'right' })).toHaveProperty(
      'ariaSelected',
      'false'
    )
    await userEvent.keyboard('{ArrowRight}')
    await waitFor(() => {
      expect(screen.getByRole('tab', { name: 'right' })).toHaveProperty(
        'ariaSelected',
        'true'
      )
      expect(screen.getByRole('tab', { name: 'left' })).toHaveProperty(
        'ariaSelected',
        'false'
      )
    })
  })

  it('should go to the last and first tabs with End and Home', async () => {
    render({
      initialSelectedId: 'first',
      items: ['first', 'middle', 'last'].map((id) => ({
        id,
        label: id,
        controls: 'form',
      })),
    })

    await userEvent.click(screen.getByRole('tab', { name: 'first' }))

    await userEvent.keyboard('{ArrowRight}')
    expect(screen.getByRole('tab', { name: 'middle' })).toHaveProperty(
      'ariaSelected',
      'true'
    )
    expect(screen.getByRole('tab', { name: 'middle' })).toHaveFocus()

    await userEvent.keyboard('{Home}')
    expect(screen.getByRole('tab', { name: 'first' })).toHaveProperty(
      'ariaSelected',
      'true'
    )
    expect(screen.getByRole('tab', { name: 'first' })).toHaveFocus()

    await userEvent.keyboard('{End}')
    expect(screen.getByRole('tab', { name: 'last' })).toHaveProperty(
      'ariaSelected',
      'true'
    )
    expect(screen.getByRole('tab', { name: 'last' })).toHaveFocus()

    await userEvent.keyboard('{ArrowLeft}')
    expect(screen.getByRole('tab', { name: 'middle' })).toHaveProperty(
      'ariaSelected',
      'true'
    )
    expect(screen.getByRole('tab', { name: 'middle' })).toHaveFocus()
    expect(screen.getByRole('tab', { name: 'first' })).toHaveAttribute(
      'tabindex',
      '-1'
    )
  })
})
