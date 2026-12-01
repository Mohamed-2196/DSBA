// Manage → Career Navigator (holders of career.edit): add an employer, preview the change, save it, see it on
// /career as a student and in the activity log. Nothing is kept: the page is put back as it was.
import { expect, test } from './fixtures';
import { api } from './support';

test('a career editor edits Career Navigator, previews it, and students see the update', async ({
  admin,
  sara,
  run,
}) => {
  const employerName = `E2E Employer ${run.tag}`;
  // Read initial document so we can restore it in finally
  const initial = await api<{ version: number; data: Record<string, unknown> }>(admin, 'GET', '/api/v1/career/edit');
  expect(initial.status).toBe(200);

  try {
    await admin.goto('/manage?tab=career');
    await expect(admin.getByRole('heading', { name: 'Career Navigator', level: 2 })).toBeVisible();

    // The sections exist
    await expect(admin.getByRole('button', { name: /Employers/i })).toBeVisible();
    await expect(admin.getByRole('button', { name: /Tracks/i })).toBeVisible();
    await expect(admin.getByRole('button', { name: /Roles/i })).toBeVisible();

    // Add an employer: the new one opens for editing. Its name goes last: the employer takes its id from the name
    // when the name loses the focus (see the next test).
    await admin.getByRole('button', { name: 'Add an employer' }).click();
    const added = admin.locator('[data-item-id]').filter({ has: admin.locator('button[aria-expanded="true"]') });
    await added.getByRole('textbox', { name: 'Initials', exact: true }).fill('E2E');
    await added.getByRole('combobox', { name: 'Sector', exact: true }).fill('Technology'); // a box with suggestions
    await added
      .getByRole('textbox', { name: 'Why it’s here', exact: true })
      .fill('Leading technology employer for e2e test.');
    await added.getByRole('textbox', { name: 'Its own page', exact: true }).fill('https://example.com/careers');
    await added.getByRole('textbox', { name: 'Name', exact: true }).fill(employerName);

    // Preview drawer opens and shows the employer card
    await admin.getByRole('button', { name: 'Preview' }).click();
    const preview = admin.getByRole('dialog', { name: 'Preview' });
    await expect(preview).toBeVisible();
    // The page opens on Careers; the employers are under Vacancies, the first ones shown and the new one last.
    await preview.getByRole('tab', { name: 'Vacancies' }).click();
    await preview.getByRole('button', { name: /^Show all \d+ employers$/ }).click();
    await expect(preview.getByRole('heading', { name: employerName })).toBeVisible();
    await admin.getByRole('button', { name: 'Close' }).click();

    // Save changes
    await admin.getByRole('button', { name: 'Save' }).first().click();
    await expect(admin.getByText('Saved. Students see the changes now.')).toBeVisible();

    // Students see the new employer on /career
    await sara.goto('/career?part=vacancies&all=1');
    await expect(sara.getByRole('heading', { name: employerName })).toBeVisible();

    // Manage Activity log records the update
    await admin.goto('/manage?tab=activity');
    await expect(admin.getByText(/edited Career Navigator/i).first()).toBeVisible();
  } finally {
    // Restore initial document
    const current = await api<{ version: number }>(admin, 'GET', '/api/v1/career/edit');
    if (current.status === 200 && initial.body.data) {
      await api(admin, 'PUT', '/api/v1/career', {
        version: current.body.version,
        data: initial.body.data,
      });
    }
  }
});

test('typing an employer’s name and moving on to its initials keeps them', async ({ admin }) => {
  await admin.goto('/manage?tab=career');
  await admin.getByRole('button', { name: 'Add an employer' }).click();
  const added = admin.locator('[data-item-id]').filter({ has: admin.locator('button[aria-expanded="true"]') });
  await added.getByRole('textbox', { name: 'Name', exact: true }).fill('E2E Tab Employer');
  await admin.keyboard.press('Tab');
  await admin.keyboard.type('ET');
  await expect(added.getByRole('textbox', { name: 'Initials', exact: true })).toHaveValue('ET', { timeout: 3_000 });
});

test('Rate my CV is switched off, for admins too: no tab, and ?part=cv opens Careers (COM-429)', async ({
  sara,
  admin,
}) => {
  const listed = await api<{ features: string[] }>(sara, 'GET', '/api/v1/features');
  expect(listed.body.features).toContain('career');
  expect(listed.body.features).not.toContain('career.cv');
  for (const page of [sara, admin]) {
    await page.goto('/career?part=cv');
    const parts = page.getByRole('tablist');
    await expect(parts.getByRole('tab', { name: 'Careers' })).toHaveAttribute('aria-selected', 'true');
    await expect(parts.getByRole('tab', { name: 'Rate my CV' })).toHaveCount(0);
    await expect(page.locator('[data-hub="career-cv"]')).toHaveCount(0);
    const cvs = await api(page, 'GET', '/api/v1/career/cvs');
    expect(cvs.status).toBe(404);
  }
});

test('on a phone the filters open in a sheet that shows how many employers they leave (COM-441)', async ({ guest }) => {
  await guest.setViewportSize({ width: 390, height: 844 });
  await guest.goto('/career?part=vacancies');
  await guest.getByRole('button', { name: /^Filters/ }).click();
  const sheet = guest.getByRole('dialog', { name: 'Filters' });
  await expect(sheet).toBeVisible();
  const internships = sheet.locator('[data-hub="career-type"][data-option-id="internship"]');
  await sheet.getByText('Internships', { exact: true }).click(); // the row is the label
  await expect(internships).toBeChecked();
  const done = sheet.locator('[data-hub="career-filters-done"]');
  await expect(done).toHaveText(/^Show \d+ employers?$/);
  const n = (await done.innerText()).match(/\d+/)?.[0];
  await done.click();
  await expect(sheet).toBeHidden();
  await expect(guest.locator('[data-hub="career-count"]')).toContainText(`${n} employer`);
  await expect(guest.getByRole('button', { name: 'Filters (1)' })).toBeVisible();
});
