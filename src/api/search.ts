import { apiFetch } from './client'
import type { SearchResponse } from './types'

export async function searchDatasets(query: string): Promise<SearchResponse> {
  return apiFetch<SearchResponse>(`/api/search?q=${encodeURIComponent(query)}`)
}

export async function fetchLog(limit = 50) {
  return apiFetch(`/api/log?limit=${limit}`)
}
