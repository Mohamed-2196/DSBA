import { describe, expect, it } from 'vitest';
import { HELD_PICTURE, pictureUploads } from './held';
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
    expect(checkNotice(copy({ mine: true, hidden: true, check: 'held' }))).toEqual({
      tone: 'hidden',
      text: expect.stringContaining('Hidden for now') as string,
    });
    expect(checkNotice(copy({ picturesHeld: true }))).toEqual({
      tone: 'waiting',
      text: 'Its pictures show once they’ve been checked.',
    });
  });

  it('points the reps to Reports', () => {
    expect(checkNotice(copy({ canModerate: true, check: 'held' }))?.text).toContain('Manage, Reports');
  });
});

describe('held pictures', () => {
  it('finds the pictures in the text and on the pages, not the files', () => {
    const doc = {
      type: 'doc',
      attrs: { pictures: [{ id: 'f1', upload: 'free', sheet: 1000, x: 0, y: 0, w: 10, h: 10 }] },
      content: [
        { type: 'image', attrs: { upload: 'inline' } },
        { type: 'attachment', attrs: { upload: 'file', name: 'data.csv' } },
      ],
    };
    const ids = pictureUploads(doc as never);
    expect(ids.has('inline')).toBe(true);
    expect(ids.has('file')).toBe(false);
    expect(HELD_PICTURE.startsWith('data:image/svg+xml')).toBe(true);
  });
});
