// Career Navigator's Careers tab (COM-456): the shelf of nine careers and the scripted conversation with each one's
// character. Every bubble on the page is checked word for word against the Researcher's careers.json (the copy that
// migration 0081 loads), for all nine careers.
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import type { Page } from '@playwright/test';
import { expect, test } from './fixtures';

interface Guide {
  script: { q: string; bubbles: { text: string }[] }[];
}
const CAREERS = JSON.parse(
  readFileSync(
    join(
      dirname(fileURLToPath(import.meta.url)),
      '../../api/migrations/versions/20261208_0081_career_guides_refresh.json',
    ),
    'utf8',
  ),
) as Record<string, Guide>;
const MATES: Record<string, string> = {
  'data-analyst': 'Tally',
  'data-scientist': 'Fizz',
  'business-analyst': 'Brief',
  'bi-developer': 'Dash',
  'risk-analyst': 'Brolly',
  'financial-analyst': 'Digit',
  'ml-engineer': 'Chip',
  'product-analyst': 'Ace',
  consultant: 'Flip',
};
const TAP = "Tap a question and I'll tell you what the job is really like here.";
const BYE = "That's everything I know. Want to meet another career?";

const chat = (page: Page) => page.locator('[data-hub="career-chat"]');
const chips = (page: Page) => page.locator('[data-hub="career-chip"]');

async function askAll(page: Page) {
  while ((await chips(page).count()) > 0) await chips(page).first().click();
  await expect(page.locator('[data-hub="career-end"]')).toBeVisible();
}

test('every bubble of all nine careers is the Researcher’s, word for word', async ({ guest }) => {
  await guest.emulateMedia({ reducedMotion: 'reduce' }); // every bubble at once
  expect(Object.keys(CAREERS)).toHaveLength(9);
  for (const [roleId, guide] of Object.entries(CAREERS)) {
    await guest.goto(`/career?role=${roleId}`);
    await expect(chat(guest)).toHaveAttribute('data-role-id', roleId);
    await askAll(guest);
    const said = await guest.locator('[data-hub="career-thread"] .career-bubble__text').allInnerTexts();
    const hello = `Hi, I'm ${MATES[roleId]}.`;
    const script = guide.script.flatMap((a) => a.bubbles.map((b) => b.text));
    expect(said, roleId).toEqual([hello, TAP, ...script, BYE]);
    const asked = await guest.locator('[data-hub="career-you"]').allInnerTexts();
    expect(
      asked.map((t) => t.replace(/^You asked:\s*/, '')),
      roleId,
    ).toEqual(guide.script.map((a) => a.q));
  }
});

test('pick a career, ask all seven in any order, then start over', async ({ guest }) => {
  await guest.goto('/career');
  const tabs = guest.getByRole('tablist');
  await expect(tabs.getByRole('tab', { name: 'Careers' })).toHaveAttribute('aria-selected', 'true');
  await expect(tabs.getByRole('tab')).toHaveText([
    'Careers',
    'Vacancies',
    'Certificates',
    'Before you apply',
    'Postgraduates',
  ]);
  await expect(guest.getByText(/skills covered by/)).toHaveCount(0); // the old score ring is gone

  const shelf = guest.getByRole('radiogroup', { name: 'Careers' });
  await shelf.getByRole('radio', { name: 'Product analyst' }).click();
  await expect(guest).toHaveURL(/role=product-analyst/);
  await expect(shelf.getByRole('radio', { name: 'Product analyst' })).toHaveAttribute('aria-checked', 'true');
  await expect(guest.getByRole('heading', { level: 2, name: 'Product analyst' })).toBeVisible();
  await expect(guest.getByRole('log', { name: 'Conversation with Ace, the product analyst' })).toBeVisible();
  await expect(guest.getByText('Facts checked 8 Dec 2026')).toBeVisible();

  const order = ['Which skills?', 'Who hires in Bahrain?', "What's a normal day?"];
  for (const q of order) await guest.getByRole('button', { name: q, exact: true }).click();
  await expect(chips(guest)).toHaveCount(4);
  await expect(guest.locator('[data-hub="career-you"]')).toHaveText(
    order.map((q) => new RegExp(`^You asked:\\s*${q.replace('?', '\\?')}$`)),
  );
  // the skills answer names each skill's module, with no total
  await expect(guest.locator('[data-hub="career-skill-row"]').first()).toContainText(
    /Year \d|Only an intro in|Partly in|Not in a module/,
  );
  // the Bahrain answer dates each posting
  await expect(guest.locator('[data-hub="career-employer-row"]').first()).toContainText(/Closed|Open until|Posted/);

  await askAll(guest);
  await expect(chat(guest)).toHaveAttribute('data-pose', 'happy');
  await expect(guest.getByText(BYE)).toBeVisible();
  await expect(guest.getByRole('button', { name: 'Meet another career' })).toBeFocused();
  await expect(guest.getByRole('navigation', { name: 'In this conversation' }).getByRole('link')).toHaveCount(7);

  // kept for the session: another career, then back
  await shelf.getByRole('radio', { name: 'Consultant' }).click();
  await expect(chips(guest)).toHaveCount(7);
  await shelf.getByRole('radio', { name: 'Product analyst' }).click();
  await expect(guest.locator('[data-hub="career-you"]')).toHaveCount(7);

  await guest.getByRole('button', { name: 'Start over' }).click();
  await expect(guest.locator('[data-hub="career-you"]')).toHaveCount(0);
  await expect(chips(guest)).toHaveCount(7);
  await expect(chips(guest).first()).toBeFocused();
});

test('keyboard only: arrows move along the shelf and pick, and focus moves to the next question', async ({ guest }) => {
  await guest.goto('/career');
  const shelf = guest.getByRole('radiogroup', { name: 'Careers' });
  const picked = shelf.getByRole('radio', { name: 'Data analyst' });
  await expect(picked).toHaveAttribute('aria-checked', 'true');
  await picked.focus();
  await guest.keyboard.press('ArrowRight');
  await expect(shelf.getByRole('radio', { name: 'Data scientist' })).toBeFocused();
  await expect(shelf.getByRole('radio', { name: 'Data scientist' })).toHaveAttribute('aria-checked', 'true'); // arrows pick
  await expect(chat(guest)).toHaveAttribute('data-role-id', 'data-scientist');
  await guest.keyboard.press('ArrowLeft');
  await guest.keyboard.press('ArrowLeft');
  await expect(shelf.getByRole('radio', { name: 'Consultant' })).toBeFocused(); // round the end
  await expect(shelf.getByRole('radio', { name: 'Consultant' })).toHaveAttribute('aria-checked', 'true');
  await expect(chat(guest)).toHaveAttribute('data-role-id', 'consultant');

  // Tab on to the first question, then Enter through all seven
  for (let i = 0; i < 40; i += 1) {
    if (
      await chips(guest)
        .first()
        .evaluate((el) => el === document.activeElement)
    )
      break;
    await guest.keyboard.press('Tab');
  }
  await expect(chips(guest).first()).toBeFocused();
  const questions = CAREERS.consultant?.script.map((a) => a.q) ?? [];
  for (const [i, q] of questions.entries()) {
    await expect(guest.locator(':focus')).toHaveText(q);
    await guest.keyboard.press('Enter');
    if (i < questions.length - 1) await expect(guest.locator(':focus')).toHaveText(questions[i + 1] as string);
  }
  await expect(guest.getByRole('button', { name: 'Meet another career' })).toBeFocused();
  await guest.keyboard.press('Enter');
  await expect(shelf.getByRole('radio', { name: 'Consultant' })).toBeFocused();
});

test('on a 390 px phone the shelf opens each career on its own screen, and Back returns to it', async ({ guest }) => {
  await guest.setViewportSize({ width: 390, height: 844 });
  await guest.goto('/');
  await guest.goto('/career');
  const shelf = guest.getByRole('list', { name: 'Careers' }); // a list of links on a phone, not a radiogroup
  await expect(shelf).toBeVisible();
  await expect(guest.getByRole('radiogroup', { name: 'Careers' })).toHaveCount(0);
  await expect(chat(guest)).toHaveCount(0);
  // all nine labels sit above the tab bar
  const bar = await guest.locator('.shell-tabbar').boundingBox();
  const lastLabel = await shelf.locator('.career-shelf__label').last().boundingBox();
  expect(bar && lastLabel ? lastLabel.y + lastLabel.height : Infinity).toBeLessThanOrEqual(bar?.y ?? 0);
  await shelf.getByRole('link', { name: 'Consultant' }).click();
  await expect(guest).toHaveURL(/role=consultant/);
  await expect(guest.getByRole('button', { name: 'All careers' })).toBeVisible();
  await expect(guest.getByRole('tablist')).toHaveCount(0); // its own screen
  await expect(guest.getByRole('heading', { level: 2, name: 'Consultant' })).toBeVisible();
  await guest.getByRole('button', { name: 'Who hires in Bahrain?' }).click();
  await expect(guest.locator('[data-hub="career-employer-row"]').first()).toBeVisible();
  const width = await guest.evaluate(() => document.documentElement.scrollWidth);
  expect(width).toBeLessThanOrEqual(390); // nothing scrolls sideways

  // "All careers" is the same as Back: the shelf, with the keyboard on the career just left
  await guest.getByRole('button', { name: 'All careers' }).click();
  await expect(guest).toHaveURL(/\/career$/);
  await expect(shelf).toBeVisible();
  await expect(shelf.getByRole('link', { name: 'Consultant' })).toBeFocused();
  await guest.goBack(); // leaves Career Navigator: no extra entry for the career
  await expect(guest).toHaveURL(/\/$/);
  await guest.goForward();
  await guest.goForward(); // the career again, with its answer kept for the session
  await expect(guest).toHaveURL(/role=consultant/);
  await expect(guest.locator('[data-hub="career-you"]')).toHaveCount(1);

  // the system Back from a career also returns to the shelf
  await guest.goBack();
  await expect(shelf).toBeVisible();
  await expect(shelf.getByRole('link', { name: 'Consultant' })).toBeFocused();
  // a link straight to a career: "All careers" swaps in the shelf without leaving the page
  await guest.goto('/career?role=risk-analyst');
  await guest.getByRole('button', { name: 'All careers' }).click();
  await expect(guest).toHaveURL(/\/career$/);
  await expect(shelf.getByRole('link', { name: 'Risk analyst' })).toBeFocused();
});

test('?part=skills opens Careers and keeps ?role=', async ({ guest }) => {
  await guest.goto('/career?part=skills&role=risk-analyst');
  await expect(guest).toHaveURL(/\/career\?role=risk-analyst$/);
  await expect(guest.getByRole('tab', { name: 'Careers' })).toHaveAttribute('aria-selected', 'true');
  await expect(chat(guest)).toHaveAttribute('data-role-id', 'risk-analyst');
  await guest.goto('/career?role=bi-developer');
  await expect(guest.getByRole('tab', { name: 'Careers' })).toHaveAttribute('aria-selected', 'true');
  await expect(chat(guest)).toHaveAttribute('data-role-id', 'bi-developer');
});

test('"Which skills?" names the role’s tools, so they are on the page', async ({ guest }) => {
  await guest.goto('/career?role=risk-analyst');
  await expect(guest.locator('[data-hub="career-tools"]')).toHaveCount(0); // not before the question
  await guest.getByRole('button', { name: 'Which skills?' }).click();
  const tools = guest.locator('[data-hub="career-tools"]');
  await expect(tools).toBeVisible();
  await expect(tools.getByRole('listitem')).toHaveText(['Excel', 'SQL', 'Python or R', 'Reporting tools']);
});

test('a certificate with a card jumps to it; one without links to the issuer', async ({ guest }) => {
  await guest.goto('/career?role=data-analyst');
  await guest.getByRole('button', { name: 'Which certificates?' }).click();
  const rows = guest.locator('[data-hub="career-cert-row"]');
  await expect(rows.first()).toBeVisible();
  const outside = rows.filter({ hasText: 'Databricks' }).getByRole('link');
  await expect(outside).toHaveAttribute('href', /^https:\/\/www\.databricks\.com\//);
  await expect(outside).toHaveAttribute('target', '_blank');
  await rows.filter({ hasText: 'PL-300' }).getByRole('button').click();
  await expect(guest.getByRole('tab', { name: 'Certificates' })).toHaveAttribute('aria-selected', 'true');
  await expect(guest.locator('#career-cert-pl300')).toBeInViewport();
});

test('layout: the name shows first and the sticky column fits a laptop screen, tablets get one column, phone skill badges sit under the name', async ({
  guest,
}) => {
  await guest.emulateMedia({ reducedMotion: 'reduce' });
  // laptops, with the longest about (business analyst) too: the career's name is in view on opening, and with all
  // seven asked every "In this conversation" link is in view; "Tools you will use" isn't shown
  for (const roleId of ['data-analyst', 'business-analyst']) {
    for (const size of [
      { width: 1440, height: 1000 },
      { width: 1440, height: 790 },
      { width: 1366, height: 780 },
      { width: 1280, height: 720 },
    ]) {
      const at = `${roleId} ${size.width}×${size.height}`;
      await guest.setViewportSize(size);
      await guest.goto(`/career?role=${roleId}`);
      await expect(chips(guest)).toHaveCount(7);
      await expect(guest.locator('#career-chat-title'), at).toBeInViewport();
      await expect(guest.getByText('Tools you will use')).toHaveCount(0);
      await askAll(guest);
      await guest.locator('[data-hub="career-end"]').scrollIntoViewIfNeeded();
      const sticky = await guest.locator('[data-hub="career-chat-sticky"]').boundingBox();
      expect(sticky, at).not.toBeNull();
      expect((sticky?.y ?? 0) + (sticky?.height ?? 0), at).toBeLessThanOrEqual(size.height);
      const links = guest.getByRole('navigation', { name: 'In this conversation' }).getByRole('link');
      await expect(links).toHaveCount(7);
      await expect(links.last(), at).toBeInViewport({ ratio: 1 });
      // the sticky block fits without scrolling inside itself
      const scrolls = await guest
        .locator('[data-hub="career-chat-sticky"]')
        .evaluate((el) => el.scrollHeight > el.clientHeight);
      expect(scrolls, at).toBe(false);
      await guest.evaluate(() => sessionStorage.clear());
    }
  }

  // a tablet: the shelf, then the conversation at full width, with no word broken inside
  await guest.setViewportSize({ width: 820, height: 1180 });
  await guest.goto('/career?role=data-analyst');
  await expect(guest.locator('[data-hub="career-chat-side"]')).toHaveCount(0);
  await guest.getByRole('button', { name: 'Who hires in Bahrain?' }).click();
  const thread = await guest.locator('[data-hub="career-thread"]').boundingBox();
  expect(thread?.width ?? 0).toBeGreaterThan(600);
  const names = guest.locator('[data-hub="career-employer-row"] .career-emprow__name');
  await expect(names.first()).toBeVisible();
  for (const name of await names.all()) {
    expect(await name.evaluate((el) => getComputedStyle(el).overflowWrap)).not.toBe('anywhere');
  }

  // a phone: each skill's module badge goes under its name
  await guest.setViewportSize({ width: 390, height: 844 });
  await guest.goto('/career?role=data-analyst');
  await guest.getByRole('button', { name: 'Which skills?' }).click();
  const row = guest.locator('.career-skillrow').first();
  await expect(row).toBeVisible();
  expect(await row.evaluate((el) => getComputedStyle(el).flexDirection)).toBe('column');
});
