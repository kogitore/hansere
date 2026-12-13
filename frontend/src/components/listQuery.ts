import { useCallback } from 'react'
import { useSearchParams } from 'react-router'
import type { ApiState } from './apiQuery.ts'

export const pageSizes = [10, 20, 50] as const
export type PageSize = (typeof pageSizes)[number]

const defaultSize: PageSize = 20

function named(prefix: string, key: string): string {
  return prefix.length === 0 ? key : `${prefix}_${key}`
}

function parsePage(value: string | null): number {
  if (value === null || !/^[1-9]\d*$/.test(value)) return 1
  return Number(value)
}

function parseSize(value: string | null): PageSize {
  if (value === '10' || value === '20' || value === '50') return Number(value) as PageSize
  return defaultSize
}

export type ListQuery = ReturnType<typeof useListQuery>

export function useListQuery(prefix = '') {
  const [params, setSearchParams] = useSearchParams()
  const pageKey = named(prefix, 'page')
  const sizeKey = named(prefix, 'size')
  const page = parsePage(params.get(pageKey))
  const size = parseSize(params.get(sizeKey))

  const write = useCallback(
    (mutate: (next: URLSearchParams) => void) => {
      setSearchParams(
        (current) => {
          const next = new URLSearchParams(current)
          mutate(next)
          return next
        },
        { replace: true },
      )
    },
    [setSearchParams],
  )

  function many(key: string): string[] {
    return params.getAll(named(prefix, key)).filter((value) => value.length > 0)
  }

  function setMany(key: string, values: string[]) {
    const name = named(prefix, key)
    write((next) => {
      next.delete(name)
      next.delete(pageKey)
      for (const value of values) next.append(name, value)
    })
  }

  function text(key: string): string {
    return params.get(named(prefix, key)) ?? ''
  }

  function setText(key: string, value: string) {
    const name = named(prefix, key)
    write((next) => {
      next.delete(pageKey)
      if (value.trim().length === 0) next.delete(name)
      else next.set(name, value)
    })
  }

  function flag(key: string): boolean {
    return params.get(named(prefix, key)) === 'true'
  }

  function setFlag(key: string, value: boolean) {
    const name = named(prefix, key)
    write((next) => {
      next.delete(pageKey)
      if (value) next.set(name, 'true')
      else next.delete(name)
    })
  }

  function tri(key: string): boolean | undefined {
    const raw = params.get(named(prefix, key))
    if (raw === 'true') return true
    if (raw === 'false') return false
    return undefined
  }

  function setTri(key: string, value: boolean | undefined) {
    const name = named(prefix, key)
    write((next) => {
      next.delete(pageKey)
      if (value === undefined) next.delete(name)
      else next.set(name, value ? 'true' : 'false')
    })
  }

  function setPage(nextPage: number) {
    write((next) => {
      if (nextPage <= 1) next.delete(pageKey)
      else next.set(pageKey, String(nextPage))
    })
  }

  function setSize(nextSize: PageSize) {
    write((next) => {
      next.delete(pageKey)
      if (nextSize === defaultSize) next.delete(sizeKey)
      else next.set(sizeKey, String(nextSize))
    })
  }

  function clearFilters(keys: readonly string[]) {
    write((next) => {
      next.delete(pageKey)
      for (const key of keys) next.delete(named(prefix, key))
    })
  }

  return {
    page,
    size,
    limit: size,
    offset: (page - 1) * size,
    search: params.toString(),
    many,
    setMany,
    text,
    setText,
    flag,
    setFlag,
    tri,
    setTri,
    setPage,
    setSize,
    clearFilters,
  }
}

export function itemState<T>(state: ApiState<{ items: T[] }>): ApiState<T[]> {
  return {
    status: state.status,
    data: state.data === null ? null : state.data.items,
    error: state.error,
    reload: state.reload,
  }
}

export function flagSelected(value: boolean | undefined): string[] {
  if (value === true) return ['true']
  if (value === false) return ['false']
  return []
}

export function labelledOptions<T extends string>(values: readonly T[], label: (value: T) => string) {
  return values.map((value) => ({ value, label: label(value) }))
}

export function idOptions<T extends { id: number }>(rows: readonly T[], label: (row: T) => string) {
  return rows.map((row) => ({ value: String(row.id), label: label(row) }))
}

export function numberParams(values: readonly string[]): number[] | undefined {
  if (values.length === 0) return undefined
  return values.map((value) => Number(value))
}

export function picked<T extends string>(values: readonly string[], allowed: readonly T[]): T[] | undefined {
  const next = values.filter((value): value is T => allowed.some((item) => item === value))
  return next.length > 0 ? next : undefined
}

export function activeQuery(includeInactive: boolean, isActive: boolean | undefined, forceVisible: boolean) {
  const widened = forceVisible || includeInactive || isActive === false
  return {
    ...(widened ? { include_inactive: true as const } : {}),
    ...(isActive === undefined ? {} : { is_active: isActive }),
  }
}

export function bindFilters(list: ListQuery, flags: readonly string[]) {
  return {
    onChange(id: string, selected: string[]) {
      if (flags.includes(id)) {
        if (selected[0] === 'true') list.setTri(id, true)
        else if (selected[0] === 'false') list.setTri(id, false)
        else list.setTri(id, undefined)
        return
      }
      list.setMany(id, selected)
    },
    onClear(id: string) {
      list.clearFilters([id])
    },
  }
}
