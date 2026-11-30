// Which viewer a PDF gets (COM-382): a browser that can't show PDFs itself (navigator.pdfViewerEnabled === false, e.g.
// Chrome set to "Download PDFs", likely Chrome on Android tablets) gets the pages drawn by the Hub, not a frame that
// Chrome fills with a blocked placeholder. Rendered to HTML in Node, with the file link and PdfPages stubbed.
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { LibraryItem } from '../types';

vi.mock('../api', () => ({
  useFileLink: () => ({ data: { url: 'https://bucket.test/paper.pdf', expiresIn: 300 }, isError: false }),
  downloadHref: () => '/download',
  openLinkHref: () => 'https://hub.test/download',
}));
vi.mock('./PdfPages', () => ({
  PdfPages: ({ href }: { href: string }) => createElement('div', { 'data-test': 'pdf-pages', 'data-href': href }),
}));

const { Preview } = await import('./Preview');

const item = {
  id: 'i1',
  slug: 'paper',
  title: 'ST2133 2024 paper',
  source: 'file',
  contentType: 'application/pdf',
  status: 'published',
} as unknown as LibraryItem;

function render(
  nav: Record<string, unknown> | undefined,
  props: { compact?: boolean; page?: number; mark?: { page: number; anchor: string | null; name: string } } = {},
) {
  vi.stubGlobal('navigator', nav);
  return renderToStaticMarkup(
    createElement(Preview, { item, compact: props.compact ?? false, page: props.page, mark: props.mark }),
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('Preview on a wide screen', () => {
  it('draws the pages itself when the browser has no PDF viewer', () => {
    const html = render({ pdfViewerEnabled: false }, { page: 4 });
    expect(html).toContain('data-test="pdf-pages"');
    expect(html).toContain('data-href="https://bucket.test/paper.pdf#page=4"');
    expect(html).not.toContain('<iframe');
  });

  it('keeps the browser’s viewer in a frame when it has one', () => {
    const html = render({ pdfViewerEnabled: true }, { page: 4 });
    expect(html).toContain('<iframe');
    expect(html).toContain('src="https://bucket.test/paper.pdf#page=4"');
    expect(html).not.toContain('pdf-pages');
  });

  it('keeps the frame when the browser doesn’t say (older Safari)', () => {
    const html = render({});
    expect(html).toContain('<iframe');
    expect(html).not.toContain('pdf-pages');
  });

  it('keeps the frame when there is no navigator at all', () => {
    const html = render(undefined);
    expect(html).toContain('<iframe');
    expect(html).not.toContain('pdf-pages');
  });

  it('draws the pages for a question to mark, even with a PDF viewer', () => {
    const html = render({ pdfViewerEnabled: true }, { mark: { page: 3, anchor: null, name: 'Q2' } });
    expect(html).toContain('data-test="pdf-pages"');
    expect(html).not.toContain('<iframe');
  });
});

describe('Preview on a phone', () => {
  it('draws the pages even with a PDF viewer', () => {
    const html = render({ pdfViewerEnabled: true }, { compact: true });
    expect(html).toContain('data-test="pdf-pages"');
    expect(html).not.toContain('<iframe');
  });
});
