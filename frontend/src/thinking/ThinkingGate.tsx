import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import type { ErrorResponse } from '../api/client.ts'
import { ErrorAlert } from '../components/ErrorAlert.tsx'
import { LoadingState } from '../components/LoadingState.tsx'
import type { ThinkingStep } from './config.ts'
import { thinkingEnabled } from './config.ts'
import { Reveal } from './Reveal.tsx'
import { Shimmer } from './Shimmer.tsx'
import { Skeleton } from './Skeleton.tsx'
import { ThinkingSteps } from './ThinkingSteps.tsx'
import { useThinking } from './useThinking.ts'
import './thinking.css'

export type ThinkingQuery<T> = {
  status: 'loading' | 'error' | 'ready'
  data: T | null
  error: ErrorResponse | null
}

export function ThinkingPlaceholder() {
  return (
    <div className="thinking-placeholder">
      <Shimmer />
      <Skeleton />
      <Skeleton />
      <Skeleton />
    </div>
  )
}

function planKeyOf(plan: readonly ThinkingStep[] | null): string | null {
  if (plan === null) return null
  return plan.map((step) => `${step.id}:${step.text}`).join('\n')
}

export function useStagedContent(plan: readonly ThinkingStep[] | null): {
  steps: ReturnType<typeof useThinking>['steps']
  hold: boolean
} {
  const thinking = useThinking()
  const planRef = useRef(plan)
  planRef.current = plan
  const planKey = planKeyOf(plan)
  const [releasedKey, setReleasedKey] = useState<string | null>(null)

  useEffect(() => {
    const current = planRef.current
    if (planKey === null || current === null) return
    let active = true
    void thinking.run(current, async () => current).then(() => {
      if (!active) return
      setReleasedKey(planKey)
    })
    return () => {
      active = false
    }
  }, [planKey, thinking.run])

  return { steps: thinking.steps, hold: thinkingEnabled() && planKey !== releasedKey }
}

export function ThinkingGate<T>({
  query,
  loading,
  plan,
  children,
}: {
  query: ThinkingQuery<T>
  loading: string
  plan: readonly ThinkingStep[] | null
  children: (data: T) => ReactNode
}) {
  const data = query.status === 'ready' ? query.data : null
  const staged = useStagedContent(data !== null ? plan : null)
  if (data === null) {
    if (query.status === 'error') return <ErrorAlert error={query.error} />
    return (
      <>
        <LoadingState label={loading} />
        <ThinkingPlaceholder />
      </>
    )
  }
  return (
    <>
      {staged.steps.length > 0 ? <ThinkingSteps steps={staged.steps} /> : null}
      {staged.hold ? <ThinkingPlaceholder /> : <Reveal mode="block">{children(data)}</Reveal>}
    </>
  )
}
