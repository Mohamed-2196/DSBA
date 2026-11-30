// Moderators: uploads waiting for review (GET /library/items?status=pending), oldest first, each with a
// preview, a download, Edit details, Publish and Reject (with a note the uploader sees), and what the Hub's automatic
// check found in it, while library.auto-check is on.
// Rendered in the Uploads section of features/manage/ManagePage.
import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { formatSize } from '../../api/uploads';
import { useModules } from '../../state/modules';
import {
  Badge,
  Button,
  CohortBadge,
  EmptyState,
  formatCount,
  glyph,
  Icon,
  Panel,
  QueryError,
  Skeleton,
  timeAgo,
} from '../../ui';
import { useLibraryAccess } from './access';
import { downloadHref, itemPath, openLinkHref, useFileLink, useLibraryList } from './api';
import { EditItemDialog } from './components/EditItemDialog';
import { FileThumb } from './components/FileThumb';
import { ReviewActions } from './components/ReviewActions';
import { checkLine, linkPlace } from './display';
import { examLabel } from '../../lib/exams';
import { formatOf, kindLabel, previewKind } from './kinds';
import type { LibraryItem } from './types';
import './UploadsQueue.css';

/** A picture shows itself, so the rep sees what they are about to publish (decision D9); other files show their
 *  cover. The first short-lived link is kept, so the picture doesn't reload when the link is refreshed. */
function QueueThumb({ item }: { item: LibraryItem }) {
  const picture = previewKind(item) === 'image';
  const link = useFileLink(picture ? item.id : null);
  const [src, setSrc] = useState<string | null>(null);
  if (!src && link.data) setSrc(link.data.url);
  if (!picture || !src) return <FileThumb item={item} size="related" className="lib-queue__thumb" />;
  return (
    <Link to={itemPath(item)} className="lib-queue__picture-link" tabIndex={-1} aria-hidden="true">
      <img className="lib-queue__picture" src={src} alt="" referrerPolicy="no-referrer" />
    </Link>
  );
}

/** What the Hub's automatic check found (library.auto-check): a tag, and Claude's reason. */
function CheckNote({ check }: { check: NonNullable<LibraryItem['check']> }) {
  const line = checkLine(check);
  return (
    <p className="lib-queue__check" data-hub="upload-check" data-state={check.state}>
      {line.tone === 'flag' ? (
        <Badge tone="alert" size="sm" icon={<Icon glyph={glyph.warning} />} className="lib-queue__flag">
          {line.tag}
        </Badge>
      ) : (
        <Badge tone={line.tone} size="sm" icon={check.state === 'checking' ? <Icon glyph={glyph.clock} /> : undefined}>
          {line.tag}
        </Badge>
      )}
      {line.text ? <span>{line.text}</span> : null}
    </p>
  );
}

function QueueRow({ item }: { item: LibraryItem }) {
  const { getModule } = useModules();
  const [editing, setEditing] = useState(false);
  const m = getModule(item.moduleId);
  const fmt = formatOf(item);
  const exam = examLabel(item);
  const who = item.uploadedBy;
  return (
    <li className="lib-queue__row" data-hub="upload-review">
      <QueueThumb item={item} />
      <div className="lib-queue__main">
        <p className="lib-queue__module">
          {m ? (
            <>
              {m.unitCode ? <span className="lib-queue__code">{m.unitCode}</span> : null}
              <span>{m.unitCode ? m.shortName : m.name}</span>
            </>
          ) : (
            <span>Not about one module</span>
          )}
          {m || item.year ? <CohortBadge year={m?.year ?? item.year} size="sm" /> : null}
        </p>
        <h3 className="lib-queue__title">
          <Link to={itemPath(item)}>{item.title}</Link>
        </h3>
        <p className="lib-queue__facts">
          <span>{kindLabel(item.kind)}</span>
          {exam ? <span>{exam}</span> : null}
          {item.source === 'file' ? (
            <span className="lib-queue__file" title={item.fileName ?? undefined}>
              {item.fileName}
              {fmt || item.sizeBytes ? ` (${[fmt?.tag, formatSize(item.sizeBytes)].filter(Boolean).join(', ')})` : ''}
            </span>
          ) : (
            <span>Link to {linkPlace(item)}</span>
          )}
        </p>
        <p className="lib-queue__by">
          Uploaded by <strong>{who?.displayName ?? 'a former member'}</strong>
          {who?.year ? `, Year ${who.year}` : ''}, <time dateTime={item.createdAt}>{timeAgo(item.createdAt)}</time>
          {item.authorName ? <> · credited to {item.authorName}</> : null}
        </p>
        {item.description ? <p className="lib-queue__desc">{item.description}</p> : null}
        {item.check ? <CheckNote check={item.check} /> : null}
        <div className="lib-queue__links">
          <Button size="sm" variant="ghost" leadingIcon={<Icon glyph={glyph.eye} />} to={itemPath(item)}>
            Preview
          </Button>
          {item.source === 'file' ? (
            <Button size="sm" variant="ghost" leadingIcon={<Icon glyph={glyph.download} />} href={downloadHref(item)}>
              Download
            </Button>
          ) : (
            <Button size="sm" variant="ghost" trailingIcon={<Icon glyph={glyph.external} />} href={openLinkHref(item)}>
              Open link
            </Button>
          )}
          <Button size="sm" variant="ghost" leadingIcon={<Icon glyph={glyph.edit} />} onClick={() => setEditing(true)}>
            Edit details
          </Button>
        </div>
      </div>
      <ReviewActions item={item} className="lib-queue__actions" />
      {editing ? <EditItemDialog item={item} open onClose={() => setEditing(false)} /> : null}
    </li>
  );
}

/** The library's review queue for moderators. */
export function UploadsQueue() {
  const { moderator: managesLibrary } = useLibraryAccess();
  const queue = useLibraryList({ status: 'pending' }, { limit: 100, enabled: managesLibrary });
  const items = useMemo(
    () =>
      [...(queue.data?.items ?? [])]
        .filter((i) => i.status === 'pending')
        .sort((a, b) => a.createdAt.localeCompare(b.createdAt)),
    [queue.data],
  );

  if (!managesLibrary) return null;

  let body;
  if (queue.isPending) {
    body = (
      <div className="lib-queue__loading" aria-hidden="true">
        {[0, 1].map((i) => (
          <div key={i} className="lib-queue__row">
            <Skeleton width={56} height={79} radius={2} />
            <Skeleton lines={3} />
          </div>
        ))}
      </div>
    );
  } else if (queue.isError) {
    body = (
      <QueryError
        error={queue.error}
        title="The review queue didn’t load"
        onRetry={() => void queue.refetch()}
        retrying={queue.isFetching}
        panel={false}
      />
    );
  } else if (!items.length) {
    body = (
      <EmptyState
        icon={<Icon glyph={glyph.success} />}
        title="No uploads waiting"
        body="When a student uploads a file, it waits here until a rep publishes it."
      />
    );
  } else {
    body = (
      <ol className="lib-queue__list" role="list">
        {items.map((item) => (
          <QueueRow key={item.id} item={item} />
        ))}
      </ol>
    );
  }

  return (
    <section className="lib-queue" aria-labelledby="lib-queue-title" data-hub="uploads-queue">
      <header className="lib-queue__head">
        <h2 id="lib-queue-title" className="lib-queue__h">
          Library uploads
          {items.length ? (
            <Badge tone="highlight" size="sm">
              {formatCount(items.length)} waiting
            </Badge>
          ) : null}
        </h2>
        <p className="lib-queue__intro">
          Publish files that are useful, in the right module, and something students may share. If you reject one, your
          note tells the uploader why.
        </p>
      </header>
      <Panel padding="none" className="lib-queue__panel">
        {body}
      </Panel>
    </section>
  );
}
