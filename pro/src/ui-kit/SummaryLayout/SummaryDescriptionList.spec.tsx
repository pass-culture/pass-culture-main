import { render, screen } from '@testing-library/react'

import { SummaryDescriptionList } from './SummaryDescriptionList'

describe('SummaryDescriptionList', () => {
  it('applies stacked layout to a single description', () => {
    render(
      <SummaryDescriptionList
        descriptions={[{ title: 'Titre', text: 'Contenu', stacked: true }]}
      />
    )

    expect(screen.getByText('Titre :').parentElement).toHaveClass(
      'summary-layout-row-stacked'
    )
  })

  it('applies stacked layout only to descriptions that request it', () => {
    render(
      <SummaryDescriptionList
        descriptions={[
          { title: 'Titre empilé', text: 'Contenu', stacked: true },
          { title: 'Titre en ligne', text: 'Autre contenu' },
        ]}
      />
    )

    expect(screen.getByText('Titre empilé :').closest('li')).toHaveClass(
      'summary-layout-row-stacked'
    )
    expect(screen.getByText('Titre en ligne :').closest('li')).not.toHaveClass(
      'summary-layout-row-stacked'
    )
  })
})
