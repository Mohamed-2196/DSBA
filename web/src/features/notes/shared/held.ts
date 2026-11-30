// The pictures of a shared copy that wait for the Hub's automatic check (SharedNote.picturesHeld): a reader is shown a
// stand-in for each, never a broken picture. Files aren't held: they open as usual.
import type { RichDoc } from '../draft';
import { picturesOfDoc } from '../pictures/document';

/** The uploads the copy shows as pictures: those in its text and those free on its pages. */
export function pictureUploads(doc: RichDoc): Set<string> {
  const ids = new Set(picturesOfDoc(doc).map((p) => p.upload));
  const walk = (node: unknown): void => {
    if (!node || typeof node !== 'object') return;
    const n = node as { type?: unknown; attrs?: { upload?: unknown }; content?: unknown };
    if (n.type === 'image' && typeof n.attrs?.upload === 'string') ids.add(n.attrs.upload);
    if (Array.isArray(n.content)) n.content.forEach(walk);
  };
  walk(doc);
  return ids;
}

const STAND_IN = `<svg xmlns="http://www.w3.org/2000/svg" width="480" height="320" viewBox="0 0 480 320" preserveAspectRatio="xMidYMid slice"><rect width="480" height="320" fill="#eef0f3"/><text x="240" y="168" font-family="system-ui, sans-serif" font-size="22" fill="#4a5563" text-anchor="middle">Picture being checked</text></svg>`;

/** Drawn in place of a picture that waits for the check. */
export const HELD_PICTURE = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(STAND_IN)}`;
