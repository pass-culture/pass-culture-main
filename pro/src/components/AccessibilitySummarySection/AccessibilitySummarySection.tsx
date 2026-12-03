import type { ReactNode } from 'react'

import { AccessibilityEnum } from '@/commons/core/shared/types'
import { AccessibilityLabel } from '@/ui-kit/AccessibilityLabel/AccessibilityLabel'
import { SummaryDescriptionList } from '@/ui-kit/SummaryLayout/SummaryDescriptionList'
import { SummarySubSection } from '@/ui-kit/SummaryLayout/SummarySubSection'

import styles from './AccessibilitySummarySection.module.scss'

// This interface is verified by both collective/individual offers and venues
interface AccessibleItem {
  audioDisabilityCompliant?: boolean | null
  mentalDisabilityCompliant?: boolean | null
  motorDisabilityCompliant?: boolean | null
  visualDisabilityCompliant?: boolean | null
}

interface AccessibilitySummarySectionProps {
  accessibleItem: AccessibleItem
  accessibleWording: string
  sectionTitle?: string
  callout?: ReactNode
  shouldShowDivider: boolean
  isSubSubSection?: boolean
}

export const AccessibilitySummarySection = ({
  accessibleItem,
  accessibleWording,
  sectionTitle = 'Modalités d’accessibilité',
  callout,
  shouldShowDivider,
  isSubSubSection = false,
}: AccessibilitySummarySectionProps) => {
  const {
    visualDisabilityCompliant,
    motorDisabilityCompliant,
    mentalDisabilityCompliant,
    audioDisabilityCompliant,
  } = accessibleItem
  const isAccessible =
    visualDisabilityCompliant ||
    motorDisabilityCompliant ||
    mentalDisabilityCompliant ||
    audioDisabilityCompliant

  const sectionContent = (
    <>
      {callout && <div className={styles.callout}>{callout}</div>}
      <SummaryDescriptionList
        descriptions={[
          { text: !isAccessible ? 'Non accessible' : accessibleWording },
        ]}
      />
      {isAccessible && (
        <ul className={styles['accessibility-list']}>
          {visualDisabilityCompliant && (
            <li>
              <AccessibilityLabel name={AccessibilityEnum.VISUAL} />
            </li>
          )}
          {mentalDisabilityCompliant && (
            <li>
              <AccessibilityLabel name={AccessibilityEnum.MENTAL} />
            </li>
          )}
          {motorDisabilityCompliant && (
            <li>
              <AccessibilityLabel name={AccessibilityEnum.MOTOR} />
            </li>
          )}
          {audioDisabilityCompliant && (
            <li>
              <AccessibilityLabel name={AccessibilityEnum.AUDIO} />
            </li>
          )}
        </ul>
      )}
    </>
  )

  return isSubSubSection ? (
    <SummarySubSection title={sectionTitle} shouldShowDivider={false}>
      {sectionContent}
    </SummarySubSection>
  ) : (
    <SummarySubSection
      title={sectionTitle}
      shouldShowDivider={shouldShowDivider}
    >
      {sectionContent}
    </SummarySubSection>
  )
}
