import cn from 'classnames'
import type { ReactNode } from 'react'

import fullClearIcon from '@/icons/full-clear.svg'
import fullValidateIcon from '@/icons/full-validate.svg'
import fullWaitIcon from '@/icons/full-wait.svg'
import { SvgIcon } from '@/ui-kit/SvgIcon/SvgIcon'

import styles from './Timeline.module.scss'

/**
 * Where the step stands in the sequence.
 */
type TimelineStepTime = 'passed' | 'current' | 'future'

/**
 * Outcome of a reached step. Steps still to come are always in the 'default' state.
 */
type TimelineStepState = 'default' | 'success' | 'pending' | 'error'

type TimelineStepBase = {
  /**
   * Free content displayed next to the node (title, text, Banner…).
   * Its direct children are stacked vertically, 8px apart: wrap inline
   * content (text with a `<strong>`, a link…) in a block element.
   */
  content: ReactNode
  /**
   * Custom icon (SVG src) displayed in place of the dot.
   * Only used in the 'default' state: the other states display their own icon.
   */
  icon?: string
}

type ReachedTimelineStep = TimelineStepBase & {
  time: 'passed' | 'current'
  /**
   * @default 'default'
   */
  state?: TimelineStepState
}

type FutureTimelineStep = TimelineStepBase & {
  time: 'future'
  state?: 'default'
}

export type TimelineStep = ReachedTimelineStep | FutureTimelineStep

export type TimelineProps = {
  /**
   * The steps, in display order. A timeline has at least 2 steps.
   */
  steps: TimelineStep[]
  /**
   * Numbers the steps in descending order (native `reversed` attribute of `<ol>`),
   * e.g. when the most recent step is displayed first.
   */
  reversed?: boolean
}

const STATE_ICONS: Record<Exclude<TimelineStepState, 'default'>, string> = {
  success: fullValidateIcon,
  pending: fullWaitIcon,
  error: fullClearIcon,
}

const STEP_LABELS: Record<
  ReachedTimelineStep['time'],
  Record<TimelineStepState, string>
> = {
  passed: {
    default: 'passée',
    success: 'validée',
    pending: 'passée, en attente',
    error: 'passée, en erreur',
  },
  current: {
    default: 'en cours',
    success: 'en cours, validée',
    pending: 'en cours, en attente',
    error: 'en cours, en erreur',
  },
}

const getStepLabel = (time: TimelineStepTime, state: TimelineStepState) =>
  time === 'future' ? 'à venir' : STEP_LABELS[time][state]

const StepNode = ({
  state,
  icon,
}: {
  state: TimelineStepState
  icon?: string
}) => {
  if (state !== 'default') {
    return (
      <SvgIcon src={STATE_ICONS[state]} width="16" className={styles.icon} />
    )
  }
  if (icon) {
    return <SvgIcon src={icon} width="16" className={styles.icon} />
  }
  return <span className={styles.dot} />
}

/**
 * The Timeline displays a vertical sequence of steps, to show a chronology
 * or the progress of a journey. Unlike the Stepper, it is not navigable:
 * only the interactive elements placed in the steps content are.
 *
 * Each step is announced to screen readers as
 * « Étape [number] sur [total], [state], [content] ».
 *
 * @example
 * <Timeline
 *   steps={[
 *     { time: 'passed', state: 'success', content: 'Offre publiée' },
 *     { time: 'current', content: 'Offre en cours de validation' },
 *     { time: 'future', content: 'Offre validée' },
 *   ]}
 * />
 */
export const Timeline = ({
  steps,
  reversed = false,
}: TimelineProps): JSX.Element => {
  return (
    <ol className={styles.timeline} reversed={reversed}>
      {steps.map((step, index) => {
        const state = step.state ?? 'default'
        const stepNumber = reversed ? steps.length - index : index + 1
        const isLast = index === steps.length - 1

        return (
          <li
            // biome-ignore lint/suspicious/noArrayIndexKey: steps have no identifier
            key={index}
            className={cn(styles.step, styles[step.time], styles[state])}
          >
            <div className={styles.line} aria-hidden="true">
              <div className={styles.node}>
                <StepNode state={state} icon={step.icon} />
              </div>
              {!isLast && <div className={styles.connector} />}
            </div>
            <div className={styles.content}>
              <span className={styles['visually-hidden']}>
                {`Étape ${stepNumber} sur ${steps.length}, ${getStepLabel(step.time, state)}, `}
              </span>
              {step.content}
            </div>
          </li>
        )
      })}
    </ol>
  )
}
