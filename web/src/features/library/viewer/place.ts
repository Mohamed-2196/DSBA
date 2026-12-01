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

/** The bars that stay over the pages as the window scrolls (the file's toolbar, Time me); hidden ones measure 0. */
const BARS = '.lib-viewer__toolbar, .lib-timer';

/** The top of what shows of the pages: under their scroller's top edge and under the bars that stay over them. */
function viewTop(page: Element): number {
  const bars = [...document.querySelectorAll(BARS)].map((b) => b.getBoundingClientRect()).filter((r) => r.height > 0);
  return Math.max(scrollerOf(page)?.getBoundingClientRect().top ?? 0, 0, ...bars.map((r) => r.bottom));
}

/** Of pages laid out top to bottom, the one the line at `top` falls on (or the first under it) and how far down it
 *  the line is, 0–1; null when every page is above the line or has no height. */
export function pageAt(
  boxes: readonly { top: number; height: number }[],
  top: number,
): { index: number; at: number } | null {
  const index = boxes.findIndex((b) => b.height > 0 && b.top + b.height > top);
  if (index < 0) return null;
  const box = boxes[index];
  return { index, at: Math.max(0, (top - box.top) / box.height) };
}

/** The page at the top of what shows of the pages in `root`, or null when there are none. */
export function placeIn(root: Element | null): Place | null {
  const pages = [...(root?.querySelectorAll(PAGES) ?? [])];
  if (!pages.length) return null;
  const found = pageAt(
    pages.map((p) => p.getBoundingClientRect()),
    viewTop(pages[0]),
  );
  return found ? { page: pages[found.index], at: found.at } : null;
}

/** Scrolls whatever holds `place`'s page now so the place is at the top again. Measured again after each scroll:
 *  the file's toolbar sticks only once the window has scrolled past it, which moves the top of the view. */
function goBackTo(place: Place): void {
  const { page, at } = place;
  for (let tries = 0; tries < 3 && page.isConnected; tries++) {
    const box = page.getBoundingClientRect();
    const by = box.top + at * box.height - viewTop(page);
    if (Math.abs(by) < 1) return;
    const scroller = scrollerOf(page);
    if (scroller) scroller.scrollTop += by;
    else window.scrollBy(0, by);
  }
}

/** How many frames `holdPlace` watches the page for. */
const HOLD_FRAMES = 30;

/**
 * Brings `place` back to the top now, and again while its page changes size over the next frames: the pen preview
 * fits its pages to the new width a frame or two after the switch (useZoom), which moves them. Returns a stop.
 */
export function holdPlace(place: Place): () => void {
  goBackTo(place);
  let height = place.page.getBoundingClientRect().height;
  let frames = 0;
  let id = 0;
  const tick = () => {
    const now = place.page.getBoundingClientRect().height;
    if (Math.abs(now - height) > 0.5) {
      height = now;
      goBackTo(place);
    }
    if (++frames < HOLD_FRAMES) id = requestAnimationFrame(tick);
  };
  id = requestAnimationFrame(tick);
  return () => cancelAnimationFrame(id);
}
