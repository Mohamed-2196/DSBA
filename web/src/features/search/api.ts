// Site-wide search: GET /api/v1/search?q= (threads, library items, newsletter issues, modules and calendar
// events, each list ranked by the API; the last word matches as a prefix, for search-as-you-type).
import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { api, call } from '../../api/client';

import { MORE_FILES, PER_TYPE } from './search';

export const SEARCH_KEY = ['search'] as const;

export function useSearch(query: string) {
  const q = query.trim().slice(0, 200);
  return useQuery({
    queryKey: [...SEARCH_KEY, q] as const,
    queryFn: ({ signal }) => call(api.GET('/api/v1/search', { params: { query: { q, limit: PER_TYPE } }, signal })),
    enabled: q.length > 0,
    placeholderData: keepPreviousData,
    staleTime: 30_000,
  });
}

/** The longer list of files for "Show more" (MORE_FILES, ranked as in useSearch); off while `query` is empty. */
export function useMoreFiles(query: string) {
  const q = query.trim().slice(0, 200);
  return useQuery({
    queryKey: [...SEARCH_KEY, q, 'library', MORE_FILES] as const,
    queryFn: ({ signal }) =>
      call(api.GET('/api/v1/search', { params: { query: { q, types: ['library'], limit: MORE_FILES } }, signal })),
    enabled: q.length > 0,
    staleTime: 30_000,
  });
}
