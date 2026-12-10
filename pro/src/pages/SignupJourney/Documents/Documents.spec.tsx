import { axe } from 'vitest-axe'

import { renderWithProviders } from '@/commons/utils/renderWithProviders'

import { Documents } from './Documents'

describe('<Documents />', () => {
  it('should render without accessibility violations', async () => {
    const { container } = renderWithProviders(<Documents />)

    expect(await axe(container)).toHaveNoViolations()
  })
})
