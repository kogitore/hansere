import { useCallback, useEffect, useRef, useState } from 'react'
import type { ThinkingStep } from './config.ts'
import { thinkingEnabled } from './config.ts'

type VisibleStep = { id: string; text: string; done: boolean }

function show(plan: readonly ThinkingStep[], done: boolean): VisibleStep[] {
  return plan.map((step) => ({ id: step.id, text: step.text, done }))
}

export function useThinking(): {
  run: <T>(steps: readonly ThinkingStep[], task: () => Promise<T>) => Promise<T>
  steps: readonly VisibleStep[]
  running: boolean
} {
  const [steps, setSteps] = useState<readonly VisibleStep[]>([])
  const [running, setRunning] = useState(false)
  const timers = useRef<number[]>([])
  const runId = useRef(0)
  const release = useRef<(() => void) | null>(null)

  useEffect(() => {
    const active = timers
    const token = runId
    const unblock = release
    return () => {
      token.current += 1
      for (const timer of active.current) window.clearTimeout(timer)
      active.current = []
      unblock.current?.()
    }
  }, [])

  const run = useCallback(<T>(plan: readonly ThinkingStep[], task: () => Promise<T>): Promise<T> => {
    release.current?.()
    release.current = null
    runId.current += 1
    const current = runId.current
    for (const timer of timers.current) window.clearTimeout(timer)
    timers.current = []
    setRunning(true)
    setSteps(show(plan, false))

    let taskPromise: Promise<T>
    try {
      taskPromise = task()
    } catch (reason) {
      if (runId.current === current) setRunning(false)
      return Promise.reject(reason)
    }

    const stillCurrent = () => runId.current === current

    if (!thinkingEnabled()) {
      return taskPromise.then(
        (value) => {
          if (stillCurrent()) {
            setSteps(show(plan, true))
            setRunning(false)
          }
          return value
        },
        (reason: unknown) => {
          if (stillCurrent()) setRunning(false)
          throw reason
        },
      )
    }

    let remaining = plan.length
    let markReady: () => void = () => {}
    const marked = new Promise<void>((resolve) => {
      markReady = () => resolve()
      if (remaining === 0) resolve()
    })
    release.current = markReady

    plan.forEach((step, index) => {
      const timer = window.setTimeout(() => {
        if (!stillCurrent()) return
        setSteps((visible) => visible.map((item, itemIndex) => (itemIndex === index ? { ...item, done: true } : item)))
        remaining -= 1
        if (remaining === 0) markReady()
      }, step.delayMs)
      timers.current.push(timer)
    })

    return new Promise<T>((resolve, reject) => {
      taskPromise.then(
        (value) => {
          marked.then(() => {
            if (stillCurrent()) {
              for (const timer of timers.current) window.clearTimeout(timer)
              timers.current = []
              setRunning(false)
            }
            resolve(value)
          }, reject)
        },
        (reason: unknown) => {
          if (stillCurrent()) {
            runId.current += 1
            for (const timer of timers.current) window.clearTimeout(timer)
            timers.current = []
            setRunning(false)
          }
          reject(reason)
        },
      )
    })
  }, [])

  return { run, steps, running }
}
