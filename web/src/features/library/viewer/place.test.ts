import { describe, expect, it } from 'vitest';
import { pageAt } from './place';

// three pages 1000 high with 8 between them, the first 100 down the screen
const pages = [0, 1, 2].map((i) => ({ top: 100 + i * 1008, height: 1000 }));

describe('pageAt', () => {
  it('finds the page the top of the view falls on, and how far down it', () => {
    expect(pageAt(pages, 1108 + 400)).toEqual({ index: 1, at: 0.4 });
    expect(pageAt(pages, 100)).toEqual({ index: 0, at: 0 });
  });

  it('takes the first page below when the top of the view is above the pages or between two', () => {
    expect(pageAt(pages, 0)).toEqual({ index: 0, at: 0 });
    expect(pageAt(pages, 1104)).toEqual({ index: 1, at: 0 });
  });

  it('is null when every page is above the view, and skips pages not laid out yet', () => {
    expect(pageAt(pages, 5000)).toBeNull();
    expect(pageAt([{ top: 0, height: 0 }, ...pages], 50)).toEqual({ index: 1, at: 0 });
    expect(pageAt([], 0)).toBeNull();
  });
});
