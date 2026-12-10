import { Button } from 'design-system/Button/Button'
import { ButtonColor, ButtonVariant } from 'design-system/Button/types'
import { type ReactNode, useId, useState } from 'react'

import fullDownIcon from '@/icons/full-down.svg'
import fullUpIcon from '@/icons/full-up.svg'

type AccordionProps = {
  label: string
  initialState?: boolean
  titleTag: 'h2' | 'h3' | 'h4'
  children: ReactNode
}

export const Accordion = ({
  label,
  initialState = true,
  titleTag: TitleTag = 'h2',
  children,
}: Readonly<AccordionProps>): JSX.Element => {
  const [isOpen, setIsOpen] = useState(initialState)
  const panelId = useId()

  return (
    <>
      <TitleTag>
        <Button
          label={label}
          color={ButtonColor.NEUTRAL}
          variant={ButtonVariant.TERTIARY}
          aria-expanded={isOpen}
          aria-controls={panelId}
          icon={isOpen ? fullUpIcon : fullDownIcon}
          onClick={() => setIsOpen((current) => !current)}
        />
      </TitleTag>

      <section id={panelId}>{isOpen && children}</section>
    </>
  )
}
