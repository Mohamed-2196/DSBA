// Where the phone shelf's links go, shared by the shelf (Careers.tsx) and pickRole (CareerPage.tsx).

/**
 * A career's own screen on a phone: the current query with ?role=, as a new history entry marked as opened from the
 * shelf, so "All careers" can go Back instead of replacing.
 */
export function careerScreen(search: string, id: string) {
  const next = new URLSearchParams(search);
  next.set('role', id);
  return { to: { search: `?${next.toString()}` }, state: { careerShelf: true } } as const;
}

/** Whether this screen was opened from the shelf (see careerScreen). */
export function openedFromShelf(state: unknown): boolean {
  return (state as { careerShelf?: boolean } | null)?.careerShelf === true;
}
