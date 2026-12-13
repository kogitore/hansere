import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { flushSync } from 'react-dom'
import { thinkingEnabled } from './config.ts'
import './thinking.css'

function startUpdate(update: () => void): boolean {
  if (typeof document.startViewTransition !== 'function') return false
  document.startViewTransition(update)
  return true
}

export function ViewTransition({ children }: { children: ReactNode }) {
  const [displayed, setDisplayed] = useState(children)
  const animate = thinkingEnabled() && typeof document.startViewTransition === 'function'

  useEffect(() => {
    if (!animate) return
    if (Object.is(displayed, children)) return
    try {
      const started = startUpdate(() => {
        flushSync(() => setDisplayed(children))
      })
      if (!started) setDisplayed(children)
    } catch {
      setDisplayed(children)
    }
  }, [animate, children, displayed])

  return <div className="thinking-view">{animate ? displayed : children}</div>
}
