import { render, screen, within } from '@testing-library/react'
import { axe } from 'vitest-axe'

import fullEditIcon from '@/icons/full-edit.svg'

import { Timeline, type TimelineStep } from './Timeline'

const steps: TimelineStep[] = [
  { time: 'passed', state: 'success', content: 'Compte créé' },
  { time: 'passed', content: 'Offre ignorée' },
  { time: 'current', content: 'Offre en cours de validation' },
  { time: 'future', content: 'Offre validée' },
]

describe('Timeline', () => {
  it('should render without accessibility violations', async () => {
    const { container } = render(<Timeline steps={steps} />)

    expect(await axe(container)).toHaveNoViolations()
  })

  it('should render the steps as an ordered list', () => {
    render(<Timeline steps={steps} />)

    const list = screen.getByRole('list')
    expect(list.tagName).toBe('OL')
    expect(within(list).getAllByRole('listitem')).toHaveLength(4)
  })

  it('should announce the position and the state of each step', () => {
    render(<Timeline steps={steps} />)

    const items = screen.getAllByRole('listitem')
    expect(items[0]).toHaveTextContent('Étape 1 sur 4, validée, Compte créé')
    expect(items[1]).toHaveTextContent('Étape 2 sur 4, passée, Offre ignorée')
    expect(items[2]).toHaveTextContent(
      'Étape 3 sur 4, en cours, Offre en cours de validation'
    )
    expect(items[3]).toHaveTextContent('Étape 4 sur 4, à venir, Offre validée')
  })

  it.each<{ step: TimelineStep; label: string }>([
    {
      step: { time: 'passed', state: 'pending', content: 'A' },
      label: 'passée, en attente',
    },
    {
      step: { time: 'passed', state: 'error', content: 'A' },
      label: 'passée, en erreur',
    },
    {
      step: { time: 'current', state: 'success', content: 'A' },
      label: 'en cours, validée',
    },
    {
      step: { time: 'current', state: 'pending', content: 'A' },
      label: 'en cours, en attente',
    },
    {
      step: { time: 'current', state: 'error', content: 'A' },
      label: 'en cours, en erreur',
    },
  ])(
    'should announce the $step.time step in $step.state state as "$label"',
    ({ step, label }) => {
      render(<Timeline steps={[step, { time: 'future', content: 'B' }]} />)

      expect(screen.getAllByRole('listitem')[0]).toHaveTextContent(
        `Étape 1 sur 2, ${label}, A`
      )
    }
  )

  it('should number the steps in descending order when reversed', () => {
    render(<Timeline steps={steps} reversed />)

    expect(screen.getByRole('list')).toHaveAttribute('reversed')
    const items = screen.getAllByRole('listitem')
    expect(items[0]).toHaveTextContent('Étape 4 sur 4')
    expect(items[3]).toHaveTextContent('Étape 1 sur 4')
  })

  it('should hide the nodes and connectors from assistive technologies', () => {
    const { container } = render(
      <Timeline
        steps={[
          { time: 'passed', icon: fullEditIcon, content: 'A' },
          { time: 'current', state: 'error', content: 'B' },
        ]}
      />
    )

    const lines = container.querySelectorAll('.line')
    expect(lines).toHaveLength(2)
    lines.forEach((line) => {
      expect(line).toHaveAttribute('aria-hidden', 'true')
    })
    expect(screen.queryByRole('img')).not.toBeInTheDocument()
  })

  it('should not render a connector after the last step', () => {
    const { container } = render(<Timeline steps={steps} />)

    const lines = container.querySelectorAll('.line')
    expect(lines).toHaveLength(4)
    expect(lines[2].querySelector('.connector')).toBeInTheDocument()
    expect(lines[3].querySelector('.connector')).not.toBeInTheDocument()
  })

  it('should display the custom icon in place of the dot in the default state', () => {
    const { container } = render(
      <Timeline
        steps={[
          { time: 'passed', icon: fullEditIcon, content: 'A' },
          {
            time: 'current',
            state: 'success',
            icon: fullEditIcon,
            content: 'B',
          },
        ]}
      />
    )

    const nodes = container.querySelectorAll('.node')
    expect(nodes[0].querySelector('use')?.getAttribute('xlink:href')).toBe(
      `${fullEditIcon}#icon`
    )
    expect(nodes[0].querySelector('.dot')).not.toBeInTheDocument()
    expect(nodes[1].querySelector('use')?.getAttribute('xlink:href')).not.toBe(
      `${fullEditIcon}#icon`
    )
  })
})
