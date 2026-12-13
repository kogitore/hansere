import { useEffect, useRef, useState } from 'react'
import type { ErrorResponse } from '../api/client.ts'
import { toErrorResponse, type ApiResult } from './errors.ts'

export type ApiState<T> = {
  status: 'loading' | 'error' | 'ready'
  data: T | null
  error: ErrorResponse | null
  reload: () => void
}

export function useApi<T>(load: (signal: AbortSignal) => Promise<ApiResult<T>>, deps: readonly unknown[]): ApiState<T> {
  const loadRef = useRef(load)
  loadRef.current = load
  const [status, setStatus] = useState<'loading' | 'error' | 'ready'>('loading')
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<ErrorResponse | null>(null)
  const [version, setVersion] = useState(0)
  const depKey = JSON.stringify(deps)

  useEffect(() => {
    const controller = new AbortController()
    let active = true
    setStatus('loading')
    setError(null)
    loadRef
      .current(controller.signal)
      .then((result) => {
        if (!active) return
        if (result.response.ok && result.data !== undefined) {
          setData(result.data)
          setStatus('ready')
          return
        }
        setError(toErrorResponse(result.error, result.response))
        setStatus('error')
      })
      .catch((reason: unknown) => {
        if (!active) return
        setError(toErrorResponse(reason))
        setStatus('error')
      })
    return () => {
      active = false
      controller.abort()
    }
  }, [depKey, version])

  return {
    status,
    data,
    error,
    reload: () => setVersion((value) => value + 1),
  }
}
