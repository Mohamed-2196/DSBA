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
