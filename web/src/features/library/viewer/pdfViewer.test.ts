// The pen on a PDF's preview is for devices whose main input is touch only (COM-386): with a mouse or trackpad the
// viewer is the one it always was, at every width and in every browser.
import { describe, expect, it } from 'vitest';
import { pdfViewer } from './pdfViewer';

const every = [true, false].flatMap((compact) =>
  [true, false].flatMap((marked) => [true, false].map((showsPdfs) => ({ compact, marked, showsPdfs }))),
);
const before = ({ compact, marked, showsPdfs }: (typeof every)[number]) =>
  compact || marked || !showsPdfs ? 'pages' : 'frame';

describe('pdfViewer', () => {
  it('never gives a mouse or trackpad the pen, and picks as before for it', () => {
    for (const c of every)
      for (const pen of [true, false]) expect(pdfViewer({ ...c, pen, touchFirst: false })).toBe(before(c));
  });

  it('gives a touch device the pen wherever the student may write over the file', () => {
    for (const c of every) expect(pdfViewer({ ...c, pen: true, touchFirst: true })).toBe('pen');
  });

  it('keeps the viewer as before on a touch device where the student may not write (notes off, suspended)', () => {
    for (const c of every) expect(pdfViewer({ ...c, pen: false, touchFirst: true })).toBe(before(c));
  });

  it('keeps the laptop’s wide frame and narrow drawn pages', () => {
    const laptop = { touchFirst: false, pen: true, marked: false, showsPdfs: true };
    expect(pdfViewer({ ...laptop, compact: false })).toBe('frame');
    expect(pdfViewer({ ...laptop, compact: true })).toBe('pages');
  });
});
