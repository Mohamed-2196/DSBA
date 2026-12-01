import { describe, expect, it } from 'vitest';
import { inTabOrder } from './tabOrder';

describe('inTabOrder', () => {
  it('keeps an element with no tabindex: a button, a link, or a contenteditable editor (whose tabIndex reads -1)', () => {
    expect(inTabOrder(null)).toBe(true);
  });

  it('keeps tabindex 0 and above', () => {
    expect(inTabOrder('0')).toBe(true);
    expect(inTabOrder('2')).toBe(true);
  });

  it('drops an element taken out of the Tab order (the search palette’s Clear and Esc)', () => {
    expect(inTabOrder('-1')).toBe(false);
  });
});
