import { Icon } from 'design-system/Button/components/Icon/Icon'
import { useRef, useState } from 'react'

import fullCheckIcon from '@/icons/full-check.svg'

import styles from './ToggleButtonGroup.module.scss'

export type ToggleElementProps = {
  id: string
  label: string
  icon?: string
  iconAlt?: string
  selected?: boolean
  handleClick?: () => void
  controls: string
}

export interface ToggleButtonGroupProps {
  items: ToggleElementProps[]
  initialSelectedId: string
}

export const ToggleButtonGroup = ({
  items,
  initialSelectedId,
}: ToggleButtonGroupProps) => {
  const [selectedId, setSelectedId] = useState(initialSelectedId)
  const buttonRefs = useRef<Record<string, HTMLButtonElement | null>>({})

  const handleKeyDown = (event: React.KeyboardEvent<HTMLButtonElement>) => {
    let nextSelectedIndex: number | null = null
    const selectedIndex = items.findIndex((item) => item.id === selectedId)

    switch (event.key) {
      case 'ArrowRight':
        nextSelectedIndex =
          selectedIndex + 1 < items.length ? selectedIndex + 1 : selectedIndex
        break
      case 'End':
        nextSelectedIndex = items.length - 1
        break
      case 'ArrowLeft':
        nextSelectedIndex =
          selectedIndex - 1 >= 0 ? selectedIndex - 1 : selectedIndex
        break
      case 'Home':
        nextSelectedIndex = 0
        break
      default:
        return
    }

    const nextSelected = items[nextSelectedIndex]
    event.preventDefault()
    if (nextSelected) {
      nextSelected.handleClick?.()
      setSelectedId(nextSelected.id)
      buttonRefs.current[nextSelected.id]?.focus()
    }
  }

  return (
    <div className={styles['btn-group']} role="tablist">
      {items.map((item) => (
        <button
          id={item.id}
          key={item.id}
          ref={(element) => {
            buttonRefs.current[item.id] = element
          }}
          tabIndex={selectedId === item.id ? 0 : -1}
          type="button"
          role="tab"
          aria-controls={item.controls}
          aria-selected={selectedId === item.id}
          onClick={() => {
            if (selectedId !== item.id) {
              setSelectedId(item.id)
              item.handleClick?.()
            }
          }}
          onKeyDown={handleKeyDown}
          className={styles['btn-group-btn']}
        >
          {selectedId === item.id && (
            <Icon
              icon={fullCheckIcon}
              className={styles['btn-group-btn-icon']}
            />
          )}
          {item.icon && (
            <Icon
              icon={item.icon}
              iconAlt={item.iconAlt}
              className={styles['btn-group-btn-icon']}
            />
          )}
          <p>{item.label}</p>
        </button>
      ))}
    </div>
  )
}
