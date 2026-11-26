import type { StoryObj } from '@storybook/react-vite'
import { withRouter } from 'storybook-addon-remix-react-router'

import { Accordion } from './Accordion'

export default {
  title: '@/ui-kit/Accordion',
  decorators: [withRouter],
  component: Accordion,
}

export const Default: StoryObj<typeof Accordion> = {
  args: {
    label: 'My label',
    children: <span>My visible content</span>,
  },
}


export const ClosedByDefault: StoryObj<typeof Accordion> = {
  args: {
    initialState: false,
    label: 'My label',
    children: <span>My hidden content</span>,
  },
}
