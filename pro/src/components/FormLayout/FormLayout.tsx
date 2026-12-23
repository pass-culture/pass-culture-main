import cn from 'classnames'

import style from './FormLayout.module.scss'
import { MandatoryInfo } from './FormLayoutMandatoryInfo'
import { Row } from './FormLayoutRow'
import { RowWithInfo } from './FormLayoutRowWithInfo'
import { Section } from './FormLayoutSection'
import { SubSection } from './FormLayoutSubSection'
import { SubSubSection } from './FormLayoutSubSubSection'
export interface FormLayoutProps {
  children: React.ReactNode | React.ReactNode[]
  className?: string
  fullWidthActions?: boolean
  mediumWidthActions?: boolean
  mediumWidthForm?: boolean
  /** Always display rows side components below their field, instead of on its right on large screens. */
  stackSideComponents?: boolean
}

export const FormLayout = ({
  children,
  className,
  fullWidthActions = false,
  mediumWidthActions = false,
  mediumWidthForm = false,
  stackSideComponents = false,
}: FormLayoutProps): JSX.Element => (
  <div
    className={cn(
      style['form-layout'],
      { [style['full-width-actions']]: fullWidthActions },
      { [style['medium-width-actions']]: mediumWidthActions },
      { [style['medium-width-form']]: mediumWidthForm },
      { [style['stacked-side-components']]: stackSideComponents },
      className
    )}
  >
    {children}
  </div>
)

FormLayout.RowWithInfo = RowWithInfo
FormLayout.Row = Row
FormLayout.SubSubSection = SubSubSection
FormLayout.SubSection = SubSection
FormLayout.Section = Section
FormLayout.MandatoryInfo = MandatoryInfo
