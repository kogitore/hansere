import { useState } from 'react'

const storageKey = 'hansere.sidebar'

export function useSidebarCollapsed(): [boolean, (collapsed: boolean) => void] {
  const [collapsed, setCollapsedState] = useState(() => window.localStorage.getItem(storageKey) === 'collapsed')

  function setCollapsed(next: boolean) {
    window.localStorage.setItem(storageKey, next ? 'collapsed' : 'expanded')
    setCollapsedState(next)
  }

  return [collapsed, setCollapsed]
}
