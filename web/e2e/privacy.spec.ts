// /privacy follows GET /privacy: a service's lines show only while it handles students' data, and all of them show
// when that can't be read (COM-280 I4, I5). The answers are stubbed, so the dev stack's own switches don't matter.
import type { Page } from '@playwright/test';
import { expect, test } from './fixtures';

const flags = (page: Page, body: object | null) =>
  page.route('**/api/v1/privacy', (route) =>
    body ? route.fulfill({ json: body }) : route.fulfill({ status: 503, json: { code: 'unavailable' } }),
  );

test('names Anthropic and Mini Noora’s counts only while her answers are on', async ({ guest }) => {
  await flags(guest, { nooraAnswers: false, forumCheck: false, notesCheck: false, libraryCheck: false, aiApps: false });
  await guest.goto('/privacy');
  await expect(guest.getByRole('heading', { level: 1, name: 'Privacy notice' })).toBeVisible();
  // founder, 30 Nov 2026 (COM-372): the Hub is responsible, not a named person
  await expect(guest.getByText('DSBA Hub, built and run by one student.')).toBeVisible();
  await expect(guest.getByText(/Alnooh/)).toHaveCount(0);
  await expect(guest.getByText('Railway, Google, Apple, Mozilla and Microsoft are US companies')).toBeVisible();
  await expect(guest.getByText('How many questions you asked Mini Noora each day')).toHaveCount(0);
  await expect(guest.getByText('Mini Noora’s daily question counts stay')).toHaveCount(0);

  await guest.unrouteAll();
  await flags(guest, { nooraAnswers: true, forumCheck: false, notesCheck: false, libraryCheck: false, aiApps: false });
  await guest.reload();
  await expect(
    guest.getByText('Railway, Google, Apple, Mozilla, Microsoft and Anthropic are US companies'),
  ).toBeVisible();
  await expect(guest.getByText('How many questions you asked Mini Noora each day')).toBeVisible();
  await expect(guest.getByText(/Mini Noora’s daily question counts stay, without your name/)).toBeVisible();
  await expect(guest.getByText(/your year, the page you’re on/)).toBeVisible();
});

test('shows every service when the answer can’t be read', async ({ guest }) => {
  await flags(guest, null);
  await guest.goto('/privacy');
  // a 503 is retried twice before the page gives up on it
  await expect(guest.getByText(/your year, the page you’re on/)).toBeVisible({ timeout: 15_000 });
  await expect(
    guest.getByText(/against the Hub’s rules: forum posts and pictures, notes shared with a module/),
  ).toBeVisible();
  await expect(guest.getByText(/and files uploaded to the library while they wait/)).toBeVisible();
  await expect(guest.getByText(/if you connect one, the Hub gives it/)).toBeVisible();
});

test('sends people to “Report a bug”, with no email gap, and names Singapore once', async ({ guest }) => {
  await flags(guest, { nooraAnswers: false, forumCheck: false, notesCheck: false, libraryCheck: false, aiApps: false });
  await guest.goto('/privacy');
  await expect(guest.getByText('[CONTACT EMAIL]')).toHaveCount(0);
  await expect(guest.getByText(/keeps the Hub in Singapore\. Bahrain/)).toBeVisible();
  const ask = guest.getByRole('region', { name: 'Who’s responsible' }).getByRole('button', { name: 'Report a bug' });
  await ask.click();
  await expect(guest.getByRole('dialog')).toBeVisible();
  await expect(guest.getByLabel('What happened?')).toBeFocused();
  await guest.keyboard.press('Escape');
  await expect(guest.getByRole('dialog')).toHaveCount(0);
  await expect(ask).toBeFocused(); // back where the reader was
});
