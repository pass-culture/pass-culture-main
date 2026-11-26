import { Button } from 'design-system/Button/Button'
import { ButtonColor, ButtonVariant } from 'design-system/Button/types'
import { type ReactNode, useId, useState } from 'react'

import fullDownIcon from '@/icons/full-down.svg'
import fullUpIcon from '@/icons/full-up.svg'

type AccordionProps = {
  label: string
  initialState?: boolean
  children: ReactNode
}

export const Accordion = ({
  label,
  initialState = true,
  children,
}: Readonly<AccordionProps>): JSX.Element => {
  const [isOpen, setIsOpen] = useState(initialState)
  const panelId = useId()

  return (
    <>
      <Button
        label={label}
        color={ButtonColor.NEUTRAL}
        variant={ButtonVariant.TERTIARY}
        aria-expanded={isOpen}
        aria-controls={panelId}
        icon={isOpen ? fullUpIcon : fullDownIcon}
        onClick={() => setIsOpen((current) => !current)}
      />
      <section id={panelId}>{isOpen && children}</section>
    </>
  )
}
