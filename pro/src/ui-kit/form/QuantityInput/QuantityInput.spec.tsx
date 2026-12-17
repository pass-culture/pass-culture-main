import { fireEvent, render, screen } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'
import { axe } from 'vitest-axe'

import { QuantityInput, type QuantityInputProps } from './QuantityInput'

const renderQuantityInput = (props: QuantityInputProps) => {
  return render(<QuantityInput {...props} />)
}

const LABELS = {
  input: 'Quantité',
  checkbox: 'Illimité',
}

describe('QuantityInput', () => {
  it('should render without accessibility violations', async () => {
    const { container } = renderQuantityInput({ label: LABELS.input })

    expect(await axe(container)).toHaveNoViolations()
  })

  it('should display an input and a checkbox', () => {
    renderQuantityInput({ label: LABELS.input })

    expect(
      screen.getByRole('spinbutton', { name: LABELS.input })
    ).toBeInTheDocument()
    expect(
      screen.getByRole('checkbox', { name: LABELS.checkbox })
    ).toBeInTheDocument()
  })

  it('should display the checkbox disabled when the input is disabled', () => {
    renderQuantityInput({ label: LABELS.input, disabled: true })

    const input = screen.getByRole('spinbutton', { name: LABELS.input })
    expect(input).toBeDisabled()

    const checkbox = screen.getByRole('checkbox', { name: LABELS.checkbox })
    expect(checkbox).toBeDisabled()
  })

  it('should execute the onChange callback when the input value changes', async () => {
    const onChange = vi.fn()
    renderQuantityInput({ label: LABELS.input, onChange })

    const input = screen.getByRole('spinbutton', { name: LABELS.input })
    await userEvent.type(input, '1')
    expect(onChange.mock.calls).toHaveLength(1)
  })

  it('should empty the input value when the checkbox is checked', async () => {
    const onChange = vi.fn()
    renderQuantityInput({ label: LABELS.input, onChange: onChange, value: 1 })

    const input = screen.getByRole('spinbutton', { name: LABELS.input })
    const checkbox = screen.getByRole('checkbox', { name: LABELS.checkbox })

    await userEvent.type(input, '1')
    expect(input).toHaveValue(1)

    await userEvent.click(checkbox)
    expect(onChange).toHaveBeenLastCalledWith(
      expect.objectContaining({
        target: expect.objectContaining({ value: '' }),
      })
    )
  })

  it('should uncheck the checkbox when the input value is set', async () => {
    renderQuantityInput({ label: LABELS.input, value: 1 })

    const input = screen.getByRole('spinbutton', { name: LABELS.input })
    const checkbox = screen.getByRole('checkbox', { name: LABELS.checkbox })

    await userEvent.type(input, '1')
    expect(input).toHaveValue(1)
    expect(checkbox).not.toBeChecked()
  })

  it('should check the checkbox when the input value is emptied manually', async () => {
    renderQuantityInput({ label: LABELS.input, value: 1 })

    const input = screen.getByRole('spinbutton', { name: LABELS.input })
    const checkbox = screen.getByRole('checkbox', { name: LABELS.checkbox })

    expect(input).toHaveValue(1)

    await userEvent.clear(input)
    expect(input).toHaveValue(null)
    expect(checkbox).toBeChecked()
  })

  it('should not check the checkbox when the input contains a partial number', () => {
    const onChange = vi.fn()
    renderQuantityInput({ label: LABELS.input, onChange, value: 0 })

    const input = screen.getByRole<HTMLInputElement>('spinbutton', {
      name: LABELS.input,
    })
    const checkbox = screen.getByRole('checkbox', { name: LABELS.checkbox })

    // Typing "0." in a number input reports an empty value with badInput.
    Object.defineProperty(input, 'validity', {
      value: { ...input.validity, badInput: true },
    })
    fireEvent.change(input, { target: { value: '' } })

    expect(onChange).not.toHaveBeenCalled()
    expect(checkbox).not.toBeChecked()
  })

  it('should move focus to the input when the checkbox is unchecked', async () => {
    const min = 10
    renderQuantityInput({ label: LABELS.input, min, value: undefined })

    const input = screen.getByRole('spinbutton', { name: LABELS.input })
    const checkbox = screen.getByRole('checkbox', { name: LABELS.checkbox })

    await userEvent.click(checkbox)
    expect(checkbox).not.toBeChecked()
    expect(input).toHaveFocus()
  })
})
