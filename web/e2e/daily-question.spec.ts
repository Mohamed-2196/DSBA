// A past question a day: with an Econometrics exam tomorrow and ten more tagged questions (the seed tags others),
// Sara (Year 2) sees the day's question on Home, keeps its paper on her board and opens it at its page; on the module's
// page she picks its chapters and asks it on Home. The spec switches its features on and puts them back as it found
// them.
import { expect, test } from './fixtures';
import { api, makeFiles, remember, switchBack, switchOn } from './support';

test.describe.configure({ mode: 'serial' });

const inDays = (n: number) =>
  new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Bahrain' }).format(new Date(Date.now() + n * 86_400_000));

test.beforeAll(async ({ browser }) =>
  switchOn(browser, 'daily-question', ['library.questions', 'library.daily-question', 'board']),
);

test.afterAll(async ({ browser }) => switchBack(browser, 'daily-question'));

test('Sara opens the day’s past question from Home and keeps its paper on her board', async ({ sara, rep, run }) => {
  const files = makeFiles(run.tag);
  const title = `EC2020 ZA May 2024 [e2e ${run.tag}]`;

  await rep.goto('/library?upload=1');
  const dialog = rep.getByRole('dialog');
  await dialog.locator('input[type="file"]').setInputFiles(files.pdf);
  await dialog.getByLabel('Title').fill(title);
  await dialog.getByLabel('Module').selectOption('econometrics');
  await dialog.getByLabel('Type').selectOption('past-paper');
  await dialog.getByLabel('Exam year').fill('2024');
  await dialog.getByLabel('Session').selectOption('may');
  await dialog.getByLabel('Zone').selectOption('A');
  const [resp] = await Promise.all([
    rep.waitForResponse((r) => r.url().endsWith('/api/v1/library/items') && r.request().method() === 'POST', {
      timeout: 30_000,
    }),
    dialog.locator('[data-hub="upload-submit"]').click(),
  ]);
  expect(resp.status(), await resp.text()).toBe(201);
  await rep.keyboard.press('Escape');
  const paper = (await resp.json()) as { id: string; slug: string };
  remember('items', paper.id);

  try {
    const mod = await api<{ chapters: { id: string }[] }>(rep, 'GET', '/api/v1/modules/econometrics');
    // Two chapters, so the picker has a choice even when the stack has none of the seed's tagged Econometrics papers.
    const [first, second] = [mod.body.chapters[0]?.id ?? '', mod.body.chapters[1]?.id ?? ''];
    for (let q = 1; q <= 10; q++) {
      const tagged = await api(rep, 'POST', `/api/v1/library/items/${paper.id}/questions`, {
        question: q,
        chapterId: q <= 5 ? first : second,
        page: 1,
      });
      expect(tagged.status).toBe(201);
    }
    const exam = await api<{ id: string }>(rep, 'POST', '/api/v1/calendar/events', {
      title: `Econometrics exam [e2e ${run.tag}]`,
      type: 'exam',
      resit: false, // a main sitting: from September to December an exam is a resit by default
      date: inDays(1),
      moduleId: 'econometrics',
    });
    expect(exam.status).toBe(201);
    remember('events', exam.body.id);

    // It's on Home by default, following her next exam.
    await api(sara, 'PATCH', '/api/v1/me', { preferences: { homeBlocks: null, dailyQuestion: null } });
    await sara.goto('/');
    const card = sara.locator('[data-hub="daily-question"]');
    await expect(card.getByRole('heading', { name: 'A past question a day' })).toBeVisible();
    // The seed tags Econometrics papers too, so the day's question may come from any of them, this one included.
    await expect(card).toContainText('EC2020 · exam tomorrow');
    await expect(card).toContainText(/Question [A-D]?\d+, /);
    await card.locator('[data-hub="board-add"]').click();
    await expect(card.locator('[data-hub="board-on"]')).toBeVisible();
    await card.locator('[data-hub="daily-open"]').click();
    await expect(sara).toHaveURL(/\/library\/[^/?#]+\?page=\d+#q\d+$/); // opens at the day's question, on its page
    await expect(sara.locator('[data-hub="question-tags"]')).toBeVisible();

    // The module's own: from the one chapter she ticks, and on Home too.
    await sara.goto('/modules/econometrics');
    const own = sara.locator('[data-hub="module-daily"]');
    await expect(own).toContainText(/Question [A-D]?\d+, /);
    await own.locator('[data-hub="module-daily-chapters"]').click();
    const picker = sara.locator('[data-hub="daily-dialog"]');
    const chapters = picker.locator('[data-hub="daily-chapter"] input');
    await expect(chapters.nth(1)).toBeVisible(); // the chapters load with the module's questions: count them after
    const n = await chapters.count();
    for (let i = 1; i < n; i++) await chapters.nth(i).uncheck();
    await picker.getByLabel('Ask me this module’s question on Home too').check();
    await sara.locator('[data-hub="daily-save"]').click();
    await expect(own).toContainText('in the chapter you chose');
    await expect(own).toContainText('Also on your Home');
    await sara.goto('/');
    await expect(card).toContainText('EC2020 · 1 chapter');
    const me = await api<{ preferences: { dailyQuestion: { moduleId: string; chapters: Record<string, string[]> } } }>(
      sara,
      'GET',
      '/api/v1/me',
    );
    expect(me.body.preferences.dailyQuestion.moduleId).toBe('econometrics');
    expect(me.body.preferences.dailyQuestion.chapters.econometrics).toHaveLength(1);
  } finally {
    await api(rep, 'DELETE', `/api/v1/library/items/${paper.id}`);
    await api(sara, 'PATCH', '/api/v1/me', { preferences: { homeBlocks: null, dailyQuestion: null } });
  }
});
