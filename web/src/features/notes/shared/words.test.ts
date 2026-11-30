import { describe, expect, it } from 'vitest';
import { checkNotice } from './words';

const copy = (over: Partial<Parameters<typeof checkNotice>[0]>) => ({
  hidden: false,
  mine: false,
  canModerate: false,
  check: null,
  picturesHeld: false,
  ...over,
});

describe('checkNotice', () => {
  it('says nothing about a copy the check has passed, or one a rep hid', () => {
    expect(checkNotice(copy({}))).toBeNull();
    expect(checkNotice(copy({ hidden: true, mine: true }))).toBeNull();
  });

  it('tells its writer why, and a reader only that the pictures come later', () => {
    expect(checkNotice(copy({ mine: true, check: 'checking' }))?.text).toMatch(/^Being checked/);
    expect(checkNotice(copy({ mine: true, check: 'held' }))?.text).toContain('wait for a student rep');
    expect(checkNotice(copy({ mine: true, check: 'held' }))?.text).toContain('You’ll get a notification');
    expect(checkNotice(copy({ mine: true, hidden: true, check: 'held' }))).toEqual({
      tone: 'waiting',
      text: expect.stringContaining('Waiting for a student rep') as string,
    });
    expect(checkNotice(copy({ picturesHeld: true }))).toEqual({
      tone: 'waiting',
      text: 'Its pictures and files show once they’ve been checked.',
    });
  });

  it('tells the reps what waits for them', () => {
    expect(checkNotice(copy({ canModerate: true, check: 'held' }))?.text).toContain('wait for a rep');
  });
});
