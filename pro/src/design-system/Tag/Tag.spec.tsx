import { render, screen } from '@testing-library/react'
import { axe } from 'vitest-axe'

import { Tag, type TagProps, TagVariant } from './Tag'

function renderTag(props: TagProps) {
  return render(<Tag {...props} />)
}

describe('Tag', () => {
  it('should render without accessibility violations', async () => {
    const { container } = renderTag({ label: 'Département' })

    expect(await axe(container)).toHaveNoViolations()
  })

  it('should always render a label', () => {
    renderTag({ label: 'Département' })

    expect(screen.getByText('Département')).toBeVisible()
  })

  it('should capitalize text label only', () => {
    renderTag({ label: 'publiée' })

    expect(screen.getByText('Publiée')).toBeVisible()
  })

  it('should not capitalize non-textual label', () => {
    renderTag({ label: <span>publiée</span> })

    expect(screen.getByText('publiée')).toBeVisible()
  })

  it('should render an icon if provided', () => {
    const { container } = renderTag({ label: 'Département', icon: 'icon.svg' })

    expect(container.querySelector('svg')).toBeInTheDocument()
  })

  it('should not render an icon if not provided', () => {
    const { container } = renderTag({ label: 'Département' })

    expect(container.querySelector('svg')).not.toBeInTheDocument()
  })

  it('should not render an icon for highlight variant', () => {
    const { container } = renderTag({
      label: 'Département',
      icon: 'icon.svg',
      variant: TagVariant.HIGHLIGHT,
    })
    expect(container.querySelector('svg')).not.toBeInTheDocument()
  })

  it.each([
    TagVariant.BOOKCLUB,
    TagVariant.HEADLINE,
    TagVariant.LIKE,
    TagVariant.PROEDITO,
  ])('should always render an icon for specific variant: %s', (variant) => {
    const { container } = renderTag({
      label: 'Département',
      variant: variant,
    })

    expect(container.querySelector('svg')).toBeInTheDocument()
  })
})
