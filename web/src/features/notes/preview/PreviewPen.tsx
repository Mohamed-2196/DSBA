// A library PDF's preview with a pen, on devices whose main input is touch: a Samsung tablet, an iPad, a phone
// (COM-386). The pages are the notebook's own writing surface (Surface), so the pen behaves as it does there: a stylus
// writes at once, fingers scroll, two fingers zoom, the pen's eraser end or button erases. With the Pen, Highlighter or
// Eraser picked on a device that has never seen a stylus, a finger writes too (two fingers then move the page).
//
// The ink goes into the student's note over this PDF, the one "Annotate in my notebook" opens: it is read when the
// preview opens (GET /notes?library_item_id=, which makes no note) and saved sheet by sheet as in the notebook
// (useInkSync), with its copy on this device. Looking makes no note: the first line written makes it
// (POST /notes/annotate), and the lines written before it is there wait here, then go into it. A guest is asked to
// sign in first. The preview has no typed text, pictures or pages of paper: those stay in the notebook.
import { useCallback, useEffect, useMemo, useRef, useState, type PointerEvent, type ReactNode } from 'react';
import type { PDFDocumentProxy } from 'pdfjs-dist';
import { errorMessage } from '../../../api/errors';
import type { Stroke } from '../../../api/types';
import { useAuth } from '../../../auth';
import { useLocalStorage, useToast } from '../../../state';
import { Button, Icon, IconButton, Spinner, cx, glyph, type Glyph } from '../../../ui';
import { useAnnotate, useNote, useNoteOver } from '../api';
import { SHOW_SAVING_AFTER, useLasted } from '../saveState';
import { usePdfAt } from '../pdf';
import { unanchoredChanges } from '../surface/anchors';
import { sheetsOf } from '../surface/layout';
import { Surface } from '../surface/Surface';
import { DEFAULT_PENS, PENS_KEY, STYLUS_KEY, asPens, type Tool } from '../surface/tools';
import { useZoom } from '../surface/useZoom';
import type { Step } from '../timeline';
import { useInkSync, type InkSync } from '../useInkSync';
import { useTimeline } from '../useTimeline';
import '../Notebook.css';
import './PreviewPen.css';

const NONE: readonly Stroke[] = [];
const SIGN_IN = 'Sign in to write on this file';
/** the lines wait to be sent (or a save has only just left): as the notebook's header (COM-434) */
const WRITING = 'Writing in your notebook';
const noHeight = () => undefined;

const TOOLS: { id: Tool; label: string; icon: Glyph }[] = [
  { id: 'pen', label: 'Pen', icon: glyph.pen },
  { id: 'highlighter', label: 'Highlighter', icon: glyph.highlighter },
  { id: 'eraser', label: 'Eraser', icon: glyph.eraser },
];

export interface PreviewPenProps {
  libraryItemId: string;
  /** the PDF's short-lived link */
  src: string;
  /** the PDF in the device's own viewer */
  href: string;
  title: string;
  /** the page to open at (a search hit, a tagged question) */
  page: number | null;
  /** what lies on page `n` under the ink: the question the paper was opened at, marked */
  layer?: (n: number, doc: PDFDocumentProxy) => ReactNode;
  /** the page lays the preview over the whole screen (COM-431); `onFull` gives the bar the button for it */
  full?: boolean;
  onFull?: (on: boolean) => void;
}

const isTyping = (t: EventTarget | null) =>
  t instanceof HTMLElement && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName));

/** What the bar says about the ink: saved where, or why not. "Saving…" only once a request has been on its way
 *  SHOW_SAVING_AFTER (`slow`). */
function saveLine(ink: InkSync, making: boolean, waiting: boolean, loading: boolean, slow: boolean): string | null {
  if (making) return slow ? 'Saving…' : WRITING;
  if (waiting) return 'Not saved yet.';
  if (loading) return 'Loading your writing…';
  switch (ink.state) {
    case 'saving':
      return slow ? 'Saving…' : WRITING;
    case 'unsaved':
      return WRITING;
    case 'offline':
      return 'Offline: kept on this device';
    case 'conflict':
      return 'Changed elsewhere: open it in your notebook';
    case 'error':
      return ink.error ?? 'Not saved';
    default:
      return ink.savedAt ? 'Saved in your notebook' : null;
  }
}

export default function PreviewPen({
  libraryItemId,
  src,
  href,
  title,
  page,
  layer,
  full = false,
  onFull,
}: PreviewPenProps) {
  const { status, requireAuth } = useAuth();
  const signedIn = status === 'signed-in';
  const { push } = useToast();
  const pdf = usePdfAt(src);
  const over = useNoteOver(libraryItemId, { enabled: signedIn });
  const annotate = useAnnotate();
  const [made, setMade] = useState<string | null>(null);
  const noteId = made ?? over.data ?? null;
  const note = useNote(noteId);
  const ink = useInkSync(noteId ?? '', note.data, { readOnly: !signedIn });
  const synced = noteId !== null && ink.load === 'ready';
  const { strokesOf: savedStrokes, setSheet: saveSheet } = ink;
  // a request on its way: the note being made, or a sheet being saved
  const slow = useLasted(annotate.isPending || ink.state === 'saving', SHOW_SAVING_AFTER);

  // ── lines written before the note is there: kept here, then put into it once its ink is read ──
  const waiting = useRef(new Map<number, readonly Stroke[]>());
  const [waitRev, setWaitRev] = useState(0);
  const making = useRef(false);
  const makeNote = useCallback(() => {
    if (making.current) return;
    making.current = true;
    annotate.mutate(libraryItemId, {
      onSuccess: (n) => setMade(n.id),
      onError: (e) => push({ title: 'Your writing isn’t saved yet', body: errorMessage(e), tone: 'alert' }),
      onSettled: () => {
        making.current = false;
      },
    });
  }, [annotate, libraryItemId, push]);

  const strokesOf = useCallback(
    (n: number) => (synced ? savedStrokes(n) : (waiting.current.get(n) ?? NONE)),
    [synced, savedStrokes],
  );
  const setSheet = useCallback(
    (n: number, strokes: readonly Stroke[]) => {
      if (synced) {
        saveSheet(n, strokes);
        return;
      }
      waiting.current.set(n, strokes);
      setWaitRev((r) => r + 1);
      if (!noteId) makeNote();
    },
    [synced, saveSheet, noteId, makeNote],
  );

  // ── undo and redo, as in the notebook (its timeline, with ink steps only) ──
  const applyStep = useCallback(
    (step: Step, how: 'undo' | 'redo') => {
      if (step.kind !== 'page') return;
      for (const c of step.ink) setSheet(c.sheet, how === 'undo' ? c.before : c.after);
    },
    [setSheet],
  );
  const history = useTimeline(null, applyStep);
  const onInk = useCallback(
    (given: Step) => {
      if (given.kind !== 'page') return;
      const step: Step = {
        ...given,
        ink: given.ink.map((c) => ({ ...c, after: unanchoredChanges(c.before, c.after) })),
      };
      history.record(step);
      for (const c of step.ink) setSheet(c.sheet, c.after);
    },
    [history, setSheet],
  );

  const { clear: clearHistory } = history;
  useEffect(() => {
    if (!synced || !waiting.current.size) return;
    let theirs = false;
    for (const [n, mine] of waiting.current) {
      const now = savedStrokes(n);
      if (now.length) theirs = true; // even where the lines written here were undone: their steps knew an empty page
      if (!mine.length) continue;
      const ids = new Set(now.map((s) => s.id));
      saveSheet(n, [...now, ...mine.filter((s) => !ids.has(s.id))]);
    }
    waiting.current.clear();
    setWaitRev((r) => r + 1);
    // the note already had ink there (written in another tab meanwhile): undo would write over it
    if (theirs) clearHistory();
  }, [synced, savedStrokes, saveSheet, clearHistory]);

  // Ctrl or ⌘ Z undoes, with Shift (or Y) redoes: a tablet's keyboard (not while the buttons are off).
  const locked = useRef(true);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (locked.current) return;
      if (e.defaultPrevented || !(e.metaKey || e.ctrlKey) || e.altKey || isTyping(e.target)) return;
      if (e.key !== 'z' && e.key !== 'Z' && e.key !== 'y') return;
      e.preventDefault();
      if (e.key === 'y' || e.shiftKey) history.redo();
      else history.undo();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [history]);

  // ── the tools: none picked reads the paper (a stylus still writes, and picks the pen) ──
  const [tool, setTool] = useState<Tool>('type');
  const [storedPens] = useLocalStorage<unknown>(PENS_KEY, DEFAULT_PENS);
  const pens = useMemo(() => asPens(storedPens), [storedPens]);
  const [stylusSeen, setStylusSeen] = useLocalStorage<boolean>(STYLUS_KEY, false);
  const pick = (t: Tool) => {
    const next = tool === t ? 'type' : t;
    if (requireAuth(SIGN_IN, () => setTool(next))) setTool(next);
  };
  // A guest's pen on the page: the sign-in comes first (the surface writes nothing for a guest).
  const onPenDown = (e: PointerEvent<HTMLDivElement>) => {
    if (e.pointerType === 'pen' && !signedIn && status !== 'loading') requireAuth(SIGN_IN);
  };

  // Nothing is drawn until the note's ink is read (a line on a sheet not read yet would replace it). That includes a
  // second look for the note while the first said there was none: it may have been made in the notebook since.
  const { isFetching: lookingAgain } = over;
  const looking = over.isPending || (made === null && over.data === null && lookingAgain);
  const loadingInk = noteId !== null && !synced;
  const reading = status === 'loading' || (signedIn && (looking || loadingInk));
  const failed = signedIn && (ink.load === 'failed' || over.isError || note.isError);
  const readOnly = !signedIn || reading || failed;
  useEffect(() => {
    locked.current = readOnly;
  }, [readOnly]);
  const retryLoad = () => {
    if (over.isError) void over.refetch();
    else if (note.isError) {
      // the note may be gone (deleted on another device): look for it again too, and the next line makes a new one
      void over.refetch();
      void note.refetch();
    } else ink.retryLoad();
  };

  // ── the pages: fitted to the width; opened at `page`, until the student moves them ──
  const [scroller, setScroller] = useState<HTMLDivElement | null>(null);
  const zoom = useZoom(scroller);
  const loaded = pdf.state.status === 'ready' ? pdf.state.pdf : null;
  const sheets = useMemo(() => (loaded ? sheetsOf(loaded.pages, 0) : []), [loaded]);
  const follow = useRef(true);
  useEffect(() => {
    follow.current = true;
  }, [page]);
  useEffect(() => {
    if (!scroller) return undefined;
    const stop = () => {
      follow.current = false;
    };
    scroller.addEventListener('touchstart', stop, { passive: true });
    scroller.addEventListener('wheel', stop, { passive: true });
    return () => {
      scroller.removeEventListener('touchstart', stop);
      scroller.removeEventListener('wheel', stop);
    };
  }, [scroller]);
  useEffect(() => {
    if (!page || !scroller || !sheets.length || !follow.current || !zoom.fitted) return;
    scroller.querySelector(`[data-sheet="${page - 1}"]`)?.scrollIntoView({ block: 'start' });
  }, [page, scroller, sheets, zoom.zoom, zoom.fitted]);

  const openOwn = (
    <Button
      variant="ghost"
      size="sm"
      href={href}
      external
      leadingIcon={<Icon glyph={glyph.external} />}
      className="lib-pen__open"
    >
      Open in your PDF viewer
    </Button>
  );
  if (pdf.state.status === 'error')
    return (
      <div className="lib-nopreview" data-hub="file-nopreview">
        <Icon glyph={glyph.filePdf} aria-hidden="true" className="lib-pdf__erricon" />
        <div className="lib-nopreview__text">
          <h2 className="lib-nopreview__title">The PDF didn’t open here</h2>
          <p>Check your connection and try again, or open it in your PDF viewer.</p>
          <div className="lib-pdf__actions">
            <Button variant="primary" onClick={pdf.retry}>
              Try again
            </Button>
            {openOwn}
          </div>
        </div>
      </div>
    );
  if (!loaded)
    return (
      <div className="lib-preview__loading" role="status">
        <Spinner />
        <span>Loading the PDF</span>
      </div>
    );

  // lines waiting for their note: being made, or the making failed (then the student can try again)
  const unsaved = waiting.current.size > 0 && !noteId;
  const stuck = unsaved && annotate.isError && !annotate.isPending;
  const line = signedIn ? saveLine(ink, unsaved && !stuck, stuck, loadingInk && !failed, slow) : null;
  return (
    <div className="lib-pen" data-hub="preview-pen">
      <div className="lib-pdf__bar lib-pen__bar">
        <div className="nb-tools" role="toolbar" aria-label="Write on this file">
          {TOOLS.map((t) => (
            <button
              key={t.id}
              type="button"
              className={cx('nb-tool', tool === t.id && 'is-active')}
              aria-label={t.label}
              aria-pressed={tool === t.id}
              title={t.label}
              onClick={() => pick(t.id)}
              disabled={status === 'loading'}
            >
              <Icon glyph={t.icon} active={tool === t.id} />
            </button>
          ))}
          <span className="lib-pen__sep" aria-hidden="true" />
          <button
            type="button"
            className="nb-tool"
            aria-label="Undo"
            title="Undo"
            onClick={history.undo}
            disabled={!history.canUndo || readOnly}
          >
            <Icon glyph={glyph.undo} />
          </button>
          <button
            type="button"
            className="nb-tool nb-tool--redo"
            aria-label="Redo"
            title="Redo"
            onClick={history.redo}
            disabled={!history.canRedo || readOnly}
          >
            <Icon glyph={glyph.undo} />
          </button>
        </div>
        {/* always there, so the bar keeps its shape as the line changes */}
        <span
          className={cx('lib-pen__state', (failed || stuck) && 'is-alert')}
          role="status"
          data-hub="preview-pen-state"
        >
          {failed ? (
            <>
              Your writing didn’t load.{' '}
              <button type="button" className="lib-pen__retry" onClick={retryLoad}>
                Try again
              </button>
            </>
          ) : stuck ? (
            <>
              {line}{' '}
              <button type="button" className="lib-pen__retry" onClick={makeNote}>
                Try again
              </button>
            </>
          ) : (
            line
          )}
        </span>
        {openOwn}
        {onFull ? (
          <IconButton
            icon={full ? glyph.collapse : glyph.expand}
            label={full ? 'Leave full screen' : 'Full screen'}
            toggle
            active={full}
            onClick={() => onFull(!full)}
            tooltip
            tooltipSide="bottom"
            className="lib-pen__full"
            data-hub="pdf-full"
          />
        ) : null}
      </div>
      <div
        ref={setScroller}
        className="nb-scroller lib-pen__pages"
        aria-label={`${title}, the PDF`}
        role="document"
        onPointerDownCapture={onPenDown}
        data-hub="preview-pen-pages"
      >
        <Surface
          sheets={sheets}
          paper="lined"
          zoom={zoom.zoom}
          onZoom={zoom.zoomTo}
          tool={tool}
          onTool={setTool}
          pens={pens}
          fingerDraws={!stylusSeen}
          onStylus={() => {
            if (!stylusSeen) setStylusSeen(true);
          }}
          strokesOf={strokesOf}
          revision={ink.revision + waitRev}
          onInk={onInk}
          pdf={loaded}
          text={null}
          readOnly={readOnly}
          scroller={scroller}
          onTextHeight={noHeight}
          pictures={null}
          onPdfSheet={layer && loaded ? (s) => (s.page ? layer(s.page, loaded.doc) : null) : undefined}
        />
      </div>
    </div>
  );
}
