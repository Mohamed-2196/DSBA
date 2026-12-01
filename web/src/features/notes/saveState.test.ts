import { describe, expect, it } from 'vitest';
import { ApiError, type ApiErrorCode } from '../../api/errors';
import { INK_SAVE_AFTER, INK_SAVE_AT_MOST_AFTER, canRetry, combinedState, inkSendIn, shownState } from './saveState';

describe('the note’s save state', () => {
  it('shows what needs the student most, text or handwriting', () => {
    expect(combinedState('saved', 'saved')).toBe('saved');
    expect(combinedState('saved', 'saving')).toBe('saving');
    expect(combinedState('unsaved', 'saving')).toBe('saving');
    expect(combinedState('saved', 'offline')).toBe('offline');
    expect(combinedState('offline', 'error')).toBe('error');
    expect(combinedState('error', 'conflict')).toBe('conflict');
  });
});

describe('trying a save again', () => {
  it('helps when the save didn’t arrive or the server failed, not when it refused what was sent', () => {
    const error = (status: number, code: ApiErrorCode = 'internal') => new ApiError({ status, code, message: 'm' });
    expect(canRetry(error(0, 'network'))).toBe(true);
    expect(canRetry(error(500))).toBe(true);
    expect(canRetry(error(429, 'rate_limited'))).toBe(true);
    expect(canRetry(error(422, 'invalid_input'))).toBe(false);
    expect(canRetry(error(413, 'too_large'))).toBe(false);
    expect(canRetry(error(404, 'not_found'))).toBe(false);
    expect(canRetry(new Error('anything else'))).toBe(true);
  });
});

describe('what the header shows while a save is on its way (COM-434)', () => {
  it('reads as changes waiting until the save has taken a moment, then as saving', () => {
    expect(shownState('saving', false)).toBe('unsaved');
    expect(shownState('saving', true)).toBe('saving');
    expect(shownState('unsaved', false)).toBe('unsaved');
  });

  it('never hides a state the student has to act on', () => {
    for (const s of ['saved', 'offline', 'conflict', 'error'] as const) {
      expect(shownState(s, false)).toBe(s);
      expect(shownState(s, true)).toBe(s);
    }
  });
});

describe('when the handwriting is sent (COM-434)', () => {
  it('waits for the pen to rest', () => {
    expect(INK_SAVE_AFTER).toBe(2_000);
    expect(inkSendIn(1_000, 1_000)).toBe(INK_SAVE_AFTER); // the first line
    expect(inkSendIn(5_000, 1_000)).toBe(INK_SAVE_AFTER); // another line 4 s later: the rest starts again
  });

  it('sends at most 10 s after the first line still waiting, however the pen keeps on', () => {
    expect(INK_SAVE_AT_MOST_AFTER).toBe(10_000);
    expect(inkSendIn(9_000, 0)).toBe(1_000);
    expect(inkSendIn(10_000, 0)).toBe(0);
    expect(inkSendIn(12_000, 0)).toBe(0); // late already: at once
  });
});
