// The notebook's saving, on a tablet with a pen (COM-434): the header says "Saving to" only while a save is on its way
// and has taken a moment, the handwriting goes to the server once the pen rests (and at least every few seconds while
// it doesn't), and every line survives a reload or leaving the page.
//
// With E2E_MEASURE=1 the spec also measures how many ink saves a stretch of writing sends, and how many bytes
// (docs/2026-12-01-notebook-saving.md in Company-HQ holds the numbers). Notes are switched on for the spec and put back
// as they were found.
import type { Browser, CDPSession, Page, Request as Sent } from '@playwright/test';
import { expect, test } from './fixtures';
import { api, personaContext, simulatePen, switchBack, switchOn, touchesArePen, touchLine } from './support';

test.describe.configure({ mode: 'serial' });

test.beforeAll(async ({ browser }) => switchOn(browser, 'notebook-saving', ['notes']));
test.afterAll(async ({ browser }) => switchBack(browser, 'notebook-saving'));

interface InkSheetOut {
  strokes: unknown[];
}

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
const isInkSave = (r: Sent) => r.method() === 'PUT' && /\/api\/v1\/notes\/[^/]+\/ink\/\d+$/.test(r.url());

interface Tablet {
  page: Page;
  cdp: CDPSession;
  id: string;
  /** the ink saves sent so far, with when each left (Date.now()) */
  saves: { sent: Sent; at: number }[];
  /** writes line `i` (6 rows under the text, inside the 800 px screen, a little to the right on each round), in
   *  `steps` moves: 12 is a short line (about 0.6 s), 24 a long word (about 1.3 s) */
  line: (i: number, steps?: number) => Promise<void>;
  /** picks the Pen and puts it on the screen again (a page loaded afresh starts without either) */
  pickPen: () => Promise<void>;
  /** the lines the server has on the note's first page of paper */
  inkOnServer: () => Promise<number>;
  done: () => Promise<void>;
}

/** A Galaxy Tab in landscape with its pen, on a new note with a line of text in it, saved. */
async function tablet(browser: Browser, tag: string): Promise<Tablet> {
  const ctx = await personaContext(browser, 'sara', { mobile: true });
  await simulatePen(ctx);
  await ctx.addInitScript(countInkSaves);
  const page = await ctx.newPage();
  await page.setViewportSize({ width: 1280, height: 800 });
  const cdp = await ctx.newCDPSession(page);
  const saves: Tablet['saves'] = [];
  page.on('request', (r) => {
    if (isInkSave(r)) saves.push({ sent: r, at: Date.now() });
  });
  await page.goto('/notes');
  await page.locator('[data-hub="note-new"]').click();
  await expect(page).toHaveURL(/\/notes\/[0-9a-f-]{36}$/);
  const id = new URL(page.url()).pathname.split('/').pop() ?? '';
  await page.locator('[data-hub="note-text"]').click();
  await page.keyboard.type(`Saving, measured [e2e ${tag}]`);
  await expect(page.locator('[data-hub="note-status"]')).toContainText('Saved in');
  const text = await page.locator('[data-hub="note-text"]').boundingBox();
  if (!text) throw new Error('The note has no text box');
  const pickPen = async () => {
    await page.getByRole('button', { name: 'Pen', exact: true }).click();
    await touchesArePen(page, true);
  };
  await pickPen();
  const top = text.y + text.height + 50;
  return {
    pickPen,
    page,
    cdp,
    id,
    saves,
    line: (i, steps = 12) =>
      touchLine(cdp, { x: text.x + 40 + (Math.floor(i / 6) % 8) * 12, y: top + (i % 6) * 40 }, 300, 0, steps),
    inkOnServer: async () => (await api<InkSheetOut>(page, 'GET', `/api/v1/notes/${id}/ink/1000`)).body.strokes.length,
    done: async () => {
      await api(page, 'DELETE', `/api/v1/notes/${id}`);
      await ctx.close();
    },
  };
}

/** The note's header, for the design check's shots. */
const header = (page: Page) => page.locator('[data-hub="notebook-header"]');

/** In the page, before the app loads (its API client keeps the `fetch` it found): the ink saves on their way now, and
 *  the size of each one sent. */
function countInkSaves(): void {
  const w = window as InkWindow;
  w.ink = { inFlight: 0, sizes: [] };
  const send = window.fetch.bind(window);
  window.fetch = async (input, init) => {
    const request = input instanceof Request ? input : null;
    const url = request ? request.url : String(input);
    const ink = (request?.method ?? init?.method ?? 'GET') === 'PUT' && /\/ink\/\d+$/.test(url);
    if (!ink) return send(input, init);
    w.ink!.inFlight++;
    const size = request ? (await request.clone().arrayBuffer()).byteLength : String(init?.body ?? '').length;
    w.ink!.sizes.push(size);
    try {
      const answer = await send(input, init);
      await answer.clone().arrayBuffer(); // the save is on its way until its answer is read…
      return answer;
    } finally {
      setTimeout(() => w.ink!.inFlight--, 50); // …and the app has shown it
    }
  };
}

interface InkWindow extends Window {
  ink?: { inFlight: number; sizes: number[] };
  savingSeen?: { shown: number; withoutRequest: number };
}

/** Watches the header in the page: every time it shows the spinner or "Saving to", and whether an ink save was on its
 *  way then (the page counts its own requests, so the check doesn't depend on the test's timing). */
async function watchSaving(page: Page): Promise<() => Promise<{ shown: number; withoutRequest: number }>> {
  await page.evaluate(() => {
    const w = window as InkWindow;
    w.savingSeen = { shown: 0, withoutRequest: 0 };
    const status = document.querySelector('[data-hub="note-status"]');
    if (!status) throw new Error('No save status in the header');
    const look = () => {
      if (status.querySelector('.ui-spinner') || status.textContent?.includes('Saving to')) {
        w.savingSeen!.shown++;
        if (!w.ink?.inFlight) w.savingSeen!.withoutRequest++;
      }
    };
    new MutationObserver(look).observe(status, { childList: true, subtree: true, characterData: true });
  });
  return () => page.evaluate(() => (window as InkWindow).savingSeen!);
}

test('between lines nothing spins and nothing says “Saving to”; the words say the writing waits', async ({
  browser,
  run,
}, testInfo) => {
  const t = await tablet(browser, run.tag);
  const status = t.page.locator('[data-hub="note-status"]');
  try {
    const seen = await watchSaving(t.page);
    for (let i = 0; i < 6; i++) {
      await t.line(i);
      await sleep(250);
      // between two lines, with nothing on its way yet
      await expect(status.locator('.ui-spinner')).toHaveCount(0);
      expect(await status.textContent()).not.toContain('Saving to');
      expect(await status.textContent()).not.toContain('Saved in');
      expect(await status.textContent()).toContain('Writing in');
      if (i === 0) await header(t.page).screenshot({ path: testInfo.outputPath('header-writing.png') });
    }
    await expect(status).toContainText('Saved in', { timeout: 15_000 });
    await header(t.page).screenshot({ path: testInfo.outputPath('header-saved.png') });
    expect(await t.inkOnServer()).toBe(6);
    expect(t.saves.length).toBeGreaterThan(0);
    // the spinner never showed without a save on its way (a save slower than 400 ms on a busy machine may show it)
    expect((await seen()).withoutRequest).toBe(0);
  } finally {
    await t.done();
  }
});

test('a slow save shows the spinner and “Saving to” until it arrives', async ({ browser, run }, testInfo) => {
  const t = await tablet(browser, run.tag);
  const status = t.page.locator('[data-hub="note-status"]');
  await t.page.route('**/api/v1/notes/*/ink/*', async (route) => {
    if (route.request().method() === 'PUT') await sleep(2_500); // a slow connection
    await route.continue();
  });
  // where the module picker after the words starts: it must not move as the words change (COM-439)
  const moduleX = async () => (await t.page.locator('[data-hub="note-module"]').boundingBox())?.x;
  try {
    const savedX = await moduleX();
    await t.line(0);
    await expect(status).toContainText('Writing in');
    const writingX = await moduleX();
    await header(t.page).screenshot({ path: testInfo.outputPath('header-writing-before-slow.png') });
    await expect(status).toContainText('Saving to', { timeout: 10_000 });
    await expect(status.locator('.ui-spinner')).toHaveCount(1);
    const savingX = await moduleX();
    await header(t.page).screenshot({ path: testInfo.outputPath('header-saving-slow.png') });
    await expect(status).toContainText('Saved in', { timeout: 15_000 });
    await expect(status.locator('.ui-spinner')).toHaveCount(0);
    expect(await t.inkOnServer()).toBe(1);
    const xs = { saved: savedX, writing: writingX, saving: savingX, savedAgain: await moduleX() };
    await testInfo.attach('module-x.json', { body: JSON.stringify(xs), contentType: 'application/json' });
    console.log(`COM-439 "Add a module" x: ${JSON.stringify(xs)}`);
    expect(new Set(Object.values(xs)).size).toBe(1);
  } finally {
    await t.done();
  }
});

test('writing without a rest still saves every few seconds, and a reload after 10 s keeps every line', async ({
  browser,
  run,
}) => {
  test.setTimeout(120_000);
  const t = await tablet(browser, run.tag);
  try {
    const start = Date.now();
    const ends: number[] = []; // when each line was finished
    while (Date.now() - start < 12_000) {
      await t.line(ends.length);
      ends.push(Date.now());
      await sleep(300); // never rests long enough for the pause save
    }
    const n = ends.length;
    // the cap sent a save about 10 s after the first line, while the pen kept writing
    await expect.poll(() => t.saves.length, { timeout: 3_000 }).toBeGreaterThan(0);
    const first = t.saves[0].at;
    const before = ends.filter((at) => at < first);
    const marks = [...before, first]; // the last line before the save and the save count too
    const rests = marks.slice(1).map((at, i) => at - marks[i]);
    expect(
      Math.max(...rests),
      'a rest of 2 s happened (a slow machine): then the pause sent it, not the cap',
    ).toBeLessThan(2_000);
    expect(first - ends[0]).toBeGreaterThan(8_000);
    expect(first - ends[0]).toBeLessThan(11_500);
    await t.page.reload();
    await expect(t.page.locator('[data-hub="note-text"]')).toContainText('Saving, measured');
    // the lines not saved yet were kept on the tablet, and go once the note opens again
    await expect.poll(t.inkOnServer, { timeout: 15_000 }).toBe(n);
    await expect(t.page.locator('[data-hub="note-status"]')).toContainText('Saved in', { timeout: 15_000 });
  } finally {
    await t.done();
  }
});

test('leaving the note during the wait keeps every line: saved on the way out, or from the tablet’s copy', async ({
  browser,
  run,
}) => {
  test.setTimeout(120_000);
  const t = await tablet(browser, run.tag);
  try {
    // Back to the notes list (the app's own link): the lines go as the note closes.
    for (let i = 0; i < 3; i++) await t.line(i);
    await t.page.locator('.nb-back').click();
    await expect(t.page).toHaveURL(/\/notes$/);
    await expect.poll(t.inkOnServer, { timeout: 10_000 }).toBe(3);

    // Away to another address at once (the page is gone before anything is sent): the copy on the tablet is sent
    // when the note opens again.
    await t.page.goto(`/notes/${t.id}`);
    await expect(t.page.locator('[data-hub="note-status"]')).toContainText('Saved in', { timeout: 15_000 });
    await t.pickPen();
    for (let i = 3; i < 6; i++) await t.line(i);
    await t.page.goto('/');
    await t.page.goto(`/notes/${t.id}`);
    await expect.poll(t.inkOnServer, { timeout: 15_000 }).toBe(6);
    await t.pickPen();

    // The tablet switches to another app (the page is hidden): the lines go at once, not after the wait.
    await expect(t.page.locator('[data-hub="note-status"]')).toContainText('Saved in', { timeout: 15_000 });
    await t.line(6);
    const sent = t.page.waitForRequest(isInkSave, { timeout: 1_000 });
    await t.page.evaluate(() => {
      Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => 'hidden' });
      document.dispatchEvent(new Event('visibilitychange'));
    });
    await sent;
    await expect.poll(t.inkOnServer, { timeout: 10_000 }).toBe(7);
  } finally {
    await t.done();
  }
});

// ── the measurement (E2E_MEASURE=1) ──

interface Measured {
  pattern: string;
  lines: number;
  seconds: number;
  saves: number;
  bytes: number;
  biggestSave: number;
  savesPerMinute: number;
}

async function measure(t: Tablet, pattern: string, write: () => Promise<number>): Promise<Measured> {
  const start = Date.now();
  const lines = await write();
  const seconds = (Date.now() - start) / 1000;
  await expect(t.page.locator('[data-hub="note-status"]')).toContainText('Saved in', { timeout: 30_000 });
  await expect.poll(t.inkOnServer, { timeout: 15_000 }).toBe(lines);
  const sizes = await t.page.evaluate(() => (window as InkWindow).ink!.sizes);
  const bytes = sizes.reduce((a, b) => a + b, 0);
  return {
    pattern,
    lines,
    seconds: Math.round(seconds),
    saves: sizes.length,
    bytes,
    biggestSave: Math.max(0, ...sizes),
    savesPerMinute: Math.round((sizes.length / seconds) * 60 * 10) / 10,
  };
}

test('measure: ink saves and bytes for 40 lines in fours, and for 60 s of writing without a rest', async ({
  browser,
  run,
}, testInfo) => {
  test.skip(!process.env.E2E_MEASURE, 'a measurement, run with E2E_MEASURE=1');
  test.setTimeout(360_000);
  const results: Measured[] = [];

  const fours = (steps: number) => async () => {
    for (let i = 0; i < 40; i++) {
      await t.line(i, steps);
      await sleep(i % 4 === 3 ? 1_000 : 150);
    }
    return 40;
  };
  let t: Tablet;
  const patterns: [string, () => Promise<number>][] = [
    ['40 short lines (about 0.6 s each), a 1 s rest after every 4', fours(12)],
    ['40 long words (about 1.3 s each), a 1 s rest after every 4', fours(24)],
    [
      '60 s without a rest (short lines, 300 ms between them)',
      async () => {
        const start = Date.now();
        let n = 0;
        while (Date.now() - start < 60_000) {
          await t.line(n++);
          await sleep(300);
        }
        return n;
      },
    ],
  ];
  for (const [pattern, write] of patterns) {
    t = await tablet(browser, run.tag);
    try {
      results.push(await measure(t, pattern, write));
    } finally {
      await t.done();
    }
  }

  const report = JSON.stringify(results, null, 2);
  console.log(`COM-434 measurement\n${report}`);
  await testInfo.attach('measurement.json', { body: report, contentType: 'application/json' });
});
