import type { Meta, StoryObj } from '@storybook/react-vite'

import { ButtonVariant } from '@/design-system/Button/types'
import fullMoreIcon from '@/icons/full-more.svg'

import { Separator } from './Separator'

const meta: Meta<typeof Separator> = {
  title: '@/design-system/Separator',
  component: Separator,
}

export default meta
type Story = StoryObj<typeof Separator>

export const Default: Story = {
  args: {},
}

export const Bold: Story = {
  args: {
    weight: 'bold',
  },
}

export const WithText: Story = {
  args: {
    label: 'ou',
  },
}

export const WithPrimaryButton: Story = {
  args: {
    button: { label: 'Bouton' },
  },
}

export const WithSecondaryButton: Story = {
  args: {
    button: {
      label: 'Ajouter un horaire',
      variant: ButtonVariant.SECONDARY,
      icon: fullMoreIcon,
    },
  },
}

export const WithTertiaryButton: Story = {
  args: {
    button: {
      label: 'Afficher plus',
      variant: ButtonVariant.TERTIARY,
    },
  },
}
