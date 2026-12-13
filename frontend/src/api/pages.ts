import type { ApiResult } from '../components/errors.ts'

export type PageEnvelope<T> = {
  items: T[]
  total: number
  limit: number
  offset: number
}

const pickerLimit = 100

export async function fetchAllPages<T>(
  load: (window: { limit: number; offset: number }, signal: AbortSignal) => Promise<ApiResult<PageEnvelope<T>>>,
  signal: AbortSignal,
): Promise<ApiResult<T[]>> {
  const items: T[] = []
  let offset = 0
  let response = new Response(null, { status: 200 })
  for (;;) {
    const result = await load({ limit: pickerLimit, offset }, signal)
    response = result.response
    if (!result.response.ok || result.data === undefined) {
      return { error: result.error, response: result.response }
    }
    items.push(...result.data.items)
    const next = offset + result.data.items.length
    if (result.data.items.length === 0 || next >= result.data.total || result.data.items.length < pickerLimit) {
      return { data: items, response }
    }
    offset = next
  }
}
