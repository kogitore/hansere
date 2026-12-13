import { useEffect, useRef } from 'react'
import type { ReactNode } from 'react'
import { blockRevealMs, textRevealMs, thinkingEnabled } from './config.ts'
import './thinking.css'

export function Reveal({ text = '', children, mode }: { text?: string; children?: ReactNode; mode: 'text' | 'block' }) {
  const enabled = thinkingEnabled()
  const nodeRef = useRef<HTMLElement | null>(null)

  useEffect(() => {
    const node = nodeRef.current
    if (!enabled || !node || typeof node.animate !== 'function') return
    if (mode === 'text') {
      const duration = textRevealMs()
      if (duration === 0 || text.length === 0) return
      const animation = node.animate(
        [{ clipPath: 'inset(0 100% 0 0)' }, { clipPath: 'inset(0 0% 0 0)' }],
        { duration, easing: `steps(${text.length}, end)`, fill: 'both' },
      )
      return () => animation.cancel()
    }
    const duration = blockRevealMs()
    if (duration === 0) return
    const animation = node.animate(
      [
        { opacity: 0, transform: 'translateY(0.45rem)' },
        { opacity: 1, transform: 'translateY(0)' },
      ],
      { duration, easing: 'ease-out', fill: 'backwards' },
    )
    return () => animation.cancel()
  }, [enabled, mode, text, children])

  if (mode === 'block') {
    return (
      <div
        className="thinking-reveal"
        ref={(node) => {
          nodeRef.current = node
        }}
      >
        {children}
      </div>
    )
  }

  return (
    <span
      className="thinking-reveal"
      ref={(node) => {
        nodeRef.current = node
      }}
    >
      {text}
    </span>
  )
}
