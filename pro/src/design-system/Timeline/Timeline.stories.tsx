import type { Meta, StoryObj } from '@storybook/react-vite'

import { Banner, BannerVariants } from '@/design-system/Banner/Banner'
import fullEditIcon from '@/icons/full-edit.svg'
import fullMailIcon from '@/icons/full-mail.svg'
import fullStarIcon from '@/icons/full-star.svg'

import { Timeline } from './Timeline'

const meta: Meta<typeof Timeline> = {
  title: '@/design-system/Timeline',
  component: Timeline,
}

export default meta
type Story = StoryObj<typeof Timeline>

export const Default: Story = {
  args: {
    steps: [
      { time: 'passed', state: 'success', content: 'Compte créé' },
      { time: 'passed', content: 'Offre créée' },
      { time: 'current', content: 'Offre en cours de validation' },
      { time: 'future', content: 'Offre validée' },
    ],
  },
}

export const CurrentStates: Story = {
  args: {
    steps: [
      { time: 'current', content: 'En cours' },
      { time: 'current', state: 'success', content: 'En cours, validée' },
      { time: 'current', state: 'pending', content: 'En cours, en attente' },
      { time: 'current', state: 'error', content: 'En cours, en erreur' },
    ],
  },
}

export const PassedStates: Story = {
  args: {
    steps: [
      { time: 'passed', content: 'Passée' },
      { time: 'passed', state: 'success', content: 'Validée' },
      { time: 'passed', state: 'pending', content: 'Passée, en attente' },
      { time: 'passed', state: 'error', content: 'Passée, en erreur' },
    ],
  },
}

export const WithIcons: Story = {
  args: {
    steps: [
      { time: 'passed', icon: fullEditIcon, content: 'Brouillon enregistré' },
      { time: 'current', icon: fullMailIcon, content: 'Invitation envoyée' },
      { time: 'future', icon: fullStarIcon, content: 'Avis reçu' },
    ],
  },
}

export const WithRichContent: Story = {
  args: {
    steps: [
      {
        time: 'passed',
        state: 'success',
        content: (
          <>
            <strong>Publiée</strong>
            <span>Le 24 juin 2028</span>
          </>
        ),
      },
      {
        time: 'current',
        state: 'error',
        content: (
          <>
            <strong>Expirée</strong>
            <Banner
              variant={BannerVariants.ERROR}
              title="Informations"
              description="L’enseignant n’a pas préréservé l’offre avant la date limite de réservation fixée au 18/04/2024."
              actions={[
                {
                  label: 'Modifier la date limite de réservation',
                  href: '#',
                  type: 'link',
                },
              ]}
            />
          </>
        ),
      },
      { time: 'future', content: 'Préréservée' },
      { time: 'future', content: 'Réservée' },
      { time: 'future', content: 'Terminée' },
    ],
  },
}

export const Reversed: Story = {
  args: {
    reversed: true,
    steps: [
      { time: 'current', content: 'Offre en cours de validation' },
      { time: 'passed', content: 'Offre créée' },
      { time: 'passed', state: 'success', content: 'Compte créé' },
    ],
  },
}
