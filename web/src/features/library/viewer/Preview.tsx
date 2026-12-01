import { Suspense, useState } from 'react';
import { isApiError } from '../../../api/errors';
import { formatSize } from '../../../api/uploads';
import { hostOf } from '../../../lib/share';
import { useMediaQuery } from '../../../state';
import { Button, Spinner, cx, glyph, Icon } from '../../../ui';
import { PreviewPen } from '../../notes/public';
import { downloadHref, openLinkHref, useFileLink } from '../api';
import { FileThumb } from '../components/FileThumb';
import { linkPlace } from '../display';
import { formatOf, previewKind } from '../kinds';
import type { LibraryItem } from '../types';
import { PdfPages, QuestionMarkBand, type QuestionMark } from './PdfPages';
import { TOUCH_FIRST, pdfViewer } from './pdfViewer';

/** Which app opens a format, for "Download it to open it in …". */
function opensIn(tag: string | undefined): string {
  switch (tag) {
    case 'DOC':
    case 'DOCX':
      return 'Word or Google Docs';
    case 'XLS':
    case 'XLSX':
      return 'Excel or Google Sheets';
    case 'PPT':
    case 'PPTX':
      return 'PowerPoint or Google Slides';
    case 'IPYNB':
      return 'Jupyter, VS Code or Google Colab';
    case 'R':
      return 'RStudio';
    default:
      return 'the app it was made with';
  }
}

/** False only when the browser says it can't show PDFs; older browsers (Safari before 16.4) don't say, and do. */
function browserShowsPdfs(): boolean {
  return typeof navigator === 'undefined' || navigator.pdfViewerEnabled !== false;
}

function Loading({ label }: { label: string }) {
  return (
    <div className="lib-preview__loading" role="status">
      <Spinner />
      <span>{label}</span>
    </div>
  );
}

/** Files the browser can't show, and links: the cover, what it is, and the way to open it. */
function NoPreview({ item, problem }: { item: LibraryItem; problem?: boolean }) {
  const fmt = formatOf(item);
  if (item.source === 'link') {
    const place = linkPlace(item);
    const host = hostOf(item.url);
    return (
      <div className="lib-nopreview" data-hub="file-nopreview">
        <FileThumb item={item} size="grid" />
        <div className="lib-nopreview__text">
          <h2 className="lib-nopreview__title">Kept on {place}</h2>
          <p>
            The Hub links to it and keeps no copy.
            {place === 'Google Drive' ? ' Google may ask you to sign in.' : ''}
          </p>
          <Button variant="primary" href={openLinkHref(item)} trailingIcon={<Icon glyph={glyph.external} />}>
            Open in {place}
          </Button>
          {host ? (
            <p className="lib-nopreview__note">
              <Icon glyph={glyph.external} aria-hidden="true" /> Opens {host} in a new tab
            </p>
          ) : null}
        </div>
      </div>
    );
  }
  return (
    <div className="lib-nopreview" data-hub="file-nopreview">
      <FileThumb item={item} size="grid" />
      <div className="lib-nopreview__text">
        <h2 className="lib-nopreview__title">
          {problem ? 'The preview didn’t load' : `No preview for ${fmt ? `${fmt.name}s` : 'this file'}`}
        </h2>
        <p>{problem ? 'You can still download the file.' : `Download it to open it in ${opensIn(fmt?.tag)}.`}</p>
        <Button variant="primary" href={downloadHref(item)} leadingIcon={<Icon glyph={glyph.download} />}>
          Download{item.sizeBytes ? ` (${[fmt?.tag, formatSize(item.sizeBytes)].filter(Boolean).join(', ')})` : ''}
        </Button>
      </div>
    </div>
  );
}

/** An image at its own size or fitted to the space (click to switch). */
function ImagePreview({ item, src }: { item: LibraryItem; src: string }) {
  const [actual, setActual] = useState(false);
  const [loaded, setLoaded] = useState(false);
  return (
    <div className={cx('lib-preview__image-wrap', actual && 'is-actual')}>
      {!loaded ? <Loading label="Loading the image" /> : null}
      <button
        type="button"
        className="lib-preview__image-button"
        onClick={() => setActual((a) => !a)}
        aria-label={actual ? 'Fit the image to the window' : 'Show the image at full size'}
      >
        <img
          className={cx('lib-preview__image', loaded && 'is-loaded')}
          src={src}
          alt={item.description || item.title}
          referrerPolicy="no-referrer"
          onLoad={() => setLoaded(true)}
          draggable={false}
        />
      </button>
      {loaded ? (
        <span className="lib-preview__zoomhint" aria-hidden="true">
          {actual ? <Icon glyph={glyph.zoomOut} /> : <Icon glyph={glyph.zoomIn} />}
          {actual ? 'Fit to the window' : 'See it full size'}
        </span>
      ) : null}
    </div>
  );
}

/**
 * The file itself: PDFs in the browser's PDF viewer and images as they are, both from a short-lived link
 * (GET /library/items/{id}/file). The Hub draws a PDF's pages itself (PdfPages) on phones, and on any screen whose
 * browser can't show PDFs (`navigator.pdfViewerEnabled === false`: Chrome set to "Download PDFs", likely Chrome on
 * Android tablets), where a frame would show Chrome's "This content is blocked" (COM-382). Other formats and links show
 * a card with Download or Open. `page` opens a PDF at that page (where a search found its words). `mark` opens it at a
 * tagged question and marks where the question starts: the Hub draws the pages then on every screen, as a browser's own
 * viewer can't be told to mark anything. On a device whose main input is touch, a PDF the student may write over gets
 * a pen on its drawn pages (pdfViewer); the ink goes into their note over it. Drawn pages have a full-screen button
 * (`onFull`); the page lays them over everything else while `full` is on.
 */
export function Preview({
  item,
  compact,
  page = null,
  mark = null,
  waitForMark = false,
  pen = false,
  full = false,
  onFull,
}: {
  item: LibraryItem;
  compact: boolean;
  page?: number | null;
  mark?: QuestionMark | null;
  /** the question to mark is still loading: show neither viewer yet, so one doesn't swap for the other */
  waitForMark?: boolean;
  /** the student may write over this PDF (as "Annotate in my notebook" does): a touch device gets a pen on it */
  pen?: boolean;
  /** the drawn pages fill the screen (COM-431); the frame of the browser's own viewer has its own full screen */
  full?: boolean;
  onFull?: (on: boolean) => void;
}) {
  const touchFirst = useMediaQuery(TOUCH_FIRST);
  const removed = item.status === 'removed';
  const kind = removed ? null : previewKind(item);
  const link = useFileLink(kind ? item.id : null);
  // The viewer keeps the first link it was given: a refreshed one would reload it (and lose the page).
  const [src, setSrc] = useState<string | null>(null);
  if (!src && link.data) setSrc(link.data.url);

  if (removed) {
    // Nothing serves a removed file any more (the API answers 404); the sweep deletes it a week later.
    return (
      <div className="lib-nopreview" data-hub="file-nopreview">
        <FileThumb item={item} size="grid" />
        <div className="lib-nopreview__text">
          <h2 className="lib-nopreview__title">This file was removed</h2>
          <p>
            It’s no longer in the library and can’t be opened. The file itself is deleted a week after it was removed.
          </p>
        </div>
      </div>
    );
  }
  if (!kind) return <NoPreview item={item} />;
  if (link.isError && !src) {
    // A file that wasn't published leaves storage a week after the review (security review SEC-14).
    const gone =
      item.status !== 'published' &&
      isApiError(link.error) &&
      (link.error.code === 'no_preview' || link.error.status === 404);
    if (gone) {
      return (
        <div className="lib-nopreview" data-hub="file-nopreview">
          <FileThumb item={item} size="grid" />
          <div className="lib-nopreview__text">
            <h2 className="lib-nopreview__title">This file was deleted</h2>
            <p>
              Files that aren’t published are deleted a week after the review.{' '}
              {item.isMine ? 'Upload it again to share a fixed version.' : ''}
            </p>
          </div>
        </div>
      );
    }
    return <NoPreview item={item} problem />;
  }
  if (!src) {
    // Offline the link waits for the connection (files aren't kept for offline reading): say so, not "Loading".
    const waiting = link.isPaused ? 'You’re offline. The file shows once you’re back online.' : null;
    return <Loading label={waiting ?? (kind === 'pdf' ? 'Loading the PDF' : 'Loading the image')} />;
  }

  if (kind === 'image') return <ImagePreview item={item} src={src} />;
  if (waitForMark) return <Loading label="Loading the PDF" />;
  const at = page ? `#page=${page}` : '';

  const viewer = pdfViewer({ touchFirst, pen, compact, marked: !!mark, showsPdfs: browserShowsPdfs() });
  if (viewer === 'pen') {
    // A tablet, iPad or phone: the Hub draws the pages, and the student writes on them (fingers scroll).
    return (
      <Suspense fallback={<Loading label="Loading the PDF" />}>
        <PreviewPen
          libraryItemId={item.id}
          src={src}
          href={(link.data?.url ?? src) + at}
          title={item.title}
          page={mark?.page ?? page}
          full={full}
          onFull={onFull}
          layer={
            mark
              ? (n, doc) => (n === mark.page ? <QuestionMarkBand doc={doc} n={n} mark={mark} ready /> : null)
              : undefined
          }
        />
      </Suspense>
    );
  }
  if (viewer === 'pages') {
    // Phone browsers show one page of a PDF in a frame, or nothing: the Hub draws it instead, so the paper stays here
    // beside Time me. A question to mark is drawn by the Hub on every screen, and so is a PDF in a browser that can't
    // show one (in a frame, Chrome swaps it for a placeholder page the CSP's frame-src blocks).
    return (
      <PdfPages
        src={src}
        href={(link.data?.url ?? src) + at}
        title={item.title}
        page={page}
        mark={mark}
        full={full}
        onFull={onFull}
      />
    );
  }

  return (
    <iframe
      key={at}
      className="lib-preview__frame"
      src={src + at}
      title={`${item.title} (PDF)`}
      referrerPolicy="no-referrer"
      data-hub="file-preview"
    />
  );
}
