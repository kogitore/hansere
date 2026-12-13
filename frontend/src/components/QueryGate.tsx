import type { ReactNode } from 'react'
import { ErrorAlert } from './ErrorAlert.tsx'
import { LoadingState } from './LoadingState.tsx'
import type { ApiState } from './apiQuery.ts'

export function QueryGate<T>({ query, loading, children }: { query: ApiState<T>; loading: string; children: (data: T) => ReactNode }) {
  if (query.status === 'loading' || query.data === null) {
    if (query.status === 'error') return <ErrorAlert error={query.error} />
    return <LoadingState label={loading} />
  }
  if (query.status === 'error') return <ErrorAlert error={query.error} />
  return children(query.data)
}
