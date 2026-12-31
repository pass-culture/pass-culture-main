import { render } from '@testing-library/react'
import { axe } from 'vitest-axe'

import { IndividualOffersFilters } from './IndividualOffersFilters'

describe('<IndividualOffersFilters />', () => {
  it('should render without accessibility violations', async () => {
    const { container } = render(
      <IndividualOffersFilters isThing={false} onClose={() => {}} />
    )

    expect(await axe(container)).toHaveNoViolations()
  })
})
