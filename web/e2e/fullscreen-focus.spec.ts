// Full screen keeps the keyboard in it (COM-443): on the founder's 1280×800 tablet with a keyboard, a library PDF's
// full screen and the notebook's lie over the app, and the app under them is inert. Tab goes round the PDF's bar or
// the notebook only, never to the covered top bar, rail or footer links; Esc still leaves full screen; a dialog
// opened from inside it (the search palette, Delete note) still works, and closing it leaves full screen on.
import fs from 'node:fs';
import type { Browser, Page } from '@playwright/test';
import { expect, test } from './fixtures';
import { api, makeFiles, personaContext, remember, switchBack, switchOn } from './support';

test.describe.configure({ mode: 'serial' });

test.beforeAll(async ({ browser }) => switchOn(browser, 'fullscreen-focus', ['notes']));
test.afterAll(async ({ browser }) => switchBack(browser, 'fullscreen-focus'));

const TABLET = { width: 1280, height: 800 };
/** The app's parts a full screen covers. */
const COVERED = ['.shell-skip', '.shell-rail', '.shell-topbar', '.shell-footer', '.shell-tabbar'];

let item: { id: string; slug: string } | null = null;

test('the rep shares a PDF for the full screen checks', async ({ rep }) => {
  // its own mark, not the run's tag, in its name and text: library.spec checks that a search for the tag finds no
  // published file
  const mark = `fs${Date.now().toString(36)}`;
  const files = makeFiles(mark);
  const pdf = `${files.dir}/fullscreen-focus-${mark}.pdf`;
  fs.copyFileSync(files.pdf, pdf);
  await rep.goto('/library?upload=1');
  const dialog = rep.getByRole('dialog');
  await dialog.locator('input[type="file"]').setInputFiles(pdf);
  await dialog.getByLabel('Title').fill(`ST2133 full screen keys [e2e ${mark}]`);
  await dialog.getByLabel('Module').selectOption('economics');
  await dialog.getByLabel('Type').selectOption('notes');
  const [resp] = await Promise.all([
    rep.waitForResponse((r) => r.url().endsWith('/api/v1/library/items') && r.request().method() === 'POST', {
      timeout: 30_000,
    }),
    dialog.locator('[data-hub="upload-submit"]').click(),
  ]);
  expect(resp.status(), await resp.text()).toBe(201);
  item = (await resp.json()) as { id: string; slug: string };
  remember('items', item.id);
});

/** Sara on a touch tablet in landscape, with a keyboard (a Samsung tablet in its keyboard cover). */
async function onTablet(browser: Browser) {
  const ctx = await personaContext(browser, 'sara', { mobile: true });
  const page = await ctx.newPage();
  await page.setViewportSize(TABLET);
  return { ctx, page };
}

/** Where the keyboard focus is: inside `layer`, in a dialog, menu or toast portalled over it (they stay usable), on
 *  the page itself (between the last stop and the first, the browser's own bar), or somewhere else in the app
 *  (named, for the failure). */
async function focusIsIn(page: Page, layer: string): Promise<string> {
  return page.evaluate((sel) => {
    const el = document.activeElement;
    if (!el || el === document.body) return 'page';
    if (el.closest(sel)) return 'layer';
    if (el.closest('[role="dialog"], [role="menu"], .ui-toast')) return 'overlay';
    const label = el.getAttribute('aria-label') ?? el.textContent?.trim().slice(0, 40) ?? '';
    return `outside: <${el.tagName.toLowerCase()} class="${el.className}"> ${label}`;
  }, layer);
}

/** Tabs `count` times from where focus is: every stop is in `layer`, an overlay on it, or the page between rounds. */
async function tabsStayIn(page: Page, layer: string, count: number, key = 'Tab') {
  const stops: string[] = [];
  const ids: string[] = [];
  for (let i = 0; i < count; i += 1) {
    await page.keyboard.press(key);
    stops.push(await focusIsIn(page, layer));
    ids.push(
      await page.evaluate(() => {
        const el = document.activeElement;
        return el && el !== document.body
          ? `${el.tagName}|${el.getAttribute('aria-label') ?? el.textContent?.slice(0, 30)}`
          : '';
      }),
    );
  }
  expect(stops.filter((s) => !['layer', 'overlay', 'page'].includes(s))).toEqual([]);
  const reached = ids.filter(Boolean);
  expect(reached.length).toBeGreaterThan(1);
  return reached;
}

/** The covered parts are inert (so a screen reader skips them too), or not, and nothing else of the app is. */
async function coveredInert(page: Page): Promise<boolean[]> {
  return page.evaluate(
    (sels) =>
      sels.flatMap((s) => {
        const el = document.querySelector(s);
        return el && el.getClientRects().length > 0 ? [!!el.closest('[inert]')] : [];
      }),
    COVERED,
  );
}

test('in the PDF’s full screen, Tab goes round its bar only; Esc leaves it; the search palette still works', async ({
  browser,
}, testInfo) => {
  if (!item) throw new Error('No PDF was shared');
  const { ctx, page } = await onTablet(browser);
  const layer = '[data-hub="file-viewer"]';
  try {
    await page.goto(`/library/${item.slug}`);
    await expect(page.locator('[data-hub="preview-pen-pages"] [data-sheet="0"] canvas')).toBeVisible({
      timeout: 30_000,
    });
    // Out of full screen, Tab reaches the app around the file (the top bar first).
    expect((await coveredInert(page)).some(Boolean)).toBe(false);

    await page.locator('[data-hub="pdf-full"]').click();
    await expect(page.locator(layer)).toHaveClass(/lib-viewer--full/);
    const leave = page.getByRole('button', { name: 'Leave full screen' });
    await expect(leave).toBeFocused();

    // Forward and back, round the bar: never into the covered app.
    const forward = await tabsStayIn(page, layer, 20);
    expect(forward).toContain('BUTTON|Leave full screen');
    expect(new Set(forward).size).toBeLessThan(forward.length); // came round again
    await tabsStayIn(page, layer, 20, 'Shift+Tab');
    expect(await coveredInert(page)).not.toContain(false);
    await page.screenshot({ path: testInfo.outputPath('pdf-full-1280x800.png') });

    // The search palette (Ctrl+K) opens over full screen, takes the keys, and Esc closes it, not full screen.
    await leave.focus();
    await page.keyboard.press('Control+k');
    const palette = page.locator('[data-hub="cmdk"]');
    await expect(palette).toBeVisible();
    await page.keyboard.type('ST2133');
    await expect(palette.locator('[data-hub="cmdk-input"]')).toHaveValue('ST2133');
    for (let i = 0; i < 3; i += 1) {
      await page.keyboard.press('Tab');
      expect(await focusIsIn(page, '[data-hub="cmdk"]')).toBe('layer');
    }
    await page.screenshot({ path: testInfo.outputPath('pdf-full-palette-1280x800.png') });
    // (its first Esc clears the query, the second closes it)
    await page.keyboard.press('Escape');
    await expect(palette.locator('[data-hub="cmdk-input"]')).toHaveValue('');
    await page.keyboard.press('Escape');
    await expect(palette).toBeHidden();
    await expect(page.locator(layer)).toHaveClass(/lib-viewer--full/);

    // Esc leaves full screen, and the app is back.
    await leave.focus();
    await page.keyboard.press('Escape');
    await expect(page.locator(layer)).not.toHaveClass(/lib-viewer--full/);
    expect((await coveredInert(page)).some(Boolean)).toBe(false);
    await expect(page.locator('[data-hub="file-toolbar"]')).toBeVisible();
  } finally {
    await ctx.close();
  }
});

test('in the notebook’s full screen, Tab stays in the notebook; Esc leaves it; Delete note’s dialog still works', async ({
  browser,
  run,
}, testInfo) => {
  const { ctx, page } = await onTablet(browser);
  const layer = '[data-hub="notebook-workspace"]';
  let id = '';
  try {
    await page.goto('/notes');
    await page.locator('[data-hub="note-new"]').click();
    await expect(page).toHaveURL(/\/notes\/[0-9a-f-]{36}$/);
    id = new URL(page.url()).pathname.split('/').pop() ?? '';
    await page.locator('[data-hub="note-title"]').fill(`Full screen keys [e2e ${run.tag}]`);
    expect((await coveredInert(page)).some(Boolean)).toBe(false);

    await page.locator('[data-hub="note-full"]').click();
    await expect(page.locator(layer)).toHaveClass(/nb--full/);
    await page.locator('[data-hub="note-full"]').focus();
    const forward = await tabsStayIn(page, layer, 30);
    expect(forward).toContain('TEXTAREA|Title');
    await page.locator('[data-hub="note-full"]').focus();
    await tabsStayIn(page, layer, 10, 'Shift+Tab');
    expect(await coveredInert(page)).not.toContain(false);
    await page.screenshot({ path: testInfo.outputPath('note-full-1280x800.png') });

    // More → Delete note, by keyboard: its dialog takes the focus, Tab stays in it, Esc closes it and keeps full
    // screen (and the note).
    await page.locator('[data-hub="note-more"]').focus();
    await page.keyboard.press('Enter');
    const menu = page.getByRole('menu');
    await expect(menu).toBeVisible();
    await menu.getByRole('menuitem', { name: 'Delete note' }).focus();
    await page.keyboard.press('Enter');
    const dialog = page.getByRole('dialog', { name: /^Delete/ });
    await expect(dialog).toBeVisible();
    await expect.poll(() => focusIsIn(page, '[role="dialog"]')).toBe('layer');
    for (let i = 0; i < 4; i += 1) {
      await page.keyboard.press('Tab');
      expect(await focusIsIn(page, '[role="dialog"]')).toBe('layer');
    }
    await page.screenshot({ path: testInfo.outputPath('note-full-dialog-1280x800.png') });
    await page.keyboard.press('Escape');
    await expect(dialog).toBeHidden();
    await expect(page.locator(layer)).toHaveClass(/nb--full/);

    // Esc leaves full screen, and the app is back.
    await page.locator('[data-hub="note-full"]').focus();
    await page.keyboard.press('Escape');
    await expect(page.locator(layer)).not.toHaveClass(/nb--full/);
    expect((await coveredInert(page)).some(Boolean)).toBe(false);
    expect((await api(page, 'GET', `/api/v1/notes/${id}`)).status).toBe(200);
  } finally {
    if (id) await api(page, 'DELETE', `/api/v1/notes/${id}`);
    await ctx.close();
  }
});
