//frontend/src/lib/fetchAll.ts
import type { Page } from '../api/types';

/** Reads every page of a paginated list (used so search covers all items, not just the visible page). */
export async function fetchAllPages<T>(
  fetchPage: (offset: number) => Promise<Page<T>>,
  pageSize: number,
  maxPages = 25,
): Promise<T[]> {
  const items: T[] = [];
  for (let i = 0; i < maxPages; i += 1) {
    const page = await fetchPage(i * pageSize);
    items.push(...page.items);
    if (page.items.length === 0 || items.length >= page.total) break;
  }
  return items;
}

/** Wraps a full list as a single Page so it can be rendered by existing page-based UI. */
export function asSinglePage<T>(items: T[], minLimit: number): Page<T> {
  return { items, total: items.length, limit: Math.max(items.length, minLimit), offset: 0 };
}
