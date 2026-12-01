// A library PDF's preview with a pen (COM-386): on a device whose main input is touch (a Samsung tablet, an iPad, a
// phone), the student writes on the paper right in its preview; the ink goes into their note over that PDF, the one
// "Annotate in my notebook" opens. With a mouse or trackpad (a laptop), the preview is what it was: the browser's own
// viewer in a frame when the window is wide, the Hub's drawn pages when it is narrow, and no pen either way.
import fs from 'node:fs';
import type { Browser, CDPSession, Page } from '@playwright/test';
import { expect, test } from './fixtures';
import { api, env, makeFiles, personaContext, prepareContext, remember, switchBack, switchOn } from './support';

test.describe.configure({ mode: 'serial' });

test.beforeAll(async ({ browser }) => switchOn(browser, 'preview-pen', ['notes', 'library.questions']));
test.afterAll(async ({ browser }) => switchBack(browser, 'preview-pen'));

interface Item {
  id: string;
  slug: string;
}
interface NoteList {
  items: { id: string }[];
}
interface InkSheetOut {
  strokes: unknown[];
}

let item: Item | null = null;

test('the rep shares a PDF for the preview-pen checks', async ({ rep, run }) => {
  const files = makeFiles(run.tag);
  const pdf = `${files.dir}/preview-pen-${run.tag}.pdf`;
  fs.copyFileSync(files.pdf, pdf);
  await rep.goto('/library?upload=1');
  const dialog = rep.getByRole('dialog');
  await dialog.locator('input[type="file"]').setInputFiles(pdf);
  await dialog.getByLabel('Title').fill(`ST2133 preview pen [e2e ${run.tag}]`);
  await dialog.getByLabel('Module').selectOption('economics');
  await dialog.getByLabel('Type').selectOption('notes');
  const [resp] = await Promise.all([
    rep.waitForResponse((r) => r.url().endsWith('/api/v1/library/items') && r.request().method() === 'POST', {
      timeout: 30_000,
    }),
    dialog.locator('[data-hub="upload-submit"]').click(),
  ]);
  expect(resp.status(), await resp.text()).toBe(201);
  item = (await resp.json()) as Item;
  remember('items', item.id);
});

/** Says the browser shows PDFs itself (as desktop Chrome and Safari do), so the wide laptop preview is the frame. */
async function showsPdfs(page: Page) {
  await page.addInitScript(() => {
    Object.defineProperty(Navigator.prototype, 'pdfViewerEnabled', { get: () => true, configurable: true });
  });
}

test('with a mouse, the preview is unchanged: the frame at 1440, the drawn pages at 600, and no pen', async ({
  browser,
}, testInfo) => {
  if (!item) throw new Error('No PDF was shared');
  const ctx = await personaContext(browser, 'sara');
  const page = await ctx.newPage();
  try {
    await showsPdfs(page);
    expect(await page.evaluate(() => matchMedia('(pointer: fine)').matches)).toBe(true);
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto(`/library/${item.slug}`);
    await expect(page.locator('main iframe[data-hub="file-preview"]')).toBeVisible();
    await expect(page.locator('[data-hub="annotate-in-notebook"]')).toBeVisible();
    await expect(page.locator('[data-hub="preview-pen"]')).toHaveCount(0);
    await expect(page.locator('[data-hub="pdf-full"]')).toHaveCount(0); // the frame keeps the browser's own viewer
    await page.waitForTimeout(2500); // Chrome's own viewer draws the page in the frame, for the before/after shots
    await page.screenshot({ path: testInfo.outputPath('laptop-1440.png') });

    await page.setViewportSize({ width: 600, height: 900 });
    await page.reload();
    await expect(page.locator('[data-hub="file-pdf-pages"]').getByRole('img', { name: 'Page 1' })).toBeVisible({
      timeout: 30_000,
    });
    await expect(page.locator('main iframe')).toHaveCount(0);
    await expect(page.locator('[data-hub="preview-pen"]')).toHaveCount(0);
    await page.screenshot({ path: testInfo.outputPath('laptop-600.png') });
  } finally {
    await ctx.close();
  }
});

/** A line on the screen through Chrome's own touch input (CDP), so `touch-action` decides as it does for an S Pen. */
async function touchLine(cdp: CDPSession, from: { x: number; y: number }, dx: number, dy: number): Promise<void> {
  const at = (i: number) => [{ x: from.x + (dx * i) / 12, y: from.y + (dy * i) / 12 + (i % 2) * 4 }];
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: at(0) });
  for (let i = 1; i <= 12; i++) {
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: at(i) });
    await new Promise((r) => setTimeout(r, 16));
  }
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
}

/** Sara on a touch device of this size; touches report as a pen while `touchIsPen` is set (Chrome on Android sends
 *  the S Pen down the touch path, so this is the pen as Chrome handles it). */
async function onTouch(browser: Browser, width: number, height: number) {
  const ctx = await personaContext(browser, 'sara', { mobile: true });
  await ctx.addInitScript(() => {
    const own = Object.getOwnPropertyDescriptor(PointerEvent.prototype, 'pointerType')?.get;
    if (!own) throw new Error('PointerEvent.prototype.pointerType has no getter, so the pen cannot be simulated');
    Object.defineProperty(PointerEvent.prototype, 'pointerType', {
      configurable: true,
      get(this: PointerEvent): string {
        const type = own.call(this) as string;
        return type === 'touch' && (window as Window & { touchIsPen?: boolean }).touchIsPen ? 'pen' : type;
      },
    });
  });
  const page = await ctx.newPage();
  await showsPdfs(page); // an iPad's Safari shows PDFs itself: the pen preview is picked by the pointer, not by that
  await page.setViewportSize({ width, height });
  const cdp = await ctx.newCDPSession(page);
  const penTouches = (on: boolean) =>
    page.evaluate((v) => ((window as Window & { touchIsPen?: boolean }).touchIsPen = v), on);
  return { ctx, page, cdp, penTouches };
}

for (const [device, width, height] of [
  ['a Samsung tablet in landscape', 1280, 800],
  ['an iPad', 1024, 1366],
  ['a phone', 390, 844],
] as const) {
  test(`on ${device} (${width}×${height}), the pen writes two lines on the preview; they stay and are in the note`, async ({
    browser,
  }, testInfo) => {
    if (!item) throw new Error('No PDF was shared');
    const { id: itemId, slug } = item;
    const { ctx, page, cdp, penTouches } = await onTouch(browser, width, height);
    const mine = async () =>
      (await api<NoteList>(page, 'GET', `/api/v1/notes?library_item_id=${itemId}&limit=1`)).body.items[0]?.id ?? null;
    const ink = async () => {
      const id = await mine();
      return id ? (await api<InkSheetOut>(page, 'GET', `/api/v1/notes/${id}/ink/0`)).body.strokes.length : 0;
    };
    const lines = page.locator('[data-hub="preview-pen-pages"] [data-sheet="0"] .ink-sheet path');
    try {
      expect(await page.evaluate(() => matchMedia('(pointer: coarse)').matches)).toBe(true);
      await page.goto(`/library/${slug}`);
      await expect(page.locator('[data-hub="preview-pen"]')).toBeVisible({ timeout: 30_000 });
      await expect(page.locator('main iframe')).toHaveCount(0);
      expect(await mine()).toBeNull(); // looking makes no note
      const sheet = page.locator('[data-hub="preview-pen-pages"] [data-sheet="0"]');
      await expect(sheet.locator('canvas')).toBeVisible({ timeout: 30_000 });
      await sheet.scrollIntoViewIfNeeded();
      const box = await sheet.boundingBox();
      if (!box) throw new Error('Page 1 is not on screen');
      const x = box.x + box.width * 0.15;
      const y = Math.max(box.y, 0) + 120;

      // The pen writes a line, lifts, and writes a second one.
      await penTouches(true);
      await touchLine(cdp, { x, y }, box.width * 0.5, 0);
      await expect.poll(ink, { timeout: 15_000 }).toBe(1);
      await touchLine(cdp, { x, y: y + 40 }, box.width * 0.5, 6);
      await expect.poll(ink, { timeout: 15_000 }).toBe(2);
      await expect(lines).toHaveCount(2);
      await page.screenshot({ path: testInfo.outputPath(`pen-${width}x${height}.png`) });

      // A finger scrolls the page and writes nothing.
      await penTouches(false);
      const before = (await sheet.boundingBox())?.y ?? 0;
      await touchLine(cdp, { x: x + 40, y: Math.min(height - 80, y + 300) }, 0, -250);
      await expect.poll(async () => (await sheet.boundingBox())?.y ?? 0).toBeLessThan(before - 40);
      await page.waitForTimeout(1200);
      expect(await ink()).toBe(2);

      // Back later: the ink is still on the preview.
      await page.reload();
      await expect(lines).toHaveCount(2, { timeout: 30_000 });

      // "Annotate in my notebook" opens the same note, with the same two lines on page 1, and makes no second one.
      const id = await mine();
      const inBar = page.locator('[data-hub="annotate-in-notebook"]');
      if (await inBar.isVisible()) await inBar.click();
      else {
        await page.locator('[data-hub="file-toolbar"]').getByRole('button', { name: 'More actions' }).click();
        await page.getByRole('menuitem', { name: 'Annotate in my notebook' }).click();
      }
      await expect(page).toHaveURL(new RegExp(`/notes/${id}$`));
      await expect(page.locator('[data-hub="note-surface"] [data-sheet="0"] .ink-sheet path')).toHaveCount(2, {
        timeout: 30_000,
      });
    } finally {
      const id = await mine();
      if (id) await api(page, 'DELETE', `/api/v1/notes/${id}`);
      await ctx.close();
    }
  });
}

test('on a tablet, a paper opened at a tagged question marks it, with the pen on its pages', async ({
  browser,
  rep,
  run,
}) => {
  const files = makeFiles(run.tag);
  await rep.goto('/library?upload=1');
  const dialog = rep.getByRole('dialog');
  await dialog.locator('input[type="file"]').setInputFiles(files.paper);
  await dialog.getByLabel('Title').fill(`EC1002 preview pen paper May 2024 [e2e ${run.tag}]`);
  await dialog.getByLabel('Module').selectOption('economics');
  await dialog.getByLabel('Type').selectOption('past-paper');
  await dialog.getByLabel('Exam year').fill('2024');
  await dialog.getByLabel('Session').selectOption('may');
  const [resp] = await Promise.all([
    rep.waitForResponse((r) => r.url().endsWith('/api/v1/library/items') && r.request().method() === 'POST', {
      timeout: 30_000,
    }),
    dialog.locator('[data-hub="upload-submit"]').click(),
  ]);
  expect(resp.status(), await resp.text()).toBe(201);
  await rep.keyboard.press('Escape');
  const paper = (await resp.json()) as Item;
  remember('items', paper.id);
  const mod = await api<{ chapters: { id: string }[] }>(rep, 'GET', '/api/v1/modules/economics');
  const tagged = await api(rep, 'POST', `/api/v1/library/items/${paper.id}/questions`, {
    question: 2,
    chapterId: mod.body.chapters[0]?.id ?? '',
    page: 1,
  });
  expect(tagged.status).toBe(201);

  const { ctx, page } = await onTouch(browser, 1280, 800);
  try {
    await page.goto(`/library/${paper.slug}?page=1#q2`);
    const pages = page.locator('[data-hub="preview-pen-pages"]');
    await expect(pages.locator('[data-hub="question-mark"]')).toBeVisible({ timeout: 30_000 });
    await expect(pages.locator('[data-hub="question-mark"]')).toContainText('Q2');
    await expect(
      page.locator('[data-hub="preview-pen"]').getByRole('button', { name: 'Pen', exact: true }),
    ).toBeVisible();
    await expect(page.locator('[data-hub="file-toolbar"]').getByRole('button', { name: 'Time me' })).toBeVisible();
  } finally {
    await ctx.close();
  }
});

test('a guest on a tablet is asked to sign in before writing', async ({ browser }) => {
  if (!item) throw new Error('No PDF was shared');
  const ctx = await browser.newContext({
    baseURL: env.baseURL,
    viewport: { width: 1280, height: 800 },
    isMobile: true,
    hasTouch: true,
  });
  await prepareContext(ctx);
  const page = await ctx.newPage();
  try {
    await page.goto(`/library/${item.slug}`);
    const bar = page.locator('[data-hub="preview-pen"]');
    await expect(bar).toBeVisible({ timeout: 30_000 });
    await bar.getByRole('button', { name: 'Pen', exact: true }).tap();
    await expect(page.getByRole('dialog')).toContainText('Sign in to write on this file');
  } finally {
    await ctx.close();
  }
});

/** Sara's note over the shared PDF, and the number of strokes on its page 1, from the API (0 without a note). */
function noteOf(page: Page, itemId: string) {
  const mine = async () =>
    (await api<NoteList>(page, 'GET', `/api/v1/notes?library_item_id=${itemId}&limit=1`)).body.items[0]?.id ?? null;
  const ink = async () => {
    const id = await mine();
    return id ? (await api<InkSheetOut>(page, 'GET', `/api/v1/notes/${id}/ink/0`)).body.strokes.length : 0;
  };
  const remove = async () => {
    const id = await mine();
    if (id) await api(page, 'DELETE', `/api/v1/notes/${id}`);
  };
  return { mine, ink, remove };
}

/** Where to write on page 1 of the pen preview, once it is drawn. */
async function firstPage(page: Page) {
  const sheet = page.locator('[data-hub="preview-pen-pages"] [data-sheet="0"]');
  await expect(sheet.locator('canvas')).toBeVisible({ timeout: 30_000 });
  await sheet.scrollIntoViewIfNeeded();
  const box = await sheet.boundingBox();
  if (!box) throw new Error('Page 1 is not on screen');
  return { sheet, box, x: box.x + box.width * 0.15, y: Math.max(box.y, 0) + 120 };
}

test('lines written while the note is being made all go into it, and undo and redo still work (review I3)', async ({
  browser,
}) => {
  if (!item) throw new Error('No PDF was shared');
  const { ctx, page, cdp, penTouches } = await onTouch(browser, 1280, 800);
  const note = noteOf(page, item.id);
  const lines = page.locator('[data-hub="preview-pen-pages"] [data-sheet="0"] .ink-sheet path');
  // The note is made slowly, so the second line is written while it is on its way.
  let release: () => void = () => undefined;
  const held = new Promise<void>((go) => (release = go));
  await page.route('**/api/v1/notes/annotate', async (route) => {
    await held;
    await route.continue();
  });
  try {
    await page.goto(`/library/${item.slug}`);
    const { box, x, y } = await firstPage(page);
    await penTouches(true);
    await touchLine(cdp, { x, y }, box.width * 0.5, 0);
    await touchLine(cdp, { x, y: y + 40 }, box.width * 0.5, 6);
    await expect(lines).toHaveCount(2);
    await expect(page.locator('[data-hub="preview-pen-state"]')).toHaveText('Saving…');
    release();
    await expect.poll(note.ink, { timeout: 15_000 }).toBe(2);

    const bar = page.locator('[data-hub="preview-pen"]');
    await bar.getByRole('button', { name: 'Undo' }).click();
    await expect(lines).toHaveCount(1);
    await expect.poll(note.ink, { timeout: 15_000 }).toBe(1);
    await bar.getByRole('button', { name: 'Redo' }).click();
    await expect(lines).toHaveCount(2);
    await expect.poll(note.ink, { timeout: 15_000 }).toBe(2);
  } finally {
    await note.remove();
    await ctx.close();
  }
});

test('when the note doesn’t load, the bar says so and Try again brings the writing back (review I2)', async ({
  browser,
}) => {
  if (!item) throw new Error('No PDF was shared');
  const { ctx, page } = await onTouch(browser, 1280, 800);
  const note = noteOf(page, item.id);
  try {
    const made = await api<{ id: string }>(page, 'POST', '/api/v1/notes/annotate', { libraryItemId: item.id });
    const one = {
      id: 'e2e-line',
      tool: 'pen',
      color: '#1f2933',
      width: 2.6,
      points: [100, 100, 0.5, 300, 100, 0.5, 500, 104, 0.5],
    };
    expect((await api(page, 'PUT', `/api/v1/notes/${made.body.id}/ink/0`, { strokes: [one], version: 0 })).status).toBe(
      200,
    );
    const fail = (route: { fulfill: (r: object) => Promise<void> }) =>
      route.fulfill({
        status: 503,
        contentType: 'application/json',
        body: '{"error":{"code":"internal","message":"x"}}',
      });
    await page.route(`**/api/v1/notes/${made.body.id}`, fail);
    await page.goto(`/library/${item.slug}`);
    const state = page.locator('[data-hub="preview-pen-state"]');
    await expect(state).toContainText('Your writing didn’t load', { timeout: 30_000 });
    await page.unroute(`**/api/v1/notes/${made.body.id}`);
    await state.getByRole('button', { name: 'Try again' }).click();
    await expect(page.locator('[data-hub="preview-pen-pages"] [data-sheet="0"] .ink-sheet path')).toHaveCount(1, {
      timeout: 30_000,
    });
    await expect(state).not.toContainText('didn’t load');
  } finally {
    await note.remove();
    await ctx.close();
  }
});

test('on a 360 phone the bar holds still from “Saving…” to “Saved”; shots for the design check', async ({
  browser,
}, testInfo) => {
  if (!item) throw new Error('No PDF was shared');
  const { ctx, page, cdp, penTouches } = await onTouch(browser, 360, 740);
  const note = noteOf(page, item.id);
  let release: () => void = () => undefined;
  const held = new Promise<void>((go) => (release = go));
  await page.route('**/api/v1/notes/*/ink/0', async (route) => {
    if (route.request().method() === 'PUT') await held;
    await route.continue();
  });
  try {
    await page.goto(`/library/${item.slug}`);
    const bar = page.locator('[data-hub="preview-pen"] .lib-pen__bar');
    const link = bar.getByRole('link', { name: 'Open in your PDF viewer' });
    const { box, x, y } = await firstPage(page);
    const before = { bar: await bar.boundingBox(), link: await link.boundingBox() };
    await penTouches(true);
    await touchLine(cdp, { x, y }, box.width * 0.5, 0);
    const state = page.locator('[data-hub="preview-pen-state"]');
    // the line waits for the pen to rest: no "Saving…" until a save has been on its way a moment (COM-434)
    await expect(state).toHaveText('Writing in your notebook');
    const writing = { bar: await bar.boundingBox(), link: await link.boundingBox() };
    await page.screenshot({ path: testInfo.outputPath('phone-360-writing.png') });
    await expect(state).toHaveText('Saving…', { timeout: 15_000 });
    const saving = { bar: await bar.boundingBox(), link: await link.boundingBox() };
    await page.screenshot({ path: testInfo.outputPath('phone-360-saving.png') });
    release();
    await expect(state).toHaveText('Saved in your notebook', { timeout: 15_000 });
    const saved = { bar: await bar.boundingBox(), link: await link.boundingBox() };
    await page.screenshot({ path: testInfo.outputPath('phone-360-saved.png') });
    for (const at of [writing, saving, saved]) {
      expect(at.bar?.height).toBe(before.bar?.height);
      expect(at.link?.x).toBe(before.link?.x);
      expect(at.link?.y).toBe(before.link?.y);
    }

    // Dark, at 390 and 1280; then a page written on elsewhere at once (the conflict line), at 1280.
    await page.setViewportSize({ width: 1280, height: 800 });
    // the rail's Theme switch (a radio group at this width); the choice stays as the window narrows
    const toggle = (to: 'dark' | 'light') =>
      page.getByRole('radio', { name: to === 'dark' ? 'Dark theme' : 'Light theme' }).click();
    await toggle('dark');
    for (const [w, h] of [
      [1280, 800],
      [390, 844],
    ] as const) {
      await page.setViewportSize({ width: w, height: h });
      await page.waitForTimeout(800);
      await page.screenshot({ path: testInfo.outputPath(`dark-${w}.png`) });
    }
    await page.setViewportSize({ width: 1280, height: 800 });
    await toggle('light');
    await page.unroute('**/api/v1/notes/*/ink/0');
    const id = await note.mine();
    const theirs = {
      id: 'elsewhere',
      tool: 'pen',
      color: '#1558f0',
      width: 2.6,
      points: [100, 400, 0.5, 600, 400, 0.5, 700, 404, 0.5],
    };
    const now = await api<{ version: number }>(page, 'GET', `/api/v1/notes/${id}/ink/0`);
    await api(page, 'PUT', `/api/v1/notes/${id}/ink/0`, { strokes: [theirs], version: now.body.version });
    const again = await firstPage(page);
    await touchLine(cdp, { x: again.x, y: again.y + 80 }, again.box.width * 0.4, 0);
    await expect(state).toHaveText('Changed elsewhere: open it in your notebook', { timeout: 15_000 });
    await page.screenshot({ path: testInfo.outputPath('conflict-1280.png') });
  } finally {
    await note.remove();
    await ctx.close();
  }
});

// ── Full screen (COM-431): the drawn pages over the rail, the top bar, the file's head and toolbar and its details ──

/** Every corner and edge of the window shows the file viewer, so nothing of the app is left around it. */
async function viewerCoversScreen(page: Page): Promise<boolean> {
  return page.evaluate(() => {
    const [w, h] = [innerWidth, innerHeight];
    const points = [
      [4, 4],
      [w / 2, 4],
      [w - 4, 4],
      [4, h / 2],
      [w - 4, h / 2],
      [4, h - 4],
      [w - 4, h - 4],
    ];
    return points.every(([x, y]) => document.elementFromPoint(x, y)?.closest('[data-hub="file-viewer"]'));
  });
}

/** The share of the window the pages' scroller takes. */
async function shareOfScreen(page: Page, selector: string): Promise<number> {
  const box = await page.locator(selector).boundingBox();
  const size = page.viewportSize();
  if (!box || !size) throw new Error(`${selector} is not on screen`);
  const w = Math.min(box.x + box.width, size.width) - Math.max(box.x, 0);
  const h = Math.min(box.y + box.height, size.height) - Math.max(box.y, 0);
  return (Math.max(w, 0) * Math.max(h, 0)) / (size.width * size.height);
}

async function rest(page: Page, slug: string) {
  await expect(page.locator('[data-hub="file-toolbar"]')).toBeVisible();
  await expect(page.locator('.lib-viewer__head')).toBeVisible();
  expect(await viewerCoversScreen(page)).toBe(false);
  expect(new URL(page.url()).pathname).toBe(`/library/${slug}`);
}

async function inFull(page: Page, pages: string) {
  await expect(page.locator('[data-hub="file-viewer"]')).toHaveClass(/lib-viewer--full/);
  await expect(page.locator('[data-hub="file-toolbar"]')).toBeHidden();
  await expect(page.locator('.lib-viewer__head')).toBeHidden();
  await expect(page.locator('#lib-file-meta')).toBeHidden();
  await expect(page.getByRole('button', { name: 'Leave full screen' })).toBeVisible();
  await expect.poll(() => viewerCoversScreen(page)).toBe(true);
  expect(await shareOfScreen(page, pages)).toBeGreaterThan(0.8);
}

for (const [device, width, height] of [
  ['a Samsung tablet in landscape', 1280, 800],
  ['a phone', 390, 844],
] as const) {
  test(`on ${device} (${width}×${height}), Full screen lays the pen preview over everything; the ink stays; Esc leaves it`, async ({
    browser,
  }, testInfo) => {
    if (!item) throw new Error('No PDF was shared');
    const { id: itemId, slug } = item;
    const { ctx, page, cdp, penTouches } = await onTouch(browser, width, height);
    const mine = async () =>
      (await api<NoteList>(page, 'GET', `/api/v1/notes?library_item_id=${itemId}&limit=1`)).body.items[0]?.id ?? null;
    const pages = '[data-hub="preview-pen-pages"]';
    const lines = page.locator(`${pages} [data-sheet="0"] .ink-sheet path`);
    try {
      await page.goto(`/library/${slug}`);
      const sheet = page.locator(`${pages} [data-sheet="0"]`);
      await expect(sheet.locator('canvas')).toBeVisible({ timeout: 30_000 });
      await sheet.scrollIntoViewIfNeeded();
      const box = await sheet.boundingBox();
      if (!box) throw new Error('Page 1 is not on screen');
      await penTouches(true);
      await touchLine(cdp, { x: box.x + box.width * 0.15, y: Math.max(box.y, 0) + 120 }, box.width * 0.5, 0);
      await expect(lines).toHaveCount(1);
      await penTouches(false);
      await page.screenshot({ path: testInfo.outputPath(`normal-${width}x${height}.png`) });
      // the same scroller before and after: the preview isn't mounted again (its zoom, undo and ink stay)
      await page.evaluate(
        (sel) => ((window as Window & { pages?: Element | null }).pages = document.querySelector(sel)),
        pages,
      );

      await page.locator('[data-hub="pdf-full"]').tap();
      await inFull(page, pages);
      await expect(lines).toHaveCount(1);
      // a tap shows no tooltip: it would stay over the page (COM-437 F2); the 350 ms it waits for, and more
      await page.waitForTimeout(700);
      await expect(page.getByRole('tooltip')).toHaveCount(0);
      expect(
        await page.evaluate(
          (sel) => (window as Window & { pages?: Element | null }).pages === document.querySelector(sel),
          pages,
        ),
      ).toBe(true);
      await page.screenshot({ path: testInfo.outputPath(`full-${width}x${height}.png`) });

      // The pen writes in full screen too.
      const inFullBox = await sheet.boundingBox();
      if (!inFullBox) throw new Error('Page 1 is not on screen in full screen');
      await penTouches(true);
      await touchLine(
        cdp,
        { x: inFullBox.x + inFullBox.width * 0.15, y: Math.max(inFullBox.y, 0) + 200 },
        inFullBox.width * 0.5,
        0,
      );
      await expect(lines).toHaveCount(2);
      await penTouches(false);

      // Esc leaves full screen, not the file; the button does too.
      await page.keyboard.press('Escape');
      await rest(page, slug);
      await expect(lines).toHaveCount(2);
      await page.locator('[data-hub="pdf-full"]').tap();
      await inFull(page, pages);
      await page.getByRole('button', { name: 'Leave full screen' }).tap();
      await rest(page, slug);
      await expect(lines).toHaveCount(2);
      expect(
        await page.evaluate(
          (sel) => (window as Window & { pages?: Element | null }).pages === document.querySelector(sel),
          pages,
        ),
      ).toBe(true);
    } finally {
      const id = await mine();
      if (id) await api(page, 'DELETE', `/api/v1/notes/${id}`);
      await ctx.close();
    }
  });
}

test('the Hub’s drawn pages (a laptop whose browser can’t show PDFs) have Full screen too; Esc leaves it', async ({
  browser,
}, testInfo) => {
  if (!item) throw new Error('No PDF was shared');
  const ctx = await personaContext(browser, 'sara');
  const page = await ctx.newPage();
  try {
    await page.addInitScript(() => {
      Object.defineProperty(Navigator.prototype, 'pdfViewerEnabled', { get: () => false, configurable: true });
    });
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto(`/library/${item.slug}`);
    const pages = '[data-hub="file-pdf-pages"] .lib-pdf__pages';
    await expect(page.locator('[data-hub="file-pdf-pages"]').getByRole('img', { name: 'Page 1' })).toBeVisible({
      timeout: 30_000,
    });
    await expect(page.locator('main iframe')).toHaveCount(0);
    await page.screenshot({ path: testInfo.outputPath('pages-normal-1280x800.png') });

    // a mouse's hover still shows the tooltip, and leaving takes it away (COM-445: taps show none)
    await page.locator('[data-hub="pdf-full"]').hover();
    await expect(page.getByRole('tooltip')).toHaveText('Full screen');
    await page.mouse.move(640, 600);
    await expect(page.getByRole('tooltip')).toHaveCount(0);

    await page.locator('[data-hub="pdf-full"]').click();
    await inFull(page, pages);
    await expect(page.getByRole('button', { name: 'Leave full screen' })).toHaveAttribute('aria-pressed', 'true');
    await page.screenshot({ path: testInfo.outputPath('pages-full-1280x800.png') });

    await page.keyboard.press('Escape');
    await rest(page, item.slug);
    await expect(page.getByRole('button', { name: 'Full screen' })).toHaveAttribute('aria-pressed', 'false');
  } finally {
    await ctx.close();
  }
});

// ── Full screen keeps the student's place in the paper (review COM-436 I1/I2, COM-437 F1): a six-page PDF ──

let long: Item | null = null;

test('the rep shares a six-page PDF for the full-screen place checks', async ({ rep, run }) => {
  const files = makeFiles(run.tag);
  await rep.goto('/library?upload=1');
  const dialog = rep.getByRole('dialog');
  await dialog.locator('input[type="file"]').setInputFiles(files.long);
  await dialog.getByLabel('Title').fill(`ST2133 revision pack [e2e ${run.tag}]`);
  await dialog.getByLabel('Module').selectOption('economics');
  await dialog.getByLabel('Type').selectOption('notes');
  const [resp] = await Promise.all([
    rep.waitForResponse((r) => r.url().endsWith('/api/v1/library/items') && r.request().method() === 'POST', {
      timeout: 30_000,
    }),
    dialog.locator('[data-hub="upload-submit"]').click(),
  ]);
  expect(resp.status(), await resp.text()).toBe(201);
  long = (await resp.json()) as Item;
  remember('items', long.id);
});

/** The top of what shows of the pages in `scroller`, in pages: 2.4 is 40% down page 3. The view's top is under the
 *  scroller's edge when it scrolls, and under the file's toolbar and Time me when they stay over the pages. */
function placeInPages(page: Page, scroller: string): Promise<number> {
  return page.evaluate((sel) => {
    const box = document.querySelector(sel);
    if (!box) throw new Error(`${sel} is not there`);
    const scrolls = ['auto', 'scroll'].includes(getComputedStyle(box).overflowY);
    const bars = Array.from(document.querySelectorAll('.lib-viewer__toolbar, .lib-timer'))
      .map((b) => b.getBoundingClientRect())
      .filter((r) => r.height > 0)
      .map((r) => r.bottom);
    const top = Math.max(0, scrolls ? box.getBoundingClientRect().top : 0, ...bars);
    const pages = Array.from(box.querySelectorAll('[data-page], [data-sheet]')).map((p) => p.getBoundingClientRect());
    const i = pages.findIndex((r) => r.height > 0 && r.bottom > top);
    if (i < 0) throw new Error('No page under the top of the view');
    return i + (top - pages[i].top) / pages[i].height;
  }, scroller);
}

/** Scrolls `scroller` (or the window, when it doesn't scroll) so the view's top is `at` pages in. */
async function scrollToPages(page: Page, scroller: string, at: number): Promise<void> {
  const now = await placeInPages(page, scroller);
  await page.evaluate(
    ([sel, pages]) => {
      const box = document.querySelector(sel);
      if (!box) return;
      const first = box.querySelector('[data-page], [data-sheet]')?.getBoundingClientRect();
      const height = first?.height ?? 0;
      const by = pages * (height + 8); // pages are 8 apart, near enough for a start
      if (['auto', 'scroll'].includes(getComputedStyle(box).overflowY)) box.scrollTop += by;
      else window.scrollBy(0, by);
    },
    [scroller, at - now] as const,
  );
  // then exactly, in the page's own height
  const next = await placeInPages(page, scroller);
  await page.evaluate(
    ([sel, miss]) => {
      const box = document.querySelector(sel);
      const first = box?.querySelector('[data-page], [data-sheet]')?.getBoundingClientRect();
      if (!box || !first) return;
      if (['auto', 'scroll'].includes(getComputedStyle(box).overflowY)) box.scrollTop += miss * first.height;
      else window.scrollBy(0, miss * first.height);
    },
    [scroller, at - next] as const,
  );
}

const near = (page: Page, scroller: string, at: number, within: number) =>
  expect.poll(async () => Math.abs((await placeInPages(page, scroller)) - at), { timeout: 5000 }).toBeLessThan(within);

test('on a phone, the pen preview comes out of full screen where the student was: the window too (COM-436 I1)', async ({
  browser,
}) => {
  if (!long) throw new Error('No six-page PDF was shared');
  const { ctx, page } = await onTouch(browser, 390, 844);
  const pages = '[data-hub="preview-pen-pages"]';
  try {
    await page.goto(`/library/${long.slug}`);
    await expect(page.locator(`${pages} [data-sheet="5"]`)).toBeAttached({ timeout: 30_000 });
    await expect(page.locator(`${pages} [data-sheet="0"] canvas`)).toBeVisible({ timeout: 30_000 });
    // the window scrolled as far as the pen's bar stays in reach: the file's head gone, the toolbar stuck at the top
    await page.evaluate(() => {
      const bar = document.querySelector('.lib-pen__bar')?.getBoundingClientRect();
      const toolbar = document.querySelector('.lib-viewer__toolbar');
      if (!bar || !toolbar) return;
      const stuckAt = parseFloat(getComputedStyle(toolbar).top) + toolbar.getBoundingClientRect().height;
      window.scrollBy(0, bar.top - stuckAt - 4);
    });
    await scrollToPages(page, pages, 2.4);
    const before = await placeInPages(page, pages);
    const windowY = await page.evaluate(() => scrollY);
    expect(windowY).toBeGreaterThan(20);
    expect(Math.abs(before - 2.4)).toBeLessThan(0.05);

    await page.locator('[data-hub="pdf-full"]').tap();
    await inFull(page, pages);
    await near(page, pages, before, 0.03);

    await page.getByRole('button', { name: 'Leave full screen' }).tap();
    await expect(page.locator('[data-hub="file-toolbar"]')).toBeVisible();
    await expect.poll(() => page.evaluate(() => scrollY)).toBeCloseTo(windowY, 0);
    await near(page, pages, before, 0.02);
  } finally {
    await ctx.close();
  }
});

test('on the 1280×800 tablet, full screen opens with page 1 at the top, and in and out half way down page 2 holds (COM-437 F1)', async ({
  browser,
}) => {
  if (!long) throw new Error('No six-page PDF was shared');
  const { ctx, page } = await onTouch(browser, 1280, 800);
  const pages = '[data-hub="preview-pen-pages"]';
  try {
    await page.goto(`/library/${long.slug}`);
    await expect(page.locator(`${pages} [data-sheet="0"] canvas`)).toBeVisible({ timeout: 30_000 });
    await page.locator('[data-hub="pdf-full"]').tap();
    await inFull(page, pages);
    const gap = () =>
      page.evaluate((sel) => {
        const box = document.querySelector(sel)?.getBoundingClientRect();
        const first = document.querySelector(`${sel} [data-sheet="0"]`)?.getBoundingClientRect();
        return box && first ? first.top - box.top : NaN;
      }, pages);
    await expect.poll(gap).toBeGreaterThanOrEqual(0);
    await expect.poll(gap).toBeLessThanOrEqual(8);

    await scrollToPages(page, pages, 1.5);
    const half = await placeInPages(page, pages);
    expect(Math.abs(half - 1.5)).toBeLessThan(0.05);
    await page.keyboard.press('Escape');
    await expect(page.locator('[data-hub="file-toolbar"]')).toBeVisible();
    await near(page, pages, half, 0.02);
    await page.locator('[data-hub="pdf-full"]').tap();
    await inFull(page, pages);
    await near(page, pages, half, 0.02);
  } finally {
    await ctx.close();
  }
});

test('on a phone, the Hub’s drawn pages come out of full screen at the page the student read to (the window scrolls)', async ({
  browser,
}) => {
  if (!long) throw new Error('No six-page PDF was shared');
  const ctx = await personaContext(browser, 'sara');
  const page = await ctx.newPage();
  const frame = '[data-hub="file-pdf-pages"] .lib-pdf__pages';
  try {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(`/library/${long.slug}`);
    await expect(page.locator('[data-hub="file-pdf-pages"]').getByRole('img', { name: 'Page 1' })).toBeVisible({
      timeout: 30_000,
    });
    await page.locator('[data-hub="pdf-full"]').click();
    await inFull(page, frame);
    await scrollToPages(page, frame, 2.4);
    const inside = await placeInPages(page, frame);
    expect(Math.abs(inside - 2.4)).toBeLessThan(0.05);
    // pages come within reach of the frame and are drawn there
    await expect(page.locator('[data-hub="file-pdf-pages"]').getByRole('img', { name: 'Page 3' })).toBeVisible();

    await page.keyboard.press('Escape');
    await expect(page.locator('[data-hub="file-toolbar"]')).toBeVisible();
    await near(page, frame, inside, 0.02);
    expect(new URL(page.url()).pathname).toBe(`/library/${long.slug}`);
  } finally {
    await ctx.close();
  }
});
