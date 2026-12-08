import { Button } from 'design-system/Button/Button'
import { ButtonColor, ButtonVariant } from 'design-system/Button/types'
import { type ReactNode, useId, useState } from 'react'

import fullDownIcon from '@/icons/full-down.svg'
import fullUpIcon from '@/icons/full-up.svg'

type AccordionProps = {
  label: string
  initialState?: boolean
  headingLevel: number
  children: ReactNode
}

export const Accordion = ({
  label,
  initialState = true,
  headingLevel,
  children,
}: Readonly<AccordionProps>): JSX.Element => {
  const [isOpen, setIsOpen] = useState(initialState)
  const panelId = useId()

  return (
    <>
      {/** biome-ignore lint/a11y/useSemanticElements: We want to dynamically set the heading level */}
      <div role="heading" aria-level={headingLevel}>
        <Button
          label={label}
          color={ButtonColor.NEUTRAL}
          variant={ButtonVariant.TERTIARY}
          aria-expanded={isOpen}
          aria-controls={panelId}
          icon={isOpen ? fullUpIcon : fullDownIcon}
          onClick={() => setIsOpen((current) => !current)}
        />
      </div>

      <section id={panelId}>{isOpen && children}</section>
    </>
  )
}
