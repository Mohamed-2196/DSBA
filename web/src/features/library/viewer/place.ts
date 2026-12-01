// Where the student is in a PDF's drawn pages, kept across full screen (COM-431). Going in or out changes what scrolls
// the pages (the window or the canvas, then the full-screen frame), so a scroll offset means nothing on the other side:
// the page at the top of what shows, and how far down it, does. Pages are PdfPages' `[data-page]` boxes and the pen
// preview's `[data-sheet]` sheets.

export interface Place {
  page: Element;
  /** how far down the page the top of the view is, 0–1 */
  at: number;
}

const PAGES = '[data-page], [data-sheet]';

/** The nearest box around `el` that scrolls; null when it is the window. */
function scrollerOf(el: Element): HTMLElement | null {
  for (let p = el.parentElement; p; p = p.parentElement) {
    const { overflowY } = getComputedStyle(p);
    if ((overflowY === 'auto' || overflowY === 'scroll') && p.scrollHeight > p.clientHeight) return p;
  }
  return null;
}

function viewTop(page: Element): number {
  return Math.max(scrollerOf(page)?.getBoundingClientRect().top ?? 0, 0);
}

/** The page at the top of what shows of the pages in `root`, or null when there are none. */
export function placeIn(root: Element | null): Place | null {
  for (const page of root?.querySelectorAll(PAGES) ?? []) {
    const box = page.getBoundingClientRect();
    const top = viewTop(page);
    if (box.height > 0 && box.bottom > top) return { page, at: Math.max(0, (top - box.top) / box.height) };
  }
  return null;
}

/** Scrolls whatever holds `place`'s page now so the place is at the top again. */
export function goBackTo(place: Place): void {
  const { page, at } = place;
  if (!page.isConnected) return;
  const box = page.getBoundingClientRect();
  const by = box.top + at * box.height - viewTop(page);
  const scroller = scrollerOf(page);
  if (scroller) scroller.scrollTop += by;
  else window.scrollBy(0, by);
}
