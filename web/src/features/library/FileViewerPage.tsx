// /library/:fileId (a slug, or an id, which gives way to the slug's address): the file with a real preview (PDFs and
// images), its details, Download or Open, Star, Copy link and Report. Its uploader sees its review status; moderators
// can review it here.
import { useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { Link, Navigate, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { isApiError } from '../../api/errors';
import { moduleFilesPath } from '../../lib/modules';
import { appUrl } from '../../lib/share';
import { useCopyLink } from '../../lib/useCopyLink';
import { BREAKPOINTS, useDocumentTitle, useMediaQuery, useToast } from '../../state';
import { useModules } from '../../state/modules';
import {
  Badge,
  Button,
  EmptyState,
  Icon,
  IconButton,
  Menu,
  Page,
  Panel,
  QueryError,
  Skeleton,
  cx,
  glyph,
  timeAgo,
  type MenuItem,
} from '../../ui';
import { useAuth } from '../../auth';
import { AddToBoard, PaperDone, PaperScoreDialog } from '../board/public';
import { useReport } from '../forum/public';
import { useAnnotate } from '../notes/public';
import { useRecordVisit } from '../carryon/public';
import { useCoverApp } from '../../shell/coverApp';
import { useLibraryAccess } from './access';
import { downloadHref, itemPath, libraryKeys, openLinkHref, useLibraryItem } from './api';
import { DeleteItemDialog, EditItemDialog } from './components/EditItemDialog';
import { CoverThumb } from './components/CoverThumb';
import type { LinkState } from './types';
import { ReviewActions } from './components/ReviewActions';
import { StarButton } from './components/StarButton';
import { examTitle, isNew, linkPlace, moduleTag, pageParam, sizeLabel, statusInfo } from './display';
import { KIND_BY_ID, formatOf } from './kinds';
import type { PaperQuestion } from '../../api/types';
import type { LibraryItem } from './types';
import { useStar } from './useStar';
import { paperContext, questionAnchor, questionMark, usePaperQuestions, usePaperSittings } from './papers';
import { AskNoora } from './viewer/AskNoora';
import { ExamTimer, TimeMeButton, TimeMeDialog, timedPaper, useEndAttempt, useTimeMe } from './viewer/ExamTimer';
import { MetaPanel } from './viewer/MetaPanel';
import { holdPlace, placeIn, type Place } from './viewer/place';
import { Preview } from './viewer/Preview';
import { toolbarLayout, toolbarRoom, type MoreAction } from './viewer/toolbar';
import './FileViewerPage.css';

const isTyping = (t: EventTarget | null) =>
  t instanceof HTMLElement && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName));

function ViewerSkeleton() {
  return (
    <div className="lib-viewer is-stacked" aria-busy="true">
      <header className="lib-viewer__head">
        <Skeleton width={220} height={16} />
        <Skeleton width="min(520px, 80%)" height={30} />
      </header>
      <div className="lib-viewer__toolbar" />
      <div className="lib-viewer__body">
        <div className="lib-viewer__canvas lib-viewer__canvas--loading">
          <Skeleton className="lib-viewer__sheet-skeleton" radius={4} />
        </div>
      </div>
    </div>
  );
}

export default function FileViewerPage() {
  const { fileId } = useParams();
  const [params] = useSearchParams();
  const { search, state } = useLocation();
  const item = useLibraryItem(fileId);
  const { getModule } = useModules();
  const notFound = item.isError && isApiError(item.error) && (item.error.status === 404 || item.error.status === 422);
  useDocumentTitle(
    item.data ? examTitle(item.data, moduleTag(getModule(item.data.moduleId))) : notFound ? 'File not found' : null,
  );

  if (item.isPending) return <ViewerSkeleton />;
  if (item.isError) {
    return (
      <Page>
        {notFound ? (
          <Panel padding="none">
            <EmptyState
              icon={<Icon glyph={glyph.search} />}
              titleAs="h1"
              title="We couldn’t find that file"
              body="It may have been removed, or it isn’t published yet. Look for it on its module’s page instead."
              action={
                <Button variant="primary" to="/modules">
                  See all modules
                </Button>
              }
            />
          </Panel>
        ) : (
          <QueryError
            error={item.error}
            title="This file didn’t load"
            onRetry={() => void item.refetch()}
            retrying={item.isFetching}
          />
        )}
      </Page>
    );
  }
  // Opened by its id: the address becomes the one every link uses, its slug's.
  if (fileId !== item.data.slug)
    return <Navigate to={{ pathname: `/library/${item.data.slug}`, search }} state={state} replace />;
  return <FileView key={item.data.id} item={item.data} page={pageParam(params.get('page'))} />;
}

/** What the uploader (or a moderator) sees above an item that isn't public. */
function StatusBanner({ item, onEdit, onDelete }: { item: LibraryItem; onEdit: () => void; onDelete: () => void }) {
  const { suspended, moderator: managesLibrary } = useLibraryAccess();
  const status = statusInfo(item.status);
  if (!status) return null;
  const who = item.uploadedBy?.displayName;
  // A suspended uploader can't change anything (the API answers 403): don't offer it.
  const manage = item.isMine && !suspended && item.status !== 'removed';
  return (
    <div className={cx('lib-status', `lib-status--${item.status}`)} role="status" data-hub="file-status">
      <div className="lib-status__text">
        <Badge tone={status.tone} size="sm">
          {status.label}
        </Badge>
        {item.status === 'pending' ? (
          <p>
            {item.isMine
              ? `A student rep checks every upload before it’s public. Until then only you and the reps can see this page.${manage ? ' You can still edit the details or delete it.' : ''}`
              : `${who ?? 'A student'} uploaded this ${timeAgo(item.createdAt)}. Check it, then publish it or tell them why not.`}
          </p>
        ) : item.status === 'rejected' ? (
          <p>
            {item.reviewNote ? (
              <>
                <strong>Note from the student rep:</strong> {item.reviewNote}
              </>
            ) : (
              'This file wasn’t published.'
            )}{' '}
            {/* Rejected files leave storage a week after the review (security review SEC-14). */}
            {item.isMine
              ? 'This copy is deleted a week after the review: to share a fixed version, upload it as a new file.'
              : 'Its file is deleted a week after the review.'}
          </p>
        ) : (
          <p>This file was removed from the library.</p>
        )}
      </div>
      {item.status === 'pending' && managesLibrary ? (
        <ReviewActions item={item} className="lib-status__review" />
      ) : manage ? (
        <div className="lib-status__actions">
          {item.canEdit ? (
            <Button size="sm" leadingIcon={<Icon glyph={glyph.edit} />} onClick={onEdit}>
              Edit details
            </Button>
          ) : null}
          <Button size="sm" variant="ghost" leadingIcon={<Icon glyph={glyph.trash} />} onClick={onDelete}>
            Delete
          </Button>
        </div>
      ) : null}
    </div>
  );
}

function FileView({ item, page }: { item: LibraryItem; page: number | null }) {
  const location = useLocation();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const { push } = useToast();
  const copy = useCopyLink();
  const { suspended, moderator: managesLibrary } = useLibraryAccess();
  const { featureOn, requireAuth, status: authStatus } = useAuth();
  const { getModule } = useModules();
  const toggleStar = useStar();
  const isDesktop = useMediaQuery(BREAKPOINTS.desktop);
  const isMobile = useMediaQuery(BREAKPOINTS.mobile);
  const wide = useMediaQuery('(min-width: 1280px)');
  const [metaPref, setMetaPref] = useState<boolean | null>(null);
  const [dialog, setDialog] = useState<'edit' | 'delete' | null>(null);
  const [params, setParams] = useSearchParams();
  const [timeMeOpen, setTimeMeOpen] = useState(false);
  const isPaper = item.kind === 'past-paper' && item.source === 'file' && item.status === 'published';
  const { timer, start, pause, resume, end, stop } = useTimeMe();
  const timing = timer?.paper.id === item.id ? timer : null;
  const { close: closeTimer, score: scoreTimed, dialog: scoreDialog } = useEndAttempt({ end, stop });
  const [scoring, setScoring] = useState(false);
  // Full screen (COM-431): the drawn pages over the rail, the bars and the details, for this file only.
  const [fullFor, setFullFor] = useState<string | null>(null);
  const place = useRef<Place | null>(null);
  // the window's scroll when full screen began: the fixed viewer leaves the page's flow, so the window goes to the top
  const windowY = useRef(0);
  const viewerRef = useRef<HTMLDivElement>(null);
  const sittings = usePaperSittings(item.moduleId, { enabled: isPaper && item.examYear !== null });
  const report = paperContext(sittings.data?.sittings, item.id)?.reports[0] ?? null;
  // Opened at a tagged question (#q3, from a chapter's list or a thread): the paper marks where it starts.
  const pointsAtQuestion = isPaper && !!item.moduleId && featureOn('library.questions') && location.hash.length > 1;
  const questions = usePaperQuestions(item.id, { enabled: pointsAtQuestion });
  const mark = useMemo(
    () => (pointsAtQuestion ? questionMark(questions.data, location.hash) : null),
    [pointsAtQuestion, questions.data, location.hash],
  );

  useEffect(() => {
    if (params.get('time') === '1') {
      setTimeMeOpen(true);
      setParams(
        (p) => {
          p.delete('time');
          return p;
        },
        { replace: true, state: location.state },
      );
    }
  }, [params, setParams, location.state]);

  // A question in "Questions by topic": the PDF at its page, with its start marked.
  const openQuestion = (t: PaperQuestion) => {
    const search = new URLSearchParams(location.search);
    if (t.page) search.set('page', String(t.page));
    navigate({ search: `?${search.toString()}`, hash: questionAnchor(t) }, { replace: true, state: location.state });
  };
  const annotate = useAnnotate();

  const startAnnotating = () =>
    annotate.mutate(item.id, {
      onSuccess: (note) => navigate(`/notes/${note.id}`),
      onError: (err) =>
        push({
          title: 'Couldn’t open your notebook',
          body: isApiError(err) ? err.message : 'Check your connection and try again.',
          tone: 'alert',
        }),
    });
  const onAnnotate = () => {
    if (requireAuth('Sign in to annotate this file in your notebook', startAnnotating)) startAnnotating();
  };

  const state = location.state as Partial<LinkState> | null;
  const m = getModule(item.moduleId);
  // Back to the list that opened the file, else its module's files.
  const backTo = typeof state?.from === 'string' ? state.from : m ? moduleFilesPath(m.id) : '/modules';
  const linkState = useMemo<LinkState>(() => ({ from: backTo }), [backTo]);
  const name = examTitle(item, moduleTag(m));
  const kind = KIND_BY_ID[item.kind];
  const fmt = formatOf(item);
  const isLink = item.source === 'link';
  const metaOpen = isDesktop ? (metaPref ?? wide) : true;
  // The uploader of an item that isn't public manages it from the status banner; a suspended one can't.
  const canManage = managesLibrary || (item.isMine && item.status === 'published' && !suspended);
  const status = statusInfo(item.status);

  // In and out of full screen at the same place in the paper: what scrolls the pages changes, so the page at the top
  // is noted before and brought back after (the Preview stays mounted, with its zoom and ink). Out of it, the window
  // goes back where it was first, so the page around the paper is as the student left it.
  const full = fullFor === item.id;
  // and the app under it is out of reach of the keyboard and screen readers (COM-443)
  useCoverApp(viewerRef, full);
  const toggleFull = useCallback(
    (on: boolean) => {
      place.current = placeIn(document.querySelector('.lib-viewer__canvas'));
      if (on) windowY.current = window.scrollY;
      setFullFor(on ? item.id : null);
    },
    [item.id],
  );
  useLayoutEffect(() => {
    const at = place.current;
    place.current = null;
    if (!at) return undefined;
    if (!full) window.scrollTo(0, windowY.current);
    return holdPlace(at);
  }, [full]);

  // Esc leaves full screen, else goes back to where the student came from.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape' || e.defaultPrevented || e.metaKey || e.ctrlKey || e.altKey || isTyping(e.target)) return;
      if (document.querySelector('[aria-modal="true"], [role="menu"]')) return;
      e.preventDefault();
      if (full) toggleFull(false);
      else navigate(backTo);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [navigate, backTo, full, toggleFull]);

  // The download is counted by the API: re-read the item a moment later (cached by id or by slug).
  const counted = () =>
    window.setTimeout(
      () =>
        void qc.invalidateQueries({
          queryKey: libraryKeys.items,
          predicate: (q) => (q.state.data as LibraryItem | undefined)?.id === item.id,
        }),
      1500,
    );

  const copyLink = () => copy(appUrl(itemPath(item)), 'Anyone can open this file with it.');

  const published = item.status === 'published';
  // "Carry on" on Home and the module page: the files opened last.
  useRecordVisit(
    published
      ? {
          kind: item.kind === 'past-paper' ? 'paper' : 'file',
          id: item.id,
          path: itemPath(item),
          title: name,
          moduleId: item.moduleId ?? null,
          onItem: null,
        }
      : null,
  );
  const reporting = useReport('library_item', item.id);
  // What "Annotate in my notebook" writes over; a tablet, iPad or phone also gets a pen on the preview (COM-386).
  const writable = featureOn('notes') && fmt?.tag === 'PDF' && published;
  const keepsScores = isPaper && authStatus === 'signed-in' && featureOn('board');
  const layout = toolbarLayout({
    room: toolbarRoom(isMobile, wide),
    published,
    score: keepsScores,
    annotate: writable,
    report: published && !item.isMine && reporting !== null,
    edit: canManage && item.canEdit,
    delete: canManage && (item.isMine || managesLibrary) && item.status !== 'removed',
  });
  const moreAction: Record<MoreAction, MenuItem> = {
    score: {
      id: 'score',
      label: 'Save my score',
      icon: <Icon glyph={glyph.grades} />,
      onSelect: () => setScoring(true),
    },
    copy: { id: 'copy', label: 'Copy link', icon: <Icon glyph={glyph.link} />, onSelect: () => void copyLink() },
    annotate: {
      id: 'annotate',
      label: 'Annotate in my notebook',
      icon: <Icon glyph={glyph.notebook} />,
      disabled: annotate.isPending,
      onSelect: onAnnotate,
    },
    report: {
      id: 'report',
      label: reporting?.label ?? 'Report',
      icon: <Icon glyph={glyph.flag} active={!!reporting?.reported} />,
      onSelect: () => reporting?.open(),
    },
    edit: { id: 'edit', label: 'Edit details', icon: <Icon glyph={glyph.edit} />, onSelect: () => setDialog('edit') },
    delete: {
      id: 'delete',
      label: 'Delete',
      icon: <Icon glyph={glyph.trash} />,
      danger: true,
      onSelect: () => setDialog('delete'),
    },
  };
  const moreItems: MenuItem[] = layout.more.map((a, i) => (a ? moreAction[a] : { divider: true, id: `sep${i}` }));

  const removed = item.status === 'removed';
  const primary = removed ? null : isLink ? (
    <Button
      variant="primary"
      size={layout.primaryLabel ? 'md' : 'sm'}
      href={openLinkHref(item)}
      trailingIcon={<Icon glyph={glyph.external} />}
      className="lib-tb__original"
      onClick={counted}
      aria-label={`Open in ${linkPlace(item)} (opens in a new tab)`}
    >
      {layout.primaryLabel ? `Open in ${linkPlace(item)}` : 'Open'}
    </Button>
  ) : !layout.primaryLabel ? (
    <IconButton
      label={`Download ${name}`}
      icon={<Icon glyph={glyph.download} />}
      href={downloadHref(item)}
      onClick={counted}
      variant="primary"
    />
  ) : (
    <Button
      variant="primary"
      leadingIcon={<Icon glyph={glyph.download} />}
      href={downloadHref(item)}
      onClick={counted}
      className="lib-tb__download"
    >
      Download
    </Button>
  );

  return (
    <div
      ref={viewerRef}
      className={cx('lib-viewer', isDesktop ? 'is-app' : 'is-stacked', full && 'lib-viewer--full')}
      data-section="library"
      data-hub="file-viewer"
    >
      <header className="lib-viewer__head">
        <nav aria-label="Breadcrumb" className="lib-crumbs">
          <ol>
            <li>
              <Link to={backTo} className="lib-crumbs__back">
                <Icon glyph={glyph.chevronLeft} />
                Back
              </Link>
            </li>
            {m ? (
              <>
                <li>
                  <Link to={moduleFilesPath(m.id)}>
                    {m.unitCode ? <strong className="u-code">{m.unitCode}</strong> : null}{' '}
                    {m.unitCode ? m.shortName : m.name}
                  </Link>
                </li>
                <li>
                  <Link to={moduleFilesPath(m.id, item.kind)}>{kind.plural}</Link>
                </li>
              </>
            ) : (
              <li>{kind.plural}</li>
            )}
          </ol>
        </nav>
        <div className="lib-viewer__titlerow">
          <CoverThumb item={item} size="md" />
          <h1 className="lib-viewer__title" title={name === item.title ? undefined : item.title}>
            {name}
          </h1>
          <span className="lib-viewer__badges">
            {fmt ? <Badge tone="outline">{fmt.tag}</Badge> : <Badge tone="outline">Link</Badge>}
            {isNew(item) ? <Badge tone="highlight">New</Badge> : null}
            {featureOn('board') && item.kind === 'past-paper' ? <PaperDone itemId={item.id} /> : null}
          </span>
          {featureOn('board') && item.status === 'published' ? (
            <AddToBoard link={{ type: 'library_item', id: item.id }} className="lib-viewer__board" />
          ) : null}
        </div>
      </header>

      <div className="lib-viewer__toolbar" role="toolbar" aria-label="File" data-hub="file-toolbar">
        <div className="lib-tb__group lib-tb__info">
          <span className="lib-tb__facts">
            {moduleTag(m) ? <strong className={m?.unitCode ? 'u-code' : undefined}>{moduleTag(m)}</strong> : null}
            <span>{sizeLabel(item)}</span>
          </span>
        </div>
        <div className="lib-tb__group lib-tb__actions">
          {published ? (
            <StarButton
              on={item.starred}
              onToggle={() => toggleStar(item)}
              title={name}
              size="md"
              tooltip={isDesktop}
            />
          ) : null}
          {isPaper ? <TimeMeButton compact={!layout.timeMeLabel} onClick={() => setTimeMeOpen(true)} /> : null}
          {layout.annotate ? (
            <Button
              variant="secondary"
              leadingIcon={<Icon glyph={glyph.notebook} />}
              onClick={onAnnotate}
              loading={annotate.isPending}
              aria-label={layout.annotate === 'short' ? 'Annotate in my notebook' : undefined}
              data-hub="annotate-in-notebook"
            >
              {layout.annotate === 'short' ? 'Annotate' : 'Annotate in my notebook'}
            </Button>
          ) : null}
          <AskNoora item={item} page={page} compact={!layout.askLabel} />
          {moreItems.length ? (
            <Menu
              align="end"
              label="More actions"
              items={moreItems}
              trigger={
                <IconButton
                  label="More actions"
                  icon={<Icon glyph={glyph.more} />}
                  tooltip={isDesktop}
                  data-hub="file-more"
                />
              }
            />
          ) : null}
          {primary}
          {isDesktop ? (
            <>
              <span className="lib-tb__sep" aria-hidden="true" />
              <IconButton
                label={metaOpen ? 'Hide details' : 'Show details'}
                icon={<Icon glyph={glyph.info} />}
                toggle
                active={metaOpen}
                onClick={() => setMetaPref(!metaOpen)}
                tooltip
                tooltipSide="bottom"
              />
            </>
          ) : null}
        </div>
      </div>

      {timing ? (
        <ExamTimer
          timer={timing}
          report={report}
          onPause={pause}
          onResume={resume}
          onClose={() => closeTimer(timing)}
          onScore={() => scoreTimed(timing.paper)}
        />
      ) : null}
      {status ? (
        <StatusBanner item={item} onEdit={() => setDialog('edit')} onDelete={() => setDialog('delete')} />
      ) : null}

      <div className={cx('lib-viewer__body', isDesktop && metaOpen && 'has-meta')}>
        <div className="lib-viewer__canvas" role="region" aria-label={`${name}, preview`}>
          <Preview
            item={item}
            compact={isMobile}
            page={page}
            mark={mark}
            waitForMark={pointsAtQuestion && questions.isPending}
            pen={writable && !suspended}
            full={full}
            onFull={toggleFull}
          />
        </div>
        {metaOpen ? (
          <MetaPanel
            id="lib-file-meta"
            item={item}
            linkState={linkState}
            className={isDesktop ? undefined : 'lib-meta--stacked'}
            onQuestion={openQuestion}
          />
        ) : null}
      </div>

      {timeMeOpen ? (
        <TimeMeDialog
          open
          onClose={() => setTimeMeOpen(false)}
          onStart={(ms) => start(timedPaper(item, name), ms)}
          replacing={timer && !timing ? timer.paper.title : null}
        />
      ) : null}
      {scoreDialog}
      {scoring ? <PaperScoreDialog itemId={item.id} title={name} onClose={() => setScoring(false)} /> : null}
      {reporting?.dialog}

      {dialog === 'edit' ? <EditItemDialog item={item} open onClose={() => setDialog(null)} /> : null}
      {dialog === 'delete' ? (
        <DeleteItemDialog
          item={item}
          open
          onClose={() => setDialog(null)}
          onDeleted={() => {
            push({ title: 'Deleted', body: `“${item.title}” is no longer in the Hub.`, tone: 'success' });
            navigate(item.isMine ? '/account#your-files' : backTo, { replace: true });
          }}
        />
      ) : null}
    </div>
  );
}
